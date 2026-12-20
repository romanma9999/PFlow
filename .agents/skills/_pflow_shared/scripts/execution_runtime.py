from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
import secrets
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from jsonschema import FormatChecker
from jsonschema.validators import validator_for
from referencing import Registry, Resource

from pflow_config import ALIASES, execution_settings
from pflow_project import CONFIG, PATHS, WORKTREES, bind_schema
from pflow_timestamp import TimestampError, parse_timestamp


SCHEMA_ROOT = Path(__file__).resolve().parents[1] / "schemas"
EXECUTION_SCHEMAS = {
    "candidate_identity",
    "check_evidence",
    "execution_run",
    "worker_assignment",
    "worker_result",
    "judge_assignment",
    "judge_verdict",
    "judge_result",
    "batch_run",
    "pbench_dispatch_evidence",
}
FORBIDDEN_JUDGE_INPUT_KEYS = {
    "executor_logs",
    "executor_claims",
    "orchestrator_status",
    "prior_verdicts",
    "repair_history",
    "process_discussion",
    "pain_records",
    "pain_context",
    "pain_store_path",
    "PAIN_STORE_PATH",
    "material_events",
    "commit_message",
}
FORBIDDEN_ROLE_KEYS = {"owner_token", "run_state", "workflow_state"}
PAIN_STORE_RELATIVE = PATHS["lessons"]
PAIN_EVENT_TYPE = "pain_file_created"
PAIN_EVENT_SUMMARY = "Pain file created"
PAIN_EVENT_PATH = re.compile(
    re.escape(PAIN_STORE_RELATIVE) + r"/[A-Za-z0-9][A-Za-z0-9._-]*\.md$"
)
EXECUTOR_PAIN_ROLES = {"worker", "review_worker"}
JUDGE_PAIN_ROLES = {
    "judge",
    "delta_judge",
    "required_full_judge",
    "strict_replacement_judge",
    "reconstructed_judge",
    "terminal_verifier",
}
_EXECUTOR = CONFIG["roles"]["executor"]
WORKER_MODEL_ALIASES = dict(ALIASES)
DEFAULT_WORKER_MODEL = next((k for k, v in ALIASES.items() if v == _EXECUTOR["model"]), _EXECUTOR["model"])
WORKER_MODEL_ALIASES.setdefault(DEFAULT_WORKER_MODEL, _EXECUTOR["model"])
DEFAULT_WORKER_EFFORT = _EXECUTOR["effort"]
WORKER_REASONING_EFFORTS = (
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
    "ultra", "inherit",
)
_WORKER_SETTING_OMITTED = object()


PFLOW_FORMAT_CHECKER = FormatChecker()


@PFLOW_FORMAT_CHECKER.checks("date-time", raises=(TimestampError, TypeError))
def _is_pflow_timestamp(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, str):
        return False
    parse_timestamp(value)
    return True


class ExecutionValidationError(RuntimeError):
    pass


class PainStoreWriteError(ExecutionValidationError):
    pass


def canonical_json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    ).encode("utf-8")


