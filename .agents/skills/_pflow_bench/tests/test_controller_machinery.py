from __future__ import annotations

import copy
import json
import shutil
import sys
import unittest
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch


BENCH = Path(__file__).resolve().parents[1]
SCRIPTS = BENCH / "scripts"
REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_TESTS = REPO_ROOT / ".agents/skills/_pflow_shared/tests"
for path in (SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import controller  # noqa: E402
import controller_bootstrap  # noqa: E402
from benchlib import capacity_snapshot, deterministic_matrix, expand_search_space, init_snapshot, load_json, runtime_preflight, successive_halving_order  # noqa: E402
from execution_test_helpers import materialize_direct_handoff, remove_test_path  # noqa: E402


TEMPLATE_ROOT = REPO_ROOT / ".runtime/tmp/pbench-controller-templates"


class ControllerMachineryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.template_root = TEMPLATE_ROOT / uuid.uuid4().hex
        cls.template_suite = cls.template_root / "suite-snapshot"
        cls.template_repository = cls.template_root / "repository"
        (cls.template_suite / "cases/simple").mkdir(parents=True)
        (cls.template_suite / "profiles").mkdir(parents=True)
        cls.template_repository.mkdir(parents=True)
        shutil.copy2(BENCH / "cases/simple/case.json", cls.template_suite / "cases/simple/case.json")
        shutil.copy2(BENCH / "cases/simple/rubric.json", cls.template_suite / "cases/simple/rubric.json")
        shutil.copy2(BENCH / "profiles/baseline.json", cls.template_suite / "profiles/baseline.json")
        (cls.template_suite / "suite.json").write_text(
            json.dumps({"baseline_profile": "profiles/baseline.json"}),
            encoding="utf-8",
        )
        (cls.template_repository / ".pbench").mkdir()
        shutil.copy2(
            BENCH / "cases/simple/prompt.md",
            cls.template_repository / ".pbench/prompt.md",
        )
        cls.template_base = init_snapshot(cls.template_repository, "fixture base")

    @classmethod
    def tearDownClass(cls) -> None:
        remove_test_path(cls.template_root)

    @staticmethod
    def _publish_evidence(path: Path, evidence: dict) -> None:
        path.write_bytes(controller.peditjson_canonical_bytes(evidence))

    @classmethod
    def _failed_evidence(cls, action: dict, *, marker: str = "fixture") -> dict:
        return {
            "kind": "pbench_dispatch_evidence",
            "task_key": action["task_key"],
            "action_sha256": action["action_sha256"],
            "phase": "planning",
            "role": action["role"],
            "status": "failed",
            "lifecycle_reason": "completed_without_result",
            "selected_route": "direct",
            "artifact_paths": [],
            "evidence_refs": [f"fixture:{marker}"],
            "lifecycle_events": [],
            "telemetry": cls._telemetry(),
        }

    def test_level_timeouts_cover_resident_worker_and_judge_envelopes(self) -> None:
        baseline = load_json(BENCH / "profiles/baseline.json")
        simple = load_json(BENCH / "cases/simple/case.json")
        hard = load_json(BENCH / "cases/hard/case.json")
        extra_hard = load_json(BENCH / "cases/extra-hard/case.json")
        self.assertGreaterEqual(baseline["timeout_seconds"], 5400)
        self.assertGreaterEqual(hard["timeout_seconds"], 2700)
        self.assertGreaterEqual(extra_hard["timeout_seconds"], 5400)
        self.assertEqual(600, min(baseline["timeout_seconds"], simple["timeout_seconds"]))
        self.assertEqual(2700, min(baseline["timeout_seconds"], hard["timeout_seconds"]))
        self.assertEqual(5400, min(baseline["timeout_seconds"], extra_hard["timeout_seconds"]))

    def _new_controller_run(
        self,
        *,
        direct_simple: bool = False,
        worker_model: str | None = None,
        worker_effort: str | None = None,
    ) -> tuple[Path, dict, dict]:
        run = Path(__file__).resolve().parents[4] / ".runtime/tmp" / f"pbench-controller-{uuid.uuid4().hex}"
        run_id = f"fixture-{uuid.uuid4().hex}"
        suite = run / "suite-snapshot"
        repository = run / "repositories/fixture--simple--r001--search0"
        shutil.copytree(self.template_suite, suite)
        shutil.copytree(self.template_repository, repository)
        base = dict(self.template_base)
        baseline = load_json(BENCH / "profiles/baseline.json")
        baseline["repetitions"] = 1
        if worker_model is not None:
            for role in ("direct_executor", "implementation_worker"):
                baseline["roles"][role]["model"] = controller.WORKER_MODEL_ALIASES[worker_model]
        if worker_effort is not None:
            for role in ("direct_executor", "implementation_worker"):
                baseline["roles"][role]["effort"] = worker_effort
        digest = "a" * 64
        diary = controller.create_diary(run_id, "single_level")
        self.addCleanup(
            (controller.REPO_ROOT / diary["path"]).unlink,
            missing_ok=True,
        )
        state = {
            "kind": "pbench_controller_state",
            "run_id": run_id,
            "mode": "single_level",
            "created_at_utc": "2026-08-03T00:00:00.000Z",
            "updated_at_utc": "2026-08-03T00:00:00.000Z",
            "suite_identity": {"identity_sha256": digest, "controller_sha256": digest, "source_clean": True},
            "candidate_identities": {"HEAD": {"identity_sha256": digest, "source_clean": True, "synthetic": False}},
            "environment": {
                "identity_sha256": digest,
                "agent_capacity": None,
                "reference_isolation": {"enforced": False, "capability": "unavailable", "evidence": "fixture"},
            },
            "runtime_preflight": {
                "ok": True,
                "source": "test",
                "executable": sys.executable,
                "version": sys.version.split()[0],
                "required_modules": [],
                "missing_modules": [],
                "reason": "ok",
                "identity_sha256": digest,
            },
            "diary": diary,
            "configurations": [{
                "configuration_id": "fixture",
                "document": baseline,
                "configuration_sha256": digest,
                "candidate_identity_sha256": digest,
                "preflight_reasons": [],
            }],
            "tasks": [{
                "task_key": "fixture--simple--r001--search0",
                "configuration_id": "fixture",
                "case_path": "cases/simple/case.json",
                "case_id": "canonical-slug",
                "level": "simple",
                "repetition": 1,
                "confirmation": False,
                "round": 0,
                "repository": repository.relative_to(controller.REPO_ROOT).as_posix(),
                "base_commit": base["commit"],
                "phase": "execution_pending" if direct_simple else "planning_pending",
                "selected_route": "direct" if direct_simple else None,
                "active_action": None,
                "planning_evidence": None,
                "execution_evidence": None,
                "result": None,
                "result_sha256": None,
                "pflow_started_ns": None,
                "pflow_ended_ns": None,
                "evidence_recovery_attempts": {"planning": 0, "execution": 0},
                "retry_accounting": {"infrastructure_retries": 0, "semantic_repairs": 0},
                "evidence_receipts": {"planning": [], "execution": []},
                "capacity_observations": [],
                "capacity_wait_started_ns": None,
                "rejected_evidence": [],
                "accepted_candidate": None,
            }],
            "search": {"levels": ["simple"], "confirmation_repetitions": 1, "strategy": "none", "report": None},
        }
        controller.save_state(run, state)
        action = controller.next_action(run, state)
        return run, state, action

    def test_simple_mode_dispatches_pexec_on_finalized_prompt_without_planning(self) -> None:
        run, state, action = self._new_controller_run(direct_simple=True)
        try:
            task = state["tasks"][0]
            self.assertEqual("execution", action["phase"])
            self.assertEqual("direct_executor", action["role"])
            self.assertEqual("pexec", action["skill"])
            self.assertEqual([".pbench/prompt.md"], action["input_artifacts"])
            self.assertEqual(".pbench/prompt.md", action["finalized_prompt_path"])
            self.assertEqual(
                controller.file_digest(
                    controller.safe_join(controller.REPO_ROOT, task["repository"])
                    / ".pbench/prompt.md"
                ),
                action["finalized_prompt_sha256"],
            )
            self.assertIsNone(task["planning_evidence"])
            self.assertEqual("direct", task["selected_route"])
            self.assertEqual("execution_dispatched", task["phase"])
            self.assertIsNotNone(task["pflow_started_ns"])
            joined = " ".join(action["constraints"])
            self.assertIn("exact stored finalized prompt", joined)
            self.assertIn("do not invoke pplan", joined)
        finally:
            remove_test_path(run)

    def test_worker_runtime_flags_override_only_execution_workers_and_dispatch_truthfully(self) -> None:
        args = controller.build_parser().parse_args(
            ["start", "simple", "--model", "terra", "--effort", "ultra"]
        )
        baseline = load_json(BENCH / "profiles/baseline.json")
        overridden = controller._override_configuration(baseline, args)
        self.assertEqual(
            {"model": "gpt-5.6-terra", "effort": "ultra"},
            overridden["roles"]["direct_executor"],
        )
        self.assertEqual(
            {"model": "gpt-5.6-terra", "effort": "ultra"},
            overridden["roles"]["implementation_worker"],
        )
        self.assertEqual("high", overridden["roles"]["planner_controller"]["effort"])
        with self.assertRaises(SystemExit):
            controller.build_parser().parse_args(
                ["start", "simple", "--model", "sol", "--model", "terra"]
            )

        run, state, action = self._new_controller_run(
            direct_simple=True, worker_model="terra", worker_effort="ultra"
        )
        try:
            self.assertEqual("gpt-5.6-terra", action["model"])
            self.assertEqual("ultra", action["effort"])
            self.assertEqual("terra", action["worker_model"])
            self.assertEqual("ultra", action["worker_effort"])
        finally:
            remove_test_path(run)

    def test_planned_execution_emits_worker_flags_without_reconfiguring_orchestrator(self) -> None:
        for route, skill in (
            ("single", "pexecplan"),
            ("independent_batch", "pexecbatch"),
        ):
            with self.subTest(route=route):
                run, state, _ = self._new_controller_run(
                    worker_model="terra", worker_effort="max"
                )
                try:
                    task = state["tasks"][0]
                    repository = controller.safe_join(
                        controller.REPO_ROOT, task["repository"]
                    )
                    planning_evidence = repository / ".pbench/planning-evidence.json"
                    controller.write_json(
                        planning_evidence,
                        {"artifact_paths": ["prompts/execution-input.md"],
                         "routing_recommendation": {"execution": "pexecbatch --max-concurrency 1 prompts/batch-index.md"
                                                     if route == "independent_batch" else "pexecplan prompts/execution-input.md"}},
                    )
                    task.update(
                        {
                            "level": "hard",
                            "phase": "execution_pending",
                            "selected_route": route,
                            "active_action": None,
                            "planning_evidence": planning_evidence.relative_to(
                                controller.REPO_ROOT
                            ).as_posix(),
                        }
                    )
                    action = controller.next_action(run, state)
                    self.assertEqual(skill, action["skill"])
                    self.assertEqual(1, action["max_concurrency"])
                    self.assertEqual("gpt-6.2-sol", action["model"])
                    self.assertEqual("high", action["effort"])
                    self.assertEqual("terra", action["worker_model"])
                    self.assertEqual("max", action["worker_effort"])
                finally:
                    remove_test_path(run)

    def test_new_simple_task_skips_planning_while_hard_task_keeps_it(self) -> None:
        configuration = {
            "configuration_id": "fixture",
            "document": {"candidate_ref": "HEAD"},
        }
        state = {
            "candidate_identities": {"HEAD": {}},
            "runtime_preflight": {"ok": True},
        }
        case_map = {
            "simple": ("cases/simple/case.json", {"case_id": "simple-case"}),
            "hard": ("cases/hard/case.json", {"case_id": "hard-case"}),
        }
        prepared = (".runtime/case", "a" * 40, {"ok": True})
        with (
            patch.object(controller, "_case_map", return_value=case_map),
            patch.object(controller, "prepare_case_repository", return_value=prepared),
        ):
            simple = controller._new_task(
                Path("unused"), state, configuration, "simple", 1,
                confirmation=False, round_number=0,
            )
            hard = controller._new_task(
                Path("unused"), state, configuration, "hard", 1,
                confirmation=False, round_number=0,
            )
        self.assertEqual(("execution_pending", "direct"), (
            simple["phase"], simple["selected_route"],
        ))
        self.assertEqual(("planning_pending", None), (
            hard["phase"], hard["selected_route"],
        ))

    def test_simple_telemetry_records_zero_planning_and_only_execution(self) -> None:
        execution = {"telemetry": self._telemetry()}
        planning, planning_ms, combined = controller._phase_telemetry(
            {"planning_evidence": None}, execution
        )
        self.assertIsNone(planning)
        self.assertEqual(0, planning_ms)
        self.assertEqual([execution["telemetry"]], combined)

    def test_simple_dispatch_rejects_planning_evidence(self) -> None:
        run, state, _ = self._new_controller_run(direct_simple=True)
        try:
            task = state["tasks"][0]
            task["phase"] = "execution_pending"
            task["active_action"] = None
            task["planning_evidence"] = ".pbench/forbidden-planning.json"
            with self.assertRaisesRegex(
                controller.BenchError,
                "simple mode must dispatch direct execution without planning evidence",
            ):
                controller.next_action(run, state)
        finally:
            remove_test_path(run)

    @staticmethod
    def _telemetry() -> dict:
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
            "agent_dispatches": 0,
            "retries": 0,
            "infrastructure_retries": 0,
            "semantic_repairs": 0,
            "queue_ms": None,
            "idle_ms": None,
            "requested_concurrency": 1,
            "planned_concurrency": 1,
            "achieved_concurrency": 1,
            "available_slots": None,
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

    def test_runtime_git_snapshots_are_deterministic(self) -> None:
        scratch = Path(__file__).resolve().parents[4] / ".runtime/tmp" / f"pbench-snapshot-{uuid.uuid4().hex}"
        left = scratch / "left"
        right = scratch / "right"
        try:
            for root in (left, right):
                root.mkdir(parents=True)
                (root / "authority.txt").write_text("fixed authority\n", encoding="utf-8")
            self.assertEqual(init_snapshot(left, "deterministic fixture"), init_snapshot(right, "deterministic fixture"))
        finally:
            remove_test_path(scratch)

    def test_matrix_order_is_seeded_and_input_order_independent(self) -> None:
        matrix = load_json(BENCH / "profiles/smoke-matrix.json")
        left = [item["configuration_id"] for item in deterministic_matrix(matrix["configurations"], matrix["seed"])]
        right = [item["configuration_id"] for item in deterministic_matrix(list(reversed(matrix["configurations"])), matrix["seed"])]
        self.assertEqual(left, right)

    def test_search_expansion_is_bounded_and_reproducible(self) -> None:
        baseline = load_json(BENCH / "profiles/baseline.json")
        search = load_json(BENCH / "search_spaces/default.json")
        first = expand_search_space(baseline, search)
        second = expand_search_space(baseline, search)
        self.assertEqual(first, second)
        self.assertLessEqual(len(first), search["max_configurations"])
        self.assertTrue(first)
        self.assertTrue(all(item["repetitions"] == search["quick_repetitions"] for item in first))

    def test_runtime_preflight_and_capacity_are_resolved_before_dispatch(self) -> None:
        with patch.dict("os.environ", {"CODEX_WORKSPACE_PYTHON": sys.executable}, clear=False):
            preflight = runtime_preflight()
        self.assertTrue(preflight["ok"], preflight)
        self.assertEqual(str(Path(sys.executable).absolute()), preflight["executable"])
        self.assertEqual([], preflight["missing_modules"])
        self.assertTrue(preflight["version_supported"])
        with patch.dict(
            "os.environ",
            {
                "CODEX_AGENT_CAPACITY": "8",
                "CODEX_AGENT_AVAILABLE_SLOTS": "2",
                "CODEX_AGENT_ACTIVE": "5",
                "CODEX_AGENT_RETAINED": "1",
                "CODEX_AGENT_REAP_SUPPORTED": "true",
            },
            clear=False,
        ):
            capacity = capacity_snapshot(4)
        self.assertEqual(4, capacity["requested"])
        self.assertEqual(2, capacity["planned"])
        self.assertTrue(capacity["degraded"])
        self.assertTrue(capacity["reap_supported"])
        with patch.dict("os.environ", CODEX_AGENT_CAPACITY="0", CODEX_AGENT_AVAILABLE_SLOTS="2"):
            self.assertEqual(0, capacity_snapshot(4)["planned"])

    def test_runtime_preflight_rejects_missing_declared_executable(self) -> None:
        missing = str(controller.REPO_ROOT / ".runtime/tmp/no-such-python.exe")
        with patch.dict("os.environ", {"CODEX_WORKSPACE_PYTHON": missing}, clear=False):
            preflight = runtime_preflight()
        self.assertFalse(preflight["ok"])
        self.assertEqual("configured Python executable does not exist", preflight["reason"])

    def test_dependency_light_bootstrap_reports_missing_modules(self) -> None:
        preflight = controller_bootstrap.probe_runtime(
            sys.executable,
            source="test",
            required_modules=["definitely_missing_pbench_module"],
        )
        self.assertFalse(preflight["ok"])
        self.assertEqual(["definitely_missing_pbench_module"], preflight["missing_modules"])
        self.assertIn("lacks required modules", preflight["reason"])
        self.assertEqual(64, len(preflight["identity_sha256"]))

    def test_peditjson_preflight_uses_real_client_without_starting_worker(self) -> None:
        task_key = f"fixture-preflight-{uuid.uuid4().hex}"
        result = controller.peditjson_runtime_preflight(
            controller.REPO_ROOT,
            {"executable": sys.executable},
            task_key,
        )
        self.assertTrue(result["ok"], result)
        worker = result["worker_result"]
        self.assertEqual("peditjson_runtime_preflight", worker["kind"])
        self.assertEqual(str(Path(sys.executable).absolute()), worker["python_executable"])
        full_run_id = f"pbench-preflight-{controller.hashlib.sha256(task_key.encode('utf-8')).hexdigest()[:24]}"
        endpoint = controller.REPO_ROOT / ".runtime/tmp/peditjson/workers" / controller.hashlib.sha256(full_run_id.encode("utf-8")).hexdigest()[:16] / "endpoint.json"
        self.assertFalse(endpoint.exists())

    def test_failed_publication_preflight_blocks_timing_and_dispatch(self) -> None:
        run, state, _ = self._new_controller_run()
        task = state["tasks"][0]
        task["phase"] = "planning_pending"
        task["active_action"] = None
        task["pflow_started_ns"] = None
        task["publication_preflight"] = {"ok": False, "reason": "fixture missing module"}
        try:
            with self.assertRaisesRegex(controller.BenchError, "peditjson runtime preflight did not pass"):
                controller.next_action(run, state)
            self.assertIsNone(task["pflow_started_ns"])
            self.assertIsNone(task["active_action"])
        finally:
            remove_test_path(run)

    def test_successive_halving_uses_lexicographic_score(self) -> None:
        scores = {
            "fast-one-level": (1, 100.0, 1.0),
            "two-levels": (2, 0.5, 0.1),
            "two-levels-efficient": (2, 0.5, 0.9),
        }
        self.assertEqual(["two-levels-efficient", "two-levels"], successive_halving_order(scores))

    def test_assignment_authority_leak_is_rejected(self) -> None:
        safe = {"kind": "pbench_role_dispatch", "repository": ".runtime/case", "prompt": ".pbench/prompt.md"}
        controller._assert_assignment_isolation(safe)
        leaked = copy.deepcopy(safe)
        leaked["reference"] = "cases/simple/reference/manifest.json"
        with self.assertRaisesRegex(controller.BenchError, "leaks"):
            controller._assert_assignment_isolation(leaked)

    def test_planning_assignment_without_execution_policy_is_rejected(self) -> None:
        action = {
            "kind": "pbench_role_dispatch",
            "phase": "planning",
            "constraints": ["Use normal pplan routing with direct repository evidence."],
        }
        with self.assertRaisesRegex(controller.BenchError, "no-project-execution policy"):
            controller._assert_assignment_isolation(action)

    def test_planning_dispatch_prohibits_project_execution(self) -> None:
        run, _, action = self._new_controller_run()
        try:
            self.assertEqual("planning", action["phase"])
            self.assertIn(
                controller.PBENCH_PLANNING_EXECUTION_POLICY,
                action["constraints"],
            )
        finally:
            remove_test_path(run)

    def test_direct_execution_policy_requires_implicit_auto_and_deadline_blocking(self) -> None:
        action = {
            "kind": "pbench_role_dispatch",
            "phase": "execution",
            "role": "direct_executor",
            "model": "gpt-6.2-sol",
            "effort": "medium",
            "worker_model": "sol",
            "worker_effort": "medium",
            "repository": ".runtime/case",
            "constraints": [
                controller.PBENCH_DIRECT_EXECUTION_POLICY,
                controller.PBENCH_DIRECT_DEADLINE_POLICY,
            ],
        }
        controller._assert_assignment_isolation(action)
        for policy in (
            controller.PBENCH_DIRECT_EXECUTION_POLICY,
            controller.PBENCH_DIRECT_DEADLINE_POLICY,
        ):
            invalid = copy.deepcopy(action)
            invalid["constraints"].remove(policy)
            with self.assertRaisesRegex(controller.BenchError, "cycle/deadline policy"):
                controller._assert_assignment_isolation(invalid)

    def test_dispatch_assigns_peditjson_owner_and_independent_retry_budgets(self) -> None:
        run, state, action = self._new_controller_run()
        try:
            self.assertEqual({"infrastructure": 1, "semantic_repair": 2}, action["retry_budgets"])
            self.assertEqual(5, action["evidence_contract_version"])
            publication = action["peditjson_publication"]
            self.assertEqual("pbench", publication["execution_kind"])
            self.assertEqual(".agents/skills/peditjson/scripts/peditjson_client.py", publication["client_path"])
            self.assertEqual(".pbench/dispatch-evidence-planning.json", publication["target"])
            assignment = controller.safe_join(
                controller.REPO_ROOT,
                state["tasks"][0]["repository"],
            ) / publication["assignment_path"]
            self.assertEqual(action, load_json(assignment))
        finally:
            remove_test_path(run)

    def test_planning_output_validation_binds_recommendation_to_direct_handoff(self) -> None:
        repo = self.template_root / uuid.uuid4().hex
        self.addCleanup(remove_test_path, repo)
        handoff = materialize_direct_handoff(repo).relative_to(repo).as_posix()
        recommendation = {
            "execution": f"pexec {handoff}",
            "model": "gpt-6.2-sol",
            "reasoning_effort": "medium",
            "task_complexity": "medium",
            "context_continuity_risk": "low",
            "assessment_confidence": "high",
            "assurance_level": "direct development evidence",
            "reason": "Focused repository-backed working set.",
            "decomposition": "none",
            "acceptance_advisory": None,
        }
        controller._validate_planning_outputs(repo, "direct", [handoff], recommendation)
        invalid = dict(recommendation)
        invalid["execution"] = "pexec prompts/other-handoff.json"
        with self.assertRaisesRegex(controller.BenchError, "exact executable artifact"):
            controller._validate_planning_outputs(repo, "direct", [handoff], invalid)

    def test_official_status_requires_confirmation_and_isolation(self) -> None:
        result = {
            "kind": "pbench_result",
            "result_id": "fixture-result",
            "run_id": "fixture-run",
            "task_key": "fixture-task",
            "configuration_id": "fixture-config",
            "case_id": "fixture-case",
            "level": "simple",
            "repetition": 1,
            "confirmation": False,
            "qualification_status": "official",
            "route": "direct",
            "correctness": {"verdict": "PASS", "eligible_for_ranking": True, "criteria": []},
            "identities": {key: "1" * 64 for key in ("suite", "controller", "candidate", "environment", "configuration", "case", "prompt", "reference", "grader", "baseline_profile")},
            "source_state": {"suite_clean": True, "candidate_clean": True, "candidate_synthetic": False},
            "artifacts": {"case_repository": ".runtime/case", "planning_evidence": None, "execution_evidence": None, "grading": None, "telemetry": None, "logs": []},
            "isolation": {"enforced": False, "capability": "unavailable", "evidence": "fixture lacks isolation"},
            "timing": {"end_to_end_ms": 1.0, "planning_ms": 0.2, "implementation_ms": 0.8, "judging_ms": None, "batch_scheduling_ms": None, "integration_audit_ms": None, "evaluator_ms": 0.1, "authority": "controller_monotonic"},
            "context_metrics": {},
            "verification_metrics": {
                "check_executions": None,
                "check_duration_ms": None,
                "duplicate_check_executions": None,
                "evidence_reuse_count": None,
                "judge_rerun_count": None,
                "judge_rerun_reasons": {},
                "retained_check_count": None,
                "run_scoped_check_count": None,
                "cleanup_failures": None,
                "infrastructure_failures": None,
                "flaky_outcomes": None,
            },
            "lifecycle": {"terminal_reason": "completed", "terminal_detail": None, "infrastructure_retries": 0, "semantic_repairs": 0, "infrastructure_retry_budget": 1, "semantic_repair_budget": 2, "requested_concurrency": 1, "planned_concurrency": 1, "achieved_concurrency": 1, "available_slots": None, "slot_wait_ms": 0.0, "capacity_degraded": False, "capacity_affected_wall_time": False, "capacity_affected_eligibility": False},
            "retries": 0,
            "timeouts": 0,
            "resume_key": "2" * 64,
            "result_sha256": "0" * 64,
        }
        result["identities"]["baseline_result"] = None
        result["result_sha256"] = controller.result_digest(result)
        scratch = Path(__file__).resolve().parents[4] / ".runtime/tmp/pbench-result-test.json"
        scratch.parent.mkdir(parents=True, exist_ok=True)
        scratch.write_text(json.dumps(result), encoding="utf-8")
        try:
            with self.assertRaisesRegex(controller.BenchError, "confirmation.*enforced isolation"):
                controller.validate_result_file(scratch)
        finally:
            scratch.unlink(missing_ok=True)

    def test_invalid_status_and_missing_execution_authority_fail_schema(self) -> None:
        base = {
            "kind": "pbench_dispatch_evidence",
            "task_key": "task",
            "action_sha256": "a" * 64,
            "phase": "execution",
            "role": "cohesive_plan_orchestrator",
            "status": "PASS",
            "artifact_paths": [],
            "evidence_refs": [],
            "lifecycle_events": [],
            "telemetry": self._telemetry(),
        }
        errors = controller.schema_errors(base, "dispatch-evidence.schema.json")
        self.assertTrue(any("status" in error for error in errors))
        base["status"] = "completed"
        errors = controller.schema_errors(base, "dispatch-evidence.schema.json")
        self.assertTrue(any("authority" in error for error in errors))
        self.assertTrue(any("candidate_identity" in error for error in errors))

    def test_malformed_evidence_gets_one_recovery_then_terminal_invalid_atomically(self) -> None:
        run, state, action = self._new_controller_run()
        evidence = run / "malformed.json"
        try:
            evidence.write_text("{not-json", encoding="utf-8")
            with self.assertRaisesRegex(controller.BenchError, "recovery 1/1"):
                controller.ingest(run, state, evidence)
            persisted = load_json(run / "run.json")
            task = persisted["tasks"][0]
            self.assertEqual("planning_dispatched", task["phase"])
            self.assertEqual(action["action_sha256"], load_json(controller.safe_join(controller.REPO_ROOT, task["active_action"]))["action_sha256"])
            self.assertIsNone(task["result"])
            with self.assertRaisesRegex(controller.BenchError, "recovery exhausted"):
                controller.ingest(run, persisted, evidence)
            terminal = load_json(run / "run.json")
            result = load_json(controller.safe_join(controller.REPO_ROOT, terminal["tasks"][0]["result"]))
            self.assertEqual("complete", terminal["tasks"][0]["phase"])
            self.assertEqual("invalid", result["qualification_status"])
            self.assertEqual(2, result["retries"])
            self.assertEqual(controller.result_digest(result), result["result_sha256"])
        finally:
            remove_test_path(run)

    def test_digest_mismatch_preserves_active_action_for_bounded_recovery(self) -> None:
        run, state, action = self._new_controller_run()
        evidence_path = run / "digest-mismatch.json"
        evidence = {
            "kind": "pbench_dispatch_evidence",
            "task_key": action["task_key"],
            "action_sha256": "f" * 64,
            "phase": "planning",
            "role": action["role"],
            "status": "failed",
            "lifecycle_reason": "completed_without_result",
            "selected_route": "direct",
            "artifact_paths": [],
            "evidence_refs": ["fixture:digest-mismatch"],
            "lifecycle_events": [],
            "telemetry": self._telemetry(),
        }
        try:
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            with self.assertRaisesRegex(controller.BenchError, "digest mismatch.*recovery 1/1"):
                controller.ingest(run, state, evidence_path)
            persisted = load_json(run / "run.json")
            self.assertEqual("planning_dispatched", persisted["tasks"][0]["phase"])
            self.assertIsNotNone(persisted["tasks"][0]["active_action"])
            self.assertEqual(1, persisted["tasks"][0]["evidence_recovery_attempts"]["planning"])
        finally:
            remove_test_path(run)

    def test_controller_deadline_persists_timeout_and_rejects_late_evidence(self) -> None:
        run, state, action = self._new_controller_run()
        evidence_path = run / "late.json"
        evidence = {
            "kind": "pbench_dispatch_evidence",
            "task_key": action["task_key"],
            "action_sha256": action["action_sha256"],
            "phase": "planning",
            "role": action["role"],
            "status": "failed",
            "lifecycle_reason": "deadline_expired",
            "selected_route": "direct",
            "artifact_paths": [],
            "evidence_refs": ["fixture:late"],
            "lifecycle_events": [],
            "telemetry": self._telemetry(),
        }
        self._publish_evidence(evidence_path, evidence)
        future = controller._parse_utc(action["deadline_at_utc"]) + timedelta(milliseconds=1)
        try:
            with patch.object(controller, "_now_utc", return_value=future):
                with self.assertRaisesRegex(controller.BenchError, "late evidence rejected"):
                    controller.ingest(run, state, evidence_path)
            persisted = load_json(run / "run.json")
            task = persisted["tasks"][0]
            result_path = controller.safe_join(controller.REPO_ROOT, task["result"])
            result = load_json(result_path)
            original_digest = result["result_sha256"]
            self.assertEqual("complete", task["phase"])
            self.assertEqual(1, result["timeouts"])
            self.assertEqual("NOT_RUN", result["correctness"]["verdict"])
            with self.assertRaisesRegex(controller.BenchError, "late or duplicate"):
                controller.ingest(run, persisted, evidence_path)
            self.assertEqual(original_digest, load_json(result_path)["result_sha256"])
        finally:
            remove_test_path(run)

    def test_timely_receipt_allows_delayed_ingestion_after_deadline(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        evidence = self._failed_evidence(action, marker="timely")
        self._publish_evidence(evidence_path, evidence)
        before = controller._parse_utc(action["deadline_at_utc"]) - timedelta(milliseconds=1)
        after = controller._parse_utc(action["deadline_at_utc"]) + timedelta(seconds=10)
        try:
            receipt = controller.record_evidence_receipt(
                run, state, task, action, evidence_path, now=before
            )
            with patch.object(controller, "_now_utc", return_value=after):
                controller.ingest(run, state, evidence_path)
            persisted = load_json(run / "run.json")
            result = load_json(controller.safe_join(controller.REPO_ROOT, persisted["tasks"][0]["result"]))
            self.assertEqual("completed_without_result", result["lifecycle"]["terminal_reason"])
            self.assertEqual(receipt["evidence_sha256"], controller.file_digest(evidence_path))
        finally:
            remove_test_path(run)

    def test_opt_in_watcher_ingests_exact_received_bytes_immediately(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        evidence = self._failed_evidence(action, marker="watch-and-ingest")
        self._publish_evidence(evidence_path, evidence)
        try:
            result = controller.watch_and_ingest_evidence(run, state, poll_interval_ms=10)
            self.assertEqual("pbench_watch_ingest_result", result["kind"])
            self.assertEqual("terminal", result["ingestion_outcome"])
            self.assertEqual("complete", result["resulting_task_phase"])
            self.assertEqual(controller.file_digest(evidence_path), result["evidence_sha256"])
            persisted = load_json(run / "run.json")
            self.assertIsNone(persisted["tasks"][0]["active_action"])
            self.assertEqual(1, len(persisted["tasks"][0]["evidence_receipts"]["planning"]))
        finally:
            remove_test_path(run)

    def test_opt_in_watcher_returns_bounded_recovery_without_rerunning_role(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        evidence = self._failed_evidence(action, marker="watch-recovery")
        evidence["telemetry"]["retries"] = 1
        self._publish_evidence(evidence_path, evidence)
        try:
            result = controller.watch_and_ingest_evidence(run, state, poll_interval_ms=10)
            self.assertEqual("recovery_required", result["ingestion_outcome"])
            self.assertEqual("planning_dispatched", result["resulting_task_phase"])
            self.assertIn("recovery 1/1 remains available", result["reason"])
            persisted = load_json(run / "run.json")
            self.assertIsNotNone(persisted["tasks"][0]["active_action"])
            self.assertEqual(1, persisted["tasks"][0]["evidence_recovery_attempts"]["planning"])
        finally:
            remove_test_path(run)

    def test_opt_in_watcher_rejects_replacement_after_receipt(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        self._publish_evidence(evidence_path, self._failed_evidence(action, marker="received"))

        def receive_then_replace(*_args, **_kwargs):
            receipt = controller.record_evidence_receipt(run, state, task, action, evidence_path)
            self._publish_evidence(evidence_path, self._failed_evidence(action, marker="replacement"))
            return receipt

        try:
            with patch.object(controller, "watch_evidence", side_effect=receive_then_replace):
                with self.assertRaisesRegex(controller.BenchError, "changed after the trusted receipt"):
                    controller.watch_and_ingest_evidence(run, state, poll_interval_ms=10)
            persisted = load_json(run / "run.json")
            self.assertIsNotNone(persisted["tasks"][0]["active_action"])
            self.assertEqual(1, len(persisted["tasks"][0]["evidence_receipts"]["planning"]))
        finally:
            remove_test_path(run)

    def test_grade_action_emits_equivalent_executable_string_and_argv(self) -> None:
        run, state, _ = self._new_controller_run()
        spaced = controller.REPO_ROOT / ".runtime/tmp/pbench grade path"
        task = state["tasks"][0]
        task["phase"] = "grading_pending"
        task["active_action"] = None
        try:
            action = controller._grade_action(spaced, state, task)
            argv = action["command_argv"]
            self.assertEqual(str(Path(sys.executable).absolute()), argv[0])
            self.assertEqual("grade", argv[2])
            self.assertEqual("--task-key", argv[4])
            self.assertEqual(task["task_key"], argv[5])
            parsed = controller.build_parser().parse_args(argv[2:])
            self.assertEqual("grade", parsed.command)
            self.assertEqual(spaced.resolve(), parsed.run.resolve())
            self.assertEqual(task["task_key"], parsed.task_key)
            self.assertIn(task["task_key"], action["command"])
            self.assertIn("pbench grade path", action["command"])
            completed = controller.subprocess.run(
                argv,
                cwd=controller.REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(1, completed.returncode)
            self.assertIn("run state is missing", completed.stderr)
            self.assertNotIn("unrecognized arguments", completed.stderr)
        finally:
            remove_test_path(run)

    def test_semantic_repairs_do_not_consume_infrastructure_retry_budget(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        evidence = self._failed_evidence(action, marker="semantic-repair")
        evidence["lifecycle_reason"] = "semantic_judge_failure"
        evidence["telemetry"]["semantic_repairs"] = 1
        evidence["telemetry"]["retries"] = 1
        evidence["lifecycle_events"] = [{
            "event_type": "semantic_repair",
            "reason_code": "semantic_judge_failure",
            "summary": "resident judge requested one bounded repair",
            "evidence_refs": ["fixture:judge-finding"],
        }]
        self._publish_evidence(evidence_path, evidence)
        try:
            controller.ingest(run, state, evidence_path)
            persisted = load_json(run / "run.json")
            result = load_json(controller.safe_join(controller.REPO_ROOT, persisted["tasks"][0]["result"]))
            self.assertEqual(0, result["lifecycle"]["infrastructure_retries"])
            self.assertEqual(1, result["lifecycle"]["semantic_repairs"])
            self.assertEqual(1, result["lifecycle"]["infrastructure_retry_budget"])
            self.assertEqual(2, result["lifecycle"]["semantic_repair_budget"])
        finally:
            remove_test_path(run)

    def test_receipt_rejects_partial_publication_and_accepts_bounded_correction(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        try:
            evidence_path.write_text('{"kind":"pbench_dispatch_evidence"', encoding="utf-8")
            with self.assertRaisesRegex(controller.BenchError, "complete JSON publication"):
                controller.record_evidence_receipt(run, state, task, action, evidence_path)
            corrected = self._failed_evidence(action, marker="corrected")
            evidence_path.write_text(json.dumps(corrected), encoding="utf-8")
            with self.assertRaisesRegex(controller.BenchError, "canonical peditjson publication"):
                controller.record_evidence_receipt(run, state, task, action, evidence_path)
            self._publish_evidence(evidence_path, corrected)
            receipt = controller.record_evidence_receipt(run, state, task, action, evidence_path)
            self.assertEqual(controller.file_digest(evidence_path), receipt["evidence_sha256"])
            self.assertEqual(1, len(task["evidence_receipts"]["planning"]))
        finally:
            remove_test_path(run)

    def test_replacement_after_receipt_is_late_and_digest_tampering_fails_closed(self) -> None:
        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        self._publish_evidence(evidence_path, self._failed_evidence(action, marker="received"))
        try:
            receipt = controller.record_evidence_receipt(run, state, task, action, evidence_path)
            replacement = self._failed_evidence(action, marker="replacement")
            self._publish_evidence(evidence_path, replacement)
            with self.assertRaisesRegex(controller.BenchError, "changed after the trusted receipt"):
                controller.ingest(
                    run,
                    state,
                    evidence_path,
                    expected_evidence_sha256=receipt["evidence_sha256"],
                )
            after = controller._parse_utc(action["deadline_at_utc"]) + timedelta(milliseconds=1)
            with patch.object(controller, "_now_utc", return_value=after):
                with self.assertRaisesRegex(controller.BenchError, "late evidence rejected"):
                    controller.ingest(run, state, evidence_path)
        finally:
            remove_test_path(run)

        run, state, action = self._new_controller_run()
        task = state["tasks"][0]
        evidence_path = controller._expected_evidence_path(task, action)
        self._publish_evidence(evidence_path, self._failed_evidence(action, marker="tamper"))
        try:
            controller.record_evidence_receipt(run, state, task, action, evidence_path)
            receipt_path = controller.safe_join(controller.REPO_ROOT, task["evidence_receipts"]["planning"][0])
            receipt = load_json(receipt_path)
            receipt["size_bytes"] += 1
            controller.write_json(receipt_path, receipt)
            with self.assertRaisesRegex(controller.BenchError, "receipt digest mismatch"):
                controller.ingest(run, state, evidence_path)
        finally:
            remove_test_path(run)

    def test_terminal_diary_cross_checks_controller_artifacts(self) -> None:
        run, state, _ = self._new_controller_run()
        diary_path = controller.safe_join(controller.REPO_ROOT, state["diary"]["path"])
        try:
            controller.supersede_incomplete(run, state, "fixture-terminal")
            report = controller.build_report(run, state)
            validation = controller.validate_diary(run, state, terminal=True)
            self.assertTrue(validation["validated"])
            self.assertTrue(validation["terminal"])
            self.assertEqual(report["report_sha256"], controller.report_digest(report))
            text = diary_path.read_text(encoding="utf-8")
            self.assertIn("#### Controller artifact cross-check manifest", text)
            self.assertIn(state["tasks"][0]["result_sha256"], text)
        finally:
            remove_test_path(run)

    def test_controller_actions_reuse_one_diary_and_create_new_collision_fails_closed(self) -> None:
        run, state, _ = self._new_controller_run()
        path = controller.safe_join(controller.REPO_ROOT, state["diary"]["path"])
        before = path.read_bytes()
        entries = state["diary"]["entries"]
        try:
            with self.assertRaisesRegex(controller.BenchError, "already exists"):
                controller.create_diary(state["run_id"], state["mode"])
            controller.append_event(
                state,
                "controller-action-recorded",
                observed="fixture controller action",
                expected="the same diary is appended",
                validation="passed",
            )
            self.assertEqual(entries + 1, state["diary"]["entries"])
            self.assertEqual(1, len(list(path.parent.glob(f"{state['run_id']}-pbench-diary.md"))))
            self.assertTrue(path.read_bytes().startswith(before))
        finally:
            remove_test_path(run)

    def test_public_start_compare_and_tune_reject_removed_resume_flag(self) -> None:
        invocations = (
            ["start", "simple", "--resume", "run"],
            ["compare", "--matrix", "matrix.json", "--resume", "run"],
            ["tune", "--search-space", "search.json", "--resume", "run"],
        )
        for invocation in invocations:
            with self.subTest(invocation=invocation), self.assertRaises(SystemExit):
                controller.build_parser().parse_args(invocation)

    def test_superseded_candidate_terminalizes_incomplete_tasks_as_invalid(self) -> None:
        run, state, _ = self._new_controller_run()
        try:
            self.assertEqual(1, controller.supersede_incomplete(run, state, "contract_repaired"))
            persisted = load_json(run / "run.json")
            task = persisted["tasks"][0]
            result = load_json(controller.safe_join(controller.REPO_ROOT, task["result"]))
            self.assertEqual("complete", task["phase"])
            self.assertIsNone(task["active_action"])
            self.assertEqual("invalid", result["qualification_status"])
            self.assertEqual("NOT_RUN", result["correctness"]["verdict"])
            self.assertFalse(result["correctness"]["eligible_for_ranking"])
        finally:
            remove_test_path(run)

    def test_single_and_batch_candidates_are_materialized_for_grading_after_cleanup(self) -> None:
        for route in ("single", "independent_batch"):
            with self.subTest(route=route):
                scratch = Path(__file__).resolve().parents[4] / ".runtime/tmp" / f"pbench-materialize-{route}-{uuid.uuid4().hex}"
                scratch.mkdir(parents=True)
                try:
                    (scratch / "payload.txt").write_text("base\n", encoding="utf-8")
                    base = init_snapshot(scratch, "base")
                    (scratch / "payload.txt").write_text(f"accepted-{route}\n", encoding="utf-8")
                    accepted = init_snapshot(scratch, f"accepted-{route}")
                    candidate = {
                        "kind": "candidate_identity",
                        "repository_id": controller._repository_id(scratch),
                        "base_commit": base["commit"],
                        "parent_commit": base["commit"],
                        "candidate_commit": accepted["commit"],
                        "candidate_tree": accepted["tree"],
                    }
                    controller.git(scratch, "reset", "--hard", base["commit"])
                    controller._materialize_accepted_candidate(scratch, base["commit"], candidate)
                    self.assertEqual(accepted["commit"], controller.git(scratch, "rev-parse", "HEAD").stdout.strip())
                    self.assertEqual(f"accepted-{route}\n", (scratch / "payload.txt").read_text(encoding="utf-8"))
                finally:
                    remove_test_path(scratch)


if __name__ == "__main__":
    unittest.main()
