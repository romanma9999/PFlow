"""Check receipts, digest verification and eligibility for reuse."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

from .candidates import candidate_key, repository_root
from .documents import ExecutionValidationError, file_digest, read_json_snapshot, validate_schema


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


def reuse_expectations(argv: list[str], tags: list[str], artifacts: list[str]) -> dict[str, Any]:
    """Capture the approved request independently of any candidate receipt."""
    return {
        "expected_command_digest": canonical_digest(argv),
        "environment_fingerprint": environment_fingerprint(tags),
        "expected_artifacts": sorted(artifacts),
    }


def validate_receipt(evidence: dict[str, Any], candidate: dict[str, Any], expected_procedure: str) -> str | None:
    """Reject malformed records and distinguish stale, well-formed records."""
    validate_schema(evidence, "check_evidence")
    if canonical_digest(evidence["executed_argv"]) != evidence["executed_command_digest"]:
        raise ExecutionValidationError("Check evidence command digest mismatch")
    if candidate_key(evidence["candidate_identity"]) != candidate_key(candidate):
        return "stale_candidate"
    if evidence["procedure_digest"] != expected_procedure:
        return "stale_procedure"
    return None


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
    expected_artifacts: list[str] | None = None,
) -> str | None:
    """Return None when exact evidence is reusable, otherwise a stable reason."""
    try:
        stale = validate_receipt(evidence, candidate, expected_procedure_digest)
    except ExecutionValidationError:
        return "corrupt"
    if stale:
        return stale
    return reuse_ineligibility(evidence, expected_command_digest, environment_fingerprint, expected_artifacts or [])


def reuse_ineligibility(evidence, expected_command_digest, environment_fingerprint, expected_artifacts):
    """Both consumers have already validated the receipt, candidate and procedure."""
    if evidence["executed_command_digest"] != expected_command_digest:
        return "stale_procedure"
    if evidence["environment_fingerprint"] != environment_fingerprint:
        return "stale_environment"
    if sorted(a["path"] for a in evidence["produced_artifacts"]) != sorted(expected_artifacts):
        return "stale_procedure"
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
    evidence, data = read_json_snapshot(path)
    if hashlib.sha256(data).hexdigest() != evidence_ref["sha256"]:
        raise ExecutionValidationError("Check evidence artifact digest mismatch")
    stale = validate_receipt(evidence, candidate, procedure_digest(check["procedure"]))
    if evidence["check_id"] != check["id"] or evidence["check_id"] != evidence_ref["check_id"]:
        raise ExecutionValidationError("Check evidence ID does not match its assignment")
    if stale == "stale_candidate":
        raise ExecutionValidationError("Check evidence is bound to a different candidate")
    if stale:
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
