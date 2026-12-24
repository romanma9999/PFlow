"""Lesson records and material events for worker invocations."""

from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from rflow_project import CONFIG, PATHS

from .candidates import repository_root
from .documents import DEFAULT_SCHEMA_STORE, ExecutionValidationError, canonical_json_bytes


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


class PainStoreWriteError(ExecutionValidationError):
    pass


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
        return ""
    return "Pain files created:\n" + "\n".join(normalized)


def resolve_pain_store_path(main_workspace: Path) -> Path | None:
    """Resolve the invoking workspace store once; callers keep it transient."""
    if not CONFIG.get("lessons", {}).get("recording", CONFIG["features"]["lessons_learned"]):
        return None
    workspace = Path(main_workspace).resolve()
    if repository_root(workspace) != workspace:
        raise ExecutionValidationError("Pain store must be resolved from the main workspace root")
    contract = workspace / ".agents/skills/_rflow_shared/pain_store_contract.md"
    if not contract.is_file():
        raise ExecutionValidationError("The canonical pain-store contract is unavailable")
    store = (workspace / PAIN_STORE_RELATIVE).resolve()
    if store != workspace / PAIN_STORE_RELATIVE:
        raise ExecutionValidationError("Canonical pain store escapes the main workspace")
    return store


def read_lesson(main_workspace: Path, name: str, *, role: str) -> str | None:
    """Owner-only retrieval of a named record. Never enumerate or follow links."""
    if role not in ("plan_orchestrator", "batch_orchestrator", "direct"):
        raise ExecutionValidationError("Only an execution owner may retrieve lessons")
    if not CONFIG.get("lessons", {}).get("retrieval", False):
        return None
    root = Path(main_workspace).resolve()
    store = root / PAIN_STORE_RELATIVE
    path = store / name
    if (repository_root(root) != root or Path(name).name != name or path.resolve() != path
            or not PAIN_EVENT_PATH.fullmatch(f"{PAIN_STORE_RELATIVE}/{name}") or not path.is_file()):
        raise ExecutionValidationError("Expected one existing local lesson record")
    return path.read_text(encoding="utf-8")


def pain_store_launch_context(
    role: str, pain_store_path: Path | None = None
) -> dict[str, str]:
    """Compatibility boundary. No role receives main-workspace access."""
    if role in JUDGE_PAIN_ROLES:
        if pain_store_path is not None:
            raise ExecutionValidationError("Judge dispatch must omit PAIN_STORE_PATH")
        return {}
    if role not in EXECUTOR_PAIN_ROLES:
        raise ExecutionValidationError(f"Unsupported pain-store launch role: {role}")
    return {}


def _validated_pain_store_path(pain_store_path: Path) -> Path:
    store = Path(pain_store_path)
    if not store.is_absolute():
        raise ExecutionValidationError("PAIN_STORE_PATH must be absolute out-of-band context")
    store = store.resolve()
    if store.parts[-len(Path(PAIN_STORE_RELATIVE).parts):] != Path(PAIN_STORE_RELATIVE).parts:
        raise ExecutionValidationError("PAIN_STORE_PATH is not the canonical rflow store")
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


def record_lesson(main_workspace: Path, **observation):
    """Owner-only optional side effect. Return a path event or a safe warning."""
    if not CONFIG.get("lessons", {}).get("recording", CONFIG["features"]["lessons_learned"]):
        return None
    try:
        store = resolve_pain_store_path(main_workspace)
        return create_pain_record(store, **observation)
    except Exception as exc:
        return {"warning": f"Lesson skipped ({type(exc).__name__})."}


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
) -> dict[str, Any] | None:
    """Create one final exclusive pain file and return its path-only event."""
    if not CONFIG.get("lessons", {}).get("recording", CONFIG["features"]["lessons_learned"]):
        return None
    if role in JUDGE_PAIN_ROLES:
        raise ExecutionValidationError("Judges cannot record lessons")
    store = _validated_pain_store_path(pain_store_path)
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
        created = False
        try:
            with target.open("x", encoding="utf-8", newline="\n") as handle:
                created = True
                handle.write(payload)
        except FileExistsError:
            continue
        except OSError as exc:
            try:
                if created:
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
