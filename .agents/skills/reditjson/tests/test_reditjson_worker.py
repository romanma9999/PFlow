from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[4]
WORKER_SCRIPT = REPO_ROOT / ".agents/skills/reditjson/scripts/reditjson_worker.py"
WORKER_SCRIPTS = WORKER_SCRIPT.parent
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_rflow_shared/tests"
for path in (WORKER_SCRIPTS, SHARED_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_runtime import SchemaStore, document_digest, repository_identity  # noqa: E402
from execution_test_helpers import (  # noqa: E402
    GitRepoSeed,
    commit_index,
    lifecycle_event,
    remove_test_path,
)
from reditjson_worker import (  # noqa: E402
    ReditjsonError,
    ReditjsonWorker,
    _engine_fingerprint,
    validate_python_runtime,
    validate_scope,
)


SUBPROCESS_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ISOLATED_REPO_ROOT = REPO_ROOT / ".runtime/tmp/reditjson-worker-tests"

WORKER_LAYER_MATRIX = {
    "transport": {
        "ordered_resident_reuse",
        "authentication",
        "uncertain_transport_replay",
        "durable_restart",
        "clean_candidate_restart",
        "real_preflight",
        "missing_dependency_startup",
    },
    "handler": {
        "rbench_publication_scope",
        "direct_generic_batch",
        "active_dispatch_binding",
        "failed_publication_atomicity",
        "schema_cache_invalidation",
    },
}


class ResidentWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.isolated_repo_seed = GitRepoSeed(ISOLATED_REPO_ROOT)
        registry_source = REPO_ROOT / ".agents/skills/reditjson/rflow_json_registry.json"
        registry_target = (
            cls.isolated_repo_seed.root
            / ".agents/skills/reditjson/rflow_json_registry.json"
        )
        registry_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(registry_source, registry_target)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.isolated_repo_seed.close()

    def setUp(self) -> None:
        self.processes: list[subprocess.Popen[str]] = []
        self.cleanup_paths: list[Path] = []
        self.isolated_roots: list[Path] = []

    def test_runtime_module_changes_invalidate_the_worker(self) -> None:
        scripts = ISOLATED_REPO_ROOT / uuid.uuid4().hex
        self.cleanup_paths.append(scripts)
        package = scripts / "rflow_runtime"
        package.mkdir(parents=True)
        for name in ("execution_runtime.py", "rflow_config.py", "rflow_project.py"):
            (scripts / name).touch()
        module = package / "evidence.py"
        module.touch()
        with mock.patch("reditjson_worker.SHARED_SCRIPTS", scripts):
            before = _engine_fingerprint(REPO_ROOT)
            module.write_text("# changed validation rules", encoding="utf-8")
            self.assertNotEqual(before, _engine_fingerprint(REPO_ROOT))

    def tearDown(self) -> None:
        for process in self.processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            if process.stdout is not None:
                process.stdout.close()
            if process.stderr is not None:
                process.stderr.close()
        isolated = {path.resolve(strict=False) for path in self.isolated_roots}
        for path in sorted(set(self.cleanup_paths), key=lambda item: len(item.parts), reverse=True):
            resolved = path.resolve(strict=False)
            if any(resolved == root or root in resolved.parents for root in isolated):
                continue
            remove_test_path(path)
        for root in reversed(self.isolated_roots):
            remove_test_path(root)

    @staticmethod
    def _short(run_id: str) -> str:
        return hashlib.sha256(run_id.encode()).hexdigest()[:16]

    def start_worker(
        self,
        run_id: str | None = None,
        *,
        execution_kind: str = "plan",
        repo_root: Path = REPO_ROOT,
    ) -> tuple[subprocess.Popen[str], dict, str, Path]:
        run_id = run_id or f"worker-{uuid.uuid4().hex}"
        if execution_kind == "rbench":
            run_folder = repo_root / ".rbench"
            namespace = ".rbench"
            run_folder.mkdir(exist_ok=True)
        else:
            run_folder = repo_root / "prompts/worker-tests/runs" / run_id
            namespace = f"prompts/.rflow/wt/{self._short(run_id)}"
        token = secrets.token_urlsafe(32)
        environment = os.environ.copy()
        environment["REDITJSON_OWNER_TOKEN"] = token
        command = [
            sys.executable,
            str(WORKER_SCRIPT),
            "serve",
            "--repo-root",
            str(repo_root),
            "--execution-kind",
            execution_kind,
            "--full-run-id",
            run_id,
            "--run-folder",
            run_folder.relative_to(repo_root).as_posix(),
            "--worktree-namespace",
            namespace,
            "--python-executable",
            sys.executable,
        ]
        process = subprocess.Popen(
            command,
            cwd=repo_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=environment,
            creationflags=SUBPROCESS_FLAGS,
        )
        self.processes.append(process)
        self.cleanup_paths.extend(
            [
                run_folder,
                repo_root / ".runtime/tmp/reditjson/workers" / self._short(run_id),
                repo_root
                / ".runtime/tmp/reditjson/scopes"
                / f"{hashlib.sha256(f'{execution_kind}:{run_id}'.encode()).hexdigest()}.lock",
                repo_root / namespace,
            ]
        )
        endpoint_path = repo_root / ".runtime/tmp/reditjson/workers" / self._short(run_id) / "endpoint.json"
        deadline = time.monotonic() + 15
        while not endpoint_path.exists() and time.monotonic() < deadline:
            if process.poll() is not None:
                stdout, stderr = process.communicate()
                self.fail(f"Worker startup failed: {stdout}\n{stderr}")
            time.sleep(0.05)
        self.assertTrue(endpoint_path.exists())
        endpoint = json.loads(endpoint_path.read_text(encoding="utf-8"))
        endpoint["_path"] = str(endpoint_path)
        return process, endpoint, token, run_folder

    def isolated_repo(self) -> Path:
        copied = self.isolated_repo_seed.copy()
        self.isolated_roots.append(copied.root)
        return copied.root

    def start_handler(
        self,
        run_id: str | None = None,
        *,
        execution_kind: str = "plan",
        repo_root: Path = REPO_ROOT,
    ) -> tuple[ReditjsonWorker, dict, str, Path]:
        run_id = run_id or f"handler-{uuid.uuid4().hex}"
        if execution_kind == "rbench":
            run_folder = repo_root / ".rbench"
            namespace = ".rbench"
            run_folder.mkdir(exist_ok=True)
        else:
            run_folder = repo_root / "prompts/worker-tests/runs" / run_id
            namespace = f"prompts/.rflow/wt/{self._short(run_id)}"
        run_root, worktree_root = validate_scope(
            repo_root,
            execution_kind=execution_kind,
            full_run_id=run_id,
            run_folder=run_folder.relative_to(repo_root).as_posix(),
            worktree_namespace=namespace,
        )
        token = secrets.token_urlsafe(32)
        worker_dir = repo_root / ".runtime/tmp/reditjson/workers" / self._short(run_id)
        worker = ReditjsonWorker(
            repo_root=repo_root,
            worker_dir=worker_dir,
            execution_kind=execution_kind,
            full_run_id=run_id,
            run_root=run_root,
            worktree_root=worktree_root,
            owner_token=token,
            python_executable=Path(sys.executable).absolute(),
        )
        endpoint = worker.metadata(0)
        endpoint["_handler"] = worker
        self.cleanup_paths.extend([run_folder, worker_dir, worktree_root])
        return worker, endpoint, token, run_folder

    @staticmethod
    def request(endpoint: dict, token: str, mode: str, **payload):
        request = {
            "version": 2,
            "owner_token": token,
            "request_id": payload.pop("request_id", uuid.uuid4().hex),
            "mode": mode,
            **payload,
        }
        handler = endpoint.get("_handler")
        if handler is not None:
            try:
                return handler.handle(request, int(endpoint["port"]))
            except Exception as exc:
                return handler.error_response(exc, request.get("request_id"))
        with socket.create_connection((endpoint["host"], endpoint["port"]), timeout=10) as connection:
            connection.sendall(json.dumps(request, separators=(",", ":")).encode() + b"\n")
            return json.loads(connection.makefile("r", encoding="utf-8").readline())

    def worker_assignment(
        self,
        run_id: str,
        dispatch: str,
        *,
        repo_root: Path = REPO_ROOT,
    ) -> dict:
        head = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "HEAD"], text=True).strip()
        short_id = self._short(run_id)
        assignment = {
            "kind": "worker_assignment",
            "dispatch_id": dispatch,
            "assignment_digest": "0" * 64,
            "run_id": run_id,
            "repository_id": repository_identity(repo_root),
            "run_folder": "prompts/worker-tests/runs/" + run_id,
            "worker_id": "worker",
            "role_instance_id": "worker-1",
            "role_session": "initial_spawn",
            "strict_judge": False,
            "mode": "initial",
            "history_inherited": False,
            "fork_turns": "none",
            "task": "Implement current worker test.",
            "acceptance_criteria": [{
                "id": "AC-01",
                "source": "Definition of Done",
                "text": "Publish valid JSON.",
                "verification_horizon": "regression",
                "check_ids": ["check-1"],
                "failure_action": "Reject invalid JSON.",
            }],
            "instructions": ["Return structured evidence."],
            "required_checks": [{
                "id": "check-1",
                "kind": "command",
                "procedure": "validate",
                "expected_observation": "The JSON validates.",
                "evidence_class": "direct",
                "stage": "candidate",
                "lifecycle": "retained",
                "failure_action": "Reject invalid JSON.",
            }],
            "worktree": {"path": f"prompts/.rflow/wt/{short_id}/impl", "expected_head": head},
            "expected_parent": head,
            "current_candidate": None,
            "authoritative_verdict": None,
        }
        assignment["assignment_digest"] = document_digest(assignment, omit=("assignment_digest",))
        return assignment

    def running_state(
        self,
        run_id: str,
        run_folder: Path,
        *,
        repo_root: Path = REPO_ROOT,
    ) -> dict:
        head = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "HEAD"], text=True).strip()
        tree = subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "HEAD^{tree}"], text=True).strip()
        short_id = self._short(run_id)
        from rflow_runtime.criteria import freeze_source, projection_ledger
        from rflow_config import execution_settings
        from rflow_project import CONFIG
        assignment = self.worker_assignment(run_id, "worker-active", repo_root=repo_root)
        plan = run_folder / "plan.md"
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text("## Task Prompt\n" + assignment["task"] + "\n## Criteria Ledger\n```json\n"
                        + json.dumps(projection_ledger(assignment)) + "\n```\n", encoding="utf-8")
        return {
            "kind": "execution_run",
            "state_version": 3,
            "settings": execution_settings(CONFIG),
            "source": freeze_source(plan, repo_root),
            "strict_judge": False,
            "worker_model": "sol",
            "worker_effort": "medium",
            "run_id": run_id,
            "execution_kind": "plan",
            "repository_id": repository_identity(repo_root),
            "base_commit": head,
            "base_tree": tree,
            "run_folder": run_folder.relative_to(repo_root).as_posix(),
            "worktree_root": f"prompts/.rflow/wt/{short_id}",
            "phase": "working",
            "outcome": "running",
            "cleanup": "pending",
            "candidate_attempt": 0,
            "retry_accounting": {"infrastructure_retries": 0, "infrastructure_retry_limit": 1, "semantic_repairs": 0, "semantic_repair_limit": 2},
            "lifecycle": {
                "resident_worker": {"logical_role_id": "worker", "current_instance_id": "worker-1", "state": "parked", "reconstruction_count": 0, "rotation_count": 0, "instances": [{"instance_id": "worker-1", "state": "parked", "original_instance_id": None, "created_at": "2026-08-01T00:00:00.000Z", "closed_at": None}]},
                "resident_judge": {"logical_role_id": "judge", "current_instance_id": "judge-1", "state": "parked", "reconstruction_count": 0, "rotation_count": 0, "instances": [{"instance_id": "judge-1", "state": "parked", "original_instance_id": None, "created_at": "2026-08-01T00:00:00.000Z", "closed_at": None}]},
                "candidate_transition": None,
                "verdict": None,
                "events": [
                    lifecycle_event("role_created", role="worker", role_instance_id="worker-1", reason="Created the initial resident worker."),
                    lifecycle_event("role_created", role="judge", role_instance_id="judge-1", reason="Created the initial resident judge."),
                ],
                "timing_ms": {"dispatch": 0, "routing": 0, "parked": 0, "waiting": 0, "repair": 0, "delta_audit": 0, "full_audit": 0, "artifact_publication": 0, "validation": 0},
                "deadline_at": None,
                "terminal_reason": None,
            },
            "implementation": {"branch": f"exec/{short_id}", "path": f"prompts/.rflow/wt/{short_id}/impl", "expected_head": head, "dirty": False},
            "judge": {"active": False, "path": None, "expected_head": None, "infrastructure_failures": 0},
            "active_dispatch": None,
            "candidate": None,
            "role_history": [],
            "artifact_refs": [],
            "material_events": [],
            "acceptance": None,
            "blocker": None,
            "updated_at": "2026-08-01T00:00:00.000Z",
        }

    def shutdown(self, process, endpoint, token):
        response = self.request(endpoint, token, "shutdown")
        self.assertTrue(response["ok"], response)
        if isinstance(process, ReditjsonWorker):
            self.assertTrue(process.stop_requested)
            return
        process.wait(timeout=10)
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()

    @staticmethod
    def rbench_telemetry() -> dict:
        return {
            "phase_ms": 1.0,
            "subphase_ms": {"implementation": None, "judging": None, "batch_scheduling": None, "integration_audit": None},
            "input_tokens": None,
            "output_tokens": None,
            "peak_prompt_bytes": None,
            "loaded_context": [],
            "context_escalations": [],
            "compactions": None,
            "tool_calls": None,
            "agent_dispatches": 1,
            "retries": 0,
            "infrastructure_retries": 0,
            "semantic_repairs": 0,
            "queue_ms": 0.0,
            "idle_ms": 0.0,
            "requested_concurrency": 1,
            "planned_concurrency": 1,
            "achieved_concurrency": 1,
            "available_slots": 1,
            "slot_wait_ms": 0.0,
            "capacity_degraded": False,
            "capacity_affected_wall_time": False,
            "capacity_affected_eligibility": False,
            "check_executions": 0,
            "check_duration_ms": 0.0,
            "duplicate_check_executions": 0,
            "evidence_reuse_count": 0,
            "judge_rerun_count": 0,
            "judge_rerun_reasons": {},
            "retained_check_count": 0,
            "run_scoped_check_count": 0,
            "cleanup_failures": 0,
            "infrastructure_failures": 0,
            "flaky_outcomes": 0,
        }

    def test_rbench_owner_publishes_only_assignment_bound_schema_valid_handback(self) -> None:
        repo_root = self.isolated_repo()
        process, endpoint, token, _ = self.start_handler(
            execution_kind="rbench",
            repo_root=repo_root,
        )
        owner = endpoint["full_run_id"]
        assignment = {
            "task_key": "fixture--simple--r001",
            "phase": "planning",
            "role": "planner_controller",
            "action_sha256": "a" * 64,
            "publication_owner_id": owner,
            "evidence_output_path": ".rbench/dispatch-evidence-planning.json",
        }
        (repo_root / ".rbench/dispatch-assignment-planning.json").write_text(
            json.dumps(assignment), encoding="utf-8"
        )
        evidence = {
            "kind": "rbench_dispatch_evidence",
            "task_key": assignment["task_key"],
            "action_sha256": assignment["action_sha256"],
            "phase": "planning",
            "role": assignment["role"],
            "status": "failed",
            "lifecycle_reason": "completed_without_result",
            "selected_route": "direct",
            "artifact_paths": [],
            "evidence_refs": ["fixture:reditjson"],
            "lifecycle_events": [],
            "telemetry": self.rbench_telemetry(),
        }
        target = ".rbench/dispatch-evidence-planning.json"
        try:
            assignment_target = ".rbench/dispatch-assignment-planning.json"
            assignment_digest = hashlib.sha256((repo_root / assignment_target).read_bytes()).hexdigest()
            assignment_overwrite = self.request(
                endpoint, token, "replace", target=assignment_target,
                expected_digest=assignment_digest, document={"changed": True},
            )
            self.assertFalse(assignment_overwrite["ok"], assignment_overwrite)
            self.assertEqual("owner_scope", assignment_overwrite["error"]["code"])
            self.assertEqual(assignment, json.loads((repo_root / assignment_target).read_text(encoding="utf-8")))

            response = self.request(
                endpoint, token, "replace", target=target,
                expected_digest="absent", document=evidence,
            )
            self.assertTrue(response["ok"], response)
            published = json.loads((repo_root / target).read_text(encoding="utf-8"))
            self.assertEqual(evidence, published)

            changed = dict(evidence)
            changed["evidence_refs"] = ["fixture:corrected"]
            stale = self.request(
                endpoint, token, "replace", target=target,
                expected_digest="0" * 64, document=changed,
            )
            self.assertFalse(stale["ok"], stale)
            current_digest = hashlib.sha256((repo_root / target).read_bytes()).hexdigest()
            corrected = self.request(
                endpoint, token, "replace", target=target,
                expected_digest=current_digest, document=changed,
            )
            self.assertTrue(corrected["ok"], corrected)

            invalid_telemetry = json.loads(json.dumps(changed))
            invalid_telemetry["telemetry"]["achieved_concurrency"] = 2
            rejected_telemetry = self.request(
                endpoint, token, "replace", target=target,
                expected_digest=hashlib.sha256((repo_root / target).read_bytes()).hexdigest(),
                document=invalid_telemetry,
            )
            self.assertFalse(rejected_telemetry["ok"], rejected_telemetry)
            self.assertEqual("validation", rejected_telemetry["error"]["code"])

            assignment["publication_owner_id"] = "foreign-owner"
            (repo_root / ".rbench/dispatch-assignment-planning.json").write_text(
                json.dumps(assignment), encoding="utf-8"
            )
            rejected = self.request(
                endpoint, token, "replace", target=target,
                expected_digest=hashlib.sha256((repo_root / target).read_bytes()).hexdigest(),
                document=evidence,
            )
            self.assertFalse(rejected["ok"], rejected)
            self.assertEqual("owner_scope", rejected["error"]["code"])
        finally:
            self.shutdown(process, endpoint, token)

    def test_worker_reuses_pid_engine_and_schema_cache_for_ordered_operations(self) -> None:
        process, endpoint, token, run_folder = self.start_worker()
        run_id = endpoint["full_run_id"]
        first = self.worker_assignment(run_id, "worker-1")
        second = self.worker_assignment(run_id, "worker-2")
        operations = []
        for name, document in (("worker-1", first), ("worker-2", second)):
            operations.append({
                "request_id": f"replace-{name}-0001",
                "target": f"{run_folder.relative_to(REPO_ROOT).as_posix()}/assignments/{name}.json",
                "expected_digest": "absent",
                "document": document,
            })
        response = self.request(endpoint, token, "batch", operations=operations)
        self.assertTrue(response["ok"], response)
        self.assertEqual(2, response["completed"])
        self.assertEqual(process.pid, response["worker"]["pid"])
        self.assertEqual(endpoint["engine_instance_id"], response["worker"]["engine_instance_id"])
        self.assertEqual(1, response["worker"]["schema_load_count"])
        status = self.request(endpoint, token, "status")
        self.assertEqual(2, status["worker"]["request_count"])
        self.assertEqual(1, status["worker"]["schema_load_count"])
        self.shutdown(process, endpoint, token)

    def test_direct_owner_reuses_worker_for_generic_json_inside_its_worktree(self) -> None:
        repo_root = self.isolated_repo()
        process, endpoint, token, _ = self.start_handler(
            execution_kind="direct",
            repo_root=repo_root,
        )
        namespace = f"prompts/.rflow/wt/{self._short(endpoint['full_run_id'])}"
        namespace_path = repo_root / namespace
        try:
            operations = [
                {
                    "request_id": "generic-source-one-0001",
                    "target": f"{namespace}/impl/source-one.json",
                    "expected_digest": "absent",
                    "document": {"value": 1},
                },
                {
                    "request_id": "generic-source-two-0001",
                    "target": f"{namespace}/impl/source-two.json",
                    "expected_digest": "absent",
                    "document": ["ordered", "json"],
                },
            ]
            response = self.request(endpoint, token, "batch", operations=operations)
            self.assertTrue(response["ok"], response)
            self.assertEqual(os.getpid(), response["worker"]["pid"])
            self.assertEqual(endpoint["engine_instance_id"], response["worker"]["engine_instance_id"])
            self.assertEqual(["ordered", "json"], json.loads((namespace_path / "impl/source-two.json").read_text(encoding="utf-8")))
        finally:
            self.shutdown(process, endpoint, token)
            remove_test_path(namespace_path)

    def test_owner_scope_and_authentication_are_immutable(self) -> None:
        with self.assertRaises(ReditjsonError):
            validate_scope(
                REPO_ROOT,
                execution_kind="plan",
                full_run_id="..",
                run_folder="prompts/group/runs/..",
                worktree_namespace="prompts/.rflow/wt/0000000000000000",
            )
        process, endpoint, token, run_folder = self.start_worker()
        assignment = self.worker_assignment(endpoint["full_run_id"], "worker-1")
        outside = self.request(
            endpoint,
            token,
            "replace",
            request_id="outside-scope-0001",
            target="prompts/another/runs/foreign/assignments/worker-1.json",
            expected_digest="absent",
            document=assignment,
        )
        self.assertFalse(outside["ok"])
        self.assertEqual("owner_scope", outside["error"]["code"])
        unauthorized = self.request(endpoint, "wrong-token" * 3, "status")
        self.assertFalse(unauthorized["ok"])
        self.assertNotIn("owner_token", json.loads(Path(endpoint["_path"]).read_text(encoding="utf-8")))
        self.shutdown(process, endpoint, token)

    def test_owner_binding_and_active_dispatch_reject_foreign_or_stale_documents(self) -> None:
        process, endpoint, token, run_folder = self.start_handler()
        run_id = endpoint["full_run_id"]
        foreign = self.running_state("foreign-run", run_folder)
        rejected_owner = self.request(
            endpoint,
            token,
            "replace",
            request_id="foreign-run-state-0001",
            target=f"{run_folder.relative_to(REPO_ROOT).as_posix()}/run.json",
            expected_digest="absent",
            document=foreign,
        )
        self.assertFalse(rejected_owner["ok"])
        self.assertEqual("owner_scope", rejected_owner["error"]["code"])

        wrong_folder = self.running_state(run_id, run_folder)
        wrong_folder["run_folder"] = f"prompts/foreign-group/runs/{run_id}"
        rejected_folder = self.request(
            endpoint,
            token,
            "replace",
            request_id="foreign-run-folder-0001",
            target=f"{run_folder.relative_to(REPO_ROOT).as_posix()}/run.json",
            expected_digest="absent",
            document=wrong_folder,
        )
        self.assertFalse(rejected_folder["ok"])
        self.assertEqual("owner_scope", rejected_folder["error"]["code"])

        assignment = self.worker_assignment(run_id, "worker-active")
        assignment_ref = f"{run_folder.relative_to(REPO_ROOT).as_posix()}/assignments/worker-active.json"
        published_assignment = self.request(
            endpoint,
            token,
            "replace",
            request_id="active-assignment-0001",
            target=assignment_ref,
            expected_digest="absent",
            document=assignment,
        )
        self.assertTrue(published_assignment["ok"], published_assignment)
        state = self.running_state(run_id, run_folder)
        state["lifecycle"]["resident_worker"]["state"] = "active"
        state["lifecycle"]["resident_worker"]["instances"][0]["state"] = "active"
        dispatch_event = lifecycle_event(
            "dispatch_published",
            role="worker",
            role_instance_id="worker-1",
            dispatch_id=assignment["dispatch_id"],
            reason="Published the initial worker dispatch.",
        )
        state["lifecycle"]["events"].append(dispatch_event)
        state["active_dispatch"] = {
            "role": "worker",
            "dispatch_id": assignment["dispatch_id"],
            "assignment_ref": assignment_ref,
            "assignment_digest": assignment["assignment_digest"],
            "expected_parent": assignment["expected_parent"],
            "transition_id": dispatch_event["transition_id"],
            "logical_role_id": "worker",
            "role_instance_id": "worker-1",
            "audit_type": None,
        }
        state["artifact_refs"] = [
            {"kind": "assignment", "path": assignment_ref, "sha256": published_assignment["sha256"]}
        ]
        subprocess.run(["git", "worktree", "add", "-b", state["implementation"]["branch"],
                        state["implementation"]["path"], state["base_commit"]], cwd=REPO_ROOT, check=True)
        self.addCleanup(subprocess.run, ["git", "branch", "-D", state["implementation"]["branch"]], cwd=REPO_ROOT)
        self.addCleanup(subprocess.run, ["git", "worktree", "remove", state["implementation"]["path"]], cwd=REPO_ROOT)
        published_state = self.request(
            endpoint,
            token,
            "replace",
            request_id="active-run-state-0001",
            target=f"{run_folder.relative_to(REPO_ROOT).as_posix()}/run.json",
            expected_digest="absent",
            document=state,
        )
        self.assertTrue(published_state["ok"], published_state)
        result = {
            "kind": "worker_result",
            "dispatch_id": "stale-worker",
            "assignment_digest": assignment["assignment_digest"],
            "run_id": assignment["run_id"],
            "repository_id": assignment["repository_id"],
            "worker_id": assignment["worker_id"],
            "role_instance_id": assignment["role_instance_id"],
            "worktree_path": assignment["worktree"]["path"],
            "mode": assignment["mode"],
            "status": "failed",
            "expected_parent": assignment["expected_parent"],
            "candidate": None,
            "repair": None,
            "checks": [],
            "evidence": [],
            "material_events": [],
            "blocker": "worker transport failed",
        }
        result_target = f"{run_folder.relative_to(REPO_ROOT).as_posix()}/results/worker-active.json"
        stale = self.request(
            endpoint,
            token,
            "replace",
            request_id="stale-worker-result-0001",
            target=result_target,
            expected_digest="absent",
            document=result,
        )
        self.assertFalse(stale["ok"])
        self.assertEqual("expected_state", stale["error"]["code"])
        result["dispatch_id"] = assignment["dispatch_id"]
        accepted = self.request(
            endpoint,
            token,
            "replace",
            request_id="matched-worker-result-0001",
            target=result_target,
            expected_digest="absent",
            document=result,
        )
        self.assertTrue(accepted["ok"], accepted)
        self.shutdown(process, endpoint, token)

    def test_uncertain_transport_probe_is_digest_driven_and_idempotent(self) -> None:
        process, endpoint, token, run_folder = self.start_worker()
        assignment = self.worker_assignment(endpoint["full_run_id"], "worker-1")
        target = f"{run_folder.relative_to(REPO_ROOT).as_posix()}/assignments/worker-1.json"
        replace = self.request(endpoint, token, "replace", request_id="uncertain-write-0001", target=target, expected_digest="absent", document=assignment)
        self.assertTrue(replace["ok"])
        replay = self.request(endpoint, token, "replace", request_id="uncertain-write-0001", target=target, expected_digest="absent", document=assignment)
        self.assertTrue(replay["replayed"])
        changed = dict(assignment)
        changed["task"] = "A different immutable assignment."
        changed["assignment_digest"] = document_digest(
            changed,
            omit=("assignment_digest",),
        )
        rejected = self.request(
            endpoint,
            token,
            "replace",
            request_id="immutable-rewrite-0001",
            target=target,
            expected_digest=replace["sha256"],
            document=changed,
        )
        self.assertFalse(rejected["ok"])
        self.assertEqual("immutable_artifact", rejected["error"]["code"])
        probe = self.request(endpoint, token, "probe", target=target, desired_digest=replace["sha256"], expected_digest="absent")
        self.assertEqual("completed", probe["disposition"])
        self.shutdown(process, endpoint, token)

    def test_worker_has_no_idle_expiry_and_restarts_from_durable_state(self) -> None:
        run_id = f"worker-{uuid.uuid4().hex}"
        process, endpoint, token, run_folder = self.start_worker(run_id)
        state = self.running_state(run_id, run_folder)
        response = self.request(
            endpoint,
            token,
            "replace",
            request_id="publish-run-state-0001",
            target=f"{run_folder.relative_to(REPO_ROOT).as_posix()}/run.json",
            expected_digest="absent",
            document=state,
        )
        self.assertTrue(response["ok"], response)
        time.sleep(0.75)
        status = self.request(endpoint, token, "status")
        self.assertTrue(status["worker"]["explicit_shutdown_required"])
        self.assertNotIn("idle_timeout_seconds", status["worker"])
        self.shutdown(process, endpoint, token)
        restarted, endpoint2, token2, _ = self.start_worker(run_id)
        self.assertNotEqual(process.pid, restarted.pid)
        self.assertTrue(self.request(endpoint2, token2, "status")["ok"])
        self.shutdown(restarted, endpoint2, token2)

    def test_worker_restart_allows_a_clean_uningested_candidate_for_recovery(self) -> None:
        run_id = f"worker-{uuid.uuid4().hex}"
        repo_root = self.isolated_repo()
        process, endpoint, token, run_folder = self.start_worker(
            run_id,
            repo_root=repo_root,
        )
        state = self.running_state(run_id, run_folder, repo_root=repo_root)
        target = f"{run_folder.relative_to(repo_root).as_posix()}/run.json"
        published = self.request(
            endpoint,
            token,
            "replace",
            request_id="publish-recovery-state-0001",
            target=target,
            expected_digest="absent",
            document=state,
        )
        self.assertTrue(published["ok"], published)
        implementation = repo_root / state["implementation"]["path"]
        branch = f"test/restart-{self._short(run_id)}"
        try:
            subprocess.run(
                ["git", "-C", str(repo_root), "worktree", "add", "-b", branch, str(implementation), state["base_commit"]],
                check=True,
                capture_output=True,
                text=True,
            )
            (implementation / "recovered.txt").write_text("clean candidate\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(implementation), "add", "recovered.txt"], check=True)
            commit_index(
                implementation,
                "recovery candidate",
                parent=state["base_commit"],
            )
            self.shutdown(process, endpoint, token)
            restarted, endpoint2, token2, _ = self.start_worker(
                run_id,
                repo_root=repo_root,
            )
            self.assertTrue(self.request(endpoint2, token2, "status")["ok"])
            self.shutdown(restarted, endpoint2, token2)
        finally:
            if process.poll() is None:
                self.shutdown(process, endpoint, token)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_root),
                    "worktree",
                    "remove",
                    "--force",
                    "--force",
                    str(implementation),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ["git", "-C", str(repo_root), "worktree", "prune"],
                check=False,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ["git", "-C", str(repo_root), "branch", "-D", branch],
                check=False,
                capture_output=True,
                text=True,
            )

    def test_rejected_or_interrupted_publication_preserves_preceding_run_record(self) -> None:
        process, endpoint, token, run_folder = self.start_handler()
        run_id = endpoint["full_run_id"]
        state = self.running_state(run_id, run_folder)
        target = f"{run_folder.relative_to(REPO_ROOT).as_posix()}/run.json"
        published = self.request(
            endpoint,
            token,
            "replace",
            request_id="stable-run-state-0001",
            target=target,
            expected_digest="absent",
            document=state,
        )
        self.assertTrue(published["ok"], published)
        invalid = dict(state)
        invalid["phase"] = "terminal"
        rejected = self.request(
            endpoint,
            token,
            "replace",
            request_id="invalid-run-state-0002",
            target=target,
            expected_digest=published["sha256"],
            document=invalid,
        )
        self.assertFalse(rejected["ok"])
        durable = json.loads((REPO_ROOT / target).read_text(encoding="utf-8"))
        self.assertEqual("working", durable["phase"])
        self.assertEqual("running", durable["outcome"])
        self.shutdown(process, endpoint, token)

    def test_incompatible_runtime_fails_before_worker_state(self) -> None:
        with self.assertRaises(ReditjsonError):
            validate_python_runtime(str(REPO_ROOT / "missing-python.exe"))
        with mock.patch("importlib.util.find_spec", return_value=None):
            with self.assertRaises(ReditjsonError):
                validate_python_runtime(sys.executable)

    def test_preflight_exercises_real_imports_without_creating_worker_state(self) -> None:
        run_id = f"rbench-preflight-{uuid.uuid4().hex}"
        worker_dir = REPO_ROOT / ".runtime/tmp/reditjson/workers" / self._short(run_id)
        command = [
            sys.executable,
            str(WORKER_SCRIPT),
            "preflight",
            "--repo-root",
            str(REPO_ROOT),
            "--execution-kind",
            "rbench",
            "--full-run-id",
            run_id,
            "--run-folder",
            ".rbench",
            "--worktree-namespace",
            ".rbench",
            "--python-executable",
            sys.executable,
        ]
        completed = subprocess.run(
            command,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, completed.returncode, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertTrue(result["ok"])
        self.assertEqual("reditjson_runtime_preflight", result["kind"])
        self.assertEqual(str(Path(sys.executable).absolute()), result["python_executable"])
        self.assertEqual("rbench_dispatch_evidence", result["registry_type_id"])
        self.assertTrue(result["registry_protected"])
        self.assertFalse(worker_dir.exists())

    def test_preflight_missing_dependency_fails_before_worker_state(self) -> None:
        run_id = f"rbench-preflight-missing-{uuid.uuid4().hex}"
        worker_dir = REPO_ROOT / ".runtime/tmp/reditjson/workers" / self._short(run_id)
        shadow = REPO_ROOT / ".runtime/tmp/reditjson-preflight-shadow" / uuid.uuid4().hex
        shadow.mkdir(parents=True)
        (shadow / "filelock.py").write_text(
            "raise ModuleNotFoundError(\"No module named 'filelock'\", name='filelock')\n",
            encoding="utf-8",
        )
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(shadow)
        command = [
            sys.executable,
            str(WORKER_SCRIPT),
            "preflight",
            "--repo-root",
            str(REPO_ROOT),
            "--execution-kind",
            "rbench",
            "--full-run-id",
            run_id,
            "--run-folder",
            ".rbench",
            "--worktree-namespace",
            ".rbench",
            "--python-executable",
            sys.executable,
        ]
        try:
            completed = subprocess.run(
                command,
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
                env=environment,
            )
            self.assertNotEqual(0, completed.returncode)
            self.assertIn("missing required module before worker startup: filelock", completed.stderr)
            self.assertFalse(worker_dir.exists())
        finally:
            remove_test_path(shadow.parent)

    def test_schema_cache_rebuilds_only_after_schema_sources_change(self) -> None:
        schema_root = REPO_ROOT / ".agents/skills/_rflow_shared/schemas"
        copy_root = REPO_ROOT / ".runtime/tmp/reditjson-schema-cache" / uuid.uuid4().hex
        shutil.copytree(schema_root, copy_root)
        try:
            store = SchemaStore(copy_root)
            store.validator("worker_assignment")
            store.validator("judge_assignment")
            self.assertEqual(1, store.load_count)
            candidate = copy_root / "candidate_identity.schema.json"
            candidate.write_text(candidate.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            store.validator("worker_assignment")
            self.assertEqual(2, store.load_count)
        finally:
            remove_test_path(copy_root.parent)

    def test_worker_layer_matrix_keeps_transport_and_handler_contracts_explicit(self) -> None:
        transport = WORKER_LAYER_MATRIX["transport"]
        handler = WORKER_LAYER_MATRIX["handler"]
        self.assertFalse(transport & handler)
        self.assertEqual(7, len(transport))
        self.assertEqual(5, len(handler))
        self.assertIn("durable_restart", transport)
        self.assertIn("active_dispatch_binding", handler)


if __name__ == "__main__":
    unittest.main()
