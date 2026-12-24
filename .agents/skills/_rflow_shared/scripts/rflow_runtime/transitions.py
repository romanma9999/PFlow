"""Owner actions and conditional run publication. No host calls or semantic decisions."""

from datetime import datetime, timezone

from batch_rules import schedule_child_dispatches
from rflow_timestamp import parse_timestamp
from .assignments import validate_worker_assignment, validate_worker_exchange, validate_judge_assignment
from .candidates import _git, validate_integration_git, repository_identity, repository_root
from .criteria import check_source
from .documents import ExecutionValidationError, file_digest, read_json
from .ownership import canonical_path, verify_plan, integration_digest
from .recovery import recover_worker_failure
from .roles import effective_worker_runtime
from .verdicts import validate_judge_exchange


def require(condition, message):
    if not condition:
        raise ExecutionValidationError(message)


def _expired(run, now):
    deadline = run.get("lifecycle", run).get("deadline_at")
    return deadline and now >= parse_timestamp(deadline)


def next_action(run, *, now=None, root=None):
    """Derive one action from validated state. A reservation never authorizes resending."""
    now = now or datetime.now(timezone.utc)
    if run.get("state_version") == 3:
        try:
            effective_worker_runtime(run)
        except ExecutionValidationError as exc:
            return {"action": "blocked", "reason": str(exc)}
    if run["phase"] == "terminal":
        if run["cleanup"] in ("complete", "retained"):
            return {"action": "none"}
        return {"action": "finish_cleanup"}
    if run.get("state_version") != 3:
        return {"action": "blocked", "reason": "Legacy run lacks frozen ownership. Start a new run."}
    try:
        if root:
            verify_plan(run, root, correlate=True)
            if run.get("parent_batch"):
                parent = read_json(canonical_path(root, run["parent_batch"]["run_ref"]))
                if parent["outcome"] != "running" or _expired(parent, now):
                    return {"action": "publish_terminal_failure"}
    except ExecutionValidationError as exc:
        return {"action": "blocked", "reason": str(exc)}
    return _decide(run, now, root)


def _decide(run, now, root):
    if _expired(run, now):
        return {"action": "publish_deadline_termination"}
    active = run["active_dispatch"]
    if active:
        ref = f'{run["run_folder"]}/results/{active["dispatch_id"]}.json'
        recorded = root and canonical_path(root, ref).is_file()
        return {"action": "ingest_result" if recorded else "reconcile_dispatch",
                "role": active["role"], "dispatch_id": active["dispatch_id"], "result_ref": ref}
    history = run["role_history"]
    last = history[-1] if history else {}
    retry = run["retry_accounting"]
    failed = last.get("status") in ("failed", "blocked", "lost")
    if failed and (last["status"] == "blocked"
                   or retry["infrastructure_retries"] >= retry["infrastructure_retry_limit"]):
        return {"action": "publish_terminal_failure"}
    if run["kind"] == "batch_run":
        if run["integration"]:
            if last.get("status") == "completed":
                return {"action": "publish_candidate_acceptance" if last.get("decision") == "ACCEPT"
                        else "publish_terminal_failure"}
            if not run["concurrency"]["planned"]:
                return {"action": "wait_for_capacity"}
            return {"action": "dispatch_fresh_integrated_judge", "role": "judge", "audit": "integrated_full"}
        if any(c["outcome"] in ("blocked", "failed") for c in run["children"]):
            return {"action": "publish_terminal_failure"}
        done = {c["child_id"] for c in run["children"] if c["outcome"] == "accepted"}
        if len(done) == len(run["children"]):
            return {"action": "reconcile_integration" if run.get("integrating") else "prepare_integration",
                    "inputs_sha256": integration_digest(run)}
        running = set(run["scheduled"]) - done
        if root:
            for c in run["children"]:
                if c["child_id"] not in running:
                    continue
                path = canonical_path(root, c["run_ref"])
                if path.exists() and read_json(path)["outcome"] != "running":
                    return {"action": "ingest_child", "child_id": c["child_id"]}
        if not run["concurrency"]["planned"]:
            return {"action": "wait_for_capacity", "reserved": sorted(running)}
        eligible = schedule_child_dispatches(run["source_order"], terminal_child_ids=done,
                                             active_child_ids=running, effective_capacity=run["concurrency"]["planned"])
        return {"action": "schedule_children" if eligible else "reconcile_children",
                "eligible": eligible, "reserved": sorted(running)}
    lifecycle = run["lifecycle"]
    decision = (lifecycle["verdict"] or {}).get("decision")
    if run["implementation"]["dirty"]:
        return {"action": "block_ambiguous"}
    if decision == "ACCEPT":
        return {"action": "publish_candidate_acceptance"}
    if decision == "TERMINAL_FAIL":
        return {"action": "publish_terminal_failure"}
    if failed:
        role = last["role"]
        if lifecycle["resident_" + role]["reconstruction_count"]:
            return {"action": "publish_terminal_failure"}
        return {"action": "reconstruct_" + role, "role": role, "audit": last["audit_type"]}
    if decision == "REPAIR_REQUIRED":
        if retry["semantic_repairs"] >= retry["semantic_repair_limit"] or run["candidate_attempt"] >= 3:
            return {"action": "publish_terminal_failure"}
        return {"action": "reactivate_resident_worker_for_repair", "role": "worker"}
    if decision == "FULL_AUDIT_REQUIRED":
        return {"action": "replace_with_fresh_required_full_judge" if run["strict_judge"]
                else "reactivate_resident_judge_for_required_full", "role": "judge", "audit": "required_full"}
    if run["candidate"]:
        return {"action": "reactivate_resident_judge", "role": "judge",
                "audit": "delta" if run["candidate_attempt"] > 1 else "initial_full"}
    return {"action": "reactivate_resident_worker", "role": "worker"}


