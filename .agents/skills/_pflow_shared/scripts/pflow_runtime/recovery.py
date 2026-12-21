"""Worker and judge recovery decisions after interrupted dispatch."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .candidates import (
    _git,
    candidate_from_git,
    repository_root,
    validate_linear_descendant_transition,
)
from .documents import ExecutionValidationError


def role_recovery_action(reconstruction_count: int) -> str:
    if reconstruction_count == 0:
        return "reconstruct_resident_role"
    if reconstruction_count == 1:
        return "terminate_run"
    raise ExecutionValidationError("Role reconstruction count is already exhausted")


def required_full_audit_action(strict_judge: bool) -> str:
    return "replace_with_fresh_judge" if strict_judge else "reuse_resident_judge"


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
