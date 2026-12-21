"""Validation of cohesive and batch execution state."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any

from pflow_project import CONFIG, WORKTREES

from .assignments import _validate_run_folder
from .candidates import (
    _git,
    _validate_git_checkout,
    candidate_key,
    repository_identity,
    repository_root,
    validate_candidate_git,
)
from .documents import (
    ExecutionValidationError,
    file_digest,
    judge_verdict_payload,
    read_json,
    validate_schema,
)
from .evidence import _resolve_artifact
from .lessons import validate_material_events
from .lifecycle import _validate_current_lifecycle
from .roles import effective_strict_judge, effective_worker_runtime
from .verdicts import (
    _authoritative_judge_is_recorded,
    acceptance_authorized,
    validate_judge_exchange,
)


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
