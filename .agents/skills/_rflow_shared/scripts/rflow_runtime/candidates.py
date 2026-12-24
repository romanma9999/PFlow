"""Git repository, candidate and role checkout identity."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from .documents import ExecutionValidationError, validate_schema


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


def validate_integration_git(root, batch, *, verify_tree=False):
    """Check parent order read-only. Only publication may compute merge objects."""
    chain = list(dict.fromkeys(c["candidate_identity"]["candidate_commit"] for c in batch["children"]))
    head = batch["integration"]["candidate_identity"]["candidate_commit"]
    for commit in reversed(chain[1:]):
        parents = _git(root, "show", "-s", "--format=%P", head).split()
        if len(parents) != 2 or parents[1] != commit:
            raise ExecutionValidationError("Incorrect merge order")
        if verify_tree:
            tree = _git(root, "merge-tree", "--write-tree", *parents).splitlines()[0]
            if tree != _git(root, "rev-parse", head + "^{tree}"):
                raise ExecutionValidationError("Integration includes unplanned edits")
        head = parents[0]
    if head != chain[0]:
        raise ExecutionValidationError("Integration did not start from the first accepted child")
