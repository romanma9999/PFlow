"""Judge results and authorization of recorded acceptance."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .assignments import _require_unique_ids, _validate_judge_assignment
from .criteria import check_source
from .candidates import candidate_key, validate_candidate_git
from .documents import ExecutionValidationError, file_digest, judge_verdict_payload, read_json
from .evidence import _resolve_artifact, reuse_ineligibility


def validate_judge_exchange(
    assignment: dict[str, Any],
    result: dict[str, Any],
    *,
    repo_root: Path | None = None,
    require_checkout: bool = False,
) -> None:
    receipts = _validate_judge_assignment(
        assignment,
        repo_root=repo_root,
        require_checkout=require_checkout,
    )
    payload = judge_verdict_payload(result)
    envelope_bindings = {
        "run_id": assignment["run_id"],
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "judge_id": assignment["judge_id"],
        "role_instance_id": assignment["role_instance_id"],
        "audit_type": assignment["audit_type"],
    }
    for key, expected in envelope_bindings.items():
        if result[key] != expected:
            raise ExecutionValidationError(f"Judge result {key} does not match assignment")
    if candidate_key(result["candidate_identity"]) != candidate_key(assignment["candidate_identity"]):
        raise ExecutionValidationError("Judge result envelope does not match the assigned candidate")
    if result["status"] == "INFRA_FAILURE":
        return
    if payload is None:
        raise ExecutionValidationError("Semantic judge result lacks its canonical verdict payload")
    bindings = {
        "run_id": assignment["run_id"],
        "dispatch_id": assignment["dispatch_id"],
        "assignment_digest": assignment["assignment_digest"],
        "judge_id": assignment["judge_id"],
        "role_instance_id": assignment["role_instance_id"],
        "audit_type": assignment["audit_type"],
    }
    for key, expected in bindings.items():
        if payload[key] != expected:
            raise ExecutionValidationError(f"Judge verdict {key} does not match assignment")
        if payload[key] != result[key]:
            raise ExecutionValidationError(f"Judge verdict {key} contradicts its result envelope")
    if candidate_key(payload["candidate_identity"]) != candidate_key(assignment["candidate_identity"]):
        raise ExecutionValidationError("Judge verdict does not match the assigned exact candidate")
    if candidate_key(payload["candidate_identity"]) != candidate_key(result["candidate_identity"]):
        raise ExecutionValidationError("Judge verdict candidate contradicts its result envelope")
    if repo_root is not None:
        validate_candidate_git(payload["candidate_identity"], repo_root)
    _require_unique_ids(
        [{"id": item["criterion_id"]} for item in payload["criterion_evidence"]],
        "Verdict criterion evidence",
    )
    _require_unique_ids(
        [{"id": item["check_id"]} for item in payload["check_results"]],
        "Verdict check result",
    )
    _require_unique_ids(
        [{"id": item["finding_id"]} for item in payload["actionable_findings"]],
        "Verdict finding",
    )
    known_criteria = {item["id"] for item in assignment["acceptance_criteria"]}
    check_by_id = {item["id"]: item for item in assignment["required_checks"]}
    known_checks = set(check_by_id)
    assigned_evidence = {
        item["check_id"]: item
        for item in assignment["check_evidence_refs"]
    }
    if any(item["criterion_id"] not in known_criteria for item in payload["criterion_evidence"]):
        raise ExecutionValidationError("Verdict evidence references an unknown criterion")
    if any(item["check_id"] not in known_checks for item in payload["check_results"]):
        raise ExecutionValidationError("Verdict result references an unknown required check")
    if any(item["criterion_id"] not in known_criteria for item in payload["actionable_findings"]):
        raise ExecutionValidationError("Verdict finding references an unknown criterion")
    for item in payload["check_results"]:
        if item["execution"] == "reused":
            reference = assigned_evidence.get(item["check_id"])
            if not reference or reference["artifact_ref"] != item["evidence_ref"]:
                raise ExecutionValidationError(
                    "Reused judge evidence is not an assigned immutable check record"
                )
            receipt = receipts.get(item["check_id"])
            if receipt is None:
                raise ExecutionValidationError("Reusing check evidence requires repository verification")
            if "expected" not in reference:
                raise ExecutionValidationError("Missing reuse expectations. Rerun the check.")
            reason = reuse_ineligibility(receipt, **reference["expected"])
            if reason:
                raise ExecutionValidationError(f"Cannot reuse check {item['check_id']}: {reason}")
        if item["execution"] == "deferred" and check_by_id[item["check_id"]]["stage"] != "ci":
            raise ExecutionValidationError("Only CI-stage checks may be deferred")
    complete_audit = assignment["audit_type"] in {
        "initial_full",
        "required_full",
        "integrated_full",
    }
    if complete_audit:
        observed_criteria = [item["criterion_id"] for item in payload["criterion_evidence"]]
        observed_checks = [item["check_id"] for item in payload["check_results"]]
        if set(observed_criteria) != known_criteria or len(observed_criteria) != len(known_criteria):
            raise ExecutionValidationError("Complete audit lacks evidence for every criterion")
        if set(observed_checks) != known_checks or len(observed_checks) != len(known_checks):
            raise ExecutionValidationError("Complete audit lacks a result for every required check")
    if result["status"] == "PASS":
        expected_criteria = [item["id"] for item in assignment["acceptance_criteria"]]
        observed_criteria = [item["criterion_id"] for item in payload["criterion_evidence"]]
        if (
            len(observed_criteria) != len(set(observed_criteria))
            or set(observed_criteria) != set(expected_criteria)
            or any(
                item["status"] != "satisfied" or not item["direct_evidence"].strip()
                for item in payload["criterion_evidence"]
            )
        ):
            raise ExecutionValidationError("PASS lacks direct evidence for every criterion")
        expected_checks = [item["id"] for item in assignment["required_checks"]]
        observed_checks = [item["check_id"] for item in payload["check_results"]]
        if (
            len(observed_checks) != len(set(observed_checks))
            or set(observed_checks) != set(expected_checks)
            or any(
                (
                    item["status"] != "passed"
                    and not (
                        check_by_id[item["check_id"]]["stage"] == "ci"
                        and item["status"] == "not_run"
                        and item["execution"] == "deferred"
                    )
                )
                or not item["direct_evidence"].strip()
                for item in payload["check_results"]
            )
        ):
            raise ExecutionValidationError("PASS lacks a satisfied result for every required check")
        if payload["actionable_findings"] or not payload["checkout_clean"]:
            raise ExecutionValidationError("PASS requires no findings and an unchanged judge checkout")
    if result["status"] == "FAIL" and not payload["actionable_findings"]:
        raise ExecutionValidationError("REPAIR_REQUIRED lacks actionable findings")
    if not payload["checkout_clean"]:
        raise ExecutionValidationError("Semantic judge verdict requires an unchanged checkout")


def _artifact_is_recorded(
    run: dict[str, Any], *, kind: str, path: str, digest: str
) -> bool:
    return any(
        item.get("kind") == kind
        and item.get("path") == path
        and item.get("sha256") == digest
        for item in run.get("artifact_refs", [])
        if isinstance(item, dict)
    )


def _authoritative_judge_is_recorded(
    run: dict[str, Any],
    assignment: dict[str, Any],
    result: dict[str, Any],
    *,
    assignment_ref: str,
    assignment_digest: str,
    result_ref: str,
    result_digest: str,
) -> bool:
    history = run.get("role_history")
    if not isinstance(history, list) or not history or not isinstance(history[-1], dict):
        return False
    event = history[-1]
    if (
        event.get("role") != "judge"
        or event.get("status") != "completed"
        or event.get("dispatch_id") != assignment.get("dispatch_id")
        or event.get("assignment_ref") != assignment_ref
        or event.get("result_ref") != result_ref
    ):
        return False
    return _artifact_is_recorded(
        run, kind="assignment", path=assignment_ref, digest=assignment_digest
    ) and _artifact_is_recorded(
        run, kind="result", path=result_ref, digest=result_digest
    )


def acceptance_authorized(run: dict[str, Any], repo_root: Path) -> bool:
    if run.get("outcome") != "accepted" or run.get("phase") != "terminal":
        return False
    acceptance = run.get("acceptance")
    candidate = run.get("candidate")
    if not isinstance(acceptance, dict) or not isinstance(candidate, dict):
        return False
    if candidate_key(acceptance["candidate_identity"]) != candidate_key(candidate):
        return False
    assignment_path = _resolve_artifact(
        repo_root, run["run_folder"], acceptance["judge_assignment_ref"]
    )
    result_path = _resolve_artifact(
        repo_root, run["run_folder"], acceptance["judge_result_ref"]
    )
    if file_digest(assignment_path) != acceptance["judge_assignment_digest"]:
        return False
    if file_digest(result_path) != acceptance["judge_result_digest"]:
        return False
    assignment = read_json(assignment_path)
    result = read_json(result_path)
    if run.get("state_version") == 3:
        check_source(assignment, run)
        verdict = run["lifecycle"]["verdict"]
        if (not verdict or verdict["sha256"] != acceptance["judge_result_digest"]
                or verdict["artifact_ref"] != acceptance["judge_result_ref"]
                or assignment["audit_type"] == "integrated_full"):
            return False
    if assignment.get("run_id") != run.get("run_id") or assignment.get("run_folder") != run["run_folder"]:
        return False
    validate_judge_exchange(assignment, result, repo_root=repo_root)
    if not _authoritative_judge_is_recorded(
        run,
        assignment,
        result,
        assignment_ref=acceptance["judge_assignment_ref"],
        assignment_digest=acceptance["judge_assignment_digest"],
        result_ref=acceptance["judge_result_ref"],
        result_digest=acceptance["judge_result_digest"],
    ):
        return False
    payload = judge_verdict_payload(result)
    if result["status"] != "PASS" or payload is None:
        return False
    return candidate_key(payload["candidate_identity"]) == candidate_key(candidate)
