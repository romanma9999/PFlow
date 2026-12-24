from __future__ import annotations

import hashlib
import os
import json
import subprocess
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from filelock import FileLock, Timeout as FileLockTimeout

from benchlib import PATHS, BenchError, REPO_ROOT, utc_now


DIARY_ROOT = REPO_ROOT / PATHS["lessons"]
DIARY_LOCK_ROOT = REPO_ROOT / PATHS["runtime"] / "tmp/rbench-diary-locks"
POSTMORTEM_HEADINGS = (
    "Design weaknesses and escaped checks",
    "Attempts and measured effectiveness",
    "Systemic patterns",
    "Recommendations",
    "Tradeoffs and residual risks",
    "External isolation, service, and capacity blockers",
)


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _metadata(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": _sha256_bytes(raw)}


def diary_relative_path(run_id: str) -> str:
    return f"{PATHS['lessons']}/{run_id}-rbench-diary.md"


def _diary_path(run_id: str) -> Path:
    path = (DIARY_ROOT / f"{run_id}-rbench-diary.md").resolve()
    try:
        path.relative_to(DIARY_ROOT.resolve())
    except ValueError as exc:
        raise BenchError("rbench diary path escapes the canonical store") from exc
    if path.parent != DIARY_ROOT.resolve():
        raise BenchError("rbench diaries must be direct files in _rflow_env")
    return path


@contextmanager
def _locked(run_id: str, timeout_seconds: float = 5.0) -> Iterator[None]:
    if DIARY_ROOT.resolve() != DIARY_ROOT:
        raise BenchError("Unsafe diary root")
    DIARY_ROOT.mkdir(parents=True, exist_ok=True)
    DIARY_LOCK_ROOT.mkdir(parents=True, exist_ok=True)
    lock = FileLock(str(DIARY_LOCK_ROOT / f"{run_id}.lock"), timeout=timeout_seconds)
    try:
        with lock:
            yield
    except FileLockTimeout as exc:
        raise BenchError("timed out acquiring the rbench diary lock") from exc


def _atomic_replace(path: Path, text: str) -> None:
    temporary = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def create_diary(run_id: str, mode: str) -> dict[str, Any]:
    path = _diary_path(run_id)
    with _locked(run_id):
        if path.exists():
            raise BenchError(f"rbench diary already exists for new run: {path}")
        text = (
            "# Rbench Run Diary\n\n"
            f"- Run ID: `{run_id}`\n"
            f"- Mode: `{mode}`\n"
            "- Artifact class: benchmark diary (not a pain record)\n\n"
            f"## {utc_now()} — run-created\n\n"
            "- Previous diary SHA-256: `none`\n"
            f"- Run identity: `{run_id}`\n"
            "- Benchmark level/repetition/phase/action: run initialization; no action dispatched\n"
            "- Source and candidate identity: pending frozen controller state\n"
            "- Envelope: timing has not started; concurrency has not been scheduled\n"
            "- Observed behavior and evidence: canonical diary created before measured work\n"
            "- Expected behavior: one durable diary per controller run\n"
            "- Root-cause assessment: not applicable\n"
            "- Decision and rationale: fail closed if diary publication or validation fails\n"
            "- Repair or configuration change: none\n"
            "- Validation outcome: create-new publication succeeded\n"
            "- Timing/retry/eligibility/qualification: not started; 0 retries; not yet eligible\n"
            "- Controller artifacts and digests: run state pending\n"
            "- Open risks and next gate: freeze identities, complete runtime preflight, then dispatch\n"
        )
        _atomic_replace(path, text)
    meta = _metadata(path)
    return {
        "path": diary_relative_path(run_id),
        "entries": 1,
        "finalized": False,
        "postmortem": False,
        **meta,
    }


def append_event(
    state: dict[str, Any],
    event_type: str,
    *,
    task: dict[str, Any] | None = None,
    action: dict[str, Any] | None = None,
    observed: str,
    expected: str,
    root_cause: str = "not applicable",
    decision: str = "continue through the next controller-owned gate",
    change: str = "none",
    validation: str = "pending",
    timing: str = "not available",
    artifacts: str = "none",
    risks: str = "none",
) -> dict[str, Any]:
    run_id = state["run_id"]
    path = _diary_path(run_id)
    with _locked(run_id):
        if not path.is_file():
            raise BenchError("rbench diary is missing")
        previous = path.read_bytes()
        previous_sha = _sha256_bytes(previous)
        task_label = "run-level"
        source = "controller state"
        qualification = "pending"
        if task is not None:
            task_label = (
                f"{task.get('level')}/r{task.get('repetition')}; "
                f"phase `{task.get('phase')}`; task `{task.get('task_key')}`"
            )
            source = f"base `{task.get('base_commit', 'pending')}`"
            candidate = task.get("accepted_candidate")
            if isinstance(candidate, dict):
                source += (
                    f"; candidate commit `{candidate.get('candidate_commit', 'pending')}`; "
                    f"tree `{candidate.get('candidate_tree', 'pending')}`"
                )
            qualification = "terminal" if task.get("phase") == "complete" else "pending"
        action_label = "none"
        envelope = "no active role envelope"
        if action is not None:
            action_label = str(action.get("action_sha256", "none"))
            envelope = (
                f"model `{action.get('model', 'controller')}`; effort `{action.get('effort', 'n/a')}`; "
                f"role `{action.get('role', action.get('action', 'controller'))}`; "
                f"route `{task.get('selected_route') if task else None}`; "
                f"timeout `{action.get('timeout_seconds', 'n/a')}`; "
                f"requested/planned concurrency `{action.get('requested_max_concurrency', 'n/a')}`/"
                f"`{action.get('max_concurrency', 'n/a')}`"
            )
        entry = (
            f"\n## {utc_now()} — {event_type}\n\n"
            f"- Previous diary SHA-256: `{previous_sha}`\n"
            f"- Run identity: `{run_id}`\n"
            f"- Benchmark level/repetition/phase/action: {task_label}; action `{action_label}`\n"
            f"- Source and candidate identity: {source}\n"
            f"- Envelope: {envelope}\n"
            f"- Observed behavior and evidence: {observed}\n"
            f"- Expected behavior: {expected}\n"
            f"- Root-cause assessment: {root_cause}\n"
            f"- Decision and rationale: {decision}\n"
            f"- Repair or configuration change: {change}\n"
            f"- Validation outcome: {validation}\n"
            f"- Timing/retry/eligibility/qualification: {timing}; qualification `{qualification}`\n"
            f"- Controller artifacts and digests: {artifacts}\n"
            f"- Open risks and next gate: {risks}\n"
        )
        _atomic_replace(path, previous.decode("utf-8") + entry)
    meta = _metadata(path)
    state["diary"].update(meta)
    state["diary"]["entries"] = int(state["diary"].get("entries", 0)) + 1
    return meta


def _cross_check_manifest(run_root: Path, state: dict[str, Any]) -> list[tuple[str, str]]:
    paths: set[Path] = set()
    for folder in ("actions", "receipts"):
        root = run_root / folder
        if root.is_dir():
            paths.update(path for path in root.glob("*.json") if path.is_file())
    for task in state["tasks"]:
        repository_ref = task.get("repository")
        if isinstance(repository_ref, str):
            public_root = (REPO_ROOT / repository_ref / ".rbench").resolve()
            if public_root.is_dir():
                paths.update(
                    path for path in public_root.glob("dispatch-assignment-*.json")
                    if path.is_file()
                )
        for key in ("planning_evidence", "execution_evidence", "result"):
            reference = task.get(key)
            if isinstance(reference, str):
                paths.add((REPO_ROOT / reference).resolve())
        result_ref = task.get("result")
        if isinstance(result_ref, str):
            result_path = (REPO_ROOT / result_ref).resolve()
            if result_path.is_file():
                result = json.loads(result_path.read_text(encoding="utf-8"))
                artifacts = result.get("artifacts", {})
                for key in ("grading", "telemetry"):
                    reference = artifacts.get(key)
                    if isinstance(reference, str):
                        paths.add((REPO_ROOT / reference).resolve())
                for reference in artifacts.get("logs", []):
                    paths.add((REPO_ROOT / reference).resolve())
    report_ref = state.get("search", {}).get("report")
    if isinstance(report_ref, str):
        paths.add((REPO_ROOT / report_ref).resolve())
    manifest: list[tuple[str, str]] = []
    for path in sorted(paths):
        if not path.is_file():
            raise BenchError(f"diary cross-check artifact is missing: {path}")
        try:
            relative = path.relative_to(REPO_ROOT.resolve()).as_posix()
        except ValueError as exc:
            raise BenchError("diary cross-check artifact escapes the repository") from exc
        manifest.append((relative, _sha256_bytes(path.read_bytes())))
    return manifest


def finalize_diary(run_root: Path, state: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    if state["diary"].get("finalized"):
        return validate_diary(run_root, state, terminal=True)
    result_digests = [
        task.get("result_sha256") or "missing"
        for task in state["tasks"]
        if task.get("phase") == "complete"
    ]
    cross_checks = _cross_check_manifest(run_root, state)
    cross_check_text = "\n".join(
        f"- `{path}` SHA-256 `{digest}`" for path, digest in cross_checks
    )
    postmortem = "\n".join(
        [
            "\n### Post-mortem",
            "",
            "#### Design weaknesses and escaped checks",
            "Controller lifecycle events are summarized from durable state; any missing evidence remains a validation failure rather than being inferred from prose.",
            "",
            "#### Attempts and measured effectiveness",
            f"The run produced {len(result_digests)} terminal result digest(s); controller report status is `{report['status']}`.",
            "",
            "#### Systemic patterns",
            "Capacity, infrastructure, semantic repair, receipt, deadline, and qualification signals remain separate so retries do not hide candidate failures.",
            "",
            "#### Recommendations",
            "Preserve public-contract coverage, trusted receipt monitoring, runtime preflight, and reditjson-owned publication in future benchmark changes.",
            "",
            "#### Tradeoffs and residual risks",
            "Platform capacity and isolation attestations may remain unavailable; results must retain their honest qualification when those capabilities are absent.",
            "",
            "#### External isolation, service, and capacity blockers",
            f"Reference isolation capability: `{state['environment']['reference_isolation']['capability']}`; available agent capacity: `{state['environment'].get('agent_capacity')}`.",
            "",
            "#### Controller artifact cross-check manifest",
            cross_check_text or "- No controller artifacts were produced.",
        ]
    )
    append_event(
        state,
        "terminal-report-and-postmortem",
        observed=f"report `{state['search']['report']}` reached `{report['status']}`; result digests `{','.join(result_digests)}`{postmortem}",
        expected="terminal report and validated post-mortem cover the complete controller run",
        validation="terminal diary cross-check pending",
        artifacts=f"report SHA-256 `{report['report_sha256']}`; results `{','.join(result_digests)}`",
        risks="no further controller action; preserve artifacts",
    )
    state["diary"]["finalized"] = True
    state["diary"]["postmortem"] = True
    return validate_diary(run_root, state, terminal=True)


def validate_diary(run_root: Path, state: dict[str, Any], *, terminal: bool = False) -> dict[str, Any]:
    run_id = state["run_id"]
    expected_relative = diary_relative_path(run_id)
    diary = state.get("diary")
    if not isinstance(diary, dict) or diary.get("path") != expected_relative:
        raise BenchError("controller state does not reference the canonical rbench diary")
    path = _diary_path(run_id)
    if not path.is_file() or path.stat().st_size == 0:
        raise BenchError("rbench diary is missing or empty")
    text = path.read_text(encoding="utf-8")
    if not text.startswith("# Rbench Run Diary\n") or f"`{run_id}`" not in text:
        raise BenchError("rbench diary identity is invalid")
    ignored = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "check-ignore", "--quiet", "--", expected_relative],
        check=False,
    )
    if ignored.returncode != 0:
        raise BenchError("rbench diary is not ignored by repository policy")
    entry_count = text.count("\n## ")
    if entry_count != diary.get("entries"):
        raise BenchError("rbench diary entry count does not match controller state")
    if terminal:
        if not diary.get("finalized") or not diary.get("postmortem"):
            raise BenchError("terminal rbench diary is not finalized")
        for heading in POSTMORTEM_HEADINGS:
            if f"#### {heading}" not in text:
                raise BenchError(f"terminal rbench diary lacks post-mortem section: {heading}")
        for task in state["tasks"]:
            if task.get("result_sha256") and task["result_sha256"] not in text:
                raise BenchError("terminal rbench diary lacks a result digest")
        report_path = state.get("search", {}).get("report")
        if report_path:
            report = (REPO_ROOT / report_path).resolve()
            if not report.is_file():
                raise BenchError("terminal rbench report referenced by the diary is missing")
        for relative, digest in _cross_check_manifest(run_root, state):
            if f"`{relative}` SHA-256 `{digest}`" not in text:
                raise BenchError(f"terminal rbench diary lacks artifact cross-check: {relative}")
    meta = _metadata(path)
    diary.update(meta)
    return {"path": expected_relative, **meta, "validated": True, "terminal": terminal}
