from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import secrets
import socket
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from filelock import FileLock, Timeout as FileLockTimeout
except ModuleNotFoundError as exc:  # pragma: no cover - exercised by startup integration
    raise SystemExit(
        f"Configured Python runtime is missing required module before worker startup: {exc.name}"
    ) from exc


SCRIPT_DIR = Path(__file__).resolve().parent
SHARED_SCRIPTS = SCRIPT_DIR.parents[1] / "_rflow_shared" / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

try:
    from execution_runtime import (  # noqa: E402
        DEFAULT_SCHEMA_STORE,
        ExecutionValidationError,
        canonical_json_bytes,
        file_digest,
        read_json,
        validate_batch_run,
        validate_execution_run,
        validate_judge_exchange,
        validate_worker_exchange,
    )
    from reditjson_engine import (  # noqa: E402
        ENGINE_INSTANCE_ID,
        ReditjsonError,
        classify_path,
        replace_document,
        resolve_inside_repo,
        resolve_repo_root,
    )
except ModuleNotFoundError as exc:  # pragma: no cover - exercised by startup integration
    raise SystemExit(
        f"Configured Python runtime is missing required module before worker startup: {exc.name}"
    ) from exc


PROTOCOL_VERSION = 2
MAX_REQUEST_BYTES = 4 * 1024 * 1024
from rflow_project import PATHS, WORKTREES
from rflow_config import execution_settings, resolve

WORKERS_ROOT = PATHS["runtime"] + "/tmp/reditjson/workers"
SCOPES_ROOT = PATHS["runtime"] + "/tmp/reditjson/scopes"
OWNER_TOKEN_ENV = "REDITJSON_OWNER_TOKEN"
REQUIRED_MODULES = ("jsonschema", "referencing", "filelock")


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def validate_python_runtime(configured: str) -> Path:
    path = Path(configured).absolute()
    if not path.is_file():
        raise ReditjsonError("Configured Python executable does not exist", code="python_runtime")
    try:
        if not path.samefile(Path(sys.executable).resolve()):
            raise ReditjsonError(
                "Worker must be launched by the explicitly configured Python executable",
                code="python_runtime",
            )
    except OSError as exc:
        raise ReditjsonError(f"Cannot validate configured Python executable: {exc}", code="python_runtime") from exc
    if sys.version_info[:2] < (3, 9):
        raise ReditjsonError(
            "Configured Python runtime must be Python 3.9 or newer",
            code="python_runtime",
        )
    missing = [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]
    if missing:
        raise ReditjsonError(
            f"Configured Python runtime is missing required modules: {', '.join(missing)}",
            code="python_dependencies",
        )
    return path


def _short_run_id(full_run_id: str) -> str:
    return hashlib.sha256(full_run_id.encode("utf-8")).hexdigest()[:16]


def _expected_worktree_namespace(full_run_id: str) -> str:
    return f"{WORKTREES}/{_short_run_id(full_run_id)}"


def validate_scope(
    repo_root: Path,
    *,
    execution_kind: str,
    full_run_id: str,
    run_folder: str,
    worktree_namespace: str,
) -> tuple[Path, Path]:
    if execution_kind not in {"direct", "plan", "child_plan", "batch", "rbench"}:
        raise ReditjsonError("Unsupported execution kind", code="owner_scope")
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", full_run_id) is None:
        raise ReditjsonError("Full run ID is not path-safe", code="owner_scope")
    if execution_kind == "rbench":
        if run_folder != ".rbench" or worktree_namespace != ".rbench":
            raise ReditjsonError(
                "Rbench publication must bind both owner scopes to .rbench",
                code="owner_scope",
            )
        public_root = resolve_inside_repo(
            repo_root, ".rbench", allow_missing_file=True
        ).absolute
        return public_root, public_root
    parts = run_folder.removeprefix(PATHS["prompts"]).split("/")
    group = parts[1] if len(parts) == 4 else ""
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", group) is None:
        raise ReditjsonError("Run group is not path-safe", code="owner_scope")
    expected_run = f"{PATHS['prompts']}/{group}/runs/{full_run_id}"
    if run_folder != expected_run:
        raise ReditjsonError("Run folder must bind exactly to the full run ID", code="owner_scope")
    expected_namespace = _expected_worktree_namespace(full_run_id)
    if worktree_namespace != expected_namespace:
        raise ReditjsonError("Worktree namespace does not match the full run ID", code="owner_scope")
    return (
        resolve_inside_repo(repo_root, run_folder, allow_missing_file=True).absolute,
        resolve_inside_repo(repo_root, worktree_namespace, allow_missing_file=True).absolute,
    )