def document_digest(value: Any, *, omit: Iterable[str] = ()) -> str:
    if isinstance(value, dict) and omit:
        value = {key: item for key, item in value.items() if key not in set(omit)}
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def procedure_digest(procedure: str) -> str:
    normalized = " ".join(procedure.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def check_evidence_reuse_reason(
    evidence: dict[str, Any],
    *,
    candidate: dict[str, Any],
    expected_procedure_digest: str,
    expected_command_digest: str,
    environment_fingerprint: str,
) -> str | None:
    """Return None when exact evidence is reusable, otherwise a stable reason."""
    try:
        validate_schema(evidence, "check_evidence")
    except ExecutionValidationError:
        return "corrupt"
    if candidate_key(evidence["candidate_identity"]) != candidate_key(candidate):
        return "stale_candidate"
    if evidence["procedure_digest"] != expected_procedure_digest:
        return "stale_procedure"
    if evidence["executed_command_digest"] != expected_command_digest:
        return "stale_procedure"
    if evidence["environment_fingerprint"] != environment_fingerprint:
        return "stale_environment"
    if evidence["status"] != "passed" or evidence["exit_status"] != 0:
        return "insufficient"
    if not evidence["deterministic"] or not evidence["reuse_eligible"]:
        return "nondeterministic"
    return None


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ExecutionValidationError(f"Cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ExecutionValidationError(f"JSON document must be an object: {path}")
    return value


class SchemaStore:
    """Caches schema documents and compiled validators until source mtimes change."""

    def __init__(self, schema_root: Path = SCHEMA_ROOT) -> None:
        self.schema_root = schema_root.resolve()
        self._fingerprint: tuple[tuple[str, int, int], ...] = ()
        self._validators: dict[str, Any] = {}
        self.load_count = 0

    def _source_fingerprint(self) -> tuple[tuple[str, int, int], ...]:
        return tuple(
            (path.name, path.stat().st_mtime_ns, path.stat().st_size)
            for path in sorted(self.schema_root.glob("*.schema.json"))
        )

    def _rebuild(self) -> None:
        documents: dict[str, dict[str, Any]] = {}
        registry = Registry()
        for path in sorted(self.schema_root.glob("*.schema.json")):
            document = bind_schema(read_json(path))
            schema_id = document.get("$id")
            if not isinstance(schema_id, str) or not schema_id:
                raise ExecutionValidationError(f"Schema lacks $id: {path}")
            documents[path.stem.removesuffix(".schema")] = document
            resource = Resource.from_contents(document)
            registry = registry.with_resource(schema_id, resource)
            registry = registry.with_resource(path.resolve().as_uri(), resource)
        validators: dict[str, Any] = {}
        for name, document in documents.items():
            validator_class = validator_for(document)
            validator_class.check_schema(document)
            validators[name] = validator_class(
                document,
                registry=registry,
                format_checker=PFLOW_FORMAT_CHECKER,
            )
        self._validators = validators
        self._fingerprint = self._source_fingerprint()
        self.load_count += 1

    def validator(self, schema_name: str) -> Any:
        current = self._source_fingerprint()
        if not self._validators or current != self._fingerprint:
            self._rebuild()
        try:
            return self._validators[schema_name]
        except KeyError as exc:
            raise ExecutionValidationError(f"Unknown schema: {schema_name}") from exc

    def validate(self, document: dict[str, Any], schema_name: str) -> None:
        errors = sorted(
            self.validator(schema_name).iter_errors(document),
            key=lambda error: tuple(str(part) for part in error.absolute_path),
        )
        if errors:
            error = errors[0]
            location = "/" + "/".join(str(part) for part in error.absolute_path)
            raise ExecutionValidationError(
                f"{schema_name} schema violation at {location}: {error.message}"
            )


DEFAULT_SCHEMA_STORE = SchemaStore()


def validate_schema(document: dict[str, Any], schema_name: str | None = None) -> str:
    selected = schema_name or str(document.get("kind", ""))
    if selected not in EXECUTION_SCHEMAS:
        raise ExecutionValidationError(f"Unsupported execution document kind: {selected}")
    DEFAULT_SCHEMA_STORE.validate(document, selected)
    return selected


def validate_material_events(events: Any) -> list[dict[str, Any]]:
    """Validate the canonical path-only pain event array."""
    if not isinstance(events, list):
        raise ExecutionValidationError("material_events must be an array")
    observed: set[bytes] = set()
    for event in events:
        if not isinstance(event, dict):
            raise ExecutionValidationError("material_events entries must be objects")
        DEFAULT_SCHEMA_STORE.validate(event, "pain_file_created_event")
        identity = canonical_json_bytes(event)
        if identity in observed:
            raise ExecutionValidationError("material_events must not contain duplicates")
        observed.add(identity)
    return events


def pain_event_paths(events: Any) -> list[str]:
    return [event["refs"][0] for event in validate_material_events(events)]


def invocation_pain_baseline(run: dict[str, Any]) -> frozenset[str]:
    """Capture durable paths at invocation start without inspecting the store."""
    if not isinstance(run, dict):
        raise ExecutionValidationError("Execution run must be an object")
    return frozenset(pain_event_paths(run.get("material_events")))


def mirror_material_events(
    run: dict[str, Any], source_events: Any
) -> list[dict[str, Any]]:
    """Idempotently mirror validated worker events into cohesive run state."""
    if not isinstance(run, dict) or not isinstance(run.get("material_events"), list):
        raise ExecutionValidationError("Current run lacks material_events storage")
    current = validate_material_events(run["material_events"])
    incoming = validate_material_events(source_events)
    known = {canonical_json_bytes(event) for event in current}
    added: list[dict[str, Any]] = []
    for event in incoming:
        identity = canonical_json_bytes(event)
        if identity in known:
            continue
        copied = json.loads(json.dumps(event))
        current.append(copied)
        added.append(copied)
        known.add(identity)
    return added


def current_invocation_pain_paths(
    events: Any, *, baseline_paths: Iterable[str] = ()
) -> list[str]:
    baseline = set(baseline_paths)
    for path in baseline:
        if not isinstance(path, str) or not PAIN_EVENT_PATH.fullmatch(path):
            raise ExecutionValidationError("Pain baseline contains an unsafe path")
    return sorted(set(pain_event_paths(events)) - baseline)


def render_pain_files_created(paths: Iterable[str]) -> str:
    observed = list(paths)
    for path in observed:
        if not isinstance(path, str) or not PAIN_EVENT_PATH.fullmatch(path):
            raise ExecutionValidationError("Pain summary contains an unsafe path")
    normalized = sorted(set(observed))
    if not normalized:
        return "Pain files created: None"
    return "Pain files created:\n" + "\n".join(normalized)


def resolve_pain_store_path(main_workspace: Path) -> Path:
    """Resolve the invoking workspace store once; callers keep it transient."""
    workspace = Path(main_workspace).resolve()
    if repository_root(workspace) != workspace:
        raise ExecutionValidationError("Pain store must be resolved from the main workspace root")
    contract = workspace / ".agents/skills/_pflow_shared/pain_store_contract.md"
    if not contract.is_file():
        raise ExecutionValidationError("The canonical pain-store contract is unavailable")
    expected_parent = (workspace / PAIN_STORE_RELATIVE).parent
    store = (workspace / PAIN_STORE_RELATIVE).resolve()
    if store.parent != expected_parent:
        raise ExecutionValidationError("Canonical pain store escapes the main workspace")
    return store


def pain_store_launch_context(
    role: str, pain_store_path: Path | None = None
) -> dict[str, str]:
    """Build executor-only out-of-band launch context; judges receive nothing."""
    if role in JUDGE_PAIN_ROLES:
        if pain_store_path is not None:
            raise ExecutionValidationError("Judge dispatch must omit PAIN_STORE_PATH")
        return {}
    if role not in EXECUTOR_PAIN_ROLES:
        raise ExecutionValidationError(f"Unsupported pain-store launch role: {role}")
    if not CONFIG["features"]["lessons_learned"]:
        return {}
    if pain_store_path is None:
        raise ExecutionValidationError("Executor dispatch requires PAIN_STORE_PATH")
    store = _validated_pain_store_path(pain_store_path)
    return {"PAIN_STORE_PATH": str(store)}


def _validated_pain_store_path(pain_store_path: Path) -> Path:
    store = Path(pain_store_path)
    if not store.is_absolute():
        raise ExecutionValidationError("PAIN_STORE_PATH must be absolute out-of-band context")
    store = store.resolve()
    if store.parts[-len(Path(PAIN_STORE_RELATIVE).parts):] != Path(PAIN_STORE_RELATIVE).parts:
        raise ExecutionValidationError("PAIN_STORE_PATH is not the canonical pflow store")
    return store


def _safe_pain_component(value: str, *, fallback: str, limit: int) -> str:
    safe = re.sub(r"[^A-Za-z0-9]+", "-", str(value)).strip("-").lower()
    return (safe[:limit].rstrip("-") or fallback)


def _pain_line(value: str, label: str, *, limit: int = 500) -> str:
    if not isinstance(value, str):
        raise ExecutionValidationError(f"{label} must be text")
    normalized = " ".join(value.split())
    if not normalized:
        raise ExecutionValidationError(f"{label} must be non-empty")
    if len(normalized) > limit:
        raise ExecutionValidationError(f"{label} is too long for a compact pain record")
    return normalized


def create_pain_record(
    pain_store_path: Path,
    *,
    role: str,
    run_id: str | None,
    slug: str,
    title: str,
    pain: str,
    impact: str,
    status: str,
    resolution: str | None = None,
    part: str | None = None,
    evidence: str | None = None,
    now: datetime | None = None,
    nonce_factory: Callable[[], str] | None = None,
) -> dict[str, Any]:
    """Create one final exclusive pain file and return its path-only event."""
    store = _validated_pain_store_path(pain_store_path)
    if not CONFIG["features"]["lessons_learned"]:
        raise PainStoreWriteError("Lessons are disabled")
    if status not in {"solved", "unresolved"}:
        raise ExecutionValidationError("Pain status must be solved or unresolved")
    title_line = _pain_line(title, "Pain title", limit=120)
    pain_line = _pain_line(pain, "Pain description")
    impact_line = _pain_line(impact, "Pain impact")
    role_line = _pain_line(role, "Pain role", limit=80)
    run_line = _pain_line(run_id or "direct", "Pain run", limit=128)
    source = f"role={role_line}, run={run_line}"
    if part is not None:
        source += f", part={_pain_line(part, 'Pain part', limit=80)}"
    if status == "solved":
        if resolution is None:
            raise ExecutionValidationError("Solved pain requires a validated resolution")
        resolution_line = _pain_line(resolution, "Pain resolution")
    else:
        resolution_line = "No validated solution was found."
    evidence_line = None if evidence is None else _pain_line(evidence, "Pain evidence", limit=300)

    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    moment = moment.astimezone(timezone.utc)
    timestamp = moment.strftime("%Y%m%dT%H%M%S") + f"{moment.microsecond // 1000:03d}Z"
    role_component = _safe_pain_component(role, fallback="worker", limit=24)
    run_component = _safe_pain_component(run_id or "direct", fallback="direct", limit=8)
    slug_component = _safe_pain_component(slug, fallback="friction", limit=32)
    make_nonce = nonce_factory or (lambda: secrets.token_hex(4))
    lines = [
        f"# {title_line}",
        "",
        f"Source: {source}",
        f"Status: {status}",
        "",
        f"Pain: {pain_line}",
        f"Impact: {impact_line}",
        f"Resolution: {resolution_line}",
    ]
    if evidence_line is not None:
        lines.append(f"Evidence: {evidence_line}")
    payload = "\n".join(lines) + "\n"

    try:
        store.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise PainStoreWriteError("Cannot create the canonical pain store") from exc
    for _ in range(128):
        nonce = str(make_nonce()).lower()
        if not re.fullmatch(r"[0-9a-f]{8}", nonce):
            raise ExecutionValidationError("Pain nonce must contain exactly eight hex characters")
        filename = (
            f"{timestamp}-{role_component}-{run_component}-{slug_component}-{nonce}.md"
        )
        target = store / filename
        try:
            with target.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
        except FileExistsError:
            continue
        except OSError as exc:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass
            raise PainStoreWriteError("Cannot create the canonical pain file") from exc
        event = {
            "type": PAIN_EVENT_TYPE,
            "summary": PAIN_EVENT_SUMMARY,
            "refs": [f"{PAIN_STORE_RELATIVE}/{filename}"],
        }
        validate_material_events([event])
        if not target.is_file() or target.stat().st_size == 0:
            raise PainStoreWriteError("Canonical pain file creation was not durable")
        return event
    raise PainStoreWriteError("Cannot allocate a collision-free canonical pain filename")


def repository_root(path: Path) -> Path:
    completed = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise ExecutionValidationError(completed.stderr.strip() or "Not a Git repository")
    return Path(completed.stdout.strip()).resolve()


def _git(repo_root: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise ExecutionValidationError(
            completed.stderr.strip() or f"Git command failed: {' '.join(args)}"
        )
    return completed.stdout.strip()


def repository_identity(repo_root: Path) -> str:
    root = repository_root(repo_root)
    common = _git(root, "rev-parse", "--git-common-dir")
    common_path = Path(common)
    if not common_path.is_absolute():
        common_path = root / common_path
    return str(common_path.resolve()).replace("\\", "/")


def candidate_from_git(repo_root: Path, *, base_commit: str, candidate_commit: str) -> dict[str, Any]:
    root = repository_root(repo_root)
    commit = _git(root, "rev-parse", f"{candidate_commit}^{{commit}}")
    parents = _git(root, "show", "-s", "--format=%P", commit).split()
    if not parents:
        raise ExecutionValidationError("Candidate commit must have a parent")
    tree = _git(root, "rev-parse", f"{commit}^{{tree}}")
    base = _git(root, "rev-parse", f"{base_commit}^{{commit}}")
    return {
        "kind": "candidate_identity",
        "repository_id": repository_identity(root),
        "base_commit": base,
        "parent_commit": parents[0],
        "candidate_commit": commit,
        "candidate_tree": tree,
    }


def candidate_key(candidate: dict[str, Any]) -> tuple[str, ...]:
    validate_schema(candidate, "candidate_identity")
    return tuple(
        str(candidate[key])
        for key in (
            "repository_id",
            "base_commit",
            "parent_commit",
            "candidate_commit",
            "candidate_tree",
        )
    )


def effective_strict_judge(state: dict[str, Any]) -> bool:
    """Read the one intentional legacy default without mutating durable state."""
    value = state.get("strict_judge", False)
    if not isinstance(value, bool):
        raise ExecutionValidationError("strict_judge must be a boolean")
    return value


def worker_runtime_config(
    worker_model: Any = _WORKER_SETTING_OMITTED,
    worker_effort: Any = _WORKER_SETTING_OMITTED,
) -> dict[str, str]:
    """Validate and resolve worker-only runtime settings before dispatch."""
    model = DEFAULT_WORKER_MODEL if worker_model is _WORKER_SETTING_OMITTED else worker_model
    effort = DEFAULT_WORKER_EFFORT if worker_effort is _WORKER_SETTING_OMITTED else worker_effort
    if CONFIG["capabilities"]["model_selection"] == "disabled" and (model != "inherit" or effort != "inherit"):
        raise ExecutionValidationError("Worker model selection is disabled")
    if not isinstance(model, str) or model not in WORKER_MODEL_ALIASES:
        supported = ", ".join(WORKER_MODEL_ALIASES)
        raise ExecutionValidationError(
            f"Unsupported worker model {model!r}; expected one of: {supported}"
        )
    if not isinstance(effort, str) or effort not in WORKER_REASONING_EFFORTS:
        supported = ", ".join(WORKER_REASONING_EFFORTS)
        raise ExecutionValidationError(
            f"Unsupported worker effort {effort!r}; expected one of: {supported}"
        )
    return {
        "worker_model": model,
        "worker_runtime_model": WORKER_MODEL_ALIASES[model],
        "worker_effort": effort,
    }


@dataclass(frozen=True)
class WorkerRuntimeInvocation:
    arguments: tuple[str, ...]
    worker_model: str
    worker_runtime_model: str
    worker_effort: str
    model_explicit: bool
    effort_explicit: bool


def parse_worker_runtime_invocation(
    argv: Iterable[str],
    *,
    resume_state: dict[str, Any] | None = None,
) -> WorkerRuntimeInvocation:
    """Parse pexecplan worker flags and resolve new-run or resume settings."""
    tokens = list(argv)
    if any(not isinstance(token, str) for token in tokens):
        raise ExecutionValidationError("pexecplan arguments must be strings")
    arguments: list[str] = []
    requested_model: str | None = None
    requested_effort: str | None = None
    model_explicit = False
    effort_explicit = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token not in {"--model", "--effort"}:
            arguments.append(token)
            index += 1
            continue
        if index + 1 >= len(tokens) or tokens[index + 1].startswith("--"):
            raise ExecutionValidationError(f"{token} requires a value")
        value = tokens[index + 1]
        if token == "--model":
            if model_explicit:
                raise ExecutionValidationError("--model may be specified only once")
            requested_model = value
            model_explicit = True
        else:
            if effort_explicit:
                raise ExecutionValidationError("--effort may be specified only once")
            requested_effort = value
            effort_explicit = True
        index += 2

    effective = (
        worker_runtime_config(
            requested_model if model_explicit else DEFAULT_WORKER_MODEL,
            requested_effort if effort_explicit else DEFAULT_WORKER_EFFORT,
        )
        if resume_state is None
        else resolve_resume_worker_runtime(
            resume_state,
            requested_model=requested_model,
            requested_effort=requested_effort,
        )
    )
    return WorkerRuntimeInvocation(
        arguments=tuple(arguments),
        worker_model=effective["worker_model"],
        worker_runtime_model=effective["worker_runtime_model"],
        worker_effort=effective["worker_effort"],
        model_explicit=model_explicit,
        effort_explicit=effort_explicit,
    )


def effective_worker_runtime(state: dict[str, Any]) -> dict[str, str]:
    """Read worker runtime settings with the intentional legacy defaults."""
    if "settings" in state and state["settings"] != execution_settings(CONFIG):
        raise ExecutionValidationError("Settings changed since execution began. Restore the original configuration.")
    return worker_runtime_config(
        state.get("worker_model", "sol"),
        state.get("worker_effort", "medium"),
    )


def resolve_resume_worker_runtime(
    state: dict[str, Any],
    *,
    requested_model: Any = None,
    requested_effort: Any = None,
) -> dict[str, str]:
    """Reject explicit resume overrides that differ from durable run settings."""
    effective = effective_worker_runtime(state)
    requested = worker_runtime_config(
        effective["worker_model"] if requested_model is None else requested_model,
        effective["worker_effort"] if requested_effort is None else requested_effort,
    )
    if requested_model is not None and requested["worker_model"] != effective["worker_model"]:
        raise ExecutionValidationError(
            "Requested worker model conflicts with the persisted cohesive run"
        )
    if requested_effort is not None and requested["worker_effort"] != effective["worker_effort"]:
        raise ExecutionValidationError(
            "Requested worker effort conflicts with the persisted cohesive run"
        )
    return effective


def worker_spawn_parameters(state: dict[str, Any]) -> dict[str, str]:
    """Project the zero-history runtime arguments for creation or reconstruction."""
    effective = effective_worker_runtime(state)
    params = {
        "agent_type": "pflow_executor",
        "fork_turns": "none",
        "model": effective["worker_runtime_model"],
        "reasoning_effort": effective["worker_effort"],
    }
    return {k: v for k, v in params.items() if v != "inherit"}


def judge_verdict_payload(result: dict[str, Any]) -> dict[str, Any] | None:
    validate_schema(result, "judge_result")
    payload = result["verdict_payload"]
    return payload if isinstance(payload, dict) else None


def transition_identity(event: dict[str, Any]) -> str:
    payload = {key: value for key, value in event.items() if key != "transition_id"}
    return f"tr-{hashlib.sha256(canonical_json_bytes(payload)).hexdigest()[:32]}"


def append_transition_once(run: dict[str, Any], event: dict[str, Any]) -> bool:
    """Idempotently stage one durable lifecycle transition in a complete state value."""
    expected = transition_identity(event)
    if event.get("transition_id") != expected:
        raise ExecutionValidationError("Lifecycle transition ID is not content-stable")
    events = run.get("lifecycle", {}).get("events")
    if not isinstance(events, list):
        raise ExecutionValidationError("Current run lacks lifecycle event storage")
    for recorded in events:
        if recorded.get("transition_id") != expected:
            continue
        if recorded != event:
            raise ExecutionValidationError("Lifecycle transition ID was reused for different content")
        return False
    events.append(event)
    return True


def role_recovery_action(reconstruction_count: int) -> str:
    if reconstruction_count == 0:
        return "reconstruct_resident_role"
    if reconstruction_count == 1:
        return "terminate_run"
    raise ExecutionValidationError("Role reconstruction count is already exhausted")


def required_full_audit_action(strict_judge: bool) -> str:
    return "replace_with_fresh_judge" if strict_judge else "reuse_resident_judge"


def validate_candidate_git(candidate: dict[str, Any], repo_root: Path) -> None:
    observed = candidate_from_git(
        repo_root,
        base_commit=str(candidate["base_commit"]),
        candidate_commit=str(candidate["candidate_commit"]),
    )
    if candidate_key(candidate) != candidate_key(observed):
        raise ExecutionValidationError("Candidate identity does not match Git commit/tree facts")
    ancestry = subprocess.run(
        [
            "git",
            "-C",
            str(repo_root),
            "merge-base",
            "--is-ancestor",
            str(candidate["base_commit"]),
            str(candidate["candidate_commit"]),
        ],
        check=False,
    )
    if ancestry.returncode != 0:
        raise ExecutionValidationError("Candidate is not a descendant of the frozen base")


def validate_linear_descendant_transition(
    repo_root: Path,
    *,
    previous_commit: str,
    current_commit: str,
) -> None:
    """Require a non-empty, merge-free commit chain rooted at the rejected candidate."""
    root = repository_root(repo_root)
    previous = _git(root, "rev-parse", f"{previous_commit}^{{commit}}")
    current = _git(root, "rev-parse", f"{current_commit}^{{commit}}")
    if current == previous:
        raise ExecutionValidationError("Repair current commit must be new")
    ancestry = subprocess.run(
        ["git", "-C", str(root), "merge-base", "--is-ancestor", previous, current],
        check=False,
        capture_output=True,
        text=True,
    )
    if ancestry.returncode != 0:
        raise ExecutionValidationError(
            "Repair candidate must be a strict descendant of the rejected candidate"
        )
    merge_commits = _git(root, "rev-list", "--merges", f"{previous}..{current}").splitlines()
    if merge_commits:
        raise ExecutionValidationError("Repair lineage must be linear and contain no merge commits")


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
        or not parts[0]
        or parts[1] != "runs"
        or parts[2] != run_id
    ):
        raise ExecutionValidationError("Run folder does not match the full run ID")


def _validate_git_checkout(
    repo_root: Path,
    checkout: str,
    expected_head: str,
    *,
    detached: bool,
) -> None:
    root = repository_root(repo_root)
    path = (root / checkout).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ExecutionValidationError("Role checkout escapes the repository") from exc
    if not path.is_dir() or repository_root(path) != path:
        raise ExecutionValidationError("Role checkout is not a registered Git worktree")
    if repository_identity(path) != repository_identity(root):
        raise ExecutionValidationError("Role checkout belongs to another repository")
    if _git(path, "rev-parse", "HEAD") != expected_head:
        raise ExecutionValidationError("Role checkout HEAD does not match the exact assignment")
    if _git(path, "status", "--porcelain"):
        raise ExecutionValidationError("Role checkout is not clean")
    symbolic = subprocess.run(
        ["git", "-C", str(path), "symbolic-ref", "-q", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if detached and symbolic.returncode == 0:
        raise ExecutionValidationError("Judge checkout must be detached")
    if not detached and symbolic.returncode == 1:
        raise ExecutionValidationError("Implementation worktree must remain on its branch")
    if symbolic.returncode not in {0, 1}:
        raise ExecutionValidationError(
            symbolic.stderr.strip() or "Cannot inspect role checkout mode"
        )


def validate_assignment_digest(assignment: dict[str, Any]) -> None:
    expected = document_digest(assignment, omit=("assignment_digest",))
    if assignment.get("assignment_digest") != expected:
        raise ExecutionValidationError("Assignment digest does not match canonical assignment content")


def validate_worker_assignment(
    assignment: dict[str, Any],
    *,
    repo_root: Path | None = None,
    require_worktree: bool = False,
) -> None:
    validate_schema(assignment, "worker_assignment")
    validate_assignment_digest(assignment)
    _require_unique_ids(assignment["acceptance_criteria"], "Acceptance criterion")
    _require_unique_ids(assignment["required_checks"], "Required check")
    forbidden = FORBIDDEN_ROLE_KEYS.intersection(_walk_keys(assignment))
    if forbidden:
        raise ExecutionValidationError(f"Worker assignment exposes forbidden state: {sorted(forbidden)}")
    expected_path = _expected_role_path(assignment["run_id"], "impl")
    if assignment["worktree"]["path"] != expected_path:
        raise ExecutionValidationError("Worker assignment is outside its run worktree namespace")
    if assignment["worktree"]["expected_head"] != assignment["expected_parent"]:
        raise ExecutionValidationError("Worker expected HEAD and parent must match")
    _validate_run_folder(assignment["run_folder"], assignment["run_id"])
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
    validate_material_events(result["material_events"])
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
    validate_schema(assignment, "judge_assignment")
    validate_assignment_digest(assignment)
    _require_unique_ids(assignment["acceptance_criteria"], "Acceptance criterion")
    _require_unique_ids(assignment["required_checks"], "Required check")
    _require_unique_ids(
        [{"id": item["check_id"]} for item in assignment["check_evidence_refs"]],
        "Check evidence reference",
    )
    forbidden = (FORBIDDEN_ROLE_KEYS | FORBIDDEN_JUDGE_INPUT_KEYS).intersection(
        _walk_keys(assignment)
    )
    if forbidden:
        raise ExecutionValidationError(f"Judge assignment exposes forbidden context: {sorted(forbidden)}")
    _validate_run_folder(assignment["run_folder"], assignment["run_id"])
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
    expected_run_scoped = sorted(
        item["id"]
        for item in assignment["required_checks"]
        if item["lifecycle"] == "run_scoped"
    )
    if sorted(assignment["run_scoped_check_ids"]) != expected_run_scoped:
        raise ExecutionValidationError(
            "Judge run-scoped inventory does not match projected check lifecycles"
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
            validate_check_evidence_reference(
                repo_root,
                run_folder=assignment["run_folder"],
                evidence_ref=evidence_ref,
                candidate=candidate,
                check=known_checks[evidence_ref["check_id"]],
            )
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


def validate_judge_exchange(
    assignment: dict[str, Any],
    result: dict[str, Any],
    *,
    repo_root: Path | None = None,
    require_checkout: bool = False,
) -> None:
    validate_judge_assignment(
        assignment,
        repo_root=repo_root,
        require_checkout=require_checkout,
    )
    payload = judge_verdict_payload(result)
    envelope_bindings = {
        "run_id": assignment["run_id"],
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "judge_id": assignment["judge_id"],
        "role_instance_id": assignment["role_instance_id"],
        "audit_type": assignment["audit_type"],
    }
    for key, expected in envelope_bindings.items():
        if result[key] != expected:
            raise ExecutionValidationError(f"Judge result {key} does not match assignment")
    if candidate_key(result["candidate_identity"]) != candidate_key(assignment["candidate_identity"]):
        raise ExecutionValidationError("Judge result envelope does not match the assigned candidate")
    if result["status"] == "INFRA_FAILURE":
        return
    if payload is None:
        raise ExecutionValidationError("Semantic judge result lacks its canonical verdict payload")
    bindings = {
        "run_id": assignment["run_id"],
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "judge_id": assignment["judge_id"],
        "role_instance_id": assignment["role_instance_id"],
        "audit_type": assignment["audit_type"],
    }
    for key, expected in bindings.items():
        if payload[key] != expected:
            raise ExecutionValidationError(f"Judge verdict {key} does not match assignment")
        if payload[key] != result[key]:
            raise ExecutionValidationError(f"Judge verdict {key} contradicts its result envelope")
    if candidate_key(payload["candidate_identity"]) != candidate_key(assignment["candidate_identity"]):
        raise ExecutionValidationError("Judge verdict does not match the assigned exact candidate")
    if candidate_key(payload["candidate_identity"]) != candidate_key(result["candidate_identity"]):
        raise ExecutionValidationError("Judge verdict candidate contradicts its result envelope")
    if repo_root is not None:
        validate_candidate_git(payload["candidate_identity"], repo_root)
    _require_unique_ids(
        [{"id": item["criterion_id"]} for item in payload["criterion_evidence"]],
        "Verdict criterion evidence",
    )
    _require_unique_ids(
        [{"id": item["check_id"]} for item in payload["check_results"]],
        "Verdict check result",
    )
    _require_unique_ids(
        [{"id": item["finding_id"]} for item in payload["actionable_findings"]],
        "Verdict finding",
    )
    known_criteria = {item["id"] for item in assignment["acceptance_criteria"]}
    check_by_id = {item["id"]: item for item in assignment["required_checks"]}
    known_checks = set(check_by_id)
    assigned_evidence = {
        item["check_id"]: item["artifact_ref"]
        for item in assignment["check_evidence_refs"]
    }
    if any(item["criterion_id"] not in known_criteria for item in payload["criterion_evidence"]):
        raise ExecutionValidationError("Verdict evidence references an unknown criterion")
    if any(item["check_id"] not in known_checks for item in payload["check_results"]):
        raise ExecutionValidationError("Verdict result references an unknown required check")
    if any(item["criterion_id"] not in known_criteria for item in payload["actionable_findings"]):
        raise ExecutionValidationError("Verdict finding references an unknown criterion")
    for item in payload["check_results"]:
        if item["execution"] == "reused":
            if assigned_evidence.get(item["check_id"]) != item["evidence_ref"]:
                raise ExecutionValidationError(
                    "Reused judge evidence is not an assigned immutable check record"
                )
        if item["execution"] == "deferred" and check_by_id[item["check_id"]]["stage"] != "ci":
            raise ExecutionValidationError("Only CI-stage checks may be deferred")
    complete_audit = assignment["audit_type"] in {
        "initial_full",
        "required_full",
        "integrated_full",
    }
    if complete_audit:
        observed_criteria = [item["criterion_id"] for item in payload["criterion_evidence"]]
        observed_checks = [item["check_id"] for item in payload["check_results"]]
        if set(observed_criteria) != known_criteria or len(observed_criteria) != len(known_criteria):
            raise ExecutionValidationError("Complete audit lacks evidence for every criterion")
        if set(observed_checks) != known_checks or len(observed_checks) != len(known_checks):
            raise ExecutionValidationError("Complete audit lacks a result for every required check")
    if result["status"] == "PASS":
        expected_criteria = [item["id"] for item in assignment["acceptance_criteria"]]
        observed_criteria = [item["criterion_id"] for item in payload["criterion_evidence"]]
        if (
            len(observed_criteria) != len(set(observed_criteria))
            or set(observed_criteria) != set(expected_criteria)
            or any(
                item["status"] != "satisfied" or not item["direct_evidence"].strip()
                for item in payload["criterion_evidence"]
            )
        ):
            raise ExecutionValidationError("PASS lacks direct evidence for every criterion")
        expected_checks = [item["id"] for item in assignment["required_checks"]]
        observed_checks = [item["check_id"] for item in payload["check_results"]]
        if (
            len(observed_checks) != len(set(observed_checks))
            or set(observed_checks) != set(expected_checks)
            or any(
                (
                    item["status"] != "passed"
                    and not (
                        check_by_id[item["check_id"]]["stage"] == "ci"
                        and item["status"] == "not_run"
                        and item["execution"] == "deferred"
                    )
                )
                or not item["direct_evidence"].strip()
                for item in payload["check_results"]
            )
        ):
            raise ExecutionValidationError("PASS lacks a satisfied result for every required check")
        if payload["actionable_findings"] or not payload["checkout_clean"]:
            raise ExecutionValidationError("PASS requires no findings and an unchanged judge checkout")
    if result["status"] == "FAIL" and not payload["actionable_findings"]:
        raise ExecutionValidationError("REPAIR_REQUIRED lacks actionable findings")
    if not payload["checkout_clean"]:
        raise ExecutionValidationError("Semantic judge verdict requires an unchanged checkout")


def _resolve_artifact(repo_root: Path, run_folder: str, reference: str) -> Path:
    root = repository_root(repo_root)
    run_root = (root / run_folder).resolve()
    path = Path(reference)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve()
    try:
        resolved.relative_to(run_root)
    except ValueError as exc:
        raise ExecutionValidationError("Execution artifact reference escapes the run folder") from exc
    if not resolved.is_file():
        raise ExecutionValidationError(f"Execution artifact is missing: {reference}")
    return resolved


def validate_check_evidence_reference(
    repo_root: Path,
    *,
    run_folder: str,
    evidence_ref: dict[str, Any],
    candidate: dict[str, Any],
    check: dict[str, Any],
) -> dict[str, Any]:
    path = _resolve_artifact(repo_root, run_folder, evidence_ref["artifact_ref"])
    if file_digest(path) != evidence_ref["sha256"]:
        raise ExecutionValidationError("Check evidence artifact digest mismatch")
    evidence = read_json(path)
    validate_schema(evidence, "check_evidence")
    if evidence["check_id"] != check["id"] or evidence["check_id"] != evidence_ref["check_id"]:
        raise ExecutionValidationError("Check evidence ID does not match its assignment")
    if candidate_key(evidence["candidate_identity"]) != candidate_key(candidate):
        raise ExecutionValidationError("Check evidence is bound to a different candidate")
    if evidence["procedure_digest"] != procedure_digest(check["procedure"]):
        raise ExecutionValidationError("Check evidence procedure is stale")
    if evidence["stage"] != check["stage"] or evidence["lifecycle"] != check["lifecycle"]:
        raise ExecutionValidationError("Check evidence stage or lifecycle contradicts the plan")
    for artifact in (evidence["stdout"], evidence["stderr"], *evidence["produced_artifacts"]):
        artifact_path = _resolve_artifact(repo_root, run_folder, artifact["path"])
        if artifact_path.stat().st_size != artifact["size_bytes"]:
            raise ExecutionValidationError("Check evidence artifact size mismatch")
        if file_digest(artifact_path) != artifact["sha256"]:
            raise ExecutionValidationError("Check evidence output digest mismatch")
    return evidence


def _artifact_is_recorded(
    run: dict[str, Any], *, kind: str, path: str, digest: str
) -> bool:
    return any(
        item.get("kind") == kind
        and item.get("path") == path
        and item.get("sha256") == digest
        for item in run.get("artifact_refs", [])
        if isinstance(item, dict)
    )


def _authoritative_judge_is_recorded(
    run: dict[str, Any],
    assignment: dict[str, Any],
    result: dict[str, Any],
    *,
    assignment_ref: str,
    assignment_digest: str,
    result_ref: str,
    result_digest: str,
) -> bool:
    history = run.get("role_history")
    if not isinstance(history, list) or not history or not isinstance(history[-1], dict):
        return False
    event = history[-1]
    if (
        event.get("role") != "judge"
        or event.get("status") != "completed"
        or event.get("dispatch_id") != assignment.get("dispatch_id")
        or event.get("assignment_ref") != assignment_ref
        or event.get("result_ref") != result_ref
    ):
        return False
    return _artifact_is_recorded(
        run, kind="assignment", path=assignment_ref, digest=assignment_digest
    ) and _artifact_is_recorded(
        run, kind="result", path=result_ref, digest=result_digest
    )


def acceptance_authorized(run: dict[str, Any], repo_root: Path) -> bool:
    if run.get("outcome") != "accepted" or run.get("phase") != "terminal":
        return False
    acceptance = run.get("acceptance")
    candidate = run.get("candidate")
    if not isinstance(acceptance, dict) or not isinstance(candidate, dict):
        return False
    if candidate_key(acceptance["candidate_identity"]) != candidate_key(candidate):
        return False
    assignment_path = _resolve_artifact(
        repo_root, run["run_folder"], acceptance["judge_assignment_ref"]
    )
    result_path = _resolve_artifact(
        repo_root, run["run_folder"], acceptance["judge_result_ref"]
    )
    if file_digest(assignment_path) != acceptance["judge_assignment_digest"]:
        return False
    if file_digest(result_path) != acceptance["judge_result_digest"]:
        return False
    assignment = read_json(assignment_path)
    result = read_json(result_path)
    if assignment.get("run_id") != run.get("run_id"):
        return False
    validate_judge_exchange(assignment, result, repo_root=repo_root)
    if not _authoritative_judge_is_recorded(
        run,
        assignment,
        result,
        assignment_ref=acceptance["judge_assignment_ref"],
        assignment_digest=acceptance["judge_assignment_digest"],
        result_ref=acceptance["judge_result_ref"],
        result_digest=acceptance["judge_result_digest"],
    ):
        return False
    payload = judge_verdict_payload(result)
    if result["status"] != "PASS" or payload is None:
        return False
    return candidate_key(payload["candidate_identity"]) == candidate_key(candidate)


def _validate_lifecycle_event_semantics(event: dict[str, Any]) -> None:
    event_type = event["event_type"]
    role = event["role"]
    logical_role_id = event["logical_role_id"]
    role_instance_id = event["role_instance_id"]
    dispatch_id = event["dispatch_id"]
    orchestrator_events = {"candidate_accepted", "terminal_published"}
    judge_events = {"judge_replaced", "verdict_published", "delta_audit", "full_audit"}
    worker_events = {"repair_published"}
    dispatch_events = {"dispatch_published", "verdict_published", "repair_published", "delta_audit", "full_audit"}

    if event_type in orchestrator_events:
        if (
            role != "orchestrator"
            or logical_role_id is not None
            or role_instance_id is not None
            or dispatch_id is not None
        ):
            raise ExecutionValidationError(
                f"{event_type} must be an orchestrator-owned terminal transition"
            )
        return
    if role not in {"worker", "judge"} or logical_role_id != role or role_instance_id is None:
        raise ExecutionValidationError(
            f"{event_type} requires one exact resident role identity"
        )
    if event_type in judge_events and role != "judge":
        raise ExecutionValidationError(f"{event_type} is judge-only")
    if event_type in worker_events and role != "worker":
        raise ExecutionValidationError(f"{event_type} is worker-only")
    if event_type in dispatch_events and dispatch_id is None:
        raise ExecutionValidationError(f"{event_type} requires a dispatch binding")
    if event_type not in dispatch_events and dispatch_id is not None:
        raise ExecutionValidationError(f"{event_type} cannot carry a dispatch binding")


def _dispatch_event_matches(
    dispatch: dict[str, Any], event: dict[str, Any] | None
) -> bool:
    return isinstance(event, dict) and all(
        event.get(key) == dispatch.get(key)
        for key in ("role", "logical_role_id", "role_instance_id", "dispatch_id")
    )


def _validate_current_lifecycle(
    run: dict[str, Any], *, repo_root: Path | None = None
) -> None:
    if run.get("state_version") != 2:
        return
    strict_judge = effective_strict_judge(run)
    lifecycle = run["lifecycle"]
    updated_at = parse_timestamp(run["updated_at"])
    if (
        run["outcome"] == "running"
        and lifecycle["deadline_at"] is not None
        and updated_at >= parse_timestamp(lifecycle["deadline_at"])
    ):
        raise ExecutionValidationError("Running state was published after its execution deadline")
    worker = lifecycle["resident_worker"]
    judge = lifecycle["resident_judge"]
    if worker["logical_role_id"] != "worker" or judge["logical_role_id"] != "judge":
        raise ExecutionValidationError("Resident logical role IDs must remain worker and judge")
    for label, role in (("worker", worker), ("judge", judge)):
        instance_ids = [item["instance_id"] for item in role["instances"]]
        if len(instance_ids) != len(set(instance_ids)):
            raise ExecutionValidationError(f"Resident {label} instance IDs must be unique")
        if role["current_instance_id"] not in instance_ids:
            raise ExecutionValidationError(f"Resident {label} current instance is not recorded")
        current = next(
            item for item in role["instances"] if item["instance_id"] == role["current_instance_id"]
        )
        if current["state"] != role["state"]:
            raise ExecutionValidationError(f"Resident {label} state contradicts its current instance")
        reconstructed = [
            item for item in role["instances"] if item["original_instance_id"] is not None
        ]
        if len(reconstructed) != role["reconstruction_count"]:
            raise ExecutionValidationError(f"Resident {label} reconstruction identity is inconsistent")
        for item in reconstructed:
            if item["original_instance_id"] not in instance_ids:
                raise ExecutionValidationError(f"Resident {label} reconstruction source is not recorded")
            if item["original_instance_id"] == item["instance_id"]:
                raise ExecutionValidationError(f"Resident {label} cannot reconstruct itself")
        for item in role["instances"]:
            created_at = parse_timestamp(item["created_at"])
            if created_at > updated_at:
                raise ExecutionValidationError(
                    f"Resident {label} instance is created after the state update"
                )
            closed_at = item["closed_at"]
            if item["state"] in {"closed", "replaced"}:
                if closed_at is None:
                    raise ExecutionValidationError(
                        f"Resident {label} closed/replaced instance lacks closed_at"
                    )
                if parse_timestamp(closed_at) < created_at:
                    raise ExecutionValidationError(
                        f"Resident {label} instance closes before it is created"
                    )
                if parse_timestamp(closed_at) > updated_at:
                    raise ExecutionValidationError(
                        f"Resident {label} instance closes after the state update"
                    )
            elif closed_at is not None:
                raise ExecutionValidationError(
                    f"Resident {label} live instance cannot carry closed_at"
                )
            if item["instance_id"] != role["current_instance_id"] and item["state"] not in {
                "closed",
                "replaced",
            }:
                raise ExecutionValidationError(
                    f"Resident {label} non-current instance must be closed or replaced"
                )
    if worker["rotation_count"] != 0:
        raise ExecutionValidationError("The resident worker cannot be rotated by strict judge behavior")
    if len(worker["instances"]) != 1 + worker["reconstruction_count"]:
        raise ExecutionValidationError("Resident worker count violates the one-reconstruction limit")
    if len(judge["instances"]) != 1 + judge["rotation_count"] + judge["reconstruction_count"]:
        raise ExecutionValidationError("Resident judge count contradicts rotation and reconstruction evidence")
    if not strict_judge and judge["rotation_count"]:
        raise ExecutionValidationError("Judge rotation is allowed only when strict_judge is enabled")
    events = lifecycle["events"]
    transition_ids: set[str] = set()
    previous_event_time = None
    for event in events:
        transition_id = event["transition_id"]
        if transition_id in transition_ids:
            raise ExecutionValidationError("Duplicate lifecycle transition replay is not allowed")
        transition_ids.add(transition_id)
        if transition_id != transition_identity(event):
            raise ExecutionValidationError("Lifecycle transition ID is not content-stable")
        event_time = parse_timestamp(event["occurred_at"])
        if event_time > updated_at:
            raise ExecutionValidationError("Lifecycle event occurs after the state update")
        if previous_event_time is not None and event_time < previous_event_time:
            raise ExecutionValidationError("Lifecycle events must remain in chronological order")
        previous_event_time = event_time
        _validate_lifecycle_event_semantics(event)
    creation_events = [
        event
        for event in events
        if event["event_type"] in {"role_created", "role_reconstructed", "judge_replaced"}
    ]
    created_instances = [(event["role"], event["role_instance_id"]) for event in creation_events]
    expected_instances = [
        (label, item["instance_id"])
        for label, role in (("worker", worker), ("judge", judge))
        for item in role["instances"]
    ]
    if len(created_instances) != len(set(created_instances)) or set(created_instances) != set(
        expected_instances
    ):
        raise ExecutionValidationError(
            "Every resident role instance requires exactly one durable creation transition"
        )
    creation_positions = {
        (event["role"], event["role_instance_id"]): index
        for index, event in enumerate(events)
        if event["event_type"] in {"role_created", "role_reconstructed", "judge_replaced"}
    }
    for index, event in enumerate(events):
        if event["dispatch_id"] is not None and creation_positions[
            (event["role"], event["role_instance_id"])
        ] >= index:
            raise ExecutionValidationError("A role cannot dispatch before its durable creation")
    reconstructed_ids = {
        (label, item["instance_id"])
        for label, role in (("worker", worker), ("judge", judge))
        for item in role["instances"]
        if item["original_instance_id"] is not None
    }
    reconstruction_event_ids = {
        (event["role"], event["role_instance_id"])
        for event in events
        if event["event_type"] == "role_reconstructed"
    }
    if reconstruction_event_ids != reconstructed_ids:
        raise ExecutionValidationError("Role reconstruction counters contradict lifecycle events")
    replacement_ids = {
        item["instance_id"]
        for item in judge["instances"][1:]
        if item["original_instance_id"] is None
    }
    replacement_event_ids = {
        event["role_instance_id"]
        for event in events
        if event["event_type"] == "judge_replaced"
    }
    if replacement_event_ids != replacement_ids or len(replacement_ids) != judge["rotation_count"]:
        raise ExecutionValidationError("Strict judge rotation count contradicts lifecycle events")
    dispatch_events = {
        event["transition_id"]: event
        for event in events
        if event["event_type"] == "dispatch_published"
    }
    active = run["active_dispatch"]
    if isinstance(active, dict):
        required = {"transition_id", "logical_role_id", "role_instance_id", "audit_type"}
        if not required.issubset(active):
            raise ExecutionValidationError("Current active dispatch lacks resident lifecycle bindings")
        role = worker if active["role"] == "worker" else judge
        if (
            active["logical_role_id"] != role["logical_role_id"]
            or active["role_instance_id"] != role["current_instance_id"]
            or role["state"] != "active"
        ):
            raise ExecutionValidationError("Active dispatch is not bound to the active resident role")
        if active["role"] == "worker" and active["audit_type"] is not None:
            raise ExecutionValidationError("Worker dispatch cannot carry an audit type")
        if active["role"] == "judge" and active["audit_type"] is None:
            raise ExecutionValidationError("Judge dispatch requires an audit type")
        dispatch_event = dispatch_events.get(active["transition_id"])
        if not _dispatch_event_matches(active, dispatch_event):
            raise ExecutionValidationError(
                "Active dispatch lacks its exact durable dispatch transition"
            )
    for event in run["role_history"]:
        required = {"transition_id", "logical_role_id", "role_instance_id", "audit_type", "decision"}
        if not required.issubset(event):
            raise ExecutionValidationError("Current role history lacks resident lifecycle bindings")
        role = worker if event["role"] == "worker" else judge
        if event["logical_role_id"] != event["role"] or event["role_instance_id"] not in {
            item["instance_id"] for item in role["instances"]
        }:
            raise ExecutionValidationError("Role history references an unknown resident identity")
        if event["role"] == "worker" and (
            event["audit_type"] is not None or event["decision"] is not None
        ):
            raise ExecutionValidationError("Worker history cannot carry judge audit semantics")
        if event["role"] == "judge" and event["audit_type"] is None:
            raise ExecutionValidationError("Judge history requires an audit type")
        dispatch_event = dispatch_events.get(event["transition_id"])
        if not _dispatch_event_matches(event, dispatch_event):
            raise ExecutionValidationError(
                "Role history lacks its exact durable dispatch transition"
            )
        if (
            role["reconstruction_count"] == 1
            and event["role_instance_id"] == role["current_instance_id"]
            and event["status"] in {"failed", "blocked", "lost"}
            and run["outcome"] == "running"
        ):
            raise ExecutionValidationError(
                f"Reconstructed resident {event['role']} failed again; the run must terminate"
            )
    transition = lifecycle["candidate_transition"]
    if run["retry_accounting"]["semantic_repairs"]:
        if transition is None or run["candidate"] is None:
            raise ExecutionValidationError("Semantic repair state lacks its exact candidate transition")
        if transition["current_commit"] != run["candidate"]["candidate_commit"]:
            raise ExecutionValidationError("Repair transition does not end at the current candidate")
        if transition["previous_commit"] == transition["current_commit"]:
            raise ExecutionValidationError("Repair transition must contain at least one new commit")
        if repo_root is not None:
            validate_linear_descendant_transition(
                repo_root,
                previous_commit=transition["previous_commit"],
                current_commit=transition["current_commit"],
            )
    repair_events = sum(event["event_type"] == "repair_published" for event in events)
    if repair_events != run["retry_accounting"]["semantic_repairs"]:
        raise ExecutionValidationError("Semantic repair counter contradicts lifecycle events")
    verdict = lifecycle["verdict"]
    if verdict is not None:
        if verdict["decision"] == "REPAIR_REQUIRED" and not verdict["active_finding_ids"]:
            raise ExecutionValidationError("Repair-required lifecycle verdict lacks active findings")
        if verdict["decision"] == "ACCEPT" and (
            verdict["active_finding_ids"] or verdict["active_criterion_ids"]
        ):
            raise ExecutionValidationError("Accepted lifecycle verdict cannot retain active findings")
        if not _artifact_is_recorded(
            run,
            kind="result",
            path=verdict["artifact_ref"],
            digest=verdict["sha256"],
        ):
            raise ExecutionValidationError("Lifecycle verdict is not an immutable recorded result")
        verdict_events = [
            event
            for event in events
            if event["event_type"] == "verdict_published"
            and event["dispatch_id"] == verdict["dispatch_id"]
            and event["role_instance_id"] == verdict["role_instance_id"]
        ]
        if len(verdict_events) != 1:
            raise ExecutionValidationError(
                "Current verdict requires exactly one durable publication transition"
            )
        matching_dispatches = [
            event
            for event in events
            if event["event_type"] == "dispatch_published"
            and event["dispatch_id"] == verdict["dispatch_id"]
            and event["role_instance_id"] == verdict["role_instance_id"]
        ]
        if len(matching_dispatches) != 1 or events.index(matching_dispatches[0]) >= events.index(
            verdict_events[0]
        ):
            raise ExecutionValidationError(
                "Verdict publication must follow its exact durable judge dispatch"
            )
        if repo_root is not None:
            verdict_path = _resolve_artifact(repo_root, run["run_folder"], verdict["artifact_ref"])
            if file_digest(verdict_path) != verdict["sha256"]:
                raise ExecutionValidationError("Lifecycle verdict artifact digest mismatch")
            result = read_json(verdict_path)
            payload = judge_verdict_payload(result)
            if payload is None:
                raise ExecutionValidationError("Lifecycle verdict reference has no semantic payload")
            finding_ids = [item["finding_id"] for item in payload["actionable_findings"]]
            criterion_ids = [item["criterion_id"] for item in payload["actionable_findings"]]
            if (
                payload["dispatch_id"] != verdict["dispatch_id"]
                or payload["judge_id"] != verdict["judge_id"]
                or payload["role_instance_id"] != verdict["role_instance_id"]
                or payload["audit_type"] != verdict["audit_type"]
                or payload["decision"] != verdict["decision"]
                or payload["decision_reason"] != verdict["reason"]
                or set(finding_ids) != set(verdict["active_finding_ids"])
                or set(criterion_ids) != set(verdict["active_criterion_ids"])
            ):
                raise ExecutionValidationError("Lifecycle verdict projection contradicts its artifact")
    terminal_events = [event for event in events if event["event_type"] == "terminal_published"]
    acceptance_events = [event for event in events if event["event_type"] == "candidate_accepted"]
    if run["phase"] == "terminal":
        if lifecycle["terminal_reason"] is None:
            raise ExecutionValidationError("Current terminal state requires a durable terminal reason")
        if worker["state"] != "closed" or judge["state"] != "closed":
            raise ExecutionValidationError("Terminal run must close both resident roles")
        if len(terminal_events) != 1:
            raise ExecutionValidationError(
                "Terminal run requires exactly one durable terminal-publication transition"
            )
        if events[-1]["event_type"] != "terminal_published":
            raise ExecutionValidationError("Terminal publication must be the final lifecycle transition")
        if run["outcome"] == "accepted":
            if len(acceptance_events) != 1 or lifecycle["terminal_reason"] != "accepted":
                raise ExecutionValidationError(
                    "Accepted run requires one acceptance transition and canonical terminal reason"
                )
            if verdict is None or verdict["decision"] != "ACCEPT":
                raise ExecutionValidationError("Accepted run lacks an ACCEPT lifecycle verdict")
            if verdict["role_instance_id"] != judge["current_instance_id"]:
                raise ExecutionValidationError(
                    "Accepted verdict is not bound to the final resident judge instance"
                )
        else:
            if acceptance_events:
                raise ExecutionValidationError("Non-accepted run cannot publish candidate acceptance")
            if lifecycle["terminal_reason"] != run["blocker"]:
                raise ExecutionValidationError(
                    "Termination reason must match the authoritative blocker"
                )
    elif lifecycle["terminal_reason"] is not None:
        raise ExecutionValidationError("Running lifecycle cannot publish a terminal reason")
    elif terminal_events or acceptance_events:
        raise ExecutionValidationError("Running lifecycle cannot publish terminal transitions")


def validate_execution_run(
    run: dict[str, Any],
    *,
    repo_root: Path | None = None,
    verify_live_worktrees: bool = True,
) -> None:
    validate_schema(run, "execution_run")
    if run.get("state_version") == 2:
        validate_material_events(run["material_events"])
    effective_strict_judge(run)
    effective_worker_runtime(run)
    if run["execution_kind"] == "direct" and run["outcome"] == "accepted":
        raise ExecutionValidationError("Direct pexec results are non-accepting")
    _validate_run_folder(run["run_folder"], run["run_id"])
    short_id = hashlib.sha256(run["run_id"].encode("utf-8")).hexdigest()[:16]
    expected_root = f"{WORKTREES}/{short_id}"
    if run["worktree_root"] != expected_root:
        raise ExecutionValidationError("Worktree namespace does not match the full run ID")
    if run["implementation"]["path"] != f"{expected_root}/impl":
        raise ExecutionValidationError("Run must use the one implementation worktree")
    judge = run["judge"]
    if judge["active"] and judge["path"] != f"{expected_root}/judge":
        raise ExecutionValidationError("Active audit must use the one transient judge checkout")
    if run["cleanup"] != "pending" and run["outcome"] == "running":
        raise ExecutionValidationError("Cleanup cannot start before a terminal outcome is persisted")
    if run["phase"] == "working" and judge["active"]:
        raise ExecutionValidationError("Judge checkout cannot be active during working phase")
    if run["phase"] == "terminal" and (
        run["active_dispatch"] is not None or judge["active"]
    ):
        raise ExecutionValidationError("Terminal run cannot retain an active role")
    if run["candidate_attempt"] > 3:
        raise ExecutionValidationError("Candidate-attempt limit exceeded")
    retries = run["retry_accounting"]
    if retries["infrastructure_retries"] > retries["infrastructure_retry_limit"]:
        raise ExecutionValidationError("Infrastructure retry budget exceeded")
    if retries["semantic_repair_limit"] > CONFIG["execution"]["max_repairs"] and "settings" in run:
        raise ExecutionValidationError("Repair budget exceeds configured limit")
    if retries["semantic_repairs"] > retries["semantic_repair_limit"]:
        raise ExecutionValidationError("Semantic repair budget exceeded")
    if retries["semantic_repairs"] != max(0, run["candidate_attempt"] - 1):
        raise ExecutionValidationError("Semantic repair count contradicts candidate attempts")
    if run["judge"]["infrastructure_failures"] > retries["infrastructure_retries"]:
        raise ExecutionValidationError("Judge infrastructure failures exceed infrastructure retry accounting")
    if run["outcome"] == "running" and run["judge"]["infrastructure_failures"] > 1:
        raise ExecutionValidationError("A reconstructed resident judge failed again; the run must terminate")
    for event in run["role_history"]:
        if event["status"] in {"failed", "blocked", "lost"} and not event.get("reason_code"):
            raise ExecutionValidationError("Non-completed role events require a structured reason code")
    if (run["candidate"] is None) != (run["candidate_attempt"] == 0):
        raise ExecutionValidationError("Candidate-attempt count and current candidate disagree")
    expected_implementation_head = (
        run["candidate"]["candidate_commit"]
        if run["candidate"] is not None
        else run["base_commit"]
    )
    if run["implementation"]["expected_head"] != expected_implementation_head:
        raise ExecutionValidationError("Implementation state is not bound to the current candidate/base")
    active = run["active_dispatch"]
    active_judge = isinstance(active, dict) and active["role"] == "judge"
    if judge["active"] != active_judge:
        raise ExecutionValidationError(
            "Judge checkout activity must match the active judge dispatch"
        )
    if isinstance(active, dict):
        if active["role"] == "worker":
            if run["phase"] != "working":
                raise ExecutionValidationError("Worker dispatch requires working phase")
            if active["expected_parent"] != run["implementation"]["expected_head"]:
                raise ExecutionValidationError("Worker dispatch parent does not match implementation HEAD")
        else:
            if run["phase"] != "judging" or run["candidate"] is None:
                raise ExecutionValidationError("Judge dispatch requires a current judging candidate")
            if active["expected_parent"] != run["candidate"]["parent_commit"]:
                raise ExecutionValidationError("Judge dispatch parent does not match the exact candidate")
    if judge["active"]:
        if run["candidate"] is None:
            raise ExecutionValidationError("Active judge checkout requires a current candidate")
        if judge["expected_head"] != run["candidate"]["candidate_commit"]:
            raise ExecutionValidationError("Judge checkout is not bound to the current candidate")
    if run["outcome"] in {"failed", "blocked"} and run["acceptance"] is not None:
        raise ExecutionValidationError("Non-accepted outcome cannot carry acceptance evidence")
    if run["outcome"] == "accepted":
        if run["candidate"] is None:
            raise ExecutionValidationError("Accepted run requires a current candidate")
        if run["implementation"]["expected_head"] != run["candidate"]["candidate_commit"]:
            raise ExecutionValidationError("Accepted implementation HEAD does not match the judged candidate")
        if run["implementation"]["dirty"] or judge["active"]:
            raise ExecutionValidationError("Accepted run requires clean implementation state and no active judge checkout")
    _validate_current_lifecycle(run, repo_root=repo_root)
    if repo_root is not None:
        root = repository_root(repo_root)
        if run["repository_id"] != repository_identity(root):
            raise ExecutionValidationError("Run repository identity does not match Git")
        observed_base = _git(root, "rev-parse", f"{run['base_commit']}^{{commit}}")
        observed_base_tree = _git(root, "rev-parse", f"{observed_base}^{{tree}}")
        if run["base_commit"] != observed_base or run["base_tree"] != observed_base_tree:
            raise ExecutionValidationError("Run frozen base identity does not match Git")
        if run["candidate"] is not None:
            if (
                run["candidate"]["repository_id"] != run["repository_id"]
                or run["candidate"]["base_commit"] != run["base_commit"]
            ):
                raise ExecutionValidationError("Current candidate is not bound to the run frozen base")
            validate_candidate_git(run["candidate"], repo_root)
        if verify_live_worktrees and (
            run["phase"] == "judging" or run["outcome"] == "accepted"
        ):
            implementation_path = (root / run["implementation"]["path"]).resolve()
            if implementation_path.is_dir():
                _validate_git_checkout(
                    root,
                    run["implementation"]["path"],
                    run["implementation"]["expected_head"],
                    detached=False,
                )
            elif run["phase"] == "judging":
                raise ExecutionValidationError("Judging requires the persistent implementation worktree")
        if verify_live_worktrees and judge["active"]:
            _validate_git_checkout(
                root,
                judge["path"],
                judge["expected_head"],
                detached=True,
            )
        if run["outcome"] == "accepted" and not acceptance_authorized(run, repo_root):
            raise ExecutionValidationError("Accepted run lacks an authoritative exact-candidate PASS")


def validate_batch_run(batch: dict[str, Any], *, repo_root: Path | None = None) -> None:
    validate_schema(batch, "batch_run")
    strict_judge = effective_strict_judge(batch)
    batch_worker_runtime = effective_worker_runtime(batch)
    if "settings" in batch and batch["concurrency"]["planned"] > CONFIG["execution"]["max_concurrency"]:
        raise ExecutionValidationError("Batch exceeds configured concurrency")
    _validate_run_folder(batch["run_folder"], batch["batch_run_id"])
    short_id = hashlib.sha256(batch["batch_run_id"].encode("utf-8")).hexdigest()[:16]
    if batch["worktree_root"] != f"{WORKTREES}/{short_id}":
        raise ExecutionValidationError("Batch worktree namespace does not match the full run ID")
    caps = batch["concurrency"]
    retries = batch["retry_accounting"]
    if retries["infrastructure_retries"] > retries["infrastructure_retry_limit"]:
        raise ExecutionValidationError("Batch infrastructure retry budget exceeded")
    if retries["semantic_repair_limit"] > CONFIG["execution"]["max_repairs"] and "settings" in batch:
        raise ExecutionValidationError("Repair budget exceeds configured limit")
    if retries["semantic_repairs"] > retries["semantic_repair_limit"]:
        raise ExecutionValidationError("Batch semantic repair budget exceeded")
    if caps["effective"] != min(
        caps["user_cap"], caps["independence_safe_cap"], caps["platform_capacity"]
    ):
        raise ExecutionValidationError("Effective concurrency is not the minimum safe capacity")
    expected_planned = caps["effective"]
    if caps["available_slots"] is not None:
        expected_planned = min(expected_planned, caps["available_slots"])
    if expected_planned < 1:
        raise ExecutionValidationError("A running batch requires at least one available fresh-agent slot")
    if caps["planned"] != expected_planned:
        raise ExecutionValidationError("Planned concurrency must reflect effective safe capacity and observed available slots")
    if caps["achieved"] > caps["planned"]:
        raise ExecutionValidationError("Achieved concurrency exceeds planned concurrency")
    if caps["degraded"] != (caps["planned"] < caps["user_cap"]):
        raise ExecutionValidationError("Capacity degradation flag contradicts the recorded caps")
    if caps["available_slots"] is not None and caps["planned"] > caps["available_slots"]:
        raise ExecutionValidationError("Planned concurrency exceeds observed available slots")
    if caps["serialized"] != (caps["planned"] == 1 and len(batch["children"]) > 1):
        raise ExecutionValidationError("Serialized-capacity flag contradicts the batch plan")
    expected_waves = max(1, (len(batch["children"]) + caps["planned"] - 1) // caps["planned"])
    if caps["wave_count"] != expected_waves:
        raise ExecutionValidationError("Wave count does not match deterministic capacity scheduling")
    if caps["completed_nodes_reaped"] and not caps["reap_supported"]:
        raise ExecutionValidationError("Completed nodes cannot be reaped when the platform does not support reaping")
    if caps["capacity_affected_eligibility"]:
        raise ExecutionValidationError("Capacity degradation cannot change semantic eligibility")
    child_ids = [child["child_id"] for child in batch["children"]]
    if len(child_ids) != len(set(child_ids)) or set(child_ids) != set(batch["source_order"]):
        raise ExecutionValidationError("Batch child summaries and source order disagree")
    for child in batch["children"]:
        if batch.get("state_version") == 2 and "strict_judge" not in child:
            raise ExecutionValidationError("Current batch child is missing strict_judge propagation")
        if effective_strict_judge(child) != strict_judge:
            raise ExecutionValidationError("Batch child strict_judge propagation was dropped or changed")
    if batch["cleanup"] != "pending" and batch["outcome"] == "running":
        raise ExecutionValidationError("Batch cleanup cannot start before terminal outcome")
    if batch["phase"] == "terminal" and batch["active_dispatch"] is not None:
        raise ExecutionValidationError("Terminal batch cannot retain an active judge")
    for event in batch["role_history"]:
        if event["status"] in {"failed", "blocked", "lost"} and not event.get("reason_code"):
            raise ExecutionValidationError("Non-completed batch role events require a structured reason code")
    if batch["phase"] == "judging":
        active = batch["active_dispatch"]
        integration = batch["integration"]
        if not isinstance(integration, dict):
            raise ExecutionValidationError("Integrated judging requires a durable candidate")
        if isinstance(active, dict) and active["expected_parent"] != integration["candidate_identity"]["parent_commit"]:
            raise ExecutionValidationError("Integrated judge dispatch parent does not match the candidate")
    root: Path | None = None
    if repo_root is not None:
        root = repository_root(repo_root)
        if batch["repository_id"] != repository_identity(root):
            raise ExecutionValidationError("Batch repository identity does not match Git")
        if batch["integration"] is not None:
            if batch["integration"]["candidate_identity"]["repository_id"] != batch["repository_id"]:
                raise ExecutionValidationError("Integrated candidate belongs to another repository")
            validate_candidate_git(batch["integration"]["candidate_identity"], root)
        for child in batch["children"]:
            child_path = Path(child["run_ref"])
            if not child_path.is_absolute():
                child_path = root / child_path
            child_path = child_path.resolve()
            try:
                child_path.relative_to(root)
            except ValueError as exc:
                raise ExecutionValidationError("Child run reference escapes the repository") from exc
            if not child_path.is_file():
                if child["outcome"] == "running":
                    continue
                raise ExecutionValidationError("Non-running child summary lacks its durable child run")
            child_run = read_json(child_path)
            validate_execution_run(child_run, repo_root=root)
            if effective_strict_judge(child_run) != strict_judge:
                raise ExecutionValidationError("Child run strict_judge differs from its parent batch")
            child_worker_runtime = effective_worker_runtime(child_run)
            if (
                child_worker_runtime["worker_model"] != batch_worker_runtime["worker_model"]
                or child_worker_runtime["worker_effort"] != batch_worker_runtime["worker_effort"]
            ):
                raise ExecutionValidationError(
                    "Child run worker runtime differs from its parent batch"
                )
            if child_run["cleanup"] != child["cleanup"]:
                raise ExecutionValidationError("Child cleanup summary contradicts its child run")
            if child["outcome"] == "running":
                if child_run["outcome"] != "running":
                    raise ExecutionValidationError("Running child summary contradicts its child run")
                continue
            if child["outcome"] in {"failed", "blocked"}:
                if child_run["outcome"] != child["outcome"]:
                    raise ExecutionValidationError("Terminal child summary contradicts its child run")
                continue
            if child_run["outcome"] != "accepted" or candidate_key(
                child_run["candidate"]
            ) != candidate_key(child["candidate_identity"]):
                raise ExecutionValidationError("Child summary does not match accepted child run")
    if batch["outcome"] == "accepted":
        if any(child["outcome"] != "accepted" for child in batch["children"]):
            raise ExecutionValidationError("Batch acceptance requires every child accepted")
        integration = batch["integration"]
        if integration["source_order"] != batch["source_order"]:
            raise ExecutionValidationError("Integrated merge order is not the declared source order")
        if candidate_key(integration["candidate_identity"]) != candidate_key(
            batch["acceptance"]["candidate_identity"]
        ):
            raise ExecutionValidationError("Batch acceptance candidate does not match integration")
        if root is not None:
            integrated_candidate = integration["candidate_identity"]
            for child in batch["children"]:
                child_candidate = child["candidate_identity"]
                if child_candidate["base_commit"] != integrated_candidate["base_commit"]:
                    raise ExecutionValidationError(
                        "Integrated candidate and child do not share the frozen base"
                    )
                ancestry = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(root),
                        "merge-base",
                        "--is-ancestor",
                        child_candidate["candidate_commit"],
                        integrated_candidate["candidate_commit"],
                    ],
                    check=False,
                )
                if ancestry.returncode != 0:
                    raise ExecutionValidationError(
                        "Integrated candidate does not contain every exact child commit"
                    )
            assignment_path = _resolve_artifact(
                root, batch["run_folder"], integration["judge_assignment_ref"]
            )
            result_path = _resolve_artifact(
                root, batch["run_folder"], integration["judge_result_ref"]
            )
            if file_digest(assignment_path) != integration["judge_assignment_digest"]:
                raise ExecutionValidationError("Integrated judge assignment digest mismatch")
            if file_digest(result_path) != integration["judge_result_digest"]:
                raise ExecutionValidationError("Integrated judge result digest mismatch")
            assignment = read_json(assignment_path)
            result = read_json(result_path)
            if (
                assignment.get("run_id") != batch["batch_run_id"]
                or assignment.get("run_folder") != batch["run_folder"]
            ):
                raise ExecutionValidationError(
                    "Integrated judge assignment belongs to another batch run"
                )
            validate_judge_exchange(assignment, result, repo_root=root)
            if not _authoritative_judge_is_recorded(
                batch,
                assignment,
                result,
                assignment_ref=integration["judge_assignment_ref"],
                assignment_digest=integration["judge_assignment_digest"],
                result_ref=integration["judge_result_ref"],
                result_digest=integration["judge_result_digest"],
            ):
                raise ExecutionValidationError("Integrated PASS is not the authoritative recorded judge exchange")
            payload = judge_verdict_payload(result)
            if result["status"] != "PASS" or payload is None:
                raise ExecutionValidationError("Integrated judge result is not PASS")
            if assignment["audit_type"] != "integrated_full" or assignment["strict_judge"]:
                raise ExecutionValidationError("Batch strict_judge must not alter integrated-audit semantics")
            if candidate_key(payload["candidate_identity"]) != candidate_key(
                integration["candidate_identity"]
            ):
                raise ExecutionValidationError("Integrated judge result targets another candidate")
            if (
                batch["acceptance"]["judge_result_ref"] != integration["judge_result_ref"]
                or batch["acceptance"]["judge_result_digest"]
                != integration["judge_result_digest"]
            ):
                raise ExecutionValidationError("Batch acceptance does not reference the integrated PASS")


def validate_document(document: dict[str, Any], *, repo_root: Path | None = None) -> str:
    kind = validate_schema(document)
    if kind == "worker_assignment":
        validate_worker_assignment(document, repo_root=repo_root)
    elif kind == "judge_assignment":
        validate_judge_assignment(document, repo_root=repo_root)
    elif kind == "candidate_identity" and repo_root is not None:
        validate_candidate_git(document, repo_root)
    elif kind == "execution_run":
        validate_execution_run(document, repo_root=repo_root)
    elif kind == "batch_run":
        validate_batch_run(document, repo_root=repo_root)
    return kind


@dataclass(frozen=True)
class WorkerRecovery:
    outcome: str
    candidate: dict[str, Any] | None
    retain_worktree: bool


def recover_worker_failure(
    repo_root: Path,
    worktree: Path,
    *,
    base_commit: str,
    expected_head: str,
    mode: str = "initial",
) -> WorkerRecovery:
    if mode not in {"initial", "repair"}:
        raise ExecutionValidationError("Worker recovery mode must be initial or repair")
    root = repository_root(repo_root)
    head = _git(worktree, "rev-parse", "HEAD")
    dirty = bool(_git(worktree, "status", "--porcelain"))
    if dirty:
        return WorkerRecovery("blocked_ambiguous", None, True)
    if head == expected_head:
        return WorkerRecovery("unchanged_redispatch", None, False)
    try:
        candidate = candidate_from_git(root, base_commit=base_commit, candidate_commit=head)
    except ExecutionValidationError:
        return WorkerRecovery("blocked_ambiguous", None, True)
    if mode == "initial":
        if candidate["parent_commit"] != expected_head:
            return WorkerRecovery("blocked_ambiguous", None, True)
    else:
        try:
            validate_linear_descendant_transition(
                root,
                previous_commit=expected_head,
                current_commit=head,
            )
        except ExecutionValidationError:
            return WorkerRecovery("blocked_ambiguous", None, True)
    return WorkerRecovery("recovered_candidate", candidate, False)


def judge_failure_action(previous_failures: int) -> str:
    if previous_failures == 0:
        return "reconstruct_resident_judge"
    if previous_failures == 1:
        return "terminate_run"
    raise ExecutionValidationError("Judge infrastructure failure count is already exhausted")
