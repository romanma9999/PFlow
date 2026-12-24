"""Public execution API for skill scripts and existing installations.

Implementations live in rflow_runtime. Keep document dispatch here so that
the individual validators never need to import this entry point.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from rflow_config import ALIASES, execution_settings
from rflow_project import CONFIG, PATHS, WORKTREES, bind_schema
from rflow_timestamp import TimestampError, parse_timestamp
from rflow_runtime.assignments import (
    FORBIDDEN_JUDGE_INPUT_KEYS,
    FORBIDDEN_ROLE_KEYS,
    validate_assignment_digest,
    validate_judge_assignment,
    validate_worker_assignment,
    validate_worker_exchange,
)
from rflow_runtime.candidates import (
    candidate_from_git,
    candidate_key,
    repository_identity,
    repository_root,
    validate_candidate_git,
    validate_linear_descendant_transition,
)
from rflow_runtime.documents import (
    DEFAULT_SCHEMA_STORE,
    EXECUTION_SCHEMAS,
    ExecutionValidationError,
    RFLOW_FORMAT_CHECKER,
    SCHEMA_ROOT,
    SchemaStore,
    canonical_json_bytes,
    document_digest,
    file_digest,
    judge_verdict_payload,
    read_json,
    read_json_snapshot,
    validate_schema,
)
from rflow_runtime.evidence import (
    check_evidence_reuse_reason,
    reuse_expectations,
    procedure_digest,
    validate_check_evidence_reference,
)
from rflow_runtime.lessons import (
    EXECUTOR_PAIN_ROLES,
    JUDGE_PAIN_ROLES,
    PAIN_EVENT_PATH,
    PAIN_EVENT_SUMMARY,
    PAIN_EVENT_TYPE,
    PAIN_STORE_RELATIVE,
    PainStoreWriteError,
    create_pain_record,
    record_lesson,
    current_invocation_pain_paths,
    invocation_pain_baseline,
    mirror_material_events,
    pain_event_paths,
    pain_store_launch_context,
    render_pain_files_created,
    resolve_pain_store_path,
    validate_material_events,
)
from rflow_runtime.lifecycle import append_transition_once, transition_identity
from rflow_runtime.recovery import (
    WorkerRecovery,
    judge_failure_action,
    recover_worker_failure,
    required_full_audit_action,
    role_recovery_action,
)
from rflow_runtime.roles import (
    DEFAULT_WORKER_EFFORT,
    DEFAULT_WORKER_MODEL,
    WORKER_MODEL_ALIASES,
    WORKER_REASONING_EFFORTS,
    WorkerRuntimeInvocation,
    effective_strict_judge,
    effective_worker_runtime,
    parse_worker_runtime_invocation,
    resolve_resume_worker_runtime,
    worker_runtime_config,
    worker_spawn_parameters,
)
from rflow_runtime.transitions import next_action, validate_transition
from rflow_runtime.criteria import freeze_source
from rflow_runtime.ownership import integration_digest
from rflow_runtime.runs import validate_batch_run, validate_execution_run
from rflow_runtime.verdicts import acceptance_authorized, validate_judge_exchange


def validate_document(document: dict[str, Any], *, repo_root: Path | None = None) -> str:
    kind = validate_schema(document)
    if kind == "worker_assignment":
        validate_worker_assignment(document, repo_root=repo_root)
    elif kind == "judge_assignment":
        validate_judge_assignment(document, repo_root=repo_root)
    elif kind == "candidate_identity" and repo_root is not None:
        validate_candidate_git(document, repo_root)
    elif kind == "execution_run":
        validate_execution_run(document, repo_root=repo_root)
    elif kind == "batch_run":
        validate_batch_run(document, repo_root=repo_root)
    return kind
