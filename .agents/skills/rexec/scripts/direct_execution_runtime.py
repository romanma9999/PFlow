from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Sequence


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from rflow_project import PATHS, WORKTREES
from rflow_runtime.criteria import validate_projection, ExecutionValidationError
from execution_runtime import (  # noqa: E402
    candidate_from_git,
    candidate_key,
    ExecutionValidationError,
    pain_event_paths,
    pain_store_launch_context,
    render_pain_files_created,
    validate_material_events,
    validate_judge_exchange,
)


NON_NEGATIVE_INTEGER = re.compile(r"^[0-9]+$")
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
FORBIDDEN_REVIEW_CONTEXT = {
    "conversation_history",
    "prior_agent_prose",
    "prior_conclusions",
    "prior_worker_result",
    "semantic_verdict",
    "worker_history",
}
FORBIDDEN_DURABLE_PAIN_CONTEXT = {
    "PAIN_STORE_PATH",
    "pain_store_path",
    "pain_context",
    "pain_content",
    "pain_status",
    "pain_evidence",
    "pain_digest",
}


class DirectExecutionValidationError(RuntimeError):
    pass


@dataclass(frozen=True)
class DirectExecutionOptions:
    fix_cycle_mode: str
    fix_cycles: int | None
    verify: bool
    source: str


@dataclass(frozen=True)
class CandidateMaterialization:
    candidate_identity: dict[str, Any]
    candidate_ref: str
    checkout_path: str
    runtime_path: str
    workspace_fingerprint: str


def parse_rexec_invocation(argv: Sequence[str]) -> DirectExecutionOptions:
    """Parse the skill arguments without treating rexec as a shell command."""
    tokens = list(argv)
    if tokens and tokens[0] == "rexec":
        tokens.pop(0)
    fix_cycles: int | None = None
    verify = False
    seen_fix_cycles = False
    seen_verify = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "--verify":
            if seen_verify:
                raise DirectExecutionValidationError("--verify may be specified only once")
            verify = True
            seen_verify = True
            index += 1
            continue
        if token == "--fix-cycles":
            if seen_fix_cycles:
                raise DirectExecutionValidationError("--fix-cycles may be specified only once")
            if index + 1 >= len(tokens):
                raise DirectExecutionValidationError("--fix-cycles requires a non-negative integer")
            value = tokens[index + 1]
            if not NON_NEGATIVE_INTEGER.fullmatch(value):
                raise DirectExecutionValidationError(
                    f"Invalid --fix-cycles value {value!r}; expected a non-negative integer"
                )
            fix_cycles = int(value)
            seen_fix_cycles = True
            index += 2
            continue
        if token.startswith("-"):
            raise DirectExecutionValidationError(f"Unknown rexec option: {token}")
        break
    source_tokens = tokens[index:]
    if not source_tokens:
        raise DirectExecutionValidationError(
            "rexec requires a finalized prompt, direct handoff, or cohesive plan"
        )
    if any(token in {"--fix-cycles", "--verify"} for token in source_tokens[1:]):
        raise DirectExecutionValidationError("rexec options must precede the task source")
    source = " ".join(source_tokens)
    if not source.strip():
        raise DirectExecutionValidationError("rexec task source must be non-empty")
    return DirectExecutionOptions(
        fix_cycle_mode="explicit_numeric" if seen_fix_cycles else "implicit_auto",
        fix_cycles=fix_cycles,
        verify=verify,
        source=source,
    )


def parse_rexec_text(invocation: str) -> DirectExecutionOptions:
    # Tokenize only the option prefix. The remaining source is opaque Markdown.
    prefix = []
    tokens = iter(re.finditer(r"\S+", invocation))
    for match in tokens:
        token = match[0]
        if (not prefix and token == "rexec") or token == "--verify":
            prefix.append(token)
        elif token == "--fix-cycles":
            prefix.append(token)
            value = next(tokens, None)
            if value:
                prefix.append(value[0])
        else:
            source = invocation[match.start():]
            if not source.startswith("## ") and "\n" not in source:
                if any(t in {"--verify", "--fix-cycles"} for t in source.split()[1:]):
                    raise DirectExecutionValidationError("rexec options must precede the task source")
            return parse_rexec_invocation(prefix + [source])
    return parse_rexec_invocation(prefix)