def artifact(run, ref, kind, root):
    path = canonical_path(root, ref)
    require(ref.startswith(run["run_folder"] + "/" + kind + "s/") and path.is_file()
            and {"kind": kind, "path": ref, "sha256": file_digest(path)} in run["artifact_refs"],
            "Missing or changed immutable " + kind)
    return read_json(path)


def _dispatch_operation(active):
    return {"action": "dispatch", "role": active["role"], "dispatch_id": active["dispatch_id"]}


def validate_dispatch(run, action, root):
    active = run["active_dispatch"]
    role = active["role"]
    require(role == action.get("role") and active["dispatch_id"] not in
            {h["dispatch_id"] for h in run["role_history"]}, "Unauthorized role or duplicate dispatch")
    require(not canonical_path(root, f'{run["run_folder"]}/results/{active["dispatch_id"]}.json').exists(),
            "Dispatch already has a result. Reconcile it.")
    assignment = artifact(run, active["assignment_ref"], "assignment", root)
    batch = run["kind"] == "batch_run"
    if role == "worker":
        validate_worker_assignment(assignment, repo_root=root, require_worktree=True)
        require(assignment["repository_id"] == run["repository_id"]
                and assignment["expected_parent"] == active["expected_parent"]
                and assignment["current_candidate"] == run["candidate"]
                and assignment["mode"] == ("repair" if run["candidate"] else "initial"),
                "Unexpected worker mode or candidate")
        if run["candidate"]:
            verdict = run["lifecycle"]["verdict"]
            require(verdict and assignment["authoritative_verdict"] ==
                    {k: verdict[k] for k in ("artifact_ref", "sha256")}, "Substituted repair verdict")
    else:
        validate_judge_assignment(assignment, repo_root=root, require_checkout=True)
        candidate = run["integration"]["candidate_identity"] if batch else run["candidate"]
        require(assignment["candidate_identity"] == candidate and assignment["audit_type"] == action.get("audit")
                and (batch or active["audit_type"] == action["audit"]), "Stale or unauthorized audit")
        if assignment["audit_type"] == "delta":
            prior = next((h for h in reversed(run["role_history"]) if h.get("decision") == "REPAIR_REQUIRED"), None)
            require(prior, "Delta requires a recorded rejection")
            require(assignment["prior_verdict"]["artifact_ref"] == prior["result_ref"]
                    and assignment["previous_candidate"]["candidate_commit"] ==
                    run["lifecycle"]["candidate_transition"]["previous_commit"], "Stale delta")
    check_source(assignment, run)
    require(assignment["assignment_digest"] == active["assignment_digest"]
            and assignment["dispatch_id"] == active["dispatch_id"]
            and assignment["strict_judge"] == (False if batch else run["strict_judge"]),
            "Dispatch contradicts assignment")
    if batch:
        require(not run["integration"]["judge_result_ref"] and not run["integration"]["judge_result_digest"]
                and assignment["role_session"] == "initial_spawn"
                and active["assignment_ref"] == run["integration"]["judge_assignment_ref"]
                and file_digest(root / active["assignment_ref"]) == run["integration"]["judge_assignment_digest"]
                and all(artifact(run, h["assignment_ref"], "assignment", root)["role_instance_id"]
                        != assignment["role_instance_id"] for h in run["role_history"]),
                "Integrated judge must be fresh")
    else:
        session = ("reconstructed" if action["action"].startswith("reconstruct_") else
                   "resident_reactivation" if any(h["role_instance_id"] == active["role_instance_id"]
                                                  for h in run["role_history"]) else "initial_spawn")
        require(assignment[role + "_id"] == role and assignment["role_instance_id"] == active["role_instance_id"]
                and assignment["role_session"] == session, "Unexpected role session")


