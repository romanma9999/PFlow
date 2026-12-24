from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any


SHARED_SCRIPTS = Path(__file__).resolve().parents[2] / "_rflow_shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    acceptance_authorized,
    candidate_from_git,
    canonical_json_bytes,
    document_digest,
    file_digest,
    read_json,
    recover_worker_failure,
    validate_batch_run,
    validate_candidate_git,
    validate_document,
    validate_execution_run,
    validate_judge_exchange,
    validate_worker_exchange,
)


class EvidenceError(ExecutionValidationError):
    pass


def materialize_immutable_artifact(
    run_folder: Path,
    relative_path: str,
    document: dict[str, Any],
) -> dict[str, str]:
    target = (run_folder / relative_path).resolve()
    try:
        target.relative_to(run_folder.resolve())
    except ValueError as exc:
        raise EvidenceError("Artifact target escapes the run folder") from exc
    top = Path(relative_path).parts[0] if Path(relative_path).parts else ""
    if top not in {"assignments", "results", "logs"}:
        raise EvidenceError("Artifact must be under assignments/, results/, or logs/")
    if target.exists():
        desired = document_digest(document)
        if file_digest(target) == desired:
            return {"path": target.as_posix(), "sha256": desired}
        raise EvidenceError("Immutable artifact path already contains different bytes")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.parent / f".{target.name}.{os.getpid()}.tmp"
    try:
        with temporary.open("xb") as handle:
            handle.write(canonical_json_bytes(document))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"path": target.as_posix(), "sha256": file_digest(target)}


def result_matches_active_dispatch(run: dict[str, Any], result: dict[str, Any]) -> bool:
    active = run.get("active_dispatch")
    if not isinstance(active, dict):
        return False
    role_kind = "worker_result" if active["role"] == "worker" else "judge_result"
    return (
        result.get("kind") == role_kind
        and result.get("dispatch_id") == active["dispatch_id"]
        and result.get("assignment_digest") == active["assignment_digest"]
    )


def validate_publication_preconditions(
    run: dict[str, Any],
    result: dict[str, Any],
    *,
    expected_parent: str,
    repo_root: Path,
) -> None:
    root = repo_root.resolve()
    validate_execution_run(run, repo_root=root)
    if not result_matches_active_dispatch(run, result):
        raise EvidenceError("Result does not match the active dispatch and assignment")
    active = run["active_dispatch"]
    if active["expected_parent"] != expected_parent:
        raise EvidenceError("Active dispatch parent does not match publication precondition")
    if result.get("expected_parent", expected_parent) != expected_parent:
        raise EvidenceError("Result parent does not match publication precondition")
    assignment_ref = Path(active["assignment_ref"])
    assignment_path = assignment_ref if assignment_ref.is_absolute() else root / assignment_ref
    assignment_path = assignment_path.resolve()
    run_root = (root / run["run_folder"]).resolve()
    try:
        assignment_path.relative_to(run_root)
    except ValueError as exc:
        raise EvidenceError("Active assignment reference escapes the run folder") from exc
    assignment = read_json(assignment_path)
    if assignment.get("assignment_digest") != active["assignment_digest"]:
        raise EvidenceError("Active assignment content digest does not match run.json")
    if assignment.get("strict_judge") != run.get("strict_judge", False):
        raise EvidenceError("Active assignment strict_judge differs from run state")
    role_id_key = "worker_id" if active["role"] == "worker" else "judge_id"
    if (
        assignment.get(role_id_key) != active.get("logical_role_id")
        or assignment.get("role_instance_id") != active.get("role_instance_id")
    ):
        raise EvidenceError("Active assignment resident identity differs from run state")
    if active["role"] == "judge" and assignment.get("audit_type") != active.get("audit_type"):
        raise EvidenceError("Active judge audit type differs from run state")
    artifact_digest = file_digest(assignment_path)
    if not any(
        item.get("kind") == "assignment"
        and item.get("path") == active["assignment_ref"]
        and item.get("sha256") == artifact_digest
        for item in run["artifact_refs"]
    ):
        raise EvidenceError("Active assignment artifact is not durably recorded")
    if active["role"] == "worker":
        validate_worker_exchange(
            assignment,
            result,
            repo_root=root,
            base_commit=run["base_commit"],
            require_worktree=result.get("status") == "completed",
        )
    else:
        validate_judge_exchange(
            assignment,
            result,
            repo_root=root,
            require_checkout=True,
        )


def _success(payload: dict[str, Any]) -> int:
    print(json.dumps({"ok": True, **payload}, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate current execution evidence")
    parser.add_argument(
        "mode",
        choices=[
            "document",
            "worker-exchange",
            "judge-exchange",
            "acceptance",
            "candidate-git",
            "worker-recovery",
        ],
    )
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--base-commit")
    parser.add_argument("--expected-head")
    parser.add_argument("--worker-mode", choices=["initial", "repair"], default="initial")
    args = parser.parse_args(argv)
    try:
        root = Path(args.repo_root).resolve()
        if args.mode == "document":
            if len(args.paths) != 1:
                raise EvidenceError("document mode requires one path")
            document = read_json(Path(args.paths[0]))
            kind = validate_document(document, repo_root=root)
            return _success({"kind": kind})
        if args.mode == "worker-exchange":
            if len(args.paths) != 2:
                raise EvidenceError("worker-exchange requires assignment and result")
            validate_worker_exchange(
                read_json(Path(args.paths[0])),
                read_json(Path(args.paths[1])),
                repo_root=root,
                base_commit=args.base_commit,
                require_worktree=True,
            )
            return _success({"exchange": "worker"})
        if args.mode == "judge-exchange":
            if len(args.paths) != 2:
                raise EvidenceError("judge-exchange requires assignment and result")
            validate_judge_exchange(
                read_json(Path(args.paths[0])),
                read_json(Path(args.paths[1])),
                repo_root=root,
                require_checkout=True,
            )
            return _success({"exchange": "judge"})
        if args.mode == "acceptance":
            if len(args.paths) != 1:
                raise EvidenceError("acceptance requires run.json")
            run = read_json(Path(args.paths[0]))
            validate_execution_run(run, repo_root=root)
            if run.get("state_version") != 3 or not acceptance_authorized(run, root):
                raise EvidenceError("Run acceptance is not authorized")
            return _success({"acceptance": "authorized"})
        if args.mode == "candidate-git":
            if len(args.paths) != 1:
                raise EvidenceError("candidate-git requires candidate identity")
            validate_candidate_git(read_json(Path(args.paths[0])), root)
            return _success({"candidate": "correlated"})
        if len(args.paths) != 1 or not args.base_commit or not args.expected_head:
            raise EvidenceError("worker-recovery requires worktree, --base-commit, and --expected-head")
        recovery = recover_worker_failure(
            root,
            Path(args.paths[0]),
            base_commit=args.base_commit,
            expected_head=args.expected_head,
            mode=args.worker_mode,
        )
        return _success(
            {
                "recovery": recovery.outcome,
                "retain_worktree": recovery.retain_worktree,
                "candidate": recovery.candidate,
            }
        )
    except ExecutionValidationError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