def _unique_nonempty_strings(values: Any, label: str) -> list[str]:
    if not isinstance(values, list) or any(
        not isinstance(value, str) or not value.strip() for value in values
    ):
        raise DirectExecutionValidationError(f"{label} must contain non-empty strings")
    if len(values) != len(set(values)):
        raise DirectExecutionValidationError(f"{label} must not contain duplicates")
    return values


def _projection_ids(items: Sequence[dict[str, Any]], label: str) -> list[str]:
    try:
        identifiers = [item["id"] for item in items]
    except (KeyError, TypeError) as exc:
        raise DirectExecutionValidationError(f"{label} must contain objects with id") from exc
    return _unique_nonempty_strings(identifiers, f"{label} IDs")


def _nested_keys(value: Any) -> set[str]:
    if isinstance(value, dict):
        keys = set(value)
        for item in value.values():
            keys.update(_nested_keys(item))
        return keys
    if isinstance(value, list):
        keys: set[str] = set()
        for item in value:
            keys.update(_nested_keys(item))
        return keys
    return set()


def review_worker_launch_context(pain_store_path: Path | None = None) -> dict[str, str]:
    return pain_store_launch_context("review_worker", pain_store_path)


def terminal_verifier_launch_context() -> dict[str, str]:
    return pain_store_launch_context("terminal_verifier")


def collect_direct_pain_paths(
    owner_events: Any, cycle_results: Sequence[dict[str, Any]]
) -> list[str]:
    paths = pain_event_paths(owner_events)
    for result in cycle_results:
        paths.extend(pain_event_paths(result.get("material_events", [])))
    return sorted(set(paths))


def render_direct_pain_summary(
    owner_events: Any, cycle_results: Sequence[dict[str, Any]]
) -> str:
    return render_pain_files_created(collect_direct_pain_paths(owner_events, cycle_results))


def validate_review_cycle_assignment(
    assignment: dict[str, Any],
    *,
    authoritative_task: str,
    acceptance_criteria: Sequence[dict[str, Any]],
    required_checks: Sequence[dict[str, Any]],
    expected_cycle_index: int,
    prior_role_instance_ids: Sequence[str] = (),
) -> None:
    required = {
        "kind",
        "cycle_index",
        "role_instance_id",
        "history_inherited",
        "fork_turns",
        "task",
        "current_workspace_state",
        "applicable_rules",
        "acceptance_criteria",
        "required_checks",
        "instructions",
        "nested_invocation",
    }
    missing = sorted(required - set(assignment))
    if missing:
        raise DirectExecutionValidationError(f"Review assignment is missing fields: {missing}")
    forbidden = sorted(FORBIDDEN_REVIEW_CONTEXT.intersection(assignment))
    if forbidden:
        raise DirectExecutionValidationError(
            f"Fresh review assignment contains prior-agent context: {forbidden}"
        )
    durable_pain = sorted(FORBIDDEN_DURABLE_PAIN_CONTEXT.intersection(_nested_keys(assignment)))
    if durable_pain:
        raise DirectExecutionValidationError(
            f"Review assignment serializes out-of-band pain context: {durable_pain}"
        )
    unexpected = sorted(set(assignment) - required)
    if unexpected:
        raise DirectExecutionValidationError(f"Review assignment has unexpected fields: {unexpected}")
    if assignment["kind"] != "rexec_review_cycle_assignment":
        raise DirectExecutionValidationError("Review assignment kind is invalid")
    if assignment["cycle_index"] != expected_cycle_index or expected_cycle_index < 1:
        raise DirectExecutionValidationError("Review cycles must use consecutive one-based indices")
    role_instance_id = assignment["role_instance_id"]
    if not isinstance(role_instance_id, str) or not role_instance_id.strip():
        raise DirectExecutionValidationError("Review role_instance_id must be non-empty")
    if role_instance_id in set(prior_role_instance_ids):
        raise DirectExecutionValidationError("Each review cycle requires a distinct fresh agent")
    if assignment["history_inherited"] is not False or assignment["fork_turns"] != "none":
        raise DirectExecutionValidationError("Review cycles must be zero-history fresh agents")
    if assignment["task"] != authoritative_task:
        raise DirectExecutionValidationError("Review assignment does not contain the authoritative task")
    if assignment["acceptance_criteria"] != list(acceptance_criteria):
        raise DirectExecutionValidationError("Review assignment criterion projection is incomplete or changed")
    if assignment["required_checks"] != list(required_checks):
        raise DirectExecutionValidationError("Review assignment check projection is incomplete or changed")
    try:
        validate_projection(assignment)
    except ExecutionValidationError as exc:
        raise DirectExecutionValidationError(str(exc)) from exc
    if not isinstance(assignment["current_workspace_state"], str) or not assignment[
        "current_workspace_state"
    ].strip():
        raise DirectExecutionValidationError("Review assignment requires the current workspace state")
    _unique_nonempty_strings(assignment["applicable_rules"], "Applicable rules")
    _unique_nonempty_strings(assignment["instructions"], "Review instructions")
    nested = assignment["nested_invocation"]
    if nested is not None:
        if not isinstance(nested, str) or not nested.strip():
            raise DirectExecutionValidationError("nested_invocation must be null or non-empty")
        options = parse_rexec_text(nested)
        if options.fix_cycles != 0 or options.verify:
            raise DirectExecutionValidationError(
                "A nested review invocation must use --fix-cycles 0 without --verify"
            )