def _worker_directory(repo_root: Path, full_run_id: str) -> Path:
    return (repo_root / WORKERS_ROOT / _short_run_id(full_run_id)).resolve()


def _scope_lock(repo_root: Path, execution_kind: str, full_run_id: str) -> Path:
    key = hashlib.sha256(f"{execution_kind}:{full_run_id}".encode("utf-8")).hexdigest()
    return (repo_root / SCOPES_ROOT / f"{key}.lock").resolve()


def _pid_alive(pid: Any) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _engine_fingerprint(repo_root: Path) -> str:
    paths = [
        SCRIPT_DIR / "reditjson_engine.py",
        SCRIPT_DIR / "reditjson_worker.py",
        repo_root / ".agents/skills/reditjson/rflow_json_registry.json",
        SHARED_SCRIPTS / "execution_runtime.py",
    ]
    paths.extend(sorted((SHARED_SCRIPTS / "rflow_runtime").glob("*.py")))
    paths.extend(SHARED_SCRIPTS / name for name in ("rflow_config.py", "rflow_project.py"))
    paths.extend(SHARED_SCRIPTS.glob("rflow_flags.py"))
    digest = hashlib.sha256()
    try:
        digest.update(canonical_json_bytes(execution_settings(resolve(repo_root))))
    except (OSError, ValueError) as exc:
        raise ReditjsonError(f"Invalid execution policy: {exc}", code="worker_stale") from exc
    for path in paths:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _owner_record(
    *,
    repo_root: Path,
    execution_kind: str,
    full_run_id: str,
    run_folder: str,
    worktree_namespace: str,
    python_executable: Path,
) -> dict[str, Any]:
    return {
        "version": PROTOCOL_VERSION,
        "repo_root": str(repo_root),
        "execution_kind": execution_kind,
        "full_run_id": full_run_id,
        "run_folder": run_folder,
        "worktree_namespace": worktree_namespace,
        "python_executable": str(python_executable),
    }


def _ensure_owner_record(path: Path, expected: dict[str, Any]) -> None:
    if path.exists():
        if read_json(path) != expected:
            raise ReditjsonError("Resident worker directory belongs to another execution owner", code="owner_scope")
        return
    _atomic_write_json(path, expected)


def _validate_durable_restart_state(run_root: Path, repo_root: Path) -> None:
    state_path = run_root / "run.json"
    if not state_path.exists():
        return
    state = read_json(state_path)
    if state.get("state_version") != 3:
        raise ReditjsonError("Legacy run is read-only. Inspect with rstate or start a new run.", code="durable_state")
    if state.get("kind") == "execution_run":
        # A worker may have left a clean commit that the preceding run.json has
        # not ingested yet. Durable state and Git identity must still validate,
        # but live worktree divergence is resolved by the explicit recovery path.
        validate_execution_run(
            state,
            repo_root=repo_root,
            verify_live_worktrees=False,
        )
    elif state.get("kind") == "batch_run":
        validate_batch_run(state, repo_root=repo_root, reconcile=True)
    else:
        raise ReditjsonError("Existing run.json has an unsupported kind", code="durable_state")


