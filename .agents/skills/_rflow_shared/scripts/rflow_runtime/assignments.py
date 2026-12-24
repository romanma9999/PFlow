"""Role assignment boundaries and worker results."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Iterable

from rflow_project import PATHS, WORKTREES

from .candidates import (
    _git,
    _validate_git_checkout,
    candidate_from_git,
    candidate_key,
    repository_root,
    validate_candidate_git,
    validate_linear_descendant_transition,
)
from .documents import (
    ExecutionValidationError,
    document_digest,
    file_digest,
    judge_verdict_payload,
    read_json,
    validate_schema,
)
from .evidence import _resolve_artifact, validate_check_evidence_reference
from .criteria import validate_projection, check_source
from .lessons import validate_material_events


FORBIDDEN_JUDGE_INPUT_KEYS = {
    "executor_logs",
    "executor_claims",
    "orchestrator_status",
    "prior_verdicts",
    "repair_history",
    "process_discussion",
    "operational_observations",
    "lesson",
    "lessons",
    "pain_records",
    "pain_context",
    "pain_store_path",
    "PAIN_STORE_PATH",
    "material_events",
    "commit_message",
}
FORBIDDEN_ROLE_KEYS = {"owner_token", "run_state", "workflow_state"}


def _walk_keys(value: Any) -> Iterable[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _walk_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_keys(item)


def _require_unique_ids(items: list[dict[str, Any]], label: str) -> None:
    identifiers = [str(item["id"]) for item in items]
    if len(identifiers) != len(set(identifiers)):
        raise ExecutionValidationError(f"{label} IDs must be unique")


def _expected_role_path(run_id: str, role: str) -> str:
    short_id = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:16]
    return f"{WORKTREES}/{short_id}/{role}"


def _validate_run_folder(run_folder: str, run_id: str) -> None:
    prefix = PATHS["prompts"] + "/"
    parts = run_folder.removeprefix(prefix).split("/")
    if (
        not run_folder.startswith(prefix)
        or len(parts) != 3
        or parts[0] in {"", ".", ".."} or "\\" in run_folder
        or parts[1] != "runs"
        or parts[2] != run_id
    ):
        raise ExecutionValidationError("Run folder does not match the full run ID")


def validate_assignment_digest(assignment: dict[str, Any]) -> None:
    expected = document_digest(assignment, omit=("assignment_digest",))
    if assignment.get("assignment_digest") != expected:
        raise ExecutionValidationError("Assignment digest does not match canonical assignment content")


def _check_projection(assignment, root):
    digest = validate_projection(assignment)
    _validate_run_folder(assignment["run_folder"], assignment["run_id"])
    if root is not None:
        path = root / assignment["run_folder"] / "run.json"
        if path.is_file():
            run = read_json(path)
            if run.get("state_version") == 3:
                check_source(assignment, run, digest)


def validate_worker_assignment(
    assignment: dict[str, Any],
    *,
    repo_root: Path | None = None,
    require_worktree: bool = False,
) -> None:
    validate_schema(assignment, "worker_assignment")
    validate_assignment_digest(assignment)
    _check_projection(assignment, repo_root)
    forbidden = FORBIDDEN_ROLE_KEYS.intersection(_walk_keys(assignment))
    if forbidden:
        raise ExecutionValidationError(f"Worker assignment exposes forbidden state: {sorted(forbidden)}")
    expected_path = _expected_role_path(assignment["run_id"], "impl")
    if assignment["worktree"]["path"] != expected_path:
        raise ExecutionValidationError("Worker assignment is outside its run worktree namespace")
    if assignment["worktree"]["expected_head"] != assignment["expected_parent"]:
        raise ExecutionValidationError("Worker expected HEAD and parent must match")
    if assignment["mode"] == "repair":
        candidate = assignment["current_candidate"]
        if candidate["candidate_commit"] != assignment["expected_parent"]:
            raise ExecutionValidationError("Repair assignment is not based on its exact current candidate")
        if candidate["repository_id"] != assignment["repository_id"]:
            raise ExecutionValidationError("Repair candidate belongs to another repository")
        if repo_root is not None:
            validate_candidate_git(candidate, repo_root)
            verdict_ref = assignment["authoritative_verdict"]
            verdict_path = _resolve_artifact(
                repo_root, assignment["run_folder"], verdict_ref["artifact_ref"]
            )
            if file_digest(verdict_path) != verdict_ref["sha256"]:
                raise ExecutionValidationError("Repair verdict artifact digest mismatch")
            result = read_json(verdict_path)
            payload = judge_verdict_payload(result)
            if payload is None or result["status"] != "FAIL":
                raise ExecutionValidationError("Repair requires an authoritative REPAIR_REQUIRED verdict")
            if (
                payload["run_id"] != assignment["run_id"]
                or candidate_key(payload["candidate_identity"]) != candidate_key(candidate)
            ):
                raise ExecutionValidationError("Repair verdict is stale or candidate-mismatched")
    if require_worktree:
        if repo_root is None:
            raise ExecutionValidationError("Worktree verification requires a repository root")
        _validate_git_checkout(
            repo_root,
            assignment["worktree"]["path"],
            assignment["worktree"]["expected_head"],
            detached=False,
        )


def validate_worker_exchange(
    assignment: dict[str, Any],
    result: dict[str, Any],
    *,
    repo_root: Path | None = None,
    base_commit: str | None = None,
    require_worktree: bool = False,
) -> None:
    validate_worker_assignment(assignment, repo_root=repo_root)
    validate_schema(result, "worker_result")
    validate_material_events(result.get("material_events", []))
    for key in (
        "dispatch_id",
        "assignment_digest",
        "run_id",
        "repository_id",
        "worker_id",
        "role_instance_id",
        "expected_parent",
        "mode",
    ):
        if result[key] != assignment[key]:
            raise ExecutionValidationError(f"Worker result {key} does not match assignment")
    if result["worktree_path"] != assignment["worktree"]["path"]:
        raise ExecutionValidationError("Worker result worktree does not match assignment")
    if result["status"] == "completed":
        for rows, field, assigned in (("checks", "id", "required_checks"),
                                      ("evidence", "criterion_id", "acceptance_criteria")):
            known = {item["id"] for item in assignment[assigned]}
            if any(item[field] not in known for item in result[rows]):
                raise ExecutionValidationError("Worker evidence references an unassigned obligation")
        if assignment["mode"] == "initial":
            candidate = result["candidate"]
            if candidate["parent_commit"] != assignment["expected_parent"]:
                raise ExecutionValidationError("Worker candidate parent does not match expected parent")
            current_commit = candidate["candidate_commit"]
        else:
            repair = result["repair"]
            if repair["previous_commit"] != assignment["expected_parent"]:
                raise ExecutionValidationError("Repair previous commit is not the rejected candidate")
            if repair["current_commit"] == repair["previous_commit"]:
                raise ExecutionValidationError("Repair current commit must be new")
            current_commit = repair["current_commit"]
        if repo_root is not None:
            frozen_base = base_commit or (
                result["candidate"]["base_commit"]
                if result["candidate"] is not None
                else assignment["current_candidate"]["base_commit"]
            )
            observed = candidate_from_git(
                repo_root,
                base_commit=frozen_base,
                candidate_commit=current_commit,
            )
            if assignment["mode"] == "initial":
                if observed["parent_commit"] != assignment["expected_parent"]:
                    raise ExecutionValidationError(
                        "Initial worker candidate parent does not match the assigned base"
                    )
            else:
                validate_linear_descendant_transition(
                    repo_root,
                    previous_commit=assignment["expected_parent"],
                    current_commit=current_commit,
                )
            if result["candidate"] is not None and candidate_key(result["candidate"]) != candidate_key(observed):
                raise ExecutionValidationError(
                    "Worker candidate does not match the orchestrator-recomputed Git identity"
                )
            if require_worktree:
                _validate_git_checkout(
                    repo_root,
                    assignment["worktree"]["path"],
                    current_commit,
                    detached=False,
                )


def validate_judge_assignment(
    assignment: dict[str, Any],
    *,
    repo_root: Path | None = None,
    require_checkout: bool = False,
) -> None:
    _validate_judge_assignment(assignment, repo_root=repo_root, require_checkout=require_checkout)


def _validate_judge_assignment(
    assignment: dict[str, Any], *, repo_root: Path | None, require_checkout: bool,
) -> dict[str, dict[str, Any]]:
    """Return verified receipts by check ID for the verdict validator."""
    receipts = {}
    validate_schema(assignment, "judge_assignment")
    validate_assignment_digest(assignment)
    _check_projection(assignment, repo_root)
    _require_unique_ids(
        [{"id": item["check_id"]} for item in assignment["check_evidence_refs"]],
        "Check evidence reference",
    )
    forbidden = (FORBIDDEN_ROLE_KEYS | FORBIDDEN_JUDGE_INPUT_KEYS).intersection(
        _walk_keys(assignment)
    )
    if forbidden:
        raise ExecutionValidationError(f"Judge assignment exposes forbidden context: {sorted(forbidden)}")
    candidate = assignment["candidate_identity"]
    known_checks = {item["id"]: item for item in assignment["required_checks"]}
    unknown_evidence = sorted(
        item["check_id"]
        for item in assignment["check_evidence_refs"]
        if item["check_id"] not in known_checks
    )
    if unknown_evidence:
        raise ExecutionValidationError(
            f"Judge check evidence references unknown checks: {unknown_evidence}"
        )
    if assignment["checkout"]["expected_head"] != candidate["candidate_commit"]:
        raise ExecutionValidationError("Judge checkout HEAD does not match exact candidate")
    base = assignment["base_identity"]
    if base["repository_id"] != candidate["repository_id"]:
        raise ExecutionValidationError("Judge base and candidate repositories differ")
    if base["base_commit"] != candidate["base_commit"]:
        raise ExecutionValidationError("Judge base commit does not match candidate base")
    expected_path = _expected_role_path(assignment["run_id"], "judge")
    if assignment["checkout"]["path"] != expected_path:
        raise ExecutionValidationError("Judge assignment is outside its run worktree namespace")
    if assignment["audit_type"] == "delta":
        previous = assignment["previous_candidate"]
        diff = assignment["diff"]
        if previous["candidate_commit"] == candidate["candidate_commit"]:
            raise ExecutionValidationError("Delta candidate must be newer than the prior candidate")
        if (
            diff["previous_commit"] != previous["candidate_commit"]
            or diff["current_commit"] != candidate["candidate_commit"]
            or diff["command"] != f"git diff {previous['candidate_commit']}..{candidate['candidate_commit']}"
        ):
            raise ExecutionValidationError("Delta audit diff is not bound to the exact candidate transition")
    if assignment["independent_full_audit"] and assignment["prior_verdict"] is not None:
        raise ExecutionValidationError("A strict fresh full audit must not receive a prior verdict")
    if assignment["audit_type"] == "required_full":
        if assignment["strict_judge"] != assignment["independent_full_audit"]:
            raise ExecutionValidationError("Required-full judge replacement contradicts strict_judge")
        if (
            not assignment["independent_full_audit"]
            and assignment["role_session"] not in {"resident_reactivation", "reconstructed"}
        ):
            raise ExecutionValidationError("Default required-full audit must reuse the resident judge")
    if assignment["audit_type"] == "integrated_full" and (
        assignment["strict_judge"] or assignment["independent_full_audit"]
    ):
        raise ExecutionValidationError("Child strict_judge cannot alter the integrated audit")
    if repo_root is not None:
        validate_candidate_git(candidate, repo_root)
        for evidence_ref in assignment["check_evidence_refs"]:
            receipt = validate_check_evidence_reference(
                repo_root,
                run_folder=assignment["run_folder"],
                evidence_ref=evidence_ref,
                candidate=candidate,
                check=known_checks[evidence_ref["check_id"]],
            )
            if receipt["run_id"] != assignment["run_id"]:
                raise ExecutionValidationError("Check evidence belongs to a different run")
            receipts[receipt["check_id"]] = receipt
        observed_base_tree = _git(
            repository_root(repo_root),
            "rev-parse",
            f"{base['base_commit']}^{{tree}}",
        )
        if base["base_tree"] != observed_base_tree:
            raise ExecutionValidationError("Judge assignment base tree does not match Git")
        if assignment["audit_type"] == "delta":
            previous = assignment["previous_candidate"]
            validate_candidate_git(previous, repo_root)
            validate_linear_descendant_transition(
                repo_root,
                previous_commit=previous["candidate_commit"],
                current_commit=candidate["candidate_commit"],
            )
            verdict_ref = assignment["prior_verdict"]
            verdict_path = _resolve_artifact(
                repo_root, assignment["run_folder"], verdict_ref["artifact_ref"]
            )
            if file_digest(verdict_path) != verdict_ref["sha256"]:
                raise ExecutionValidationError("Prior verdict artifact digest mismatch")
            prior_result = read_json(verdict_path)
            prior_payload = judge_verdict_payload(prior_result)
            if prior_payload is None or prior_result["status"] != "FAIL":
                raise ExecutionValidationError("Delta audit requires a prior REPAIR_REQUIRED verdict")
            if (
                prior_payload["run_id"] != assignment["run_id"]
                or candidate_key(prior_payload["candidate_identity"]) != candidate_key(previous)
            ):
                raise ExecutionValidationError("Prior verdict is stale or candidate-mismatched")
            finding_ids = [item["finding_id"] for item in prior_payload["actionable_findings"]]
            criterion_ids = [item["criterion_id"] for item in prior_payload["actionable_findings"]]
            if (
                set(finding_ids) != set(assignment["active_finding_ids"])
                or set(criterion_ids) != set(assignment["active_criterion_ids"])
            ):
                raise ExecutionValidationError("Delta audit active findings do not match the prior verdict")
    if require_checkout:
        if repo_root is None:
            raise ExecutionValidationError("Checkout verification requires a repository root")
        _validate_git_checkout(
            repo_root,
            assignment["checkout"]["path"],
            candidate["candidate_commit"],
            detached=True,
        )
    return receipts