def validate_review_cycle_result(
    result: dict[str, Any],
    *,
    acceptance_criteria: Sequence[dict[str, Any]],
    required_checks: Sequence[dict[str, Any]],
    expected_cycle_index: int,
    expected_role_instance_id: str | None = None,
) -> bool:
    required = {
        "kind",
        "cycle_index",
        "role_instance_id",
        "status",
        "changed_files",
        "criterion_evidence",
        "check_results",
        "blockers",
        "residual_risks",
    }
    missing = sorted(required - set(result))
    if missing:
        raise DirectExecutionValidationError(f"Review result is missing fields: {missing}")
    if result["kind"] != "rexec_review_cycle_result":
        raise DirectExecutionValidationError("Review result kind is invalid")
    if result["cycle_index"] != expected_cycle_index:
        raise DirectExecutionValidationError("Review result cycle index does not match its assignment")
    if expected_role_instance_id is not None and result["role_instance_id"] != expected_role_instance_id:
        raise DirectExecutionValidationError("Review result came from another agent")
    if result["status"] not in {"completed", "failed", "blocked"}:
        raise DirectExecutionValidationError("Review result status is invalid")
    durable_pain = sorted(FORBIDDEN_DURABLE_PAIN_CONTEXT.intersection(_nested_keys(result)))
    if durable_pain:
        raise DirectExecutionValidationError(
            f"Review result serializes out-of-band pain context: {durable_pain}"
        )
    unexpected = sorted(set(result) - required - {"material_events"})
    if unexpected:
        raise DirectExecutionValidationError(f"Review result has unexpected fields: {unexpected}")
    try:
        validate_material_events(result.get("material_events", []))
    except ExecutionValidationError as exc:
        raise DirectExecutionValidationError(f"Review material_events are invalid: {exc}") from exc
    _unique_nonempty_strings(result["changed_files"], "Changed files")
    blockers = _unique_nonempty_strings(result["blockers"], "Blockers")
    residual_risks = _unique_nonempty_strings(result["residual_risks"], "Residual risks")

    criterion_ids = _projection_ids(acceptance_criteria, "Acceptance criteria")
    criterion_evidence = result["criterion_evidence"]
    if not isinstance(criterion_evidence, list):
        raise DirectExecutionValidationError("criterion_evidence must be an array")
    observed_criteria: list[str] = []
    for item in criterion_evidence:
        if not isinstance(item, dict) or set(item) != {"criterion_id", "status", "direct_evidence"}:
            raise DirectExecutionValidationError("Criterion evidence has invalid fields")
        observed_criteria.append(item["criterion_id"])
        if item["status"] not in {"satisfied", "unsatisfied", "unavailable"}:
            raise DirectExecutionValidationError("Criterion evidence status is invalid")
        if not isinstance(item["direct_evidence"], str) or not item["direct_evidence"].strip():
            raise DirectExecutionValidationError("Every criterion needs direct evidence")
    if len(observed_criteria) != len(set(observed_criteria)) or set(observed_criteria) != set(
        criterion_ids
    ):
        raise DirectExecutionValidationError("Review result must cover every criterion exactly once")

    check_ids = _projection_ids(required_checks, "Required checks")
    check_results = result["check_results"]
    if not isinstance(check_results, list):
        raise DirectExecutionValidationError("check_results must be an array")
    observed_checks: list[str] = []
    for item in check_results:
        if not isinstance(item, dict) or set(item) != {"check_id", "status", "direct_evidence"}:
            raise DirectExecutionValidationError("Check result has invalid fields")
        observed_checks.append(item["check_id"])
        if item["status"] not in {"passed", "failed", "blocked", "not_runnable"}:
            raise DirectExecutionValidationError("Check result status is invalid")
        if not isinstance(item["direct_evidence"], str) or not item["direct_evidence"].strip():
            raise DirectExecutionValidationError("Every required check needs direct evidence")
    if len(observed_checks) != len(set(observed_checks)) or set(observed_checks) != set(check_ids):
        raise DirectExecutionValidationError("Review result must cover every required check exactly once")

    if result["status"] == "completed" and blockers:
        raise DirectExecutionValidationError("A completed review cycle cannot report blockers")
    if result["status"] in {"failed", "blocked"} and not blockers:
        raise DirectExecutionValidationError("A failed or blocked review cycle must report a blocker")

    return (
        result["status"] == "completed"
        and not result["changed_files"]
        and not blockers
        and not residual_risks
        and all(item["status"] in {"satisfied", "unavailable"} for item in criterion_evidence)
        and all(item["status"] in {"passed", "not_runnable"} for item in check_results)
    )