class ReditjsonWorker:
    def __init__(
        self,
        *,
        repo_root: Path,
        worker_dir: Path,
        execution_kind: str,
        full_run_id: str,
        run_root: Path,
        worktree_root: Path,
        owner_token: str,
        python_executable: Path,
    ) -> None:
        self.repo_root = repo_root
        self.worker_dir = worker_dir
        self.execution_kind = execution_kind
        self.full_run_id = full_run_id
        self.scope_roots = (run_root, worktree_root)
        self.run_folder = run_root.relative_to(repo_root).as_posix()
        self.worktree_namespace = worktree_root.relative_to(repo_root).as_posix()
        self.owner_token = owner_token
        self.python_executable = python_executable
        self.started_at = utc_timestamp()
        self.start_fingerprint = _engine_fingerprint(repo_root)
        self.endpoint_path = worker_dir / "endpoint.json"
        self.stop_requested = False
        self.request_count = 0

    def _owner_relative_parts(self, target: str) -> tuple[str, ...]:
        path = resolve_inside_repo(self.repo_root, target, allow_missing_file=True).absolute
        run_root = self.scope_roots[0]
        try:
            return path.relative_to(run_root).parts
        except ValueError as exc:
            raise ReditjsonError("Publication target is outside the owner run folder", code="owner_scope") from exc

    def _load_authoritative_run(self) -> dict[str, Any]:
        path = self.scope_roots[0] / "run.json"
        if not path.is_file():
            raise ReditjsonError("A role result requires an authoritative run.json", code="expected_state")
        return read_json(path)

    def _validate_owner_document(self, target: str, document: dict[str, Any]) -> None:
        parts = self._owner_relative_parts(target)
        kind = document.get("kind")
        if kind == "rbench_dispatch_evidence":
            if self.execution_kind != "rbench" or parts not in {
                ("dispatch-evidence-planning.json",),
                ("dispatch-evidence-execution.json",),
            }:
                raise ReditjsonError(
                    "Rbench evidence must publish to its fixed .rbench handback path",
                    code="owner_scope",
                )
            phase = document.get("phase")
            assignment_path = self.scope_roots[0] / f"dispatch-assignment-{phase}.json"
            if not assignment_path.is_file():
                raise ReditjsonError(
                    "Rbench evidence requires its immutable public dispatch assignment",
                    code="expected_state",
                )
            assignment = read_json(assignment_path)
            expected_target = assignment.get("evidence_output_path")
            if expected_target != target:
                raise ReditjsonError(
                    "Rbench evidence target does not match its assignment",
                    code="expected_state",
                )
            if assignment.get("publication_owner_id") != self.full_run_id:
                raise ReditjsonError(
                    "Rbench assignment does not match the publication owner",
                    code="owner_scope",
                )
            for field, assignment_field in (
                ("task_key", "task_key"),
                ("action_sha256", "action_sha256"),
                ("phase", "phase"),
                ("role", "role"),
            ):
                if document.get(field) != assignment.get(assignment_field):
                    raise ReditjsonError(
                        f"Rbench evidence {field} does not match its assignment",
                        code="expected_state",
                    )
            telemetry = document.get("telemetry", {})
            planned = telemetry.get("planned_concurrency")
            requested = telemetry.get("requested_concurrency")
            achieved = telemetry.get("achieved_concurrency")
            available = telemetry.get("available_slots")
            if planned is not None and achieved is not None and achieved > planned:
                raise ReditjsonError(
                    "Rbench achieved concurrency exceeds planned concurrency",
                    code="validation",
                )
            if planned is not None and available is not None and planned > available:
                raise ReditjsonError(
                    "Rbench planned concurrency exceeds observed available slots",
                    code="validation",
                )
            if (
                planned is not None
                and requested is not None
                and telemetry.get("capacity_degraded") != (planned < requested)
            ):
                raise ReditjsonError(
                    "Rbench capacity degradation flag contradicts telemetry",
                    code="validation",
                )
            if telemetry.get("capacity_affected_eligibility") is True:
                raise ReditjsonError(
                    "Rbench capacity cannot change semantic eligibility",
                    code="validation",
                )
            if telemetry.get("retries") != (
                telemetry.get("infrastructure_retries", 0)
                + telemetry.get("semantic_repairs", 0)
            ):
                raise ReditjsonError(
                    "Rbench total retries must equal infrastructure plus semantic retries",
                    code="validation",
                )
            lifecycle_events = document.get("lifecycle_events", [])
            if sum(item.get("event_type") == "infrastructure_retry" for item in lifecycle_events) != telemetry.get("infrastructure_retries", 0):
                raise ReditjsonError(
                    "Rbench infrastructure lifecycle events contradict telemetry",
                    code="validation",
                )
            if sum(item.get("event_type") == "semantic_repair" for item in lifecycle_events) != telemetry.get("semantic_repairs", 0):
                raise ReditjsonError(
                    "Rbench semantic lifecycle events contradict telemetry",
                    code="validation",
                )
            if telemetry.get("slot_wait_ms") and not any(
                item.get("event_type") == "capacity_wait" for item in lifecycle_events
            ):
                raise ReditjsonError(
                    "Rbench slot wait lacks a capacity-wait lifecycle event",
                    code="validation",
                )
            budgets = assignment.get("retry_budgets", {})
            if telemetry.get("infrastructure_retries", 0) > budgets.get("infrastructure", 0):
                raise ReditjsonError(
                    "Rbench infrastructure retry budget exceeded",
                    code="validation",
                )
            if telemetry.get("semantic_repairs", 0) > budgets.get("semantic_repair", 0):
                raise ReditjsonError(
                    "Rbench semantic repair budget exceeded",
                    code="validation",
                )
            if document.get("status") == "completed" and phase == "planning":
                artifacts = document.get("artifact_paths", [])
                route = document.get("selected_route")
                recommendation = document["routing_recommendation"]
                if route == "direct":
                    handoffs = [path for path in artifacts if path.endswith(".json")]
                    if (
                        len(artifacts) != 1
                        or len(handoffs) != 1
                        or recommendation["execution"] != f"rexec {handoffs[0]}"
                    ):
                        raise ReditjsonError(
                            "Direct planning recommendation must bind exactly one JSON handoff",
                            code="validation",
                        )
                if route == "single":
                    plans = [path for path in artifacts if path.endswith(".md")]
                    if (
                        len(artifacts) != 1
                        or len(plans) != 1
                        or recommendation["execution"] != f"rexecplan {plans[0]}"
                    ):
                        raise ReditjsonError(
                            "Single planning recommendation must bind exactly one Markdown plan",
                            code="validation",
                        )
                if route == "independent_batch" and (
                    len(artifacts) != 2
                    or sum(
                        path.endswith("/batch-index.md") or path == "batch-index.md"
                        for path in artifacts
                    ) != 1
                    or sum(
                        path.endswith("/independence-assessment.yml")
                        or path == "independence-assessment.yml"
                        for path in artifacts
                    ) != 1
                ):
                    raise ReditjsonError(
                        "Batch planning requires one batch index and one independence assessment",
                        code="validation",
                    )
                if route == "independent_batch":
                    batch_index = next(
                        path for path in artifacts
                        if path.endswith("/batch-index.md") or path == "batch-index.md"
                    )
                    pattern = (
                        rf"^rexecbatch --max-concurrency "
                        rf"[1-9][0-9]* {re.escape(batch_index)}$"
                    )
                    if re.fullmatch(pattern, recommendation["execution"]) is None:
                        raise ReditjsonError(
                            "Batch planning recommendation must bind the emitted batch index",
                            code="validation",
                        )
            return
        if kind in {"execution_run", "batch_run"}:
            if self.execution_kind == "rbench":
                raise ReditjsonError(
                    "Rbench publication owner cannot publish execution run state",
                    code="owner_scope",
                )
            previous = self.scope_roots[0] / "run.json"
            if previous.exists():
                existing = read_json(previous)
                if "settings" in existing and existing["settings"] != document.get("settings"):
                    raise ReditjsonError("Cannot change settings on an existing run", code="owner_scope")
            elif any((self.repo_root / key).exists() for key in ("rflow.yml", "rflow.local.yml")) and "settings" not in document:
                raise ReditjsonError("Configured runs require execution_settings(CONFIG)", code="owner_scope")
            if parts != ("run.json",):
                raise ReditjsonError("Authoritative run state must publish only to run.json", code="owner_scope")
            document_run_id = document.get("run_id") if kind == "execution_run" else document.get("batch_run_id")
            if document_run_id != self.full_run_id:
                raise ReditjsonError("Run document does not match the execution owner", code="owner_scope")
            if document.get("run_folder") != self.run_folder:
                raise ReditjsonError("Run document folder does not match the execution owner", code="owner_scope")
            if document.get("worktree_root") != self.worktree_namespace:
                raise ReditjsonError("Run worktree namespace does not match the execution owner", code="owner_scope")
            expected_kind = "batch_run" if self.execution_kind == "batch" else "execution_run"
            if kind != expected_kind:
                raise ReditjsonError("Run document kind does not match the execution owner", code="owner_scope")
            if kind == "execution_run" and document.get("execution_kind") != self.execution_kind:
                raise ReditjsonError("Cohesive run kind does not match the execution owner", code="owner_scope")
            return
        if kind in {"worker_assignment", "judge_assignment"}:
            if len(parts) < 2 or parts[0] != "assignments":
                raise ReditjsonError("Assignments must publish under assignments/", code="owner_scope")
            if document.get("run_id") != self.full_run_id:
                raise ReditjsonError("Assignment does not match the execution owner", code="owner_scope")
            return
        if kind in {"worker_result", "judge_result"}:
            if len(parts) < 2 or parts[0] != "results":
                raise ReditjsonError("Results must publish under results/", code="owner_scope")
            run = self._load_authoritative_run()
            active = run.get("active_dispatch")
            if run.get("state_version") != 3 or not active or parts != ("results", active["dispatch_id"] + ".json"):
                raise ReditjsonError("Use the current dispatch result path", code="expected_state")
            expected_role = "worker" if kind == "worker_result" else "judge"
            if not isinstance(active, dict) or active.get("role") != expected_role:
                raise ReditjsonError("Role result does not match an active owner dispatch", code="expected_state")
            if document.get("dispatch_id") != active.get("dispatch_id") or document.get("assignment_digest") != active.get("assignment_digest"):
                raise ReditjsonError("Role result dispatch or assignment digest is stale", code="expected_state")
            assignment_path = resolve_inside_repo(
                self.repo_root,
                str(active.get("assignment_ref", "")),
                allow_missing_file=False,
            ).absolute
            try:
                assignment_path.relative_to(self.scope_roots[0])
            except ValueError as exc:
                raise ReditjsonError("Active assignment reference escapes the owner run folder", code="owner_scope") from exc
            assignment = read_json(assignment_path)
            if assignment.get("assignment_digest") != active.get("assignment_digest"):
                raise ReditjsonError("Active assignment content digest changed", code="expected_state")
            assignment_parent = (
                assignment.get("expected_parent")
                if kind == "worker_result"
                else assignment.get("candidate_identity", {}).get("parent_commit")
            )
            if assignment_parent != active.get("expected_parent"):
                raise ReditjsonError(
                    "Active dispatch parent does not match its immutable assignment",
                    code="expected_state",
                )
            observed_artifact_digest = file_digest(assignment_path)
            if not any(
                item.get("kind") == "assignment"
                and item.get("path") == active.get("assignment_ref")
                and item.get("sha256") == observed_artifact_digest
                for item in run.get("artifact_refs", [])
                if isinstance(item, dict)
            ):
                raise ReditjsonError("Active assignment artifact is not durably recorded", code="expected_state")
            try:
                if kind == "worker_result":
                    validate_worker_exchange(
                        assignment,
                        document,
                        repo_root=self.repo_root,
                        base_commit=str(run["base_commit"]),
                        require_worktree=document.get("status") == "completed",
                    )
                else:
                    validate_judge_exchange(
                        assignment,
                        document,
                        repo_root=self.repo_root,
                        require_checkout=True,
                    )
            except ExecutionValidationError as exc:
                raise ReditjsonError(str(exc), code="validation") from exc
            return
        if kind == "candidate_identity":
            if len(parts) < 2 or parts[0] != "results":
                raise ReditjsonError("Candidate artifacts must publish under results/", code="owner_scope")
            return
        raise ReditjsonError("Unsupported execution document kind", code="validation")

    def metadata(self, port: int) -> dict[str, Any]:
        return {
            "version": PROTOCOL_VERSION,
            "transport": "tcp",
            "host": "127.0.0.1",
            "port": port,
            "pid": os.getpid(),
            "repo_root": str(self.repo_root),
            "execution_kind": self.execution_kind,
            "full_run_id": self.full_run_id,
            "python_executable": str(self.python_executable),
            "engine_instance_id": ENGINE_INSTANCE_ID,
            "engine_fingerprint": self.start_fingerprint,
            "schema_load_count": DEFAULT_SCHEMA_STORE.load_count,
            "request_count": self.request_count,
            "started_at": self.started_at,
            "explicit_shutdown_required": True,
        }

    def _authorize(self, request: dict[str, Any]) -> None:
        token = request.get("owner_token")
        if not isinstance(token, str) or not secrets.compare_digest(token, self.owner_token):
            raise ReditjsonError("Resident worker authentication failed", code="worker_auth")
        if request.get("version") != PROTOCOL_VERSION:
            raise ReditjsonError(f"Worker protocol version must be {PROTOCOL_VERSION}", code="worker_protocol")

    def _replace(self, request: dict[str, Any]) -> dict[str, Any]:
        document = request.get("document")
        if not isinstance(document, (dict, list)):
            raise ReditjsonError("Replacement document must be a JSON object or array", code="request")
        target = str(request.get("target", ""))
        resolved = resolve_inside_repo(self.repo_root, target, allow_missing_file=True).absolute
        classification = classify_path(
            self.repo_root, resolved.relative_to(self.repo_root).as_posix()
        )
        if classification.protected:
            if not isinstance(document, dict):
                raise ReditjsonError("Protected execution JSON must be an object", code="request")
            self._validate_owner_document(target, document)
            if (
                classification.type_id != "rbench_dispatch_evidence"
                and resolved.is_file()
                and self._owner_relative_parts(target) != ("run.json",)
            ):
                desired_digest = hashlib.sha256(canonical_json_bytes(document)).hexdigest()
                if file_digest(resolved) != desired_digest:
                    raise ReditjsonError(
                        "Immutable execution artifact already contains different bytes",
                        code="immutable_artifact",
                    )
        else:
            if self.execution_kind == "rbench":
                raise ReditjsonError(
                    "Rbench publication owner can publish only protected dispatch evidence",
                    code="owner_scope",
                )
            worktree_root = self.scope_roots[1]
            try:
                resolved.relative_to(worktree_root)
            except ValueError as exc:
                raise ReditjsonError(
                    "Generic JSON replacement is limited to the owner worktree namespace",
                    code="owner_scope",
                ) from exc
        response = replace_document(
            repo_root=self.repo_root,
            target=target,
            document=document,
            expected_digest=str(request.get("expected_digest", "")),
            request_id=str(request.get("request_id", "")),
            scope_roots=self.scope_roots,
            schema_store=DEFAULT_SCHEMA_STORE,
        )
        self.request_count += 1
        return response

    def _batch(self, request: dict[str, Any]) -> dict[str, Any]:
        operations = request.get("operations")
        if not isinstance(operations, list) or not operations:
            raise ReditjsonError("Ordered batch requires non-empty operations", code="batch")
        results: list[dict[str, Any]] = []
        for operation in operations:
            if not isinstance(operation, dict):
                raise ReditjsonError("Batch operation must be an object", code="batch")
            try:
                results.append(self._replace(operation))
            except ReditjsonError as exc:
                return {
                    "ok": False,
                    "request_id": request.get("request_id"),
                    "completed": len(results),
                    "results": results,
                    "error": {"code": exc.code, "message": str(exc)},
                }
        return {
            "ok": True,
            "request_id": request.get("request_id"),
            "completed": len(results),
            "results": results,
        }

    def _probe(self, request: dict[str, Any]) -> dict[str, Any]:
        path = resolve_inside_repo(self.repo_root, str(request.get("target", "")), allow_missing_file=True)
        if not any(path.absolute == root or root in path.absolute.parents for root in self.scope_roots):
            raise ReditjsonError("Probe target is outside owner scope", code="owner_scope")
        observed = file_digest(path.absolute) if path.absolute.is_file() else "absent"
        desired = request.get("desired_digest")
        expected = request.get("expected_digest")
        if observed == desired:
            disposition = "completed"
        elif observed == expected:
            disposition = "retry_idempotent_replace"
        else:
            disposition = "precondition_changed"
        return {
            "ok": True,
            "request_id": request.get("request_id"),
            "observed_digest": observed,
            "disposition": disposition,
        }

    def handle(self, request: Any, port: int) -> dict[str, Any]:
        if not isinstance(request, dict):
            raise ReditjsonError("Worker request must be an object", code="worker_protocol")
        self._authorize(request)
        mode = request.get("mode")
        if mode == "status":
            return {"ok": True, "request_id": request.get("request_id"), "worker": self.metadata(port)}
        if mode == "shutdown":
            self.stop_requested = True
            return {"ok": True, "request_id": request.get("request_id"), "status": "shutting_down"}
        if _engine_fingerprint(self.repo_root) != self.start_fingerprint:
            raise ReditjsonError("Worker code or registry changed after startup", code="worker_stale")
        if mode == "replace":
            response = self._replace(request)
        elif mode == "batch":
            response = self._batch(request)
        elif mode == "probe":
            response = self._probe(request)
        else:
            raise ReditjsonError(f"Unsupported worker mode: {mode}", code="worker_protocol")
        response["worker"] = self.metadata(port)
        return response

    @staticmethod
    def error_response(exc: Exception, request_id: str | None) -> dict[str, Any]:
        return {
            "ok": False,
            "request_id": request_id,
            "error": {
                "code": getattr(exc, "code", "worker_internal"),
                "message": str(exc),
            },
        }

    @staticmethod
    def read_request(connection: socket.socket) -> Any:
        chunks: list[bytes] = []
        size = 0
        while True:
            chunk = connection.recv(min(65536, MAX_REQUEST_BYTES - size + 1))
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
            if size > MAX_REQUEST_BYTES:
                raise ReditjsonError("Worker request exceeds size limit", code="worker_protocol")
            if b"\n" in chunk:
                break
        raw = b"".join(chunks).split(b"\n", 1)[0]
        if not raw:
            raise ReditjsonError("Worker request is empty", code="worker_protocol")
        return json.loads(raw.decode("utf-8"))

    def serve(self) -> int:
        self.worker_dir.mkdir(parents=True, exist_ok=True)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", 0))
            listener.listen(32)
            listener.settimeout(0.5)
            port = int(listener.getsockname()[1])
            _atomic_write_json(self.endpoint_path, self.metadata(port))
            try:
                while not self.stop_requested:
                    try:
                        connection, _ = listener.accept()
                    except socket.timeout:
                        continue
                    with connection:
                        connection.settimeout(120)
                        request: Any = None
                        try:
                            request = self.read_request(connection)
                            response = self.handle(request, port)
                        except Exception as exc:
                            request_id = request.get("request_id") if isinstance(request, dict) else None
                            response = self.error_response(exc, request_id)
                        connection.sendall(json.dumps(response, separators=(",", ":")).encode("utf-8") + b"\n")
            finally:
                self.endpoint_path.unlink(missing_ok=True)
        return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Execution-owner resident JSON worker")
    parser.add_argument("command", choices=["preflight", "serve"])
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--execution-kind", choices=["direct", "plan", "child_plan", "batch", "rbench"], required=True)
    parser.add_argument("--full-run-id", required=True)
    parser.add_argument("--run-folder", required=True)
    parser.add_argument("--worktree-namespace", required=True)
    parser.add_argument("--python-executable", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    python_executable = validate_python_runtime(args.python_executable)
    repo_root = resolve_repo_root(args.repo_root)
    run_root, worktree_root = validate_scope(
        repo_root,
        execution_kind=args.execution_kind,
        full_run_id=args.full_run_id,
        run_folder=args.run_folder,
        worktree_namespace=args.worktree_namespace,
    )
    DEFAULT_SCHEMA_STORE.validator("execution_run")
    if args.command == "preflight":
        classification = classify_path(
            repo_root, ".rbench/dispatch-evidence-preflight.json"
        )
        engine_fingerprint = _engine_fingerprint(repo_root)
        print(
            json.dumps(
                {
                    "kind": "reditjson_runtime_preflight",
                    "ok": True,
                    "python_executable": str(python_executable),
                    "python_version": sys.version.split()[0],
                    "required_modules": list(REQUIRED_MODULES),
                    "execution_kind": args.execution_kind,
                    "run_folder": args.run_folder,
                    "worktree_namespace": args.worktree_namespace,
                    "engine_fingerprint": engine_fingerprint,
                    "registry_type_id": classification.type_id,
                    "registry_protected": classification.protected,
                },
                separators=(",", ":"),
                sort_keys=True,
            )
        )
        return 0
    owner_token = os.environ.pop(OWNER_TOKEN_ENV, "")
    if len(owner_token) < 24:
        raise ReditjsonError(f"Worker startup requires a strong {OWNER_TOKEN_ENV}", code="worker_auth")
    worker_dir = _worker_directory(repo_root, args.full_run_id)
    endpoint = worker_dir / "endpoint.json"
    if endpoint.exists():
        try:
            if _pid_alive(read_json(endpoint).get("pid")):
                raise ReditjsonError("A resident worker is already live for this execution owner", code="worker_live")
        except ExecutionValidationError:
            pass
    _validate_durable_restart_state(run_root, repo_root)
    owner = _owner_record(
        repo_root=repo_root,
        execution_kind=args.execution_kind,
        full_run_id=args.full_run_id,
        run_folder=args.run_folder,
        worktree_namespace=args.worktree_namespace,
        python_executable=python_executable,
    )
    worker_dir.mkdir(parents=True, exist_ok=True)
    _ensure_owner_record(worker_dir / "owner.json", owner)
    lock_path = _scope_lock(repo_root, args.execution_kind, args.full_run_id)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = FileLock(str(lock_path))
    try:
        with lock.acquire(timeout=0):
            worker = ReditjsonWorker(
                repo_root=repo_root,
                worker_dir=worker_dir,
                execution_kind=args.execution_kind,
                full_run_id=args.full_run_id,
                run_root=run_root,
                worktree_root=worktree_root,
                owner_token=owner_token,
                python_executable=python_executable,
            )
            return worker.serve()
    except FileLockTimeout as exc:
        raise ReditjsonError("Execution owner already has a resident worker", code="worker_live") from exc


if __name__ == "__main__":
    raise SystemExit(main())
