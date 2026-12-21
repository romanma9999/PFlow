from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
from typing import Any

from pflow_runtime.candidates import _git
from pflow_runtime.evidence import validate_evidence_outputs
from execution_runtime import (
    ExecutionValidationError,
    candidate_from_git,
    check_evidence_reuse_reason,
    file_digest,
    procedure_digest,
    read_json,
    validate_schema,
)


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def environment_fingerprint(tags: list[str]) -> str:
    return canonical_digest(
        {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "executable": str(Path(sys.executable).resolve()),
            "tags": sorted(tags),
        }
    )


def artifact(root: Path, path: Path) -> dict[str, Any]:
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise ExecutionValidationError(f"Evidence artifact escapes the repository: {path}") from exc
    if not resolved.is_file():
        raise ExecutionValidationError(f"Evidence artifact is missing: {path}")
    return {
        "path": relative,
        "sha256": file_digest(resolved),
        "size_bytes": resolved.stat().st_size,
    }


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    # A same-filesystem hard link publishes the complete file without replacing a winner.
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / "receipt.json"
        temporary.write_text(
            json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        os.link(temporary, path)


def verify_checkout(repo: Path, commit: str, tree: str) -> None:
    if _git(repo, "rev-parse", "HEAD", "HEAD^{tree}").splitlines() != [commit, tree]:
        raise ExecutionValidationError("Check checkout HEAD or tree is not the assigned exact candidate")
    if _git(repo, "status", "--porcelain", "--untracked-files=no"):
        raise ExecutionValidationError("Check checkout has tracked changes")


def run(args: argparse.Namespace) -> int:
    repo = args.repo_root.resolve()
    run_root = (repo / args.run_folder).resolve()
    output = repo / args.output
    stdout_path = output.with_suffix(".stdout.txt")
    stderr_path = output.with_suffix(".stderr.txt")
    artifacts = [repo / name for name in args.produced_artifact]
    paths = [output, stdout_path, stderr_path, *artifacts]
    if not run_root.is_relative_to(repo) or any(not p.resolve().is_relative_to(run_root) for p in paths):
        raise ExecutionValidationError("Check evidence outputs must stay inside the repository run folder")
    if len({p.resolve() for p in paths}) != len(paths):
        raise ExecutionValidationError("Check evidence outputs must use distinct paths")

    candidate = candidate_from_git(
        repo,
        base_commit=args.base_commit,
        candidate_commit=args.candidate_commit,
    )
    verify_checkout(repo, args.candidate_commit, candidate["candidate_tree"])

    fingerprint = environment_fingerprint(args.environment)
    expected_procedure_digest = procedure_digest(args.procedure)
    command_digest = canonical_digest(args.command)
    request = {
        "run_id": args.run_id,
        "check_id": args.check_id,
        "stage": args.stage,
        "lifecycle": args.lifecycle,
        "executed_argv": args.command,
    }
    if args.reuse_from:
        existing_path = (repo / args.reuse_from).resolve()
        if not existing_path.is_relative_to(run_root):
            raise ExecutionValidationError("Reuse requires a receipt inside the run folder")
        try:
            existing = read_json(existing_path)
            reason = check_evidence_reuse_reason(
                existing,
                candidate=candidate,
                expected_procedure_digest=expected_procedure_digest,
                expected_command_digest=command_digest,
                environment_fingerprint=fingerprint,
            )
            if reason is None:
                requested_paths = {p.resolve().relative_to(repo).as_posix() for p in artifacts}
                recorded_paths = {a["path"] for a in existing["produced_artifacts"]}
                if args.nondeterministic:
                    reason = "nondeterministic"
                elif requested_paths != recorded_paths or any(existing[k] != v for k, v in request.items()):
                    reason = "stale_procedure"
                else:
                    validate_evidence_outputs(repo, args.run_folder, existing)
        except (OSError, ExecutionValidationError):
            reason = "corrupt"
        if reason is None:
            print(f"REUSED {args.reuse_from} sha256={file_digest(existing_path)}")
            return 0
        print(f"RERUN_REQUIRED reason={reason}")

    for path in paths:
        if path.exists() or path.is_symlink():
            raise ExecutionValidationError(f"Evidence already exists at {path}. Choose fresh output paths.")
    output.parent.mkdir(parents=True, exist_ok=True)
    started = timestamp()
    started_clock = time.perf_counter_ns()
    completed = subprocess.run(
        args.command,
        cwd=repo,
        capture_output=True,
        text=False,
        check=False,
        shell=False,
    )
    ended = timestamp()
    duration_ms = (time.perf_counter_ns() - started_clock) / 1_000_000
    verify_checkout(repo, args.candidate_commit, candidate["candidate_tree"])
    for path, data in ((stdout_path, completed.stdout), (stderr_path, completed.stderr)):
        with path.open("xb") as stream:
            stream.write(data)

    produced = [artifact(repo, path) for path in artifacts]
    evidence = {
        "kind": "check_evidence",
        **request,
        "candidate_identity": candidate,
        "procedure_digest": expected_procedure_digest,
        "executed_command_digest": command_digest,
        "environment_fingerprint": fingerprint,
        "started_at": started,
        "ended_at": ended,
        "duration_ms": duration_ms,
        "exit_status": completed.returncode,
        "status": "passed" if completed.returncode == 0 else "failed",
        "stdout": artifact(repo, stdout_path),
        "stderr": artifact(repo, stderr_path),
        "produced_artifacts": produced,
        "deterministic": not args.nondeterministic,
        "reuse_eligible": (
            not args.nondeterministic
            and args.stage == "candidate"
            and completed.returncode == 0
        ),
    }
    validate_schema(evidence, "check_evidence")
    atomic_json(output, evidence)
    print(f"WROTE {args.output} sha256={file_digest(output)} status={evidence['status']}")
    return 0 if completed.returncode == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run one exact-candidate check and write immutable evidence.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--run-folder", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--check-id", required=True)
    parser.add_argument("--base-commit", required=True)
    parser.add_argument("--candidate-commit", required=True)
    parser.add_argument("--procedure", required=True)
    parser.add_argument("--stage", choices=("fast", "candidate", "ci"), required=True)
    parser.add_argument("--lifecycle", choices=("retained", "run_scoped", "none"), required=True)
    parser.add_argument("--environment", action="append", default=[])
    parser.add_argument("--produced-artifact", action="append", default=[])
    parser.add_argument("--reuse-from")
    parser.add_argument("--nondeterministic", action="store_true")
    parser.add_argument("--output", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    if not args.command:
        print("ERROR: command is required after --", file=sys.stderr)
        return 2
    try:
        return run(args)
    except (OSError, subprocess.SubprocessError, ExecutionValidationError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