def validate_auto_cycle_decision(decision: Any) -> dict[str, str]:
    if not isinstance(decision, dict) or set(decision) != {"additional_cycle", "reason"}:
        raise DirectExecutionValidationError(
            "Auto-cycle decision must contain exactly additional_cycle and reason"
        )
    if decision["additional_cycle"] not in {"run", "skip"}:
        raise DirectExecutionValidationError("additional_cycle must be run or skip")
    reason = decision["reason"]
    if not isinstance(reason, str) or not reason.strip():
        raise DirectExecutionValidationError("Auto-cycle decision reason must be non-empty")
    if len(reason.strip()) > 240:
        raise DirectExecutionValidationError("Auto-cycle decision reason must be concise")
    if re.search(
        r"\b(?:semantic\s+(?:pass|acceptance|verdict)|candidate\s+(?:is\s+)?accepted|acceptance\s+(?:is\s+)?granted)\b",
        reason,
        re.IGNORECASE,
    ):
        raise DirectExecutionValidationError(
            "Auto-cycle decision reason must not claim or imply semantic acceptance"
        )
    return {"additional_cycle": decision["additional_cycle"], "reason": reason.strip()}


def selected_fix_cycle_count(
    options: DirectExecutionOptions, auto_decision: dict[str, Any] | None
) -> int:
    if options.fix_cycle_mode == "explicit_numeric":
        if options.fix_cycles is None or options.fix_cycles < 0:
            raise DirectExecutionValidationError("Explicit numeric mode requires a cycle count")
        if auto_decision is not None:
            raise DirectExecutionValidationError(
                "Explicit numeric mode must not contain an auto-cycle decision"
            )
        return options.fix_cycles
    if options.fix_cycle_mode != "implicit_auto" or options.fix_cycles is not None:
        raise DirectExecutionValidationError("Direct execution fix-cycle mode is invalid")
    if auto_decision is None:
        raise DirectExecutionValidationError("Implicit auto mode requires an auto-cycle decision")
    validated = validate_auto_cycle_decision(auto_decision)
    return 1 if validated["additional_cycle"] == "run" else 0


def direct_execution_evidence(
    options: DirectExecutionOptions,
    *,
    auto_decision: dict[str, Any] | None,
    cycle_results: Sequence[dict[str, Any]],
    verification_completed: bool,
    unresolved_risks: Sequence[str] = (),
    main_status: str = "completed",
) -> dict[str, Any]:
    if main_status not in {"completed", "failed", "blocked", "timeout"}:
        raise DirectExecutionValidationError("Main implementation status is invalid")
    if main_status != "completed":
        if auto_decision is not None or cycle_results or verification_completed:
            raise DirectExecutionValidationError(
                "Failed, blocked, or timed-out main passes cannot decide, review, or verify"
            )
        if options.fix_cycle_mode == "explicit_numeric":
            selected = selected_fix_cycle_count(options, None)
        elif options.fix_cycle_mode == "implicit_auto" and options.fix_cycles is None:
            selected = 0
        else:
            raise DirectExecutionValidationError("Direct execution fix-cycle mode is invalid")
    else:
        selected = selected_fix_cycle_count(options, auto_decision)
    if len(cycle_results) > selected:
        raise DirectExecutionValidationError("Completed cycles exceed the selected cycle count")
    if verification_completed and not options.verify:
        raise DirectExecutionValidationError(
            "Completed terminal verification requires explicit --verify"
        )
    if verification_completed and len(cycle_results) != selected:
        raise DirectExecutionValidationError(
            "Terminal verification cannot complete before selected cycles"
        )
    risks = _unique_nonempty_strings(list(unresolved_risks), "Unresolved risks")
    return {
        "fix_cycle_mode": options.fix_cycle_mode,
        "auto_decision": (
            validate_auto_cycle_decision(auto_decision)
            if options.fix_cycle_mode == "implicit_auto" and auto_decision is not None
            else None
        ),
        "fix_cycles_selected": selected,
        "fix_cycles_completed": len(cycle_results),
        "verify_requested": options.verify,
        "verification_completed": verification_completed,
        "last_cycle_changed_files": bool(cycle_results and cycle_results[-1].get("changed_files")),
        "unresolved_risks": risks,
    }


