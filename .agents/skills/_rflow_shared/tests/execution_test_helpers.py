from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"


def remove_test_path(path: Path) -> None:
    """Remove one repository-local test path and fail if cleanup is incomplete."""
    path = Path(path)
    resolved = path.resolve(strict=False)
    try:
        relative = resolved.relative_to(REPO_ROOT)
    except ValueError as exc:
        raise RuntimeError(f"Refusing to remove test path outside the repository: {resolved}") from exc
    if not relative.parts:
        raise RuntimeError("Refusing to remove the repository root")
    if not path.exists() and not path.is_symlink():
        return

    def retry_readonly(function, target, error) -> None:
        if not isinstance(error, PermissionError):
            raise error
        os.chmod(target, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        function(target)

    if path.is_symlink() or path.is_file():
        try:
            path.unlink()
        except PermissionError:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
            path.unlink()
    else:
        shutil.rmtree(path, onexc=retry_readonly)
    if path.exists() or path.is_symlink():
        raise RuntimeError(f"Test cleanup left residual path: {path}")


@dataclass(frozen=True)
class GitRepoFixture:
    root: Path
    base: str
    candidate: str


class GitRepoSeed:
    """Immutable tiny repository copied into a private checkout for each test."""

    def __init__(self, test_root: Path) -> None:
        self.test_root = Path(test_root)
        self.test_root.mkdir(parents=True, exist_ok=True)
        self.root = self.test_root / f"seed-{uuid.uuid4().hex}"
        self.base, self.candidate = initialize_git_repo(self.root)

    def copy(self) -> GitRepoFixture:
        destination = self.test_root / uuid.uuid4().hex
        shutil.copytree(self.root, destination)
        return GitRepoFixture(destination, self.base, self.candidate)

    def close(self) -> None:
        remove_test_path(self.root)


def git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        diagnostic = "\n".join(
            part.strip() for part in (completed.stdout, completed.stderr) if part.strip()
        )
        raise RuntimeError(diagnostic or f"Git exited {completed.returncode}: {' '.join(args)}")
    return completed.stdout.strip()


def commit_index(repo: Path, message: str, *, parent: str | None = None) -> str:
    tree = git(repo, "write-tree")
    command = ["git", "-C", str(repo), "commit-tree", tree]
    if parent is not None:
        command.extend(["-p", parent])
    completed = subprocess.run(
        command,
        input=f"{message}\n",
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        diagnostic = "\n".join(
            part.strip() for part in (completed.stdout, completed.stderr) if part.strip()
        )
        raise RuntimeError(diagnostic or "git commit-tree failed")
    commit = completed.stdout.strip()
    git(repo, "update-ref", "HEAD", commit)
    return commit


def initialize_git_repo(path: Path) -> tuple[str, str]:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init")
    git(path, "config", "user.email", "execution-tests@example.invalid")
    git(path, "config", "user.name", "Execution Tests")
    git(path, "config", "core.fscache", "false")
    (path / "tracked.txt").write_text("base\n", encoding="utf-8")
    git(path, "add", "tracked.txt")
    base = commit_index(path, "base")
    (path / "tracked.txt").write_text("candidate\n", encoding="utf-8")
    git(path, "add", "tracked.txt")
    candidate = commit_index(path, "candidate", parent=base)
    return base, candidate


def canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def lifecycle_event(
    event_type: str,
    *,
    role: str | None,
    role_instance_id: str | None,
    dispatch_id: str | None = None,
    occurred_at: str = "2026-08-01T00:00:00.000Z",
    reason: str,
) -> dict[str, Any]:
    event = {
        "event_type": event_type,
        "role": role,
        "logical_role_id": role if role in {"worker", "judge"} else None,
        "role_instance_id": role_instance_id,
        "dispatch_id": dispatch_id,
        "occurred_at": occurred_at,
        "duration_ms": 0,
        "reason": reason,
    }
    event["transition_id"] = (
        "tr-" + hashlib.sha256(canonical_bytes(event)).hexdigest()[:32]
    )
    return event


def digest_without_assignment_digest(value: dict[str, Any]) -> str:
    payload = {key: item for key, item in value.items() if key != "assignment_digest"}
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def write_document(path: Path, value: dict[str, Any]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical_bytes(value))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def criterion() -> list[dict[str, Any]]:
    return [{
        "id": "AC-01",
        "source": "Definition of Done",
        "text": "The exact candidate satisfies the task.",
        "verification_horizon": "regression",
        "check_ids": ["check-1"],
        "failure_action": "Reject the candidate and repair the behavior.",
    }]


def checks() -> list[dict[str, Any]]:
    return [{
        "id": "check-1",
        "kind": "command",
        "procedure": "verify exact candidate",
        "expected_observation": "The exact-candidate verification passes.",
        "evidence_class": "direct",
        "stage": "candidate",
        "lifecycle": "retained",
        "failure_action": "Reject the candidate when verification fails.",
    }]


def judge_assignment(
    candidate: dict[str, Any],
    run_id: str,
    short_id: str,
    *,
    base_tree: str | None = None,
    audit_type: str = "initial_full",
    strict_judge: bool = False,
    judge_id: str = "judge",
    role_instance_id: str = "judge-1",
    previous_candidate: dict[str, Any] | None = None,
    prior_verdict: dict[str, str] | None = None,
    active_finding_ids: list[str] | None = None,
    active_criterion_ids: list[str] | None = None,
    independent_full_audit: bool = False,
    group: str = "group",
) -> dict[str, Any]:
    resident = audit_type in {"delta", "required_full"} and not independent_full_audit
    role_session = "resident_reactivation" if resident else "initial_spawn"
    diff = None
    if audit_type == "delta" and previous_candidate is not None:
        diff = {
            "previous_commit": previous_candidate["candidate_commit"],
            "current_commit": candidate["candidate_commit"],
            "command": f"git diff {previous_candidate['candidate_commit']}..{candidate['candidate_commit']}",
        }
    assignment: dict[str, Any] = {
        "kind": "judge_assignment",
        "dispatch_id": "judge-1",
        "assignment_digest": "0" * 64,
        "run_id": run_id,
        "run_folder": f"prompts/{group}/runs/{run_id}",
        "judge_id": judge_id,
        "role_instance_id": role_instance_id,
        "role_session": role_session,
        "history_inherited": resident,
        "fork_turns": "resident" if resident else "none",
        "audit_type": audit_type,
        "strict_judge": strict_judge,
        "independent_full_audit": independent_full_audit,
        "task": "Audit the exact candidate.",
        "acceptance_criteria": criterion(),
        "instructions": ["Use direct evidence only."],
        "required_checks": checks(),
        "check_evidence_refs": [],
        "run_scoped_check_ids": [],
        "artifact_obligations": ["Required source files are tracked."],
        "base_identity": {
            "repository_id": candidate["repository_id"],
            "base_commit": candidate["base_commit"],
            "base_tree": base_tree or candidate.get("base_tree", "0" * 40),
        },
        "candidate_identity": {
            key: candidate[key]
            for key in (
                "kind",
                "repository_id",
                "base_commit",
                "parent_commit",
                "candidate_commit",
                "candidate_tree",
            )
        },
        "previous_candidate": previous_candidate,
        "prior_verdict": prior_verdict,
        "active_finding_ids": active_finding_ids or [],
        "active_criterion_ids": active_criterion_ids or [],
        "diff": diff,
        "checkout": {
            "path": f"prompts/.rflow/wt/{short_id}/judge",
            "expected_head": candidate["candidate_commit"],
            "detached": True,
            "source_read_only": True,
            "scratch_path": ".runtime/tmp/audit/judge-1",
        },
    }
    assignment["assignment_digest"] = digest_without_assignment_digest(assignment)
    return assignment


def judge_result(assignment: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "kind": "judge_verdict",
        "run_id": assignment["run_id"],
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "judge_id": assignment["judge_id"],
        "role_instance_id": assignment["role_instance_id"],
        "audit_type": assignment["audit_type"],
        "candidate_identity": assignment["candidate_identity"],
        "decision": "ACCEPT",
        "decision_reason": "Direct evidence is sufficient for acceptance.",
        "criterion_evidence": [
            {"criterion_id": "AC-01", "status": "satisfied", "direct_evidence": "Inspected tracked diff."}
        ],
        "check_results": [
            {
                "check_id": "check-1",
                "status": "passed",
                "direct_evidence": "Command exited zero.",
                "evidence_ref": None,
                "execution": "performed",
                "rerun_reason": None,
            }
        ],
        "actionable_findings": [],
        "checkout_clean": True,
    }
    return {
        "kind": "judge_result",
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "run_id": assignment["run_id"],
        "judge_id": assignment["judge_id"],
        "role_instance_id": assignment["role_instance_id"],
        "audit_type": assignment["audit_type"],
        "candidate_identity": assignment["candidate_identity"],
        "status": "PASS",
        "verdict_payload": payload,
        "infrastructure_error": None,
    }


def repair_required_result(assignment: dict[str, Any]) -> dict[str, Any]:
    result = judge_result(assignment)
    result["status"] = "FAIL"
    payload = result["verdict_payload"]
    payload["decision"] = "REPAIR_REQUIRED"
    payload["decision_reason"] = "The exact candidate has an actionable defect."
    payload["criterion_evidence"] = [
        {"criterion_id": "AC-01", "status": "unsatisfied", "direct_evidence": "Observed the defect directly."}
    ]
    payload["check_results"] = [
        {
            "check_id": "check-1",
            "status": "failed",
            "direct_evidence": "The required check failed.",
            "evidence_ref": None,
            "execution": "performed",
            "rerun_reason": None,
        }
    ]
    payload["actionable_findings"] = [
        {
            "finding_id": "finding-1",
            "criterion_id": "AC-01",
            "problem": "The required behavior is missing.",
            "location": "tracked.txt",
            "expected_behavior": "The required behavior is present.",
            "direct_observation": "The exact candidate still contains the old behavior.",
            "repair_suggestion": "Update only the affected behavior.",
        }
    ]
    return result


def full_audit_required_result(assignment: dict[str, Any]) -> dict[str, Any]:
    result = judge_result(assignment)
    result["status"] = "FULL_AUDIT_REQUIRED"
    payload = result["verdict_payload"]
    payload["decision"] = "FULL_AUDIT_REQUIRED"
    payload["decision_reason"] = "The delta is too broad for local evidence to be sufficient."
    payload["criterion_evidence"] = []
    payload["check_results"] = []
    payload["actionable_findings"] = []
    return result


def worker_assignment(
    candidate: dict[str, Any],
    run_id: str,
    short_id: str,
    *,
    repair: bool = False,
    group: str = "group",
    verdict_ref: str | None = None,
    verdict_digest: str | None = None,
    strict_judge: bool = False,
) -> dict[str, Any]:
    assignment: dict[str, Any] = {
        "kind": "worker_assignment",
        "dispatch_id": "worker-2" if repair else "worker-1",
        "assignment_digest": "0" * 64,
        "run_id": run_id,
        "repository_id": candidate["repository_id"],
        "run_folder": f"prompts/{group}/runs/{run_id}",
        "worker_id": "worker",
        "role_instance_id": "worker-1",
        "role_session": "resident_reactivation" if repair else "initial_spawn",
        "strict_judge": strict_judge,
        "mode": "repair" if repair else "initial",
        "history_inherited": repair,
        "fork_turns": "resident" if repair else "none",
        "task": "Implement the task.",
        "acceptance_criteria": criterion(),
        "instructions": ["Return structured evidence."],
        "required_checks": checks(),
        "worktree": {
            "path": f"prompts/.rflow/wt/{short_id}/impl",
            "expected_head": candidate["candidate_commit"] if repair else candidate["parent_commit"],
        },
        "expected_parent": candidate["candidate_commit"] if repair else candidate["parent_commit"],
        "current_candidate": (
            {
                key: candidate[key]
                for key in (
                    "kind",
                    "repository_id",
                    "base_commit",
                    "parent_commit",
                    "candidate_commit",
                    "candidate_tree",
                )
            }
            if repair
            else None
        ),
        "authoritative_verdict": (
            {
                "artifact_ref": verdict_ref or f"prompts/{group}/runs/{run_id}/results/judge-1.json",
                "sha256": verdict_digest or "a" * 64,
            }
            if repair
            else None
        ),
    }
    assignment["assignment_digest"] = digest_without_assignment_digest(assignment)
    return assignment


def worker_result(
    assignment: dict[str, Any],
    *,
    candidate: dict[str, Any] | None = None,
    current_commit: str | None = None,
    status: str = "completed",
) -> dict[str, Any]:
    repair = None
    candidate_payload = candidate
    if assignment["mode"] == "repair" and status == "completed":
        repair = {
            "previous_commit": assignment["expected_parent"],
            "current_commit": current_commit or "f" * 40,
        }
        candidate_payload = None
    if status != "completed":
        candidate_payload = None
        repair = None
    return {
        "kind": "worker_result",
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "run_id": assignment["run_id"],
        "repository_id": assignment["repository_id"],
        "worker_id": assignment["worker_id"],
        "role_instance_id": assignment["role_instance_id"],
        "worktree_path": assignment["worktree"]["path"],
        "mode": assignment["mode"],
        "status": status,
        "expected_parent": assignment["expected_parent"],
        "candidate": candidate_payload,
        "repair": repair,
        "checks": [] if status != "completed" else [{"id": "check-1", "status": "passed", "evidence": "direct"}],
        "evidence": [] if status != "completed" else [{"criterion_id": "AC-01", "summary": "done", "artifact_refs": ["tracked.txt"]}],
        "material_events": [],
        "blocker": None if status == "completed" else "worker transport failed",
    }


def resident_lifecycle(
    *,
    verdict_ref: str,
    verdict_digest: str,
    result: dict[str, Any],
    terminal_reason: str = "accepted",
) -> dict[str, Any]:
    payload = result["verdict_payload"]
    timestamp = "2026-08-01T00:00:00.000Z"
    role = lambda name: {
        "logical_role_id": name,
        "current_instance_id": f"{name}-1",
        "state": "closed",
        "reconstruction_count": 0,
        "rotation_count": 0,
        "instances": [
            {
                "instance_id": f"{name}-1",
                "state": "closed",
                "original_instance_id": None,
                "created_at": timestamp,
                "closed_at": timestamp,
            }
        ],
    }
    events = [
        lifecycle_event(
            "role_created",
            role="worker",
            role_instance_id="worker-1",
            reason="Created the initial resident worker.",
        ),
        lifecycle_event(
            "role_created",
            role="judge",
            role_instance_id="judge-1",
            reason="Created the initial resident judge.",
        ),
        lifecycle_event(
            "dispatch_published",
            role="judge",
            role_instance_id=payload["role_instance_id"],
            dispatch_id=payload["dispatch_id"],
            reason="Published the exact initial full-audit dispatch.",
        ),
        lifecycle_event(
            "verdict_published",
            role="judge",
            role_instance_id=payload["role_instance_id"],
            dispatch_id=payload["dispatch_id"],
            reason="Published the canonical immutable judge verdict.",
        ),
        lifecycle_event(
            "candidate_accepted",
            role="orchestrator",
            role_instance_id=None,
            reason="Accepted the exact candidate from authoritative PASS evidence.",
        ),
        lifecycle_event(
            "terminal_published",
            role="orchestrator",
            role_instance_id=None,
            reason="Published the accepted terminal outcome.",
        ),
    ]
    return {
        "resident_worker": role("worker"),
        "resident_judge": role("judge"),
        "candidate_transition": None,
        "verdict": {
            "artifact_ref": verdict_ref,
            "sha256": verdict_digest,
            "dispatch_id": payload["dispatch_id"],
            "judge_id": payload["judge_id"],
            "role_instance_id": payload["role_instance_id"],
            "audit_type": payload["audit_type"],
            "decision": payload["decision"],
            "reason": payload["decision_reason"],
            "active_finding_ids": [],
            "active_criterion_ids": [],
        },
        "events": events,
        "timing_ms": {
            "dispatch": 0,
            "routing": 0,
            "parked": 0,
            "waiting": 0,
            "repair": 0,
            "delta_audit": 0,
            "full_audit": 0,
            "artifact_publication": 0,
            "validation": 0,
        },
        "deadline_at": None,
        "terminal_reason": terminal_reason,
    }


def accepted_run(repo: Path, candidate: dict[str, Any], run_id: str, *, group: str = "group") -> tuple[dict[str, Any], Path]:
    short_id = hashlib.sha256(run_id.encode()).hexdigest()[:16]
    base_tree = git(repo, "rev-parse", f"{candidate['base_commit']}^{{tree}}")
    candidate_identity = {
        key: candidate[key]
        for key in (
            "kind",
            "repository_id",
            "base_commit",
            "parent_commit",
            "candidate_commit",
            "candidate_tree",
        )
    }
    assignment = judge_assignment(candidate, run_id, short_id, base_tree=base_tree, group=group)
    result = judge_result(assignment)
    run_path = repo / f"prompts/{group}/runs/{run_id}/run.json"
    assignment_ref = f"prompts/{group}/runs/{run_id}/assignments/judge-1.json"
    result_ref = f"prompts/{group}/runs/{run_id}/results/judge-1.json"
    assignment_digest = write_document(repo / assignment_ref, assignment)
    result_digest = write_document(repo / result_ref, result)
    resident_lifecycle_state = resident_lifecycle(
        verdict_ref=result_ref,
        verdict_digest=result_digest,
        result=result,
    )
    run = {
        "kind": "execution_run",
        "state_version": 2,
        "strict_judge": False,
        "worker_model": "sol",
        "worker_effort": "medium",
        "run_id": run_id,
        "execution_kind": "child_plan",
        "repository_id": candidate["repository_id"],
        "base_commit": candidate["base_commit"],
        "base_tree": base_tree,
        "run_folder": f"prompts/{group}/runs/{run_id}",
        "worktree_root": f"prompts/.rflow/wt/{short_id}",
        "phase": "terminal",
        "outcome": "accepted",
        "cleanup": "complete",
        "candidate_attempt": 1,
        "retry_accounting": {"infrastructure_retries": 0, "infrastructure_retry_limit": 1, "semantic_repairs": 0, "semantic_repair_limit": 2},
        "lifecycle": resident_lifecycle_state,
        "implementation": {
            "branch": f"exec/{short_id}",
            "path": f"prompts/.rflow/wt/{short_id}/impl",
            "expected_head": candidate["candidate_commit"],
            "dirty": False,
        },
        "judge": {"active": False, "path": None, "expected_head": None, "infrastructure_failures": 0},
        "active_dispatch": None,
        "candidate": candidate_identity,
        "role_history": [
            {"role": "judge", "dispatch_id": "judge-1", "assignment_ref": assignment_ref, "result_ref": result_ref, "status": "completed", "transition_id": next(event["transition_id"] for event in resident_lifecycle_state["events"] if event["event_type"] == "dispatch_published"), "logical_role_id": "judge", "role_instance_id": "judge-1", "audit_type": "initial_full", "decision": "ACCEPT"}
        ],
        "artifact_refs": [
            {"kind": "assignment", "path": assignment_ref, "sha256": assignment_digest},
            {"kind": "result", "path": result_ref, "sha256": result_digest},
        ],
        "material_events": [],
        "acceptance": {
            "candidate_identity": candidate_identity,
            "judge_assignment_ref": assignment_ref,
            "judge_assignment_digest": assignment_digest,
            "judge_result_ref": result_ref,
            "judge_result_digest": result_digest,
        },
        "blocker": None,
        "updated_at": "2026-08-01T00:00:00.000Z",
    }
    write_document(run_path, run)
    return run, run_path


def materialize_direct_handoff(root: Path) -> Path:
    """Bind the example handoff to a private Git history and real file digests."""
    _, head = initialize_git_repo(root)
    # This pinned routing fixture models the reference host, independent of local profiles.
    (root / "rflow.yml").write_text("version: 1\nenvironment: {platform: codex}\n", encoding="utf-8")
    skills = Path(".agents/skills")
    for directory in ("rplan/scripts", "_rflow_shared/scripts", "_rflow_shared/schemas"):
        shutil.copytree(REPO_ROOT / skills / directory, root / skills / directory,
                        ignore=shutil.ignore_patterns("__pycache__"))
    schema = skills / "_rflow_shared/config.schema.json"
    shutil.copyfile(REPO_ROOT / schema, root / schema)
    shutil.copyfile(REPO_ROOT / skills / "rplan/SKILL.md", root / skills / "rplan/SKILL.md")
    fixtures = skills / "rplan/tests/fixtures/direct"
    (root / fixtures).mkdir(parents=True)
    document = json.loads((REPO_ROOT / fixtures / "handoff-template.json").read_text(encoding="utf-8"))
    document["repository"] = {
        "base_commit": head,
        "base_tree": git(root, "rev-parse", "HEAD^{tree}"),
        "identity": f"example@{head}",
    }
    for section, field, digest in (
        ("finalized_prompt", "path", "sha256"),
        ("routing", "assessment_path", "assessment_sha256"),
    ):
        relative = document[section][field]
        data = (REPO_ROOT / relative).read_bytes()
        (root / relative).write_bytes(data)
        document[section][digest] = hashlib.sha256(data).hexdigest()
    payload = json.dumps(document, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    document["handoff_sha256"] = hashlib.sha256(payload.encode()).hexdigest()
    result = root / fixtures / "direct-handoff.json"
    result.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return result
