from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterable


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_rflow_shared/scripts"))
from rflow_project import PATHS, WORKTREES


class WorktreeLifecycleError(RuntimeError):
    pass


def short_run_key(full_run_id: str) -> str:
    if not full_run_id:
        raise WorktreeLifecycleError("Full run ID must be non-empty")
    return hashlib.sha256(full_run_id.encode("utf-8")).hexdigest()[:16]


def central_root(full_run_id: str) -> str:
    return f"{WORKTREES}/{short_run_key(full_run_id)}"


def worktree_layout(full_run_id: str) -> dict[str, str]:
    root = central_root(full_run_id)
    return {
        "root": root,
        "implementation": f"{root}/impl",
        "judge": f"{root}/judge",
        "integration": f"{root}/int",
        "inbox": f"{root}/inbox",
    }


_DIGEST_RE = re.compile(r"[0-9a-f]{64}")
_SEGMENT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def validate_relative_transport_path(value: str, *, allow_dot: bool = False) -> str:
    if not isinstance(value, str) or not value:
        raise WorktreeLifecycleError("Transport path must be non-empty")
    if value == ".":
        if allow_dot:
            return value
        raise WorktreeLifecycleError("Assignment path cannot be the workspace root")
    windows = PureWindowsPath(value)
    if (
        "\\" in value
        or value.startswith("/")
        or windows.drive
        or windows.root
        or PurePosixPath(value).is_absolute()
    ):
        raise WorktreeLifecycleError("Transport paths must be normalized relative paths")
    path = PurePosixPath(value)
    if path.as_posix() != value or any(part in {"", ".", ".."} for part in path.parts):
        raise WorktreeLifecycleError("Transport paths must be normalized and parent-traversal-free")
    return value


def _validate_segment(value: str, label: str) -> str:
    if not isinstance(value, str) or not _SEGMENT_RE.fullmatch(value) or value in {".", ".."}:
        raise WorktreeLifecycleError(f"{label} must be one normalized path segment")
    return value


def _file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class RoleAssignmentTransport:
    workspace_path: str
    assignment_path: str
    assignment_sha256: str
    inbox_path: str
    reused: bool

    def carrier_coordinates(self) -> dict[str, str]:
        return {
            "workspace_path": self.workspace_path,
            "assignment_path": self.assignment_path,
            "assignment_sha256": self.assignment_sha256,
        }


def role_workspace_path(shared_workspace_root: Path, repository_root: Path) -> str:
    shared = shared_workspace_root.resolve()
    repository = repository_root.resolve()
    try:
        relative = repository.relative_to(shared)
    except ValueError as exc:
        raise WorktreeLifecycleError(
            "Assigned repository must be beneath the shared Codex workspace root"
        ) from exc
    value = relative.as_posix() if relative.parts else "."
    return validate_relative_transport_path(value, allow_dot=True)


def _inbox_directory(repository_root: Path, full_run_id: str, dispatch_id: str) -> Path:
    _validate_segment(full_run_id, "Full run ID")
    _validate_segment(dispatch_id, "Dispatch ID")
    repository = repository_root.resolve()
    inbox_relative = Path(worktree_layout(full_run_id)["inbox"])
    inbox_root = repository / inbox_relative
    current = repository
    for part in inbox_relative.parts:
        current /= part
        if current.is_symlink():
            raise WorktreeLifecycleError("Dispatch inbox ancestry must not contain symbolic links")
    target = inbox_root / dispatch_id
    if target.parent != inbox_root:
        raise WorktreeLifecycleError("Dispatch inbox escaped its bounded runtime root")
    return target


def _remove_exact_inbox(inbox: Path) -> None:
    if inbox.is_symlink():
        inbox.unlink()
    elif inbox.exists():
        shutil.rmtree(inbox)


def cleanup_role_inbox(repository_root: Path, *, full_run_id: str, dispatch_id: str) -> None:
    inbox = _inbox_directory(repository_root, full_run_id, dispatch_id)
    _remove_exact_inbox(inbox)