def next_direct_action(
    options: DirectExecutionOptions,
    *,
    main_status: str,
    cycle_results: Sequence[dict[str, Any]],
    acceptance_criteria: Sequence[dict[str, Any]],
    required_checks: Sequence[dict[str, Any]],
    auto_decision: dict[str, Any] | None = None,
    verification_count: int = 0,
    work_deadline_reached: bool = False,
) -> str:
    if main_status not in {"completed", "failed", "blocked"}:
        raise DirectExecutionValidationError("Main implementation status is invalid")
    if verification_count not in {0, 1}:
        raise DirectExecutionValidationError("rexec may launch at most one terminal verifier")
    if main_status != "completed":
        if cycle_results or verification_count or auto_decision is not None:
            raise DirectExecutionValidationError(
                "No auto decision, review, or verification may follow main-pass failure"
            )
        return "report_failure"

    try:
        validate_projection(dict(acceptance_criteria=acceptance_criteria, required_checks=required_checks))
    except ExecutionValidationError as exc:
        raise DirectExecutionValidationError(str(exc)) from exc
    if options.fix_cycle_mode == "implicit_auto" and auto_decision is None:
        if cycle_results or verification_count:
            raise DirectExecutionValidationError(
                "Auto-cycle decision must precede review and verification"
            )
        return "auto_cycle_decision"
    selected_cycles = selected_fix_cycle_count(options, auto_decision)
    if len(cycle_results) > selected_cycles:
        raise DirectExecutionValidationError("More review cycles ran than the selected count permits")

    prior_roles: set[str] = set()
    for index, result in enumerate(cycle_results, start=1):
        role = result.get("role_instance_id")
        if role in prior_roles:
            raise DirectExecutionValidationError("Review cycles must use distinct fresh agents")
        prior_roles.add(role)
        validate_review_cycle_result(
            result,
            acceptance_criteria=acceptance_criteria,
            required_checks=required_checks,
            expected_cycle_index=index,
        )
        if result["status"] in {"failed", "blocked"}:
            if index != len(cycle_results) or verification_count:
                raise DirectExecutionValidationError(
                    "A failed or blocked review cycle must stop later cycles and verification"
                )
            return "report_failure"
    cycles_finished = len(cycle_results) == selected_cycles
    if not cycles_finished:
        if verification_count:
            raise DirectExecutionValidationError("Terminal verification cannot precede required cycles")
        return "report_blocked_deadline" if work_deadline_reached else "review_cycle"

    if options.verify:
        if verification_count == 0:
            return "report_blocked_deadline" if work_deadline_reached else "terminal_verification"
        return "report"
    if verification_count:
        raise DirectExecutionValidationError("Terminal verification requires explicit --verify")
    return "report"


