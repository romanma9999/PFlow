from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SHARED_SCRIPTS = Path(__file__).resolve().parents[2] / "_pflow_shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    effective_strict_judge,
    effective_worker_runtime,
    parse_timestamp,
    read_json,
    repository_root,
    validate_batch_run,
    validate_execution_run,
)


class StateSemanticsError(RuntimeError):
    pass


def _resolve_state_path(raw: str, repo_root: Path) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root / path
    resolved = path.resolve()
    try:
        resolved.relative_to(repo_root)
    except ValueError as exc:
        raise StateSemanticsError("State path escapes the repository") from exc
    if not resolved.is_file():
        raise StateSemanticsError(f"State file does not exist: {raw}")
    return resolved


def validate_state_document(document: dict[str, Any], *, repo_root: Path | None = None) -> str:
    kind = document.get("kind")
    if kind == "execution_run":
        validate_execution_run(document, repo_root=repo_root)
    elif kind == "batch_run":
        validate_batch_run(document, repo_root=repo_root)
    else:
        raise StateSemanticsError("State kind must be execution_run or batch_run")
    return str(kind)


def _candidate_projection(candidate: Any) -> Any:
    if not isinstance(candidate, dict):
        return None
    return {
        key: candidate[key]
        for key in (
            "repository_id",
            "base_commit",
            "parent_commit",
            "candidate_commit",
            "candidate_tree",
        )
    }


def summarize_state(document: dict[str, Any]) -> dict[str, Any]:
    if document["kind"] == "execution_run":
        active = document["active_dispatch"]
        lifecycle = document.get("lifecycle")
        return {
            "kind": "execution_run_summary",
            "run_id": document["run_id"],
            "execution_kind": document["execution_kind"],
            "phase": document["phase"],
            "outcome": document["outcome"],
            "cleanup": document["cleanup"],
            "candidate_attempt": document["candidate_attempt"],
            "retry_accounting": document["retry_accounting"],
            "strict_judge": effective_strict_judge(document),
            "worker_runtime": effective_worker_runtime(document),
            "candidate": _candidate_projection(document["candidate"]),
            "active_role": active["role"] if isinstance(active, dict) else None,
            "active_dispatch_id": active["dispatch_id"] if isinstance(active, dict) else None,
            "implementation_dirty": document["implementation"]["dirty"],
            "judge_active": document["judge"]["active"],
            "judge_infrastructure_failures": document["judge"]["infrastructure_failures"],
            "resident_roles": (
                {
                    "worker": lifecycle["resident_worker"],
                    "judge": lifecycle["resident_judge"],
                }
                if isinstance(lifecycle, dict)
                else None
            ),
            "audit": lifecycle["verdict"] if isinstance(lifecycle, dict) else None,
            "timing_ms": lifecycle["timing_ms"] if isinstance(lifecycle, dict) else None,
            "blocker": document["blocker"],
        }
    return {
        "kind": "batch_run_summary",
        "batch_run_id": document["batch_run_id"],
        "phase": document["phase"],
        "outcome": document["outcome"],
        "cleanup": document["cleanup"],
        "concurrency": document["concurrency"],
        "retry_accounting": document["retry_accounting"],
        "strict_judge": effective_strict_judge(document),
        "children": [
            {
                "child_id": child["child_id"],
                "outcome": child["outcome"],
                "cleanup": child["cleanup"],
                "candidate": _candidate_projection(child["candidate_identity"]),
                "strict_judge": effective_strict_judge(child),
            }
            for child in document["children"]
        ],
        "integrated_judge_result_ref": (
            document["integration"]["judge_result_ref"]
            if isinstance(document["integration"], dict)
            else None
        ),
        "blocker": document["blocker"],
    }


def resume_point_state(
    document: dict[str, Any], *, now: datetime | None = None
) -> dict[str, Any]:
    if document["phase"] == "terminal":
        action = "finish_cleanup" if document["cleanup"] in {"pending", "in_progress"} else "none"
        owner = "orchestrator" if action != "none" else None
    elif document["kind"] == "batch_run":
        if document["phase"] == "judging":
            action = (
                "ingest_integrated_judge_result"
                if isinstance(document["active_dispatch"], dict)
                else "dispatch_fresh_integrated_judge"
            )
            owner = "batch_orchestrator"
        else:
            action, owner = "schedule_or_ingest_children", "batch_orchestrator"
    else:
        active = document["active_dispatch"]
        if isinstance(active, dict):
            action = f"ingest_{active['role']}_result"
        else:
            lifecycle = document.get("lifecycle")
            deadline = lifecycle.get("deadline_at") if isinstance(lifecycle, dict) else None
            current_time = now or datetime.now(timezone.utc)
            if deadline is not None and current_time >= parse_timestamp(deadline):
                action = "publish_deadline_termination"
            else:
                verdict = lifecycle.get("verdict") if isinstance(lifecycle, dict) else None
                decision = verdict.get("decision") if isinstance(verdict, dict) else None
                if decision == "ACCEPT":
                    action = "publish_candidate_acceptance"
                elif decision == "TERMINAL_FAIL":
                    action = "publish_terminal_failure"
                elif decision == "REPAIR_REQUIRED":
                    action = "reactivate_resident_worker_for_repair"
                elif decision == "FULL_AUDIT_REQUIRED":
                    action = (
                        "replace_with_fresh_required_full_judge"
                        if effective_strict_judge(document)
                        else "reactivate_resident_judge_for_required_full"
                    )
                elif document["phase"] == "judging":
                    action = "reactivate_resident_judge"
                else:
                    action = "reactivate_resident_worker"
        owner = "plan_orchestrator"
    return {
        "kind": "resume_point",
        "state_kind": document["kind"],
        "phase": document["phase"],
        "outcome": document["outcome"],
        "cleanup": document["cleanup"],
        "owner": owner,
        "action": action,
    }


def _projection_envelope(path: Path, document: dict[str, Any], projection: dict[str, Any]) -> dict[str, Any]:
    return {
        "state": {
            "path": path.as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "kind": document["kind"],
        },
        "projection": projection,
    }


def main(argv: Any = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only current execution-state projection")
    parser.add_argument("command", choices=["validate", "summarize", "resume-point"])
    parser.add_argument("state")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        root = repository_root(Path(args.repo_root))
        path = _resolve_state_path(args.state, root)
        document = read_json(path)
        kind = validate_state_document(document, repo_root=root)
        if args.command == "validate":
            projection = {"ok": True, "kind": kind}
        elif args.command == "summarize":
            projection = summarize_state(document)
        else:
            projection = resume_point_state(document)
        envelope = _projection_envelope(path, document, projection)
    except (ExecutionValidationError, StateSemanticsError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}) if args.json else f"ERROR: {exc}")
        return 2
    print(json.dumps(envelope, sort_keys=True) if args.json else json.dumps(projection, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