def stage_role_assignment(
    shared_workspace_root: Path,
    repository_root: Path,
    *,
    full_run_id: str,
    dispatch_id: str,
    authoritative_assignment_path: Path,
    expected_sha256: str,
) -> RoleAssignmentTransport:
    repository = repository_root.resolve()
    workspace_path = role_workspace_path(shared_workspace_root, repository)
    _validate_segment(full_run_id, "Full run ID")
    _validate_segment(dispatch_id, "Dispatch ID")
    if not isinstance(expected_sha256, str) or not _DIGEST_RE.fullmatch(expected_sha256):
        raise WorktreeLifecycleError("Assignment SHA-256 must be 64 lowercase hexadecimal characters")

    source = authoritative_assignment_path
    if not source.is_absolute():
        source = repository / source
    if source.is_symlink():
        raise WorktreeLifecycleError("Authoritative assignment must not be a symbolic link")
    source = source.resolve()
    try:
        source_relative = source.relative_to(repository).as_posix()
    except ValueError as exc:
        raise WorktreeLifecycleError("Authoritative assignment must be inside the assigned repository") from exc
    validate_relative_transport_path(source_relative)
    prefix = PATHS["prompts"] + "/"
    parts = source_relative.removeprefix(prefix).split("/")
    if not source_relative.startswith(prefix) or len(parts) != 5 or parts[1:] != [
        "runs", full_run_id, "assignments", f"{dispatch_id}.json"
    ]:
        raise WorktreeLifecycleError(
            "Authoritative assignment must use prompts/<group>/runs/<run-id>/assignments/<dispatch-id>.json"
        )
    if not source.is_file() or source.is_symlink():
        raise WorktreeLifecycleError("Authoritative assignment is missing, unreadable, or not a regular file")

    try:
        authoritative_bytes = source.read_bytes()
    except OSError as exc:
        raise WorktreeLifecycleError("Authoritative assignment is unreadable") from exc
    authoritative_digest = hashlib.sha256(authoritative_bytes).hexdigest()
    if authoritative_digest != expected_sha256:
        raise WorktreeLifecycleError("Authoritative assignment digest does not match the active dispatch")

    inbox = _inbox_directory(repository, full_run_id, dispatch_id)
    target = inbox / "assignment.json"
    assignment_path = target.relative_to(repository).as_posix()
    validate_relative_transport_path(assignment_path)

    if inbox.exists() or inbox.is_symlink():
        entries = list(inbox.iterdir()) if inbox.is_dir() and not inbox.is_symlink() else []
        if len(entries) == 1 and entries[0] == target and target.is_file() and not target.is_symlink():
            if _file_digest(target) == expected_sha256:
                return RoleAssignmentTransport(
                    workspace_path, assignment_path, expected_sha256, inbox.relative_to(repository).as_posix(), True
                )
        _remove_exact_inbox(inbox)

    inbox.mkdir(parents=True, exist_ok=False)
    temporary = inbox / f".assignment.json.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("xb") as handle:
            handle.write(authoritative_bytes)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        if _file_digest(target) != expected_sha256:
            _remove_exact_inbox(inbox)
            raise WorktreeLifecycleError("Staged assignment digest mismatch")
    except Exception:
        if temporary.exists():
            temporary.unlink()
        _remove_exact_inbox(inbox)
        raise

    return RoleAssignmentTransport(
        workspace_path, assignment_path, expected_sha256, inbox.relative_to(repository).as_posix(), False
    )