def validate_terminal_verification(
    assignment: dict[str, Any],
    result: dict[str, Any],
    *,
    authoritative_task: str,
    acceptance_criteria: Sequence[dict[str, Any]],
    required_checks: Sequence[dict[str, Any]],
    applicable_rules: Sequence[str],
    candidate_before: dict[str, Any],
    candidate_after: dict[str, Any],
    workspace_fingerprint_before: str,
    workspace_fingerprint_after: str,
    prior_role_instance_ids: Sequence[str],
    repo_root: Path | None = None,
    require_checkout: bool = True,
) -> str:
    if assignment.get("audit_type") != "initial_full":
        raise DirectExecutionValidationError("rexec terminal verification requires audit_type=initial_full")
    if (
        assignment.get("role_session") != "initial_spawn"
        or assignment.get("history_inherited") is not False
        or assignment.get("fork_turns") != "none"
    ):
        raise DirectExecutionValidationError("rexec terminal verification requires one fresh zero-history judge")
    if assignment.get("role_instance_id") in set(prior_role_instance_ids):
        raise DirectExecutionValidationError("The terminal rverify judge must be distinct from every worker")
    if assignment.get("task") != authoritative_task:
        raise DirectExecutionValidationError("Terminal judge assignment does not contain the authoritative task")
    if assignment.get("acceptance_criteria") != list(acceptance_criteria):
        raise DirectExecutionValidationError("Terminal judge criterion projection is incomplete or changed")
    if assignment.get("required_checks") != list(required_checks):
        raise DirectExecutionValidationError("Terminal judge check projection is incomplete or changed")
    rules = _unique_nonempty_strings(list(applicable_rules), "Applicable terminal rules")
    instructions = assignment.get("instructions", [])
    missing_rules = sorted(set(rules) - set(instructions))
    if missing_rules:
        raise DirectExecutionValidationError(
            f"Terminal judge assignment is missing applicable rules: {missing_rules}"
        )
    if workspace_fingerprint_before != workspace_fingerprint_after:
        raise DirectExecutionValidationError(
            "Implementation mutation after candidate materialization invalidates verification"
        )
    expected = candidate_key(candidate_before)
    if candidate_key(candidate_after) != expected or candidate_key(
        assignment["candidate_identity"]
    ) != expected:
        raise DirectExecutionValidationError("Terminal verification candidate is stale or mismatched")
    validate_judge_exchange(
        assignment,
        result,
        repo_root=repo_root,
        require_checkout=require_checkout,
    )
    if candidate_key(result["candidate_identity"]) != expected:
        raise DirectExecutionValidationError("Terminal judge result targets another candidate")
    return result["status"]


def _safe_scope_paths(repo_root: Path, paths: Sequence[str]) -> list[str]:
    if not paths:
        raise DirectExecutionValidationError("Candidate materialization requires task-owned paths")
    normalized: list[str] = []
    for value in paths:
        if not isinstance(value, str) or not value.strip():
            raise DirectExecutionValidationError("Task-owned paths must be non-empty strings")
        item = value.strip().replace("\\", "/")
        path = Path(item)
        if item.startswith(":") or any(c in item for c in "*?[") or value != value.strip():
            raise DirectExecutionValidationError(f"Use literal task-owned paths without patterns: {value}")
        if path.is_absolute() or re.match(r"^[A-Za-z]:", item):
            raise DirectExecutionValidationError(f"Task-owned path must be repository-relative: {value}")
        if any(part in {"", ".", ".."} for part in item.split("/")):
            raise DirectExecutionValidationError(f"Unsafe task-owned path: {value}")
        resolved = (repo_root / path).resolve(strict=False)
        try:
            resolved.relative_to(repo_root)
        except ValueError as exc:
            raise DirectExecutionValidationError(f"Task-owned path escapes the repository: {value}") from exc
        normalized.append(item)
    if len(normalized) != len(set(normalized)):
        raise DirectExecutionValidationError("Task-owned paths must not contain duplicates")
    return normalized


def workspace_fingerprint(repo_root: Path, task_owned_paths: Sequence[str]) -> str:
    root = Path(repo_root).resolve()
    paths = _safe_scope_paths(root, task_owned_paths)
    digest = hashlib.sha256()
    for relative in sorted(paths):
        target = root / relative
        digest.update(relative.encode("utf-8") + b"\0")
        if not target.exists() and not target.is_symlink():
            digest.update(b"missing\0")
            continue
        entries = [target]
        if target.is_dir():
            entries.extend(sorted(target.rglob("*")))
        for entry in entries:
            entry_relative = entry.relative_to(root).as_posix()
            digest.update(entry_relative.encode("utf-8") + b"\0")
            if entry.is_symlink():
                digest.update(b"link\0" + os.readlink(entry).encode("utf-8") + b"\0")
            elif entry.is_file():
                mode = b"100755" if entry.stat().st_mode & 0o100 else b"100644"
                digest.update(mode + b"\0" + hashlib.sha256(entry.read_bytes()).digest())
            else:
                digest.update(b"dir\0")
    return digest.hexdigest()