def _ingest(old, new, root):
    active = old["active_dispatch"]
    event = new["role_history"][-1]
    worker = active["role"] == "worker"
    require(all(event.get(k) == active.get(k) for k in
                ("role", "dispatch_id", "assignment_ref", "role_instance_id", "audit_type", "transition_id")),
            "Result is not for the active dispatch")
    assignment = artifact(old, active["assignment_ref"], "assignment", root)
    ref = f'{old["run_folder"]}/results/{active["dispatch_id"]}.json'
    require(event["result_ref"] == (ref if canonical_path(root, ref).exists() else None),
            "Reconcile the immutable dispatch result first")
    result = artifact(new, ref, "result", root) if event["result_ref"] else None
    if result:
        if worker:
            validate_worker_exchange(assignment, result, repo_root=root, base_commit=old["base_commit"])
        else:
            validate_judge_exchange(assignment, result, repo_root=root)
            payload = result["verdict_payload"]
            if payload:
                require(event["status"] == "completed" and event["decision"] == payload["decision"],
                        "Semantic verdict cannot be retried as infrastructure failure")
                if "lifecycle" in new:
                    verdict = new["lifecycle"]["verdict"]
                    require(verdict and verdict["artifact_ref"] == ref and verdict["decision"] == event["decision"],
                            "Verdict was not ingested")
                else:
                    require(new["integration"]["judge_result_ref"] == ref
                            and new["integration"]["judge_result_digest"] == file_digest(root / ref),
                            "Integrated result was not ingested")
                return
    if worker:
        impl = canonical_path(root, old["implementation"]["path"])
        require(repository_root(impl) == impl and repository_identity(impl) == old["repository_id"]
                and _git(impl, "branch", "--show-current") == old["implementation"]["branch"],
                "Cannot recover a foreign implementation checkout")
        recovered = recover_worker_failure(root, impl,
                                           base_commit=old["base_commit"], expected_head=active["expected_parent"],
                                           mode=assignment["mode"])
        if recovered.candidate:
            candidate = recovered.candidate
            if result and result["status"] == "completed":
                require((result.get("candidate") == candidate if assignment["mode"] == "initial"
                         else result["repair"]["current_commit"] == candidate["candidate_commit"]),
                        "Worker result contradicts Git")
            require(new["candidate"] == candidate and event["status"] == "completed"
                    and new["lifecycle"]["verdict"] is None and new["phase"] == "judging",
                    "Recover the exact clean candidate before dispatch")
            if old["candidate"]:
                require(new["lifecycle"]["candidate_transition"]["previous_commit"] == active["expected_parent"],
                        "Repair changed its rejected parent")
            return
        require(recovered.outcome == "unchanged_redispatch" and (not result or result["status"] != "completed"),
                "Ambiguous implementation. Retain the worktree and block.")
    if result and result["status"] == "blocked":
        require(event["status"] == "blocked", "Blocked result cannot authorize retries")
    require(event["status"] in ("failed", "lost", "blocked") and not event.get("decision")
            and new.get("candidate") == old.get("candidate")
            and new.get("lifecycle", {}).get("verdict") == old.get("lifecycle", {}).get("verdict"),
            "Invalid failure observation")