def _git(repo_root: Path, *args: str, cwd: Path | None = None) -> str:
    completed = subprocess.run(
        ["git", "-C", str(cwd or repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise WorktreeLifecycleError(completed.stderr.strip() or "Git worktree command failed")
    return completed.stdout.strip()


def effective_ignore_check(repository_root: Path, candidate_path: str) -> bool:
    completed = subprocess.run(
        ["git", "-C", str(repository_root), "check-ignore", "-q", "--", candidate_path],
        check=False,
    )
    return completed.returncode == 0


def ensure_runtime_roots_ignored(repository_root: Path, full_run_id: str, run_folder: str) -> None:
    for path in (
        f"{run_folder}/run.json",
        f"{central_root(full_run_id)}/impl",
        f"{central_root(full_run_id)}/inbox/example/assignment.json",
    ):
        if not effective_ignore_check(repository_root, path):
            raise WorktreeLifecycleError(f"Runtime path is not effectively ignored: {path}")


def registered_worktrees(repository_root: Path) -> dict[str, str]:
    lines = _git(repository_root, "worktree", "list", "--porcelain").splitlines()
    result: dict[str, str] = {}
    current: str | None = None
    for line in lines:
        if line.startswith("worktree "):
            current = str(Path(line[9:]).resolve())
            result[current] = ""
        elif current is not None and line.startswith("HEAD "):
            result[current] = line[5:]
    return result


def validate_role_worktree(
    repository_root: Path,
    *,
    full_run_id: str,
    role: str,
    path: str,
    expected_head: str,
) -> None:
    if role not in {"implementation", "judge", "integration"}:
        raise WorktreeLifecycleError(f"Unsupported worktree role: {role}")
    expected = worktree_layout(full_run_id)[role]
    normalized = path.replace("\\", "/")
    if normalized != expected:
        raise WorktreeLifecycleError(f"{role} worktree path must be {expected}")
    absolute = (repository_root / expected).resolve()
    registered = registered_worktrees(repository_root)
    observed = registered.get(str(absolute))
    if observed is None:
        raise WorktreeLifecycleError(f"Worktree is not Git-registered: {path}")
    if observed != expected_head:
        raise WorktreeLifecycleError("Worktree HEAD does not match the persisted expected HEAD")
    if role == "judge":
        branch = subprocess.run(
            ["git", "-C", str(absolute), "symbolic-ref", "-q", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        if branch.returncode == 0:
            raise WorktreeLifecycleError("Judge checkout must be detached")
        if branch.returncode not in {0, 1}:
            raise WorktreeLifecycleError(branch.stderr.strip() or "Cannot inspect judge checkout mode")


def create_implementation_worktree(
    repository_root: Path,
    *,
    full_run_id: str,
    branch: str,
    start_commit: str,
) -> Path:
    path = (repository_root / worktree_layout(full_run_id)["implementation"]).resolve()
    if path.exists() or str(path) in registered_worktrees(repository_root):
        raise WorktreeLifecycleError("Implementation worktree already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    _git(repository_root, "worktree", "add", "-b", branch, str(path), start_commit)
    return path


def create_judge_checkout(repository_root: Path, *, full_run_id: str, candidate_commit: str) -> Path:
    path = (repository_root / worktree_layout(full_run_id)["judge"]).resolve()
    if path.exists() or str(path) in registered_worktrees(repository_root):
        raise WorktreeLifecycleError("A judge checkout is already active")
    path.parent.mkdir(parents=True, exist_ok=True)
    _git(repository_root, "worktree", "add", "--detach", str(path), candidate_commit)
    validate_role_worktree(
        repository_root,
        full_run_id=full_run_id,
        role="judge",
        path=worktree_layout(full_run_id)["judge"],
        expected_head=_git(repository_root, "rev-parse", f"{candidate_commit}^{{commit}}"),
    )
    return path


@dataclass(frozen=True)
class CleanupDisposition:
    state: str
    reason: str


def cleanup_disposition(
    *,
    path: Path,
    expected_head: str,
    registered_paths: Iterable[str],
    uniquely_recoverable: bool = False,
) -> CleanupDisposition:
    resolved = str(path.resolve())
    if uniquely_recoverable:
        return CleanupDisposition("retained", "worktree contains uniquely recoverable state")
    if resolved not in {str(Path(item).resolve()) for item in registered_paths}:
        return CleanupDisposition("retained", "worktree registration is ambiguous")
    status = _git(path, "status", "--porcelain", cwd=path)
    if status:
        return CleanupDisposition("retained", "worktree is dirty")
    head = _git(path, "rev-parse", "HEAD", cwd=path)
    if head != expected_head:
        return CleanupDisposition("retained", "worktree HEAD is uncorrelated")
    return CleanupDisposition("removable", "clean registered worktree matches expected HEAD")


def remove_worktree(
    repository_root: Path,
    *,
    full_run_id: str,
    role: str,
    expected_head: str,
    uniquely_recoverable: bool = False,
) -> CleanupDisposition:
    if role not in {"implementation", "judge", "integration"}:
        raise WorktreeLifecycleError("Only named run worktrees may be removed")
    relative = worktree_layout(full_run_id)[role]
    path = (repository_root / relative).resolve()
    registered = registered_worktrees(repository_root)
    disposition = cleanup_disposition(
        path=path,
        expected_head=expected_head,
        registered_paths=registered,
        uniquely_recoverable=uniquely_recoverable,
    )
    if disposition.state != "removable":
        return disposition
    _git(repository_root, "worktree", "remove", str(path))
    _git(repository_root, "worktree", "prune")
    return CleanupDisposition("complete", "worktree removed through Git")


def judge_checkout_clean(path: Path, expected_head: str) -> bool:
    return not _git(path, "status", "--porcelain", cwd=path) and _git(
        path, "rev-parse", "HEAD", cwd=path
    ) == expected_head


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Current cohesive-run worktree helper")
    parser.add_argument(
        "command", choices=["layout", "validate-ignore", "stage-assignment", "cleanup-inbox"]
    )
    parser.add_argument("run_id")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--workspace-root", default=".")
    parser.add_argument("--run-folder")
    parser.add_argument("--dispatch-id")
    parser.add_argument("--assignment")
    parser.add_argument("--sha256")
    args = parser.parse_args(argv)
    try:
        root = Path(args.repo_root).resolve()
        if args.command == "layout":
            print(json.dumps(worktree_layout(args.run_id), sort_keys=True))
        elif args.command == "validate-ignore":
            if not args.run_folder:
                raise WorktreeLifecycleError("--run-folder is required")
            ensure_runtime_roots_ignored(root, args.run_id, args.run_folder)
            print("OK: runtime roots are ignored")
        elif args.command == "stage-assignment":
            if not args.dispatch_id or not args.assignment or not args.sha256:
                raise WorktreeLifecycleError(
                    "--dispatch-id, --assignment, and --sha256 are required"
                )
            transport = stage_role_assignment(
                Path(args.workspace_root),
                root,
                full_run_id=args.run_id,
                dispatch_id=args.dispatch_id,
                authoritative_assignment_path=Path(args.assignment),
                expected_sha256=args.sha256,
            )
            print(json.dumps(transport.carrier_coordinates(), sort_keys=True))
        else:
            if not args.dispatch_id:
                raise WorktreeLifecycleError("--dispatch-id is required")
            cleanup_role_inbox(root, full_run_id=args.run_id, dispatch_id=args.dispatch_id)
            print("OK: dispatch inbox absent")
    except WorktreeLifecycleError as exc:
        print(f"ERROR: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