def _git(
    repo_root: Path,
    *args: str,
    env: dict[str, str] | None = None,
    input_text: str | None = None,
    allowed_returncodes: set[int] = {0},
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        input=input_text,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if completed.returncode not in allowed_returncodes:
        detail = "\n".join(
            part.strip() for part in (completed.stdout, completed.stderr) if part.strip()
        )
        raise DirectExecutionValidationError(detail or f"Git command failed: {' '.join(args)}")
    return completed


def materialize_exact_candidate(
    repo_root: Path,
    *,
    base_commit: str,
    task_owned_paths: Sequence[str],
    run_id: str,
) -> CandidateMaterialization:
    """Create a detached exact candidate without moving HEAD or using the user's index."""
    root = Path(repo_root).resolve()
    if not RUN_ID.fullmatch(run_id):
        raise DirectExecutionValidationError("run_id is invalid")
    paths = _safe_scope_paths(root, task_owned_paths)
    head_before = _git(root, "rev-parse", "HEAD^{commit}").stdout.strip()
    base = _git(root, "rev-parse", f"{base_commit}^{{commit}}").stdout.strip()
    _git(root, "merge-base", "--is-ancestor", base, head_before)
    index_tree_before = _git(root, "write-tree").stdout.strip()
    status_before = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout
    fingerprint = workspace_fingerprint(root, paths)

    short_id = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:16]
    runtime = root / PATHS["runtime"] / "tmp/rexec" / short_id
    checkout = root / WORKTREES / short_id / "judge"
    candidate_ref = f"refs/rflow/rexec-verification/{short_id}"
    if runtime.resolve() != runtime or checkout.resolve() != checkout:
        raise DirectExecutionValidationError("Candidate paths must not traverse symlinks")
    if runtime.exists() or checkout.exists():
        raise DirectExecutionValidationError("Candidate materialization namespace already exists")
    if _git(root, "show-ref", "--verify", "--quiet", candidate_ref, allowed_returncodes={0, 1}).returncode == 0:
        raise DirectExecutionValidationError("Candidate materialization ref already exists")
    for ignored in (root / PATHS["runtime"], root / PATHS["prompts"] / ".rflow"):
        ignored.parent.mkdir(parents=True, exist_ok=True)
        ignored.mkdir(parents=True, exist_ok=True)
        relative = ignored.relative_to(root).as_posix()
        if _git(root, "check-ignore", "--quiet", relative, allowed_returncodes={0, 1}).returncode != 0:
            raise DirectExecutionValidationError(f"Runtime path is not ignored: {relative}")

    runtime.mkdir(parents=True)
    created_runtime = runtime.stat()
    created_ref = None
    created_checkout = None
    try:
        temporary_index = runtime / "candidate.index"
        environment = os.environ.copy()
        environment["GIT_INDEX_FILE"] = str(temporary_index)
        _git(root, "read-tree", head_before, env=environment)
        _git(root, "--literal-pathspecs", "add", "-A", "--", *paths, env=environment)
        # Compare the actual index delta, including both sides of renames.
        changed = _git(root, "diff", "--cached", "--no-renames", "--name-only", "-z",
                       head_before, "--", env=environment).stdout
        for name in changed.split("\0"):
            if name and not any(name == path or name.startswith(path + "/") for path in paths):
                raise DirectExecutionValidationError(f"Candidate includes an unowned path: {name!r}")
        tree = _git(root, "write-tree", env=environment).stdout.strip()
        if tree == _git(root, "rev-parse", f"{head_before}^{{tree}}").stdout.strip():
            candidate_commit = head_before
        else:
            candidate_commit = _git(
                root,
                "commit-tree",
                tree,
                "-p",
                head_before,
                env=environment,
                input_text="rexec terminal verification candidate\n",
            ).stdout.strip()
        _git(root, "update-ref", "--no-deref", candidate_ref, candidate_commit, "")
        created_ref = candidate_commit
        checkout.parent.mkdir(parents=True, exist_ok=True)
        _git(root, "worktree", "add", "--detach", str(checkout), candidate_commit)

        created_checkout = checkout.stat()
        if _git(root, "rev-parse", "HEAD^{commit}").stdout.strip() != head_before:
            raise DirectExecutionValidationError("Candidate materialization moved the user branch")
        if _git(root, "write-tree").stdout.strip() != index_tree_before:
            raise DirectExecutionValidationError("Candidate materialization changed the user index")
        if _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").stdout != status_before:
            raise DirectExecutionValidationError("Candidate materialization disturbed pre-existing work")
        if workspace_fingerprint(root, paths) != fingerprint:
            raise DirectExecutionValidationError("Candidate materialization changed implementation files")

        candidate = candidate_from_git(root, base_commit=base, candidate_commit=candidate_commit)
        return CandidateMaterialization(
            candidate_identity=candidate,
            candidate_ref=candidate_ref,
            checkout_path=checkout.relative_to(root).as_posix(),
            runtime_path=runtime.relative_to(root).as_posix(),
            workspace_fingerprint=fingerprint,
        )
    except BaseException as error:
        try:
            if not os.path.samestat(created_runtime, runtime.lstat()):
                raise DirectExecutionValidationError("Candidate runtime directory was replaced")
            if created_checkout is not None:
                if not os.path.samestat(created_checkout, checkout.lstat()):
                    raise DirectExecutionValidationError("Candidate checkout was replaced")
                _remove_checkout(root, checkout, candidate_ref, candidate_commit)
            if created_ref is not None:
                _git(root, "update-ref", "--no-deref", "-d", candidate_ref, created_ref)
            if _remove_runtime(runtime) != "removed":
                raise DirectExecutionValidationError(f"Unexpected files retained in {runtime}")
        except (OSError, DirectExecutionValidationError) as cleanup_error:
            error.add_note(f"Candidate rollback incomplete: {cleanup_error}")
        raise