def _batch_step(old, new, action, root):
    for before, after in zip(old["children"], new["children"]):
        require(all(before[k] == after[k] for k in ("child_id", "run_ref", "plan_sha256"))
                and (before["outcome"] == "running" or before == after), "Changed child ownership or outcome")
    require(len(new["children"]) == len(old["children"]), "Changed child count")
    added = new["scheduled"][len(old["scheduled"]):]
    require(new["scheduled"] == old["scheduled"] + action.get("eligible", [])[:len(added)],
            "Ineligible child reservation")
    if new.get("integrating") != old.get("integrating"):
        require(action["action"] == "prepare_integration" and new.get("integrating") == integration_digest(old),
                "Unexpected integration reservation")
    integration = new["integration"]
    if not old["integration"] and integration:
        require(not integration["judge_result_ref"] and not integration["judge_result_digest"],
                "Integration cannot include an undispatched verdict")
        require(action["action"] == "reconcile_integration" and old["integrating"] == integration_digest(new),
                "Integration has no matching reservation")
        validate_integration_git(root, new, verify_tree=True)
    elif old["integration"]:
        require(integration and all(integration[k] == old["integration"][k]
                                    for k in ("candidate_identity", "source_order", "inputs_sha256")),
                "Cannot change an integrated candidate")
        if old["active_dispatch"]:
            require(all(integration[k] == old["integration"][k] for k in
                        ("judge_assignment_ref", "judge_assignment_digest")), "Changed integrated assignment")
        if not new["active_dispatch"] and not old["active_dispatch"]:
            require(old["integration"] == integration, "Cannot rewrite integrated judge evidence")


