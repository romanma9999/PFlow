from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_pflow_shared/tests"
PLAN_SCRIPTS = REPO_ROOT / ".agents/skills/pexecplan/scripts"
for path in (SHARED_SCRIPTS, SHARED_TESTS, PLAN_SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_runtime import (  # noqa: E402
    DEFAULT_SCHEMA_STORE,
    ExecutionValidationError,
    acceptance_authorized,
    append_transition_once,
    candidate_from_git,
    document_digest,
    effective_strict_judge,
    effective_worker_runtime,
    judge_failure_action,
    parse_worker_runtime_invocation,
    resolve_resume_worker_runtime,
    required_full_audit_action,
    role_recovery_action,
    transition_identity,
    recover_worker_failure,
    validate_candidate_git,
    validate_execution_run,
    validate_judge_assignment,
    validate_judge_exchange,
    validate_worker_assignment,
    validate_worker_exchange,
    worker_runtime_config,
    worker_spawn_parameters,
)
from execution_test_helpers import (  # noqa: E402
    checks,
    accepted_run,
    commit_index,
    git,
    GitRepoSeed,
    judge_assignment,
    judge_result,
    lifecycle_event,
    full_audit_required_result,
    remove_test_path,
    repair_required_result,
    worker_assignment,
    worker_result,
    write_document,
)
from validate_execution_evidence import (  # noqa: E402
    materialize_immutable_artifact,
    result_matches_active_dispatch,
    validate_publication_preconditions,
)


TEST_ROOT = REPO_ROOT / ".runtime/tmp/current-execution-tests"


class CurrentExecutionArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo_seed = GitRepoSeed(TEST_ROOT)
        owner = cls(methodName="runTest")
        owner._repo_fixture = None
        owner.run_id = "run-current"
        owner.short_id = hashlib.sha256(owner.run_id.encode()).hexdigest()[:16]
        try:
            cls.pure_accepted_run = copy.deepcopy(owner._accepted_run())
        except Exception:
            cls.repo_seed.close()
            raise
        finally:
            if owner._repo_fixture is not None:
                remove_test_path(owner._repo_fixture["root"])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.repo_seed.close()

    def setUp(self) -> None:
        self._repo_fixture = None
        self.run_id = "run-current"
        self.short_id = hashlib.sha256(self.run_id.encode()).hexdigest()[:16]

    def tearDown(self) -> None:
        if self._repo_fixture is not None:
            remove_test_path(self._repo_fixture["root"])

    def _ensure_repo_fixture(self) -> dict:
        if self._repo_fixture is None:
            copied = self.repo_seed.copy()
            candidate = candidate_from_git(
                copied.root,
                base_commit=copied.base,
                candidate_commit=copied.candidate,
            )
            self._repo_fixture = {
                "root": copied.root,
                "base": copied.base,
                "commit": copied.candidate,
                "candidate": candidate,
                "base_tree": git(copied.root, "rev-parse", f"{copied.base}^{{tree}}"),
            }
        return self._repo_fixture

    @property
    def root(self) -> Path:
        return self._ensure_repo_fixture()["root"]

    @property
    def base(self) -> str:
        return self._ensure_repo_fixture()["base"]

    @property
    def commit(self) -> str:
        return self._ensure_repo_fixture()["commit"]

    @property
    def candidate(self) -> dict:
        return self._ensure_repo_fixture()["candidate"]

    @property
    def base_tree(self) -> str:
        return self._ensure_repo_fixture()["base_tree"]

    def _accepted_run(self) -> dict:
        run, _ = accepted_run(self.root, self.candidate, self.run_id)
        run["execution_kind"] = "plan"
        return run

    def _accepted_state(self) -> dict:
        return copy.deepcopy(self.pure_accepted_run)

    def _running_fixture(self) -> dict:
        path = (
            REPO_ROOT
            / ".agents/skills/_pflow_shared/tests/fixtures/current-execution/execution_run.json"
        )
        return json.loads(path.read_text(encoding="utf-8"))

    def test_exact_eight_execution_schemas_are_materialized(self) -> None:
        expected = {
            "candidate_identity.schema.json",
            "execution_run.schema.json",
            "worker_assignment.schema.json",
            "worker_result.schema.json",
            "judge_assignment.schema.json",
            "judge_verdict.schema.json",
            "judge_result.schema.json",
            "batch_run.schema.json",
        }
        schema_root = REPO_ROOT / ".agents/skills/_pflow_shared/schemas"
        execution_names = {path.name for path in schema_root.glob("*.schema.json") if path.name in expected}
        self.assertEqual(expected, execution_names)
        for name in expected:
            self.assertGreater((schema_root / name).stat().st_size, 0)
            DEFAULT_SCHEMA_STORE.validator(name.removesuffix(".schema.json"))

    def test_runtime_paths_are_ignored_and_source_paths_are_versionable(self) -> None:
        runtime_paths = (
            "prompts/example/runs/example-run/run.json",
            "prompts/.pflow/wt/0123456789abcdef/impl/file.json",
            ".runtime/tmp/peditjson/workers/example/endpoint.json",
        )
        for path in runtime_paths:
            ignored = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "check-ignore", "-q", "--", path],
                check=False,
            )
            self.assertEqual(0, ignored.returncode, path)
        source = ".agents/skills/_pflow_shared/schemas/execution_run.schema.json"
        source_ignored = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "check-ignore", "-q", "--", source],
            check=False,
        )
        self.assertNotEqual(0, source_ignored.returncode)
        tree = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "ls-tree", "-r", "--name-only", "HEAD"],
            text=True,
        ).splitlines()
        self.assertFalse(
            any(
                (path.startswith("prompts/") and "/runs/" in path)
                or path.startswith("prompts/.pflow/wt/")
                for path in tree
            )
        )

    def test_public_command_help_and_profiles_describe_resident_strict_lifecycle(self) -> None:
        plan_help = (REPO_ROOT / ".agents/skills/pexecplan/SKILL.md").read_text(encoding="utf-8")
        batch_help = (REPO_ROOT / ".agents/skills/pexecbatch/SKILL.md").read_text(encoding="utf-8")
        executor = (REPO_ROOT / ".codex/agents/pflow-executor.toml").read_text(encoding="utf-8")
        judge = (REPO_ROOT / ".codex/agents/pflow-judge.toml").read_text(encoding="utf-8")
        self.assertIn("[--strict-judge]", plan_help)
        self.assertIn("[--model <worker-alias>]", plan_help)
        self.assertIn("[--effort <low|medium|high|xhigh|max|ultra>]", plan_help)
        self.assertIn("[--strict-judge]", batch_help)
        self.assertIn("resident", executor.lower())
        self.assertIn("delta", judge.lower())
        self.assertNotIn("sanitized_findings", plan_help + batch_help + executor + judge)

    def test_worker_runtime_defaults_supported_values_and_spawn_mapping(self) -> None:
        self.assertEqual(
            {
                "worker_model": "sol",
                "worker_runtime_model": "gpt-6.2-sol",
                "worker_effort": "medium",
            },
            worker_runtime_config(),
        )
        for model, runtime_model in (
            ("sol", "gpt-6.2-sol"),
            ("terra", "gpt-5.6-terra"),
        ):
            for effort in ("low", "medium", "high", "xhigh", "max", "ultra"):
                state = {"worker_model": model, "worker_effort": effort}
                self.assertEqual(runtime_model, effective_worker_runtime(state)["worker_runtime_model"])
                self.assertEqual(
                    {
                        "agent_type": "pflow_executor",
                        "fork_turns": "none",
                        "model": runtime_model,
                        "reasoning_effort": effort,
                    },
                    worker_spawn_parameters(state),
                )

    def test_worker_runtime_invocation_parses_defaults_and_every_supported_value(self) -> None:
        defaults = parse_worker_runtime_invocation(["plans/cohesive.json", "--strict-judge"])
        self.assertEqual(("plans/cohesive.json", "--strict-judge"), defaults.arguments)
        self.assertEqual("sol", defaults.worker_model)
        self.assertEqual("gpt-6.2-sol", defaults.worker_runtime_model)
        self.assertEqual("medium", defaults.worker_effort)
        self.assertFalse(defaults.model_explicit)
        self.assertFalse(defaults.effort_explicit)

        for model, runtime_model in (("sol", "gpt-6.2-sol"), ("terra", "gpt-5.6-terra")):
            parsed = parse_worker_runtime_invocation(["--model", model, "plans/cohesive.json"])
            self.assertEqual(model, parsed.worker_model)
            self.assertEqual(runtime_model, parsed.worker_runtime_model)
            self.assertTrue(parsed.model_explicit)
        for effort in ("low", "medium", "high", "xhigh", "max", "ultra"):
            parsed = parse_worker_runtime_invocation(["resume", "run.json", "--effort", effort])
            self.assertEqual(effort, parsed.worker_effort)
            self.assertTrue(parsed.effort_explicit)

    def test_worker_runtime_invocation_rejects_missing_duplicate_and_malformed_flags(self) -> None:
        for invocation, message in (
            (["plans/cohesive.json", "--model"], "--model requires a value"),
            (["--effort", "--strict-judge", "plans/cohesive.json"], "--effort requires a value"),
            (["--model", "sol", "--model", "terra", "plans/cohesive.json"], "--model may be specified only once"),
            (["--effort", "low", "--effort", "high", "plans/cohesive.json"], "--effort may be specified only once"),
            (["--model", "luna", "plans/cohesive.json"], "Unsupported worker model"),
            (["--effort", "extreme", "plans/cohesive.json"], "Unsupported worker effort"),
        ):
            with self.subTest(invocation=invocation), self.assertRaisesRegex(
                ExecutionValidationError, message
            ):
                parse_worker_runtime_invocation(invocation)

    def test_worker_runtime_rejects_invalid_values_before_resume_mutation(self) -> None:
        for model in ("", "luna", "SOL", 1):
            with self.subTest(model=model), self.assertRaisesRegex(
                ExecutionValidationError, "Unsupported worker model"
            ):
                worker_runtime_config(model, "medium")
        for effort in ("", "none", "extreme", 1):
            with self.subTest(effort=effort), self.assertRaisesRegex(
                ExecutionValidationError, "Unsupported worker effort"
            ):
                worker_runtime_config("sol", effort)

        state = {"worker_model": "terra", "worker_effort": "high"}
        before = copy.deepcopy(state)
        self.assertEqual(before | {"worker_runtime_model": "gpt-5.6-terra"}, resolve_resume_worker_runtime(state))
        with self.assertRaisesRegex(ExecutionValidationError, "worker model conflicts"):
            resolve_resume_worker_runtime(state, requested_model="sol")
        with self.assertRaisesRegex(ExecutionValidationError, "worker effort conflicts"):
            resolve_resume_worker_runtime(state, requested_effort="medium")
        self.assertEqual(before, state)

        resumed = parse_worker_runtime_invocation(
            ["resume", "run.json"],
            resume_state=state,
        )
        self.assertEqual("terra", resumed.worker_model)
        self.assertEqual("high", resumed.worker_effort)
        with self.assertRaisesRegex(ExecutionValidationError, "worker model conflicts"):
            parse_worker_runtime_invocation(
                ["resume", "run.json", "--model", "sol"],
                resume_state=state,
            )
        with self.assertRaisesRegex(ExecutionValidationError, "worker effort conflicts"):
            parse_worker_runtime_invocation(
                ["resume", "run.json", "--effort", "medium"],
                resume_state=state,
            )

    def test_legacy_worker_runtime_defaults_without_mutating_state(self) -> None:
        legacy = {}
        self.assertEqual(
            {
                "worker_model": "sol",
                "worker_runtime_model": "gpt-6.2-sol",
                "worker_effort": "medium",
            },
            effective_worker_runtime(legacy),
        )
        self.assertEqual({}, legacy)
        with self.assertRaisesRegex(ExecutionValidationError, "Unsupported worker model"):
            effective_worker_runtime({"worker_model": None})

    def test_worker_runtime_state_round_trip_persists_resume_configuration(self) -> None:
        run = self._running_fixture()
        run["worker_model"] = "terra"
        run["worker_effort"] = "ultra"
        round_trip = json.loads(json.dumps(run))
        validate_execution_run(round_trip)
        self.assertEqual(
            {
                "worker_model": "terra",
                "worker_runtime_model": "gpt-5.6-terra",
                "worker_effort": "ultra",
            },
            resolve_resume_worker_runtime(round_trip),
        )

    def test_worker_and_judge_assignments_are_zero_history_and_minimal(self) -> None:
        initial = worker_assignment(self.candidate, self.run_id, self.short_id)
        repair = worker_assignment(self.candidate, self.run_id, self.short_id, repair=True)
        judge = judge_assignment(self.candidate, self.run_id, self.short_id, base_tree=self.base_tree)
        validate_worker_assignment(initial)
        validate_worker_assignment(repair)
        validate_judge_assignment(judge)
        self.assertFalse(initial["history_inherited"])
        self.assertTrue(repair["history_inherited"])
        self.assertEqual("resident", repair["fork_turns"])
        self.assertEqual("none", judge["fork_turns"])
        polluted = copy.deepcopy(judge)
        polluted["executor_logs"] = ["persuasion"]
        with self.assertRaises(ExecutionValidationError):
            validate_judge_assignment(polluted)
        unsanitized = copy.deepcopy(repair)
        unsanitized["authoritative_verdict"]["summary"] = "orchestrator paraphrase"
        with self.assertRaises(ExecutionValidationError):
            validate_worker_assignment(unsanitized)

    def test_assignments_require_unique_countable_criteria_and_exact_run_paths(self) -> None:
        worker = worker_assignment(self.candidate, self.run_id, self.short_id)
        worker["acceptance_criteria"].append(
            {"id": "AC-01", "text": "A duplicate identifier must not collapse coverage."}
        )
        worker["assignment_digest"] = document_digest(
            worker,
            omit=("assignment_digest",),
        )
        with self.assertRaises(ExecutionValidationError):
            validate_worker_assignment(worker)

        judge = judge_assignment(self.candidate, self.run_id, self.short_id, base_tree=self.base_tree)
        judge["checkout"]["path"] = "prompts/.pflow/wt/0000000000000000/judge"
        judge["assignment_digest"] = document_digest(
            judge,
            omit=("assignment_digest",),
        )
        with self.assertRaises(ExecutionValidationError):
            validate_judge_assignment(judge)

    def test_pass_rejects_duplicate_or_contradictory_evidence(self) -> None:
        assignment = judge_assignment(
            self.candidate,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
        )
        result = judge_result(assignment)
        result["verdict_payload"]["criterion_evidence"].append(
            {
                "criterion_id": "AC-01",
                "status": "unsatisfied",
                "direct_evidence": "A contradictory observation remains.",
            }
        )
        with self.assertRaises(ExecutionValidationError):
            validate_judge_exchange(assignment, result, repo_root=self.root)

    def test_complete_audits_require_full_known_ledger_and_check_coverage(self) -> None:
        assignment = judge_assignment(
            self.candidate, self.run_id, self.short_id, base_tree=self.base_tree
        )
        assignment["acceptance_criteria"].append(
            {
                "id": "AC-02",
                "source": "Definition of Done",
                "text": "The complete audit covers the second criterion.",
                "verification_horizon": "task_only",
                "check_ids": ["check-2"],
                "failure_action": "Reject incomplete evidence.",
            }
        )
        assignment["required_checks"].append(
            {
                "id": "check-2",
                "kind": "inspection",
                "procedure": "Verify the second requirement.",
                "expected_observation": "The second requirement is satisfied.",
                "evidence_class": "direct",
                "stage": "candidate",
                "lifecycle": "none",
                "failure_action": "Reject incomplete evidence.",
            }
        )
        assignment["assignment_digest"] = document_digest(
            assignment, omit=("assignment_digest",)
        )
        incomplete = repair_required_result(assignment)
        with self.assertRaisesRegex(ExecutionValidationError, "every criterion"):
            validate_judge_exchange(assignment, incomplete)

        known_assignment = judge_assignment(
            self.candidate, self.run_id, self.short_id, base_tree=self.base_tree
        )
        unknown = repair_required_result(known_assignment)
        unknown["verdict_payload"]["criterion_evidence"][0]["criterion_id"] = "AC-unknown"
        with self.assertRaisesRegex(ExecutionValidationError, "unknown criterion"):
            validate_judge_exchange(known_assignment, unknown)

    def test_git_candidate_and_role_exchange_reject_mismatches(self) -> None:
        validate_candidate_git(self.candidate, self.root)
        bad_candidate = copy.deepcopy(self.candidate)
        bad_candidate["candidate_tree"] = "f" * 40
        with self.assertRaises(ExecutionValidationError):
            validate_candidate_git(bad_candidate, self.root)
        assignment = worker_assignment(self.candidate, self.run_id, self.short_id)
        result = worker_result(assignment, candidate=self.candidate)
        validate_worker_exchange(assignment, result, repo_root=self.root)
        result["dispatch_id"] = "stale-worker"
        with self.assertRaises(ExecutionValidationError):
            validate_worker_exchange(assignment, result, repo_root=self.root)

    def test_completed_role_results_match_their_live_git_checkouts(self) -> None:
        worker_path = self.root / f"prompts/.pflow/wt/{self.short_id}/impl"
        git(self.root, "worktree", "add", "-b", "exec/live-worker", str(worker_path), self.base)
        (worker_path / "worker.txt").write_text("implemented\n", encoding="utf-8")
        git(worker_path, "add", "worker.txt")
        worker_commit = commit_index(
            worker_path,
            "worker candidate",
            parent=self.base,
        )
        worker_candidate = candidate_from_git(
            self.root,
            base_commit=self.base,
            candidate_commit=worker_commit,
        )
        assignment = worker_assignment(worker_candidate, self.run_id, self.short_id)
        result = worker_result(assignment, candidate=worker_candidate)
        validate_worker_exchange(
            assignment,
            result,
            repo_root=self.root,
            base_commit=self.base,
            require_worktree=True,
        )
        (worker_path / "dirty.txt").write_text("dirty\n", encoding="utf-8")
        with self.assertRaises(ExecutionValidationError):
            validate_worker_exchange(
                assignment,
                result,
                repo_root=self.root,
                base_commit=self.base,
                require_worktree=True,
            )
        (worker_path / "dirty.txt").unlink()

        judge_path = self.root / f"prompts/.pflow/wt/{self.short_id}/judge"
        git(self.root, "worktree", "add", "--detach", str(judge_path), worker_commit)
        judge = judge_assignment(
            worker_candidate,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
        )
        verdict = judge_result(judge)
        validate_judge_exchange(
            judge,
            verdict,
            repo_root=self.root,
            require_checkout=True,
        )
        (judge_path / "audit-output.txt").write_text("must use scratch\n", encoding="utf-8")
        with self.assertRaises(ExecutionValidationError):
            validate_judge_exchange(
                judge,
                verdict,
                repo_root=self.root,
                require_checkout=True,
            )

    def test_acceptance_requires_fresh_exact_complete_pass(self) -> None:
        run = self._accepted_run()
        validate_execution_run(run, repo_root=self.root)
        self.assertTrue(acceptance_authorized(run, self.root))
        result_path = self.root / run["acceptance"]["judge_result_ref"]
        result = __import__("json").loads(result_path.read_text(encoding="utf-8"))
        result["status"] = "FAIL"
        result["verdict_payload"]["decision"] = "REPAIR_REQUIRED"
        result["verdict_payload"]["decision_reason"] = "A defect remains."
        result["verdict_payload"]["actionable_findings"] = [{"finding_id": "f-1", "criterion_id": "AC-01", "problem": "bad", "location": "tracked.txt", "expected_behavior": "good", "direct_observation": "failed", "repair_suggestion": None}]
        run["acceptance"]["judge_result_digest"] = write_document(result_path, result)
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(run, repo_root=self.root)
        fresh = self._accepted_run()
        fresh["role_history"].append(
            {
                "role": "worker",
                "dispatch_id": "worker-after-judge",
                "assignment_ref": "prompts/group/runs/run-current/assignments/worker-after-judge.json",
                "result_ref": None,
                "status": "lost",
                "transition_id": "worker-after-judge",
                "logical_role_id": "worker",
                "role_instance_id": "worker-1",
                "audit_type": None,
                "decision": None,
                "reason_code": "agent_service_interrupted",
            }
        )
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(fresh, repo_root=self.root)

    def test_candidate_mutation_after_judging_is_rejected(self) -> None:
        run = self._accepted_run()
        implementation = self.root / run["implementation"]["path"]
        implementation.mkdir(parents=True)
        (implementation / "uncommitted.txt").write_text("mutation\n", encoding="utf-8")
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(run, repo_root=self.root)

    def test_failed_and_blocked_cleanup_do_not_require_acceptance(self) -> None:
        run = self._accepted_state()
        for outcome, cleanup in (("failed", "complete"), ("blocked", "retained")):
            terminal = copy.deepcopy(run)
            terminal["outcome"] = outcome
            terminal["cleanup"] = cleanup
            terminal["acceptance"] = None
            terminal["blocker"] = f"{outcome} reason"
            terminal["role_history"] = []
            terminal["artifact_refs"] = []
            terminal["lifecycle"]["verdict"] = None
            terminal["lifecycle"]["terminal_reason"] = terminal["blocker"]
            terminal["lifecycle"]["events"] = [
                event
                for event in terminal["lifecycle"]["events"]
                if event["event_type"] == "role_created"
            ]
            terminal["lifecycle"]["events"].append(
                lifecycle_event(
                    "terminal_published",
                    role="orchestrator",
                    role_instance_id=None,
                    reason=f"Published the {outcome} terminal outcome.",
                )
            )
            validate_execution_run(terminal)

    def test_run_state_binds_folder_base_candidate_and_terminal_roles(self) -> None:
        run = self._accepted_run()
        wrong_folder = copy.deepcopy(run)
        wrong_folder["run_folder"] = "prompts/group/runs/another-run"
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(wrong_folder)

        wrong_base = copy.deepcopy(run)
        wrong_base["base_tree"] = "f" * 40
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(wrong_base, repo_root=self.root)

        active_terminal = copy.deepcopy(run)
        active_terminal["active_dispatch"] = {
            "role": "worker",
            "dispatch_id": "worker-late",
            "assignment_ref": "prompts/group/runs/run-current/assignments/worker-late.json",
            "assignment_digest": "a" * 64,
            "expected_parent": self.commit,
            "transition_id": "worker-late",
            "logical_role_id": "worker",
            "role_instance_id": "worker-1",
            "audit_type": None,
        }
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(active_terminal)

    def test_direct_execution_cannot_authorize_acceptance(self) -> None:
        run = self._accepted_run()
        run["execution_kind"] = "direct"
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(run, repo_root=self.root)

    def test_exact_verdict_and_linear_descendant_repair_payload_are_enforced(self) -> None:
        initial_judge = judge_assignment(
            self.candidate, self.run_id, self.short_id, base_tree=self.base_tree
        )
        rejected = repair_required_result(initial_judge)
        verdict_ref = f"prompts/group/runs/{self.run_id}/results/judge-1.json"
        verdict_digest = write_document(self.root / verdict_ref, rejected)
        repair = worker_assignment(
            self.candidate,
            self.run_id,
            self.short_id,
            repair=True,
            verdict_ref=verdict_ref,
            verdict_digest=verdict_digest,
        )
        validate_worker_assignment(repair, repo_root=self.root)
        (self.root / "tracked.txt").write_text("repair-1\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        commit_2 = commit_index(self.root, "repair 1", parent=self.commit)
        repaired = worker_result(repair, current_commit=commit_2)
        self.assertEqual(
            {"previous_commit", "current_commit"}, set(repaired["repair"])
        )
        validate_worker_exchange(repair, repaired, repo_root=self.root)

        (self.root / "tracked.txt").write_text("repair-2\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        commit_3 = commit_index(self.root, "repair 2", parent=commit_2)
        multi_commit_repair = worker_result(repair, current_commit=commit_3)
        validate_worker_exchange(repair, multi_commit_repair, repo_root=self.root)

        candidate_3 = candidate_from_git(
            self.root, base_commit=self.base, candidate_commit=commit_3
        )
        delta = judge_assignment(
            candidate_3,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
            audit_type="delta",
            previous_candidate=self.candidate,
            prior_verdict={"artifact_ref": verdict_ref, "sha256": verdict_digest},
            active_finding_ids=["finding-1"],
            active_criterion_ids=["AC-01"],
        )
        validate_judge_assignment(delta, repo_root=self.root)

        (self.root / "tracked.txt").write_text("sibling repair\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        sibling = commit_index(self.root, "sibling repair", parent=self.base)
        invalid_sibling = worker_result(repair, current_commit=sibling)
        with self.assertRaisesRegex(ExecutionValidationError, "strict descendant"):
            validate_worker_exchange(repair, invalid_sibling, repo_root=self.root)

    def test_repair_rejects_merge_anywhere_in_the_descendant_range(self) -> None:
        initial_judge = judge_assignment(
            self.candidate, self.run_id, self.short_id, base_tree=self.base_tree
        )
        rejected = repair_required_result(initial_judge)
        verdict_ref = f"prompts/group/runs/{self.run_id}/results/judge-merge.json"
        verdict_digest = write_document(self.root / verdict_ref, rejected)
        repair = worker_assignment(
            self.candidate,
            self.run_id,
            self.short_id,
            repair=True,
            verdict_ref=verdict_ref,
            verdict_digest=verdict_digest,
        )
        (self.root / "side.txt").write_text("side\n", encoding="utf-8")
        git(self.root, "add", "side.txt")
        side_commit = commit_index(self.root, "side", parent=self.base)
        tree = git(self.root, "write-tree")
        merge_commit = subprocess.run(
            [
                "git",
                "-C",
                str(self.root),
                "commit-tree",
                tree,
                "-p",
                self.commit,
                "-p",
                side_commit,
            ],
            input="merge repair\n",
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        git(self.root, "update-ref", "HEAD", merge_commit)
        (self.root / "tracked.txt").write_text("post-merge repair\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        final_commit = commit_index(self.root, "post-merge repair", parent=merge_commit)
        result = worker_result(repair, current_commit=final_commit)
        with self.assertRaisesRegex(ExecutionValidationError, "no merge commits"):
            validate_worker_exchange(repair, result, repo_root=self.root)

    def test_delta_acceptance_escalation_and_strict_fresh_context(self) -> None:
        initial_judge = judge_assignment(
            self.candidate, self.run_id, self.short_id, base_tree=self.base_tree
        )
        rejected = repair_required_result(initial_judge)
        verdict_ref = f"prompts/group/runs/{self.run_id}/results/judge-1.json"
        verdict_digest = write_document(self.root / verdict_ref, rejected)
        (self.root / "tracked.txt").write_text("focused repair\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        commit_2 = commit_index(self.root, "focused repair", parent=self.commit)
        candidate_2 = candidate_from_git(
            self.root, base_commit=self.base, candidate_commit=commit_2
        )
        delta = judge_assignment(
            candidate_2,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
            audit_type="delta",
            previous_candidate=self.candidate,
            prior_verdict={"artifact_ref": verdict_ref, "sha256": verdict_digest},
            active_finding_ids=["finding-1"],
            active_criterion_ids=["AC-01"],
        )
        validate_judge_exchange(delta, judge_result(delta), repo_root=self.root)
        validate_judge_exchange(
            delta, full_audit_required_result(delta), repo_root=self.root
        )

        default_full = judge_assignment(
            candidate_2,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
            audit_type="required_full",
        )
        validate_judge_assignment(default_full, repo_root=self.root)
        self.assertEqual("resident_reactivation", default_full["role_session"])

        strict_full = judge_assignment(
            candidate_2,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
            audit_type="required_full",
            strict_judge=True,
            role_instance_id="judge-2",
            independent_full_audit=True,
        )
        validate_judge_assignment(strict_full, repo_root=self.root)
        self.assertEqual("initial_spawn", strict_full["role_session"])
        self.assertIsNone(strict_full["prior_verdict"])
        self.assertEqual([], strict_full["active_finding_ids"])

    def test_delta_pass_authorizes_exact_candidate_acceptance(self) -> None:
        initial_judge = judge_assignment(
            self.candidate, self.run_id, self.short_id, base_tree=self.base_tree
        )
        rejected = repair_required_result(initial_judge)
        prior_ref = f"prompts/group/runs/{self.run_id}/results/judge-rejected.json"
        prior_digest = write_document(self.root / prior_ref, rejected)
        (self.root / "tracked.txt").write_text("focused repair checkpoint\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        checkpoint = commit_index(self.root, "focused repair checkpoint", parent=self.commit)
        (self.root / "tracked.txt").write_text("focused accepted repair\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        commit_2 = commit_index(self.root, "focused accepted repair", parent=checkpoint)
        candidate_2 = candidate_from_git(
            self.root, base_commit=self.base, candidate_commit=commit_2
        )
        self.assertEqual(checkpoint, candidate_2["parent_commit"])
        self.assertNotEqual(self.commit, candidate_2["parent_commit"])
        run, _ = accepted_run(self.root, candidate_2, self.run_id)
        run["execution_kind"] = "plan"
        delta = judge_assignment(
            candidate_2,
            self.run_id,
            self.short_id,
            base_tree=self.base_tree,
            audit_type="delta",
            previous_candidate=self.candidate,
            prior_verdict={"artifact_ref": prior_ref, "sha256": prior_digest},
            active_finding_ids=["finding-1"],
            active_criterion_ids=["AC-01"],
        )
        delta_result = judge_result(delta)
        assignment_ref = f"prompts/group/runs/{self.run_id}/assignments/judge-delta.json"
        result_ref = f"prompts/group/runs/{self.run_id}/results/judge-delta.json"
        assignment_digest = write_document(self.root / assignment_ref, delta)
        result_digest = write_document(self.root / result_ref, delta_result)
        dispatch_event = lifecycle_event(
            "dispatch_published",
            role="judge",
            role_instance_id="judge-1",
            dispatch_id=delta["dispatch_id"],
            reason="Published the resident delta-audit dispatch.",
        )
        verdict_event = lifecycle_event(
            "verdict_published",
            role="judge",
            role_instance_id="judge-1",
            dispatch_id=delta["dispatch_id"],
            reason="Published the authoritative delta ACCEPT verdict.",
        )
        run["candidate_attempt"] = 2
        run["retry_accounting"]["semantic_repairs"] = 1
        run["lifecycle"]["candidate_transition"] = {
            "previous_commit": self.commit,
            "current_commit": commit_2,
        }
        run["lifecycle"]["verdict"] = {
            "artifact_ref": result_ref,
            "sha256": result_digest,
            "dispatch_id": delta["dispatch_id"],
            "judge_id": delta["judge_id"],
            "role_instance_id": delta["role_instance_id"],
            "audit_type": "delta",
            "decision": "ACCEPT",
            "reason": delta_result["verdict_payload"]["decision_reason"],
            "active_finding_ids": [],
            "active_criterion_ids": [],
        }
        creation_events = [
            event
            for event in run["lifecycle"]["events"]
            if event["event_type"] == "role_created"
        ]
        run["lifecycle"]["events"] = creation_events + [
            lifecycle_event(
                "repair_published",
                role="worker",
                role_instance_id="worker-1",
                dispatch_id="worker-repair-1",
                reason="Published the focused linear-descendant repair range.",
            ),
            dispatch_event,
            verdict_event,
            lifecycle_event(
                "candidate_accepted",
                role="orchestrator",
                role_instance_id=None,
                reason="Accepted the repaired candidate from delta evidence.",
            ),
            lifecycle_event(
                "terminal_published",
                role="orchestrator",
                role_instance_id=None,
                reason="Published the accepted terminal outcome.",
            ),
        ]
        run["role_history"] = [
            {"role": "judge", "dispatch_id": delta["dispatch_id"], "assignment_ref": assignment_ref, "result_ref": result_ref, "status": "completed", "transition_id": dispatch_event["transition_id"], "logical_role_id": "judge", "role_instance_id": "judge-1", "audit_type": "delta", "decision": "ACCEPT"}
        ]
        run["artifact_refs"] = [
            {"kind": "result", "path": prior_ref, "sha256": prior_digest},
            {"kind": "assignment", "path": assignment_ref, "sha256": assignment_digest},
            {"kind": "result", "path": result_ref, "sha256": result_digest},
        ]
        run["acceptance"] = {
            "candidate_identity": candidate_2,
            "judge_assignment_ref": assignment_ref,
            "judge_assignment_digest": assignment_digest,
            "judge_result_ref": result_ref,
            "judge_result_digest": result_digest,
        }
        validate_execution_run(run, repo_root=self.root)
        self.assertTrue(acceptance_authorized(run, self.root))
        self.assertEqual(1, run["retry_accounting"]["semantic_repairs"])

    def test_resident_role_counts_and_transition_replay_are_measurable(self) -> None:
        run = self._accepted_state()
        run["candidate_attempt"] = 3
        run["retry_accounting"]["semantic_repairs"] = 2
        run["lifecycle"]["candidate_transition"] = {
            "previous_commit": run["candidate"]["parent_commit"],
            "current_commit": run["candidate"]["candidate_commit"],
        }
        for index in range(2):
            run["lifecycle"]["events"].insert(
                2 + index,
                lifecycle_event(
                    "repair_published",
                    role="worker",
                    role_instance_id="worker-1",
                    dispatch_id=f"worker-repair-{index + 1}",
                    reason="Published one verified linear-descendant repair candidate.",
                ),
            )
        validate_execution_run(run)
        self.assertEqual(1, len(run["lifecycle"]["resident_worker"]["instances"]))
        self.assertEqual(1, len(run["lifecycle"]["resident_judge"]["instances"]))

        event = {
            "event_type": "role_parked",
            "role": "judge",
            "logical_role_id": "judge",
            "role_instance_id": "judge-1",
            "dispatch_id": None,
            "occurred_at": "2026-08-01T00:00:00.000Z",
            "duration_ms": 0,
            "reason": "Awaiting orchestrator-routed worker repair without polling.",
        }
        event["transition_id"] = transition_identity(event)
        replay_run = self._running_fixture()
        self.assertTrue(append_transition_once(replay_run, event))
        self.assertFalse(append_transition_once(replay_run, event))
        validate_execution_run(replay_run)

        strict = copy.deepcopy(run)
        strict["strict_judge"] = True
        judge = strict["lifecycle"]["resident_judge"]
        judge["rotation_count"] = 2
        judge["current_instance_id"] = "judge-3"
        judge["instances"][0]["state"] = "replaced"
        judge["instances"].extend(
            [
                {"instance_id": "judge-2", "state": "replaced", "original_instance_id": None, "created_at": "2026-08-01T00:00:00.000Z", "closed_at": "2026-08-01T00:00:00.000Z"},
                {"instance_id": "judge-3", "state": "closed", "original_instance_id": None, "created_at": "2026-08-01T00:00:00.000Z", "closed_at": "2026-08-01T00:00:00.000Z"},
            ]
        )
        for offset, new_instance in enumerate(("judge-2", "judge-3")):
            rotation = {
                "event_type": "judge_replaced",
                "role": "judge",
                "logical_role_id": "judge",
                "role_instance_id": new_instance,
                "dispatch_id": None,
                "occurred_at": "2026-08-01T00:00:00.000Z",
                "duration_ms": 0,
                "reason": "strict_judge required an independent complete audit.",
            }
            rotation["transition_id"] = transition_identity(rotation)
            strict["lifecycle"]["events"].insert(2 + offset, rotation)
        dispatch_event = next(
            event
            for event in strict["lifecycle"]["events"]
            if event["event_type"] == "dispatch_published"
        )
        dispatch_event["role_instance_id"] = "judge-3"
        dispatch_event["transition_id"] = transition_identity(dispatch_event)
        verdict_event = next(
            event
            for event in strict["lifecycle"]["events"]
            if event["event_type"] == "verdict_published"
        )
        verdict_event["role_instance_id"] = "judge-3"
        verdict_event["transition_id"] = transition_identity(verdict_event)
        strict["lifecycle"]["verdict"]["role_instance_id"] = "judge-3"
        strict["role_history"][-1]["role_instance_id"] = "judge-3"
        strict["role_history"][-1]["transition_id"] = dispatch_event["transition_id"]
        validate_execution_run(strict)
        self.assertEqual(3, len(judge["instances"]))

        strict["strict_judge"] = False
        with self.assertRaisesRegex(ExecutionValidationError, "rotation"):
            validate_execution_run(strict)

    def test_reconstruction_is_single_attempt_and_parked_state_cannot_poll(self) -> None:
        run = self._accepted_state()
        worker = run["lifecycle"]["resident_worker"]
        worker["reconstruction_count"] = 1
        worker["current_instance_id"] = "worker-2"
        worker["instances"][0]["state"] = "replaced"
        worker["instances"].append(
            {"instance_id": "worker-2", "state": "closed", "original_instance_id": "worker-1", "created_at": "2026-08-01T00:00:00.000Z", "closed_at": "2026-08-01T00:00:00.000Z"}
        )
        reconstruction = {
            "event_type": "role_reconstructed",
            "role": "worker",
            "logical_role_id": "worker",
            "role_instance_id": "worker-2",
            "dispatch_id": None,
            "occurred_at": "2026-08-01T00:00:00.000Z",
            "duration_ms": 0,
            "reason": "Reconstructed once from durable canonical state.",
        }
        reconstruction["transition_id"] = transition_identity(reconstruction)
        run["lifecycle"]["events"].insert(2, reconstruction)
        validate_execution_run(run)

        invalid_poll = copy.deepcopy(run)
        invalid_poll["lifecycle"]["events"][0]["event_type"] = "active_poll"
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(invalid_poll)

        running = self._running_fixture()
        worker = running["lifecycle"]["resident_worker"]
        worker["reconstruction_count"] = 1
        worker["current_instance_id"] = "worker-2"
        worker["instances"][0]["state"] = "replaced"
        worker["instances"][0]["closed_at"] = "2026-08-01T00:00:00.000Z"
        worker["instances"].append(
            {"instance_id": "worker-2", "state": "parked", "original_instance_id": "worker-1", "created_at": "2026-08-01T00:00:00.000Z", "closed_at": None}
        )
        running["lifecycle"]["events"].append(
            lifecycle_event(
                "role_reconstructed",
                role="worker",
                role_instance_id="worker-2",
                reason="Reconstructed once from durable canonical state.",
            )
        )
        failed_dispatch = lifecycle_event(
            "dispatch_published",
            role="worker",
            role_instance_id="worker-2",
            dispatch_id="worker-reconstructed",
            reason="Published the reconstructed worker dispatch.",
        )
        running["lifecycle"]["events"].append(failed_dispatch)
        running["role_history"].append(
            {"role": "worker", "dispatch_id": "worker-reconstructed", "assignment_ref": "prompts/fixtures/runs/fixture-run/assignments/worker-reconstructed.json", "result_ref": None, "status": "lost", "transition_id": failed_dispatch["transition_id"], "logical_role_id": "worker", "role_instance_id": "worker-2", "audit_type": None, "decision": None, "reason_code": "agent_service_interrupted"}
        )
        with self.assertRaisesRegex(ExecutionValidationError, "failed again"):
            validate_execution_run(running)

        parked_dispatch = self._running_fixture()
        dispatch = lifecycle_event(
            "dispatch_published",
            role="worker",
            role_instance_id="worker-1",
            dispatch_id="worker-parked",
            reason="Attempted dispatch while the role remained parked.",
        )
        parked_dispatch["lifecycle"]["events"].append(dispatch)
        parked_dispatch["active_dispatch"] = {
            "role": "worker",
            "dispatch_id": "worker-parked",
            "assignment_ref": "prompts/fixtures/runs/fixture-run/assignments/worker-parked.json",
            "assignment_digest": "a" * 64,
            "expected_parent": parked_dispatch["base_commit"],
            "transition_id": dispatch["transition_id"],
            "logical_role_id": "worker",
            "role_instance_id": "worker-1",
            "audit_type": None,
        }
        with self.assertRaisesRegex(ExecutionValidationError, "active resident role"):
            validate_execution_run(parked_dispatch)

    def test_terminal_and_deadline_transitions_are_not_replayable_or_stale(self) -> None:
        accepted = self._accepted_state()
        accepted["lifecycle"]["events"].append(
            lifecycle_event(
                "terminal_published",
                role="orchestrator",
                role_instance_id=None,
                reason="A duplicate terminal publication must be rejected.",
            )
        )
        with self.assertRaisesRegex(ExecutionValidationError, "exactly one"):
            validate_execution_run(accepted)

        expired = self._running_fixture()
        expired["lifecycle"]["deadline_at"] = "2026-07-31T23:59:59.999Z"
        with self.assertRaisesRegex(ExecutionValidationError, "deadline"):
            validate_execution_run(expired)

    def test_worker_loss_recovery_uses_git_and_preserves_ambiguity(self) -> None:
        unchanged = recover_worker_failure(
            self.root, self.root, base_commit=self.base, expected_head=self.commit
        )
        self.assertEqual("unchanged_redispatch", unchanged.outcome)
        (self.root / "tracked.txt").write_text("next\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        commit_index(self.root, "next", parent=self.commit)
        recovered = recover_worker_failure(
            self.root, self.root, base_commit=self.base, expected_head=self.commit
        )
        self.assertEqual("recovered_candidate", recovered.outcome)
        checkpoint = git(self.root, "rev-parse", "HEAD")
        (self.root / "tracked.txt").write_text("next checkpoint\n", encoding="utf-8")
        git(self.root, "add", "tracked.txt")
        commit_index(self.root, "next checkpoint", parent=checkpoint)
        initial_blocked = recover_worker_failure(
            self.root, self.root, base_commit=self.base, expected_head=self.commit
        )
        self.assertEqual("blocked_ambiguous", initial_blocked.outcome)
        repaired_chain = recover_worker_failure(
            self.root,
            self.root,
            base_commit=self.base,
            expected_head=self.commit,
            mode="repair",
        )
        self.assertEqual("recovered_candidate", repaired_chain.outcome)
        (self.root / "dirty.txt").write_text("dirty\n", encoding="utf-8")
        blocked = recover_worker_failure(
            self.root, self.root, base_commit=self.base, expected_head=git(self.root, "rev-parse", "HEAD")
        )
        self.assertEqual("blocked_ambiguous", blocked.outcome)
        self.assertTrue(blocked.retain_worktree)

    def test_semantic_and_infrastructure_retry_budgets_are_independent(self) -> None:
        run = self._accepted_run()
        run["candidate_attempt"] = 2
        run["retry_accounting"]["semantic_repairs"] = 1
        run["lifecycle"]["candidate_transition"] = {
            "previous_commit": self.candidate["parent_commit"],
            "current_commit": self.candidate["candidate_commit"],
        }
        run["lifecycle"]["events"].insert(
            2,
            lifecycle_event(
                "repair_published",
                role="worker",
                role_instance_id="worker-1",
                dispatch_id="worker-repair-1",
                reason="Published one verified linear-descendant repair candidate.",
            ),
        )
        validate_execution_run(run, repo_root=self.root)
        self.assertEqual(0, run["retry_accounting"]["infrastructure_retries"])

        run["retry_accounting"]["infrastructure_retries"] = 1
        run["judge"]["infrastructure_failures"] = 1
        validate_execution_run(run, repo_root=self.root)
        self.assertEqual(1, run["retry_accounting"]["semantic_repairs"])

        run["retry_accounting"]["infrastructure_retries"] = 2
        with self.assertRaisesRegex(ExecutionValidationError, "Infrastructure retry budget"):
            validate_execution_run(run, repo_root=self.root)

    def test_judge_infrastructure_failure_has_one_retry(self) -> None:
        self.assertEqual("reconstruct_resident_judge", judge_failure_action(0))
        self.assertEqual("terminate_run", judge_failure_action(1))
        self.assertEqual("reconstruct_resident_role", role_recovery_action(0))
        self.assertEqual("terminate_run", role_recovery_action(1))
        self.assertEqual("reuse_resident_judge", required_full_audit_action(False))
        self.assertEqual("replace_with_fresh_judge", required_full_audit_action(True))
        with self.assertRaises(ExecutionValidationError):
            judge_failure_action(2)

    def test_immutable_artifact_and_active_dispatch_correlation(self) -> None:
        run_folder = self.root / "prompts/group/runs" / self.run_id
        assignment = worker_assignment(
            self.candidate,
            self.run_id,
            self.short_id,
        )
        artifact = materialize_immutable_artifact(run_folder, "assignments/worker-2.json", assignment)
        self.assertEqual(64, len(artifact["sha256"]))
        changed = copy.deepcopy(assignment)
        changed["task"] = "different"
        with self.assertRaises(ExecutionValidationError):
            materialize_immutable_artifact(run_folder, "assignments/worker-2.json", changed)
        run = self._accepted_run()
        run["phase"] = "working"
        run["outcome"] = "running"
        run["cleanup"] = "pending"
        run["acceptance"] = None
        run["blocker"] = None
        run["candidate_attempt"] = 0
        run["candidate"] = None
        run["implementation"]["expected_head"] = self.base
        run["lifecycle"]["verdict"] = None
        run["lifecycle"]["terminal_reason"] = None
        run["lifecycle"]["events"] = [
            event
            for event in run["lifecycle"]["events"]
            if event["event_type"] == "role_created"
        ]
        run["role_history"] = []
        run["artifact_refs"] = []
        run["lifecycle"]["resident_worker"]["state"] = "active"
        run["lifecycle"]["resident_worker"]["instances"][0]["state"] = "active"
        run["lifecycle"]["resident_worker"]["instances"][0]["closed_at"] = None
        run["lifecycle"]["resident_judge"]["state"] = "parked"
        run["lifecycle"]["resident_judge"]["instances"][0]["state"] = "parked"
        run["lifecycle"]["resident_judge"]["instances"][0]["closed_at"] = None
        assignment_ref = f"prompts/group/runs/{self.run_id}/assignments/worker-2.json"
        dispatch_event = lifecycle_event(
            "dispatch_published",
            role="worker",
            role_instance_id="worker-1",
            dispatch_id=assignment["dispatch_id"],
            reason="Published the initial worker dispatch.",
        )
        run["lifecycle"]["events"].insert(2, dispatch_event)
        run["active_dispatch"] = {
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
        run["artifact_refs"].append(
            {"kind": "assignment", "path": assignment_ref, "sha256": artifact["sha256"]}
        )
        result = worker_result(assignment, status="failed")
        self.assertTrue(result_matches_active_dispatch(run, result))
        validate_publication_preconditions(
            run,
            result,
            expected_parent=assignment["expected_parent"],
            repo_root=self.root,
        )
        result["dispatch_id"] = "lost"
        self.assertFalse(result_matches_active_dispatch(run, result))
        with self.assertRaises(ExecutionValidationError):
            validate_publication_preconditions(
                run,
                result,
                expected_parent=assignment["expected_parent"],
                repo_root=self.root,
            )


if __name__ == "__main__":
    unittest.main()