def cleanup_exact_candidate(
    repo_root: Path,
    materialization: CandidateMaterialization,
    *,
    verdict_reference_durable: bool,
) -> dict[str, str]:
    """Remove only the verified transient checkout/ref after verdict durability."""
    if not verdict_reference_durable:
        raise DirectExecutionValidationError(
            "Verification artifacts must remain until the verdict reference is durable"
        )
    root = Path(repo_root).resolve()
    candidate = materialization.candidate_identity
    candidate_commit = candidate["candidate_commit"]
    checkout_relative = materialization.checkout_path
    runtime_relative = materialization.runtime_path
    ref = materialization.candidate_ref
    checkout_match = re.fullmatch(re.escape(WORKTREES) + r"/([0-9a-f]{16})/judge", checkout_relative)
    runtime_match = re.fullmatch(re.escape(PATHS["runtime"]) + r"/tmp/rexec/([0-9a-f]{16})", runtime_relative)
    ref_match = re.fullmatch(r"refs/rflow/rexec-verification/([0-9a-f]{16})", ref)
    if (
        checkout_match is None
        or runtime_match is None
        or ref_match is None
        or len({checkout_match.group(1), runtime_match.group(1), ref_match.group(1)}) != 1
    ):
        raise DirectExecutionValidationError("Candidate cleanup coordinates are inconsistent")
    checkout = root / checkout_relative
    runtime = root / runtime_relative
    _remove_checkout(root, checkout, ref, candidate_commit)
    _git(root, "update-ref", "--no-deref", "-d", ref, candidate_commit)
    return {
        "checkout": "removed",
        "candidate_ref": "removed",
        "runtime": _remove_runtime(runtime),
    }


def _remove_checkout(root: Path, checkout: Path, ref: str, candidate_commit: str) -> None:
    if checkout.resolve() != checkout:
        raise DirectExecutionValidationError("Candidate checkout path changed before cleanup")
    if not checkout.is_dir():
        raise DirectExecutionValidationError("Candidate checkout is missing during cleanup")
    if _git(checkout, "rev-parse", "HEAD^{commit}").stdout.strip() != candidate_commit:
        raise DirectExecutionValidationError("Candidate checkout HEAD changed before cleanup")
    if _git(checkout, "status", "--porcelain=v1", "--untracked-files=all").stdout:
        raise DirectExecutionValidationError("Dirty candidate checkout is retained for recovery")
    if _git(root, "rev-parse", f"{ref}^{{commit}}").stdout.strip() != candidate_commit:
        raise DirectExecutionValidationError("Candidate ref changed before cleanup")

    _git(root, "worktree", "remove", str(checkout))


def _remove_runtime(runtime: Path) -> str:
    if runtime.resolve() != runtime:
        raise DirectExecutionValidationError("Candidate runtime path changed before cleanup")
    temporary_index = runtime / "candidate.index"
    if temporary_index.is_file() and not temporary_index.is_symlink():
        temporary_index.unlink()
    if runtime.is_dir() and not any(runtime.iterdir()):
        runtime.rmdir()
        return "removed"
    return "retained"