def validate_transition(old, new, root, *, now=None):
    """Validate a complete proposed successor after schema, repository and digest checks."""
    now = now or datetime.now(timezone.utc)
    require(new.get("state_version") == 3, "Legacy execution is read-only. Start a new version 3 run.")
    batch = new["kind"] == "batch_run"
    active = new["active_dispatch"]
    history = new["role_history"]
    retry = new["retry_accounting"]
    life = new.get("lifecycle", {})
    require(len({a["path"] for a in new["artifact_refs"]}) == len(new["artifact_refs"]),
            "Duplicate immutable artifact reference")
    if not old:
        require(not new.get("parent_batch") or next_action(new, root=root, now=now)["action"] == "reactivate_resident_worker",
                "Parent no longer permits child execution")
        verify_plan(new, root, initial=True)
        require(new["phase"] == "working" and not history and not new.get("candidate")
                and not life.get("verdict") and not life.get("candidate_transition")
                and not new.get("concurrency", {}).get("achieved")
                and not new.get("scheduled") and not new.get("integration") and not new.get("integrating")
                and not retry["infrastructure_retries"] and not retry["semantic_repairs"]
                and not _expired(new, now), "Start with an empty, unexpired execution")
        for role in ("worker", "judge") if life else ():
            require(len(life["resident_" + role]["instances"]) == 1, "Unexpected initial role replacement")
        if active:
            validate_dispatch(new, {"role": "worker", "action": "initial"}, root)
            return _dispatch_operation(active)
        return None
    require(old.get("state_version") == 3, "Cannot upgrade an existing run. Start a new run.")
    require(parse_timestamp(new["updated_at"]) >= parse_timestamp(old["updated_at"]), "Run time moved backwards")
    if old["phase"] == "terminal":
        require(all(old.get(k) == new.get(k) for k in old.keys() | new.keys() if k not in ("cleanup", "updated_at"))
                and old["cleanup"] in ("pending", "in_progress")
                and new["cleanup"] in ("in_progress", "retained", "complete"), "Terminal evidence is immutable")
        return
    for key in ("kind", "execution_kind", "run_folder", "run_id", "batch_run_id", "repository_id", "worktree_root",
                "base_commit", "base_tree", "strict_judge", "worker_model", "worker_effort", "settings", "source",
                "parent_batch", "source_order", "assessment_sha256", "deadline_at"):
        require(old.get(key) == new.get(key), "Immutable run field changed: " + key)
    before = old.get("lifecycle", {})
    for a, b in ((old["role_history"], history), (old["artifact_refs"], new["artifact_refs"]),
                 (before.get("events", []), life.get("events", []))):
        require(a == b[:len(a)], "Cannot rewrite execution history")
    prior = old["active_dispatch"]
    terminal = new["phase"] == "terminal"
    # The proposed state already passed live source and configuration validation.
    # Their identities are frozen above, so choose from the prior lifecycle only.
    action = _decide(old, now, root)
    if new.get("parent_batch") and not terminal:
        parent = read_json(canonical_path(root, new["parent_batch"]["run_ref"]))
        require(not _expired(parent, now), "Parent deadline expired")
    stopping = terminal and new["outcome"] != "accepted"
    if stopping:
        require(not active and new.get("scheduled") == old.get("scheduled")
                and new.get("integrating") == old.get("integrating")
                and new.get("integration") == old.get("integration"), "Termination cannot start new operations")
    require(stopping or action["action"] not in ("blocked", "publish_terminal_failure", "block_ambiguous",
                                               "publish_deadline_termination"), "Execution must stop")
    require(stopping or not terminal or action["action"] == "publish_candidate_acceptance",
            "Acceptance requires the last authorized audit")
    require(not terminal or new["cleanup"] == "pending", "Publish outcome before cleanup")
    if batch:
        if new["active_dispatch"] or len(new["scheduled"]) > len(old["scheduled"]):
            require(new["concurrency"] == old["concurrency"], "Publish capacity before reserving work")
        require(old["concurrency"]["achieved"] <= new["concurrency"]["achieved"]
                <= max(old["concurrency"]["achieved"], len(old["scheduled"])),
                "Achieved capacity must reflect prior reservations")
        require(old["concurrency"]["user_cap"] == new["concurrency"]["user_cap"]
                and old["concurrency"]["independence_safe_cap"] == new["concurrency"]["independence_safe_cap"],
                "Batch policy changed")
        _batch_step(old, new, action, root)
    else:
        require(before["deadline_at"] == life["deadline_at"]
                and old["implementation"]["branch"] == new["implementation"]["branch"], "Frozen execution policy changed")
        for role in ("worker", "judge"):
            key = "resident_" + role
            a, b = before[key], life[key]
            replacing = active and active["role"] == role and action["action"] in (
                "reconstruct_" + role, "replace_with_fresh_required_full_judge")
            current = len(a["instances"]) - 1
            require(len(b["instances"]) == len(a["instances"]) + int(bool(replacing))
                    and b["instances"][:current] == a["instances"][:-1]
                    and all(a["instances"][-1][k] == b["instances"][current][k]
                            for k in ("instance_id", "created_at", "original_instance_id"))
                    and b["current_instance_id"] == b["instances"][-1]["instance_id"],
                    "Unauthorized resident role change")
            if replacing:
                original = a["current_instance_id"] if action["action"].startswith("reconstruct") else None
                require(b["instances"][-1]["original_instance_id"] == original, "Rotation is not recovery")
    ingest = prior and not stopping
    require(len(history) == len(old["role_history"]) + int(bool(ingest)), "Out-of-order role event")
    if ingest:
        require(not active and not terminal, "Record one dispatch result before continuing")
        _ingest(old, new, root)
    else:
        require(new.get("candidate") == old.get("candidate") and life.get("verdict") == before.get("verdict")
                and new.get("candidate_attempt") == old.get("candidate_attempt"), "Uncorrelated candidate or verdict")
        if active:
            validate_dispatch(new, action, root)
    if not terminal:
        if batch:
            expected_phase = "judging" if new["integration"] else "working"
        else:
            decision = (life["verdict"] or {}).get("decision")
            expected_phase = "working" if not new["candidate"] or decision == "REPAIR_REQUIRED" else "judging"
        require(new["phase"] == expected_phase, "Phase contradicts next authorized action")
    if life:
        for event in life["events"][len(before["events"]):]:
            if event["event_type"] == "dispatch_published":
                require(active and event["dispatch_id"] == active["dispatch_id"], "Uncorrelated dispatch event")
            elif event["dispatch_id"]:
                require(ingest and event["dispatch_id"] == prior["dispatch_id"], "Uncorrelated result event")
        repairing = bool(ingest and prior["role"] == "worker" and old["candidate"] and history[-1]["status"] == "completed")
        require(new["candidate_attempt"] == old["candidate_attempt"] + int(bool(
            ingest and prior["role"] == "worker" and history[-1]["status"] == "completed"))
            and (repairing or life["candidate_transition"] == before["candidate_transition"]),
            "Unexpected candidate transition")
        if ingest and prior["role"] == "judge":
            require(new["candidate"] == old["candidate"], "Judge cannot change candidate")
    retrying = active and old["role_history"] and old["role_history"][-1]["status"] in ("failed", "lost")
    previous = old["retry_accounting"]
    require(all(retry[k] == previous[k] for k in ("semantic_repair_limit", "infrastructure_retry_limit"))
            and retry["infrastructure_retries"] == previous["infrastructure_retries"] + int(bool(retrying))
            and (not batch or retry["semantic_repairs"] == 0), "Retry accounting contradicts dispatch")
    if active:
        return _dispatch_operation(active)
    if batch and new["scheduled"] != old["scheduled"]:
        return {"action": "start_children", "children": new["scheduled"][len(old["scheduled"]):]}
    if new.get("integrating") and not old.get("integrating"):
        return {"action": "integrate", "inputs_sha256": new["integrating"]}
    return None
