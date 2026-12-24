"""Resident role history, transitions and audit invariants."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from rflow_timestamp import parse_timestamp

from .candidates import validate_linear_descendant_transition
from .documents import (
    ExecutionValidationError,
    canonical_json_bytes,
    file_digest,
    judge_verdict_payload,
    read_json,
)
from .evidence import _resolve_artifact
from .roles import effective_strict_judge
from .verdicts import _artifact_is_recorded


def transition_identity(event: dict[str, Any]) -> str:
    payload = {key: value for key, value in event.items() if key != "transition_id"}
    return f"tr-{hashlib.sha256(canonical_json_bytes(payload)).hexdigest()[:32]}"


def append_transition_once(run: dict[str, Any], event: dict[str, Any]) -> bool:
    """Idempotently stage one durable lifecycle transition in a complete state value."""
    expected = transition_identity(event)
    if event.get("transition_id") != expected:
        raise ExecutionValidationError("Lifecycle transition ID is not content-stable")
    events = run.get("lifecycle", {}).get("events")
    if not isinstance(events, list):
        raise ExecutionValidationError("Current run lacks lifecycle event storage")
    for recorded in events:
        if recorded.get("transition_id") != expected:
            continue
        if recorded != event:
            raise ExecutionValidationError("Lifecycle transition ID was reused for different content")
        return False
    events.append(event)
    return True


def _validate_lifecycle_event_semantics(event: dict[str, Any]) -> None:
    event_type = event["event_type"]
    role = event["role"]
    logical_role_id = event["logical_role_id"]
    role_instance_id = event["role_instance_id"]
    dispatch_id = event["dispatch_id"]
    orchestrator_events = {"candidate_accepted", "terminal_published"}
    judge_events = {"judge_replaced", "verdict_published", "delta_audit", "full_audit"}
    worker_events = {"repair_published"}
    dispatch_events = {"dispatch_published", "verdict_published", "repair_published", "delta_audit", "full_audit"}

    if event_type in orchestrator_events:
        if (
            role != "orchestrator"
            or logical_role_id is not None
            or role_instance_id is not None
            or dispatch_id is not None
        ):
            raise ExecutionValidationError(
                f"{event_type} must be an orchestrator-owned terminal transition"
            )
        return
    if role not in {"worker", "judge"} or logical_role_id != role or role_instance_id is None:
        raise ExecutionValidationError(
            f"{event_type} requires one exact resident role identity"
        )
    if event_type in judge_events and role != "judge":
        raise ExecutionValidationError(f"{event_type} is judge-only")
    if event_type in worker_events and role != "worker":
        raise ExecutionValidationError(f"{event_type} is worker-only")
    if event_type in dispatch_events and dispatch_id is None:
        raise ExecutionValidationError(f"{event_type} requires a dispatch binding")
    if event_type not in dispatch_events and dispatch_id is not None:
        raise ExecutionValidationError(f"{event_type} cannot carry a dispatch binding")


def _dispatch_event_matches(
    dispatch: dict[str, Any], event: dict[str, Any] | None
) -> bool:
    return isinstance(event, dict) and all(
        event.get(key) == dispatch.get(key)
        for key in ("role", "logical_role_id", "role_instance_id", "dispatch_id")
    )


def _validate_current_lifecycle(
    run: dict[str, Any], *, repo_root: Path | None = None
) -> None:
    if run.get("state_version") not in (2, 3):
        return
    strict_judge = effective_strict_judge(run)
    lifecycle = run["lifecycle"]
    updated_at = parse_timestamp(run["updated_at"])
    if (
        run["outcome"] == "running"
        and lifecycle["deadline_at"] is not None
        and updated_at >= parse_timestamp(lifecycle["deadline_at"])
    ):
        raise ExecutionValidationError("Running state was published after its execution deadline")
    worker = lifecycle["resident_worker"]
    judge = lifecycle["resident_judge"]
    if worker["logical_role_id"] != "worker" or judge["logical_role_id"] != "judge":
        raise ExecutionValidationError("Resident logical role IDs must remain worker and judge")
    for label, role in (("worker", worker), ("judge", judge)):
        instance_ids = [item["instance_id"] for item in role["instances"]]
        if len(instance_ids) != len(set(instance_ids)):
            raise ExecutionValidationError(f"Resident {label} instance IDs must be unique")
        if role["current_instance_id"] not in instance_ids:
            raise ExecutionValidationError(f"Resident {label} current instance is not recorded")
        current = next(
            item for item in role["instances"] if item["instance_id"] == role["current_instance_id"]
        )
        if current["state"] != role["state"]:
            raise ExecutionValidationError(f"Resident {label} state contradicts its current instance")
        reconstructed = [
            item for item in role["instances"] if item["original_instance_id"] is not None
        ]
        if len(reconstructed) != role["reconstruction_count"]:
            raise ExecutionValidationError(f"Resident {label} reconstruction identity is inconsistent")
        for item in reconstructed:
            if item["original_instance_id"] not in instance_ids:
                raise ExecutionValidationError(f"Resident {label} reconstruction source is not recorded")
            if item["original_instance_id"] == item["instance_id"]:
                raise ExecutionValidationError(f"Resident {label} cannot reconstruct itself")
        for item in role["instances"]:
            created_at = parse_timestamp(item["created_at"])
            if created_at > updated_at:
                raise ExecutionValidationError(
                    f"Resident {label} instance is created after the state update"
                )
            closed_at = item["closed_at"]
            if item["state"] in {"closed", "replaced"}:
                if closed_at is None:
                    raise ExecutionValidationError(
                        f"Resident {label} closed/replaced instance lacks closed_at"
                    )
                if parse_timestamp(closed_at) < created_at:
                    raise ExecutionValidationError(
                        f"Resident {label} instance closes before it is created"
                    )
                if parse_timestamp(closed_at) > updated_at:
                    raise ExecutionValidationError(
                        f"Resident {label} instance closes after the state update"
                    )
            elif closed_at is not None:
                raise ExecutionValidationError(
                    f"Resident {label} live instance cannot carry closed_at"
                )
            if item["instance_id"] != role["current_instance_id"] and item["state"] not in {
                "closed",
                "replaced",
            }:
                raise ExecutionValidationError(
                    f"Resident {label} non-current instance must be closed or replaced"
                )
    if worker["rotation_count"] != 0:
        raise ExecutionValidationError("The resident worker cannot be rotated by strict judge behavior")
    if len(worker["instances"]) != 1 + worker["reconstruction_count"]:
        raise ExecutionValidationError("Resident worker count violates the one-reconstruction limit")
    if len(judge["instances"]) != 1 + judge["rotation_count"] + judge["reconstruction_count"]:
        raise ExecutionValidationError("Resident judge count contradicts rotation and reconstruction evidence")
    if not strict_judge and judge["rotation_count"]:
        raise ExecutionValidationError("Judge rotation is allowed only when strict_judge is enabled")
    events = lifecycle["events"]
    transition_ids: set[str] = set()
    previous_event_time = None
    for event in events:
        transition_id = event["transition_id"]
        if transition_id in transition_ids:
            raise ExecutionValidationError("Duplicate lifecycle transition replay is not allowed")
        transition_ids.add(transition_id)
        if transition_id != transition_identity(event):
            raise ExecutionValidationError("Lifecycle transition ID is not content-stable")
        event_time = parse_timestamp(event["occurred_at"])
        if event_time > updated_at:
            raise ExecutionValidationError("Lifecycle event occurs after the state update")
        if previous_event_time is not None and event_time < previous_event_time:
            raise ExecutionValidationError("Lifecycle events must remain in chronological order")
        previous_event_time = event_time
        _validate_lifecycle_event_semantics(event)
    creation_events = [
        event
        for event in events
        if event["event_type"] in {"role_created", "role_reconstructed", "judge_replaced"}
    ]
    created_instances = [(event["role"], event["role_instance_id"]) for event in creation_events]
    expected_instances = [
        (label, item["instance_id"])
        for label, role in (("worker", worker), ("judge", judge))
        for item in role["instances"]
    ]
    if len(created_instances) != len(set(created_instances)) or set(created_instances) != set(
        expected_instances
    ):
        raise ExecutionValidationError(
            "Every resident role instance requires exactly one durable creation transition"
        )
    creation_positions = {
        (event["role"], event["role_instance_id"]): index
        for index, event in enumerate(events)
        if event["event_type"] in {"role_created", "role_reconstructed", "judge_replaced"}
    }
    for index, event in enumerate(events):
        if event["dispatch_id"] is not None and creation_positions[
            (event["role"], event["role_instance_id"])
        ] >= index:
            raise ExecutionValidationError("A role cannot dispatch before its durable creation")
    reconstructed_ids = {
        (label, item["instance_id"])
        for label, role in (("worker", worker), ("judge", judge))
        for item in role["instances"]
        if item["original_instance_id"] is not None
    }
    reconstruction_event_ids = {
        (event["role"], event["role_instance_id"])
        for event in events
        if event["event_type"] == "role_reconstructed"
    }
    if reconstruction_event_ids != reconstructed_ids:
        raise ExecutionValidationError("Role reconstruction counters contradict lifecycle events")
    replacement_ids = {
        item["instance_id"]
        for item in judge["instances"][1:]
        if item["original_instance_id"] is None
    }
    replacement_event_ids = {
        event["role_instance_id"]
        for event in events
        if event["event_type"] == "judge_replaced"
    }
    if replacement_event_ids != replacement_ids or len(replacement_ids) != judge["rotation_count"]:
        raise ExecutionValidationError("Strict judge rotation count contradicts lifecycle events")
    dispatch_events = {
        event["transition_id"]: event
        for event in events
        if event["event_type"] == "dispatch_published"
    }
    active = run["active_dispatch"]
    if isinstance(active, dict):
        required = {"transition_id", "logical_role_id", "role_instance_id", "audit_type"}
        if not required.issubset(active):
            raise ExecutionValidationError("Current active dispatch lacks resident lifecycle bindings")
        role = worker if active["role"] == "worker" else judge
        if (
            active["logical_role_id"] != role["logical_role_id"]
            or active["role_instance_id"] != role["current_instance_id"]
            or role["state"] != "active"
        ):
            raise ExecutionValidationError("Active dispatch is not bound to the active resident role")
        if active["role"] == "worker" and active["audit_type"] is not None:
            raise ExecutionValidationError("Worker dispatch cannot carry an audit type")
        if active["role"] == "judge" and active["audit_type"] is None:
            raise ExecutionValidationError("Judge dispatch requires an audit type")
        dispatch_event = dispatch_events.get(active["transition_id"])
        if not _dispatch_event_matches(active, dispatch_event):
            raise ExecutionValidationError(
                "Active dispatch lacks its exact durable dispatch transition"
            )
    for event in run["role_history"]:
        required = {"transition_id", "logical_role_id", "role_instance_id", "audit_type", "decision"}
        if not required.issubset(event):
            raise ExecutionValidationError("Current role history lacks resident lifecycle bindings")
        role = worker if event["role"] == "worker" else judge
        if event["logical_role_id"] != event["role"] or event["role_instance_id"] not in {
            item["instance_id"] for item in role["instances"]
        }:
            raise ExecutionValidationError("Role history references an unknown resident identity")
        if event["role"] == "worker" and (
            event["audit_type"] is not None or event["decision"] is not None
        ):
            raise ExecutionValidationError("Worker history cannot carry judge audit semantics")
        if event["role"] == "judge" and event["audit_type"] is None:
            raise ExecutionValidationError("Judge history requires an audit type")
        dispatch_event = dispatch_events.get(event["transition_id"])
        if not _dispatch_event_matches(event, dispatch_event):
            raise ExecutionValidationError(
                "Role history lacks its exact durable dispatch transition"
            )
        if (
            run["state_version"] == 2
            and role["reconstruction_count"] == 1
            and event["role_instance_id"] == role["current_instance_id"]
            and event["status"] in {"failed", "blocked", "lost"}
            and run["outcome"] == "running"
        ):
            raise ExecutionValidationError(
                f"Reconstructed resident {event['role']} failed again; the run must terminate"
            )
    if run["state_version"] == 3:
        issued = [e["dispatch_id"] for e in events if e["event_type"] == "dispatch_published"]
        observed = [h["dispatch_id"] for h in run["role_history"]]
        if active:
            observed.append(active["dispatch_id"])
        if len(issued) != len(set(issued)) or (issued != observed and not (
                run["outcome"] in ("blocked", "failed") and issued[:-1] == observed)):
            raise ExecutionValidationError("Missing, repeated or out-of-order dispatch")
        if {i["instance_id"] for i in worker["instances"]} & {i["instance_id"] for i in judge["instances"]}:
            raise ExecutionValidationError("Worker and judge identities must be independent")
        for label, role in (("worker", worker), ("judge", judge)):
            if run["phase"] != "terminal":
                expected = "active" if active and active["role"] == label else "parked"
                if role["state"] != expected:
                    raise ExecutionValidationError("Resident activity contradicts dispatch")
    transition = lifecycle["candidate_transition"]
    if run["retry_accounting"]["semantic_repairs"]:
        if transition is None or run["candidate"] is None:
            raise ExecutionValidationError("Semantic repair state lacks its exact candidate transition")
        if transition["current_commit"] != run["candidate"]["candidate_commit"]:
            raise ExecutionValidationError("Repair transition does not end at the current candidate")
        if transition["previous_commit"] == transition["current_commit"]:
            raise ExecutionValidationError("Repair transition must contain at least one new commit")
        if repo_root is not None:
            validate_linear_descendant_transition(
                repo_root,
                previous_commit=transition["previous_commit"],
                current_commit=transition["current_commit"],
            )
    repair_events = sum(event["event_type"] == "repair_published" for event in events)
    if repair_events != run["retry_accounting"]["semantic_repairs"]:
        raise ExecutionValidationError("Semantic repair counter contradicts lifecycle events")
    verdict = lifecycle["verdict"]
    if verdict is not None:
        if verdict["decision"] == "REPAIR_REQUIRED" and not verdict["active_finding_ids"]:
            raise ExecutionValidationError("Repair-required lifecycle verdict lacks active findings")
        if verdict["decision"] == "ACCEPT" and (
            verdict["active_finding_ids"] or verdict["active_criterion_ids"]
        ):
            raise ExecutionValidationError("Accepted lifecycle verdict cannot retain active findings")
        if not _artifact_is_recorded(
            run,
            kind="result",
            path=verdict["artifact_ref"],
            digest=verdict["sha256"],
        ):
            raise ExecutionValidationError("Lifecycle verdict is not an immutable recorded result")
        verdict_events = [
            event
            for event in events
            if event["event_type"] == "verdict_published"
            and event["dispatch_id"] == verdict["dispatch_id"]
            and event["role_instance_id"] == verdict["role_instance_id"]
        ]
        if len(verdict_events) != 1:
            raise ExecutionValidationError(
                "Current verdict requires exactly one durable publication transition"
            )
        matching_dispatches = [
            event
            for event in events
            if event["event_type"] == "dispatch_published"
            and event["dispatch_id"] == verdict["dispatch_id"]
            and event["role_instance_id"] == verdict["role_instance_id"]
        ]
        if len(matching_dispatches) != 1 or events.index(matching_dispatches[0]) >= events.index(
            verdict_events[0]
        ):
            raise ExecutionValidationError(
                "Verdict publication must follow its exact durable judge dispatch"
            )
        if repo_root is not None:
            verdict_path = _resolve_artifact(repo_root, run["run_folder"], verdict["artifact_ref"])
            if file_digest(verdict_path) != verdict["sha256"]:
                raise ExecutionValidationError("Lifecycle verdict artifact digest mismatch")
            result = read_json(verdict_path)
            payload = judge_verdict_payload(result)
            if payload is None:
                raise ExecutionValidationError("Lifecycle verdict reference has no semantic payload")
            finding_ids = [item["finding_id"] for item in payload["actionable_findings"]]
            criterion_ids = [item["criterion_id"] for item in payload["actionable_findings"]]
            if (
                payload["dispatch_id"] != verdict["dispatch_id"]
                or payload["judge_id"] != verdict["judge_id"]
                or payload["role_instance_id"] != verdict["role_instance_id"]
                or payload["audit_type"] != verdict["audit_type"]
                or payload["decision"] != verdict["decision"]
                or payload["decision_reason"] != verdict["reason"]
                or set(finding_ids) != set(verdict["active_finding_ids"])
                or set(criterion_ids) != set(verdict["active_criterion_ids"])
            ):
                raise ExecutionValidationError("Lifecycle verdict projection contradicts its artifact")
    terminal_events = [event for event in events if event["event_type"] == "terminal_published"]
    acceptance_events = [event for event in events if event["event_type"] == "candidate_accepted"]
    if run["phase"] == "terminal":
        if lifecycle["terminal_reason"] is None:
            raise ExecutionValidationError("Current terminal state requires a durable terminal reason")
        if worker["state"] != "closed" or judge["state"] != "closed":
            raise ExecutionValidationError("Terminal run must close both resident roles")
        if len(terminal_events) != 1:
            raise ExecutionValidationError(
                "Terminal run requires exactly one durable terminal-publication transition"
            )
        if events[-1]["event_type"] != "terminal_published":
            raise ExecutionValidationError("Terminal publication must be the final lifecycle transition")
        if run["outcome"] == "accepted":
            if len(acceptance_events) != 1 or lifecycle["terminal_reason"] != "accepted":
                raise ExecutionValidationError(
                    "Accepted run requires one acceptance transition and canonical terminal reason"
                )
            if verdict is None or verdict["decision"] != "ACCEPT":
                raise ExecutionValidationError("Accepted run lacks an ACCEPT lifecycle verdict")
            if verdict["role_instance_id"] != judge["current_instance_id"]:
                raise ExecutionValidationError(
                    "Accepted verdict is not bound to the final resident judge instance"
                )
        else:
            if acceptance_events:
                raise ExecutionValidationError("Non-accepted run cannot publish candidate acceptance")
            if lifecycle["terminal_reason"] != run["blocker"]:
                raise ExecutionValidationError(
                    "Termination reason must match the authoritative blocker"
                )
    elif lifecycle["terminal_reason"] is not None:
        raise ExecutionValidationError("Running lifecycle cannot publish a terminal reason")
    elif terminal_events or acceptance_events:
        raise ExecutionValidationError("Running lifecycle cannot publish terminal transitions")
