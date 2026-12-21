"""Check receipts, digest verification and eligibility for reuse."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .candidates import candidate_key, repository_root
from .documents import ExecutionValidationError, file_digest, read_json, validate_schema


def procedure_digest(procedure: str) -> str:
    normalized = " ".join(procedure.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def check_evidence_reuse_reason(
    evidence: dict[str, Any],
    *,
    candidate: dict[str, Any],
    expected_procedure_digest: str,
    expected_command_digest: str,
    environment_fingerprint: str,
) -> str | None:
    """Return None when exact evidence is reusable, otherwise a stable reason."""
    try:
        validate_schema(evidence, "check_evidence")
    except ExecutionValidationError:
        return "corrupt"
    if candidate_key(evidence["candidate_identity"]) != candidate_key(candidate):
        return "stale_candidate"
    if evidence["procedure_digest"] != expected_procedure_digest:
        return "stale_procedure"
    if evidence["executed_command_digest"] != expected_command_digest:
        return "stale_procedure"
    if evidence["environment_fingerprint"] != environment_fingerprint:
        return "stale_environment"
    return reuse_ineligibility(evidence)


def reuse_ineligibility(evidence: dict[str, Any]) -> str | None:
    """Both callers have already validated the receipt and its candidate binding."""
    if evidence["status"] != "passed" or evidence["exit_status"] != 0:
        return "insufficient"
    if not evidence["deterministic"] or not evidence["reuse_eligible"]:
        return "nondeterministic"
    return None


def _resolve_artifact(repo_root: Path, run_folder: str, reference: str) -> Path:
    root = repository_root(repo_root)
    run_root = (root / run_folder).resolve()
    path = Path(reference)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve()
    try:
        resolved.relative_to(run_root)
    except ValueError as exc:
        raise ExecutionValidationError("Execution artifact reference escapes the run folder") from exc
    if not resolved.is_file():
        raise ExecutionValidationError(f"Execution artifact is missing: {reference}")
    return resolved


def validate_check_evidence_reference(
    repo_root: Path,
    *,
    run_folder: str,
    evidence_ref: dict[str, Any],
    candidate: dict[str, Any],
    check: dict[str, Any],
) -> dict[str, Any]:
    path = _resolve_artifact(repo_root, run_folder, evidence_ref["artifact_ref"])
    if file_digest(path) != evidence_ref["sha256"]:
        raise ExecutionValidationError("Check evidence artifact digest mismatch")
    evidence = read_json(path)
    validate_schema(evidence, "check_evidence")
    if evidence["check_id"] != check["id"] or evidence["check_id"] != evidence_ref["check_id"]:
        raise ExecutionValidationError("Check evidence ID does not match its assignment")
    if candidate_key(evidence["candidate_identity"]) != candidate_key(candidate):
        raise ExecutionValidationError("Check evidence is bound to a different candidate")
    if evidence["procedure_digest"] != procedure_digest(check["procedure"]):
        raise ExecutionValidationError("Check evidence procedure is stale")
    if evidence["stage"] != check["stage"] or evidence["lifecycle"] != check["lifecycle"]:
        raise ExecutionValidationError("Check evidence stage or lifecycle contradicts the plan")
    validate_evidence_outputs(repo_root, run_folder, evidence)
    return evidence


def validate_evidence_outputs(repo_root: Path, run_folder: str, evidence: dict[str, Any]) -> None:
    for artifact in (evidence["stdout"], evidence["stderr"], *evidence["produced_artifacts"]):
        artifact_path = _resolve_artifact(repo_root, run_folder, artifact["path"])
        if artifact_path.stat().st_size != artifact["size_bytes"]:
            raise ExecutionValidationError("Check evidence artifact size mismatch")
        if file_digest(artifact_path) != artifact["sha256"]:
            raise ExecutionValidationError("Check evidence output digest mismatch")
