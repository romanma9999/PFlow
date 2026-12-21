from __future__ import annotations

import copy
import hashlib
import sys
import unittest
from unittest.mock import patch
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_pflow_shared/tests"
BATCH_SCRIPTS = REPO_ROOT / ".agents/skills/pexecbatch/scripts"
PLAN_SCRIPTS = REPO_ROOT / ".agents/skills/pexecplan/scripts"
for path in (SHARED_SCRIPTS, SHARED_TESTS, BATCH_SCRIPTS, PLAN_SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from pflow_project import CONFIG
from pflow_config import execution_settings
from execution_runtime import ExecutionValidationError, candidate_from_git, parse_worker_runtime_invocation, validate_batch_run  # noqa: E402
from execution_test_helpers import (  # noqa: E402
    accepted_run,
    commit_index,
    git,
    GitRepoSeed,
    judge_assignment,
    judge_result,
    remove_test_path,
    write_document,
)
from validate_batch_shape import (  # noqa: E402
    BatchError,
    deterministic_merge_steps,
    effective_concurrency,
    independence_failure,
    integrated_candidate_matches_acceptance,
    schedule_child_dispatches,
    validate_batch_index_lint,
    validate_independence_evidence,
)
from worktree_lifecycle import cleanup_role_inbox, stage_role_assignment  # noqa: E402


TEST_ROOT = REPO_ROOT / ".runtime/tmp/current-batch-tests"


class IndependentBatchArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo_seed = GitRepoSeed(TEST_ROOT)
        owner = cls(methodName="runTest")
        owner._repo_fixture = None
        try:
            cls.pure_accepted_batch = copy.deepcopy(owner._accepted_batch())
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
            child_run, child_path = accepted_run(
                copied.root,
                candidate,
                "child-a",
                group="children",
            )
            self._repo_fixture = {
                "root": copied.root,
                "candidate": candidate,
                "base_tree": git(copied.root, "rev-parse", f"{copied.base}^{{tree}}"),
                "child_run": child_run,
                "child_path": child_path,
            }
        return self._repo_fixture

    @property
    def root(self) -> Path:
        return self._ensure_repo_fixture()["root"]

    @property
    def candidate(self) -> dict:
        return self._ensure_repo_fixture()["candidate"]

    @property
    def base_tree(self) -> str:
        return self._ensure_repo_fixture()["base_tree"]

    @property
    def child_run(self) -> dict:
        return self._ensure_repo_fixture()["child_run"]

    @property
    def child_path(self) -> Path:
        return self._ensure_repo_fixture()["child_path"]

    def _accepted_batch(self) -> dict:
        run_id = "batch-current"
        short_id = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        assignment = judge_assignment(
            self.candidate,
            run_id,
            short_id,
            base_tree=self.base_tree,
            audit_type="integrated_full",
            group="batches",
        )
        result = judge_result(assignment)
        run_folder = self.root / f"prompts/batches/runs/{run_id}"
        assignment_ref = f"prompts/batches/runs/{run_id}/assignments/judge-integrated.json"
        result_ref = f"prompts/batches/runs/{run_id}/results/judge-integrated.json"
        assignment_digest = write_document(self.root / assignment_ref, assignment)
        result_digest = write_document(self.root / result_ref, result)
        candidate = {key: self.candidate[key] for key in ("kind", "repository_id", "base_commit", "parent_commit", "candidate_commit", "candidate_tree")}
        return {
            "kind": "batch_run",
            "state_version": 2,
            "strict_judge": False,
            "worker_model": "sol",
            "worker_effort": "medium",
            "batch_run_id": run_id,
            "repository_id": self.candidate["repository_id"],
            "run_folder": f"prompts/batches/runs/{run_id}",
            "worktree_root": f"prompts/.pflow/wt/{short_id}",
            "phase": "terminal",
            "outcome": "accepted",
            "cleanup": "complete",
            "concurrency": {"user_cap": 4, "independence_safe_cap": 2, "platform_capacity": 3, "effective": 2, "planned": 2, "achieved": 2, "available_slots": 3, "slot_wait_ms": 0.0, "degraded": True, "reason": "capacity_degraded", "reap_supported": False, "completed_nodes_reaped": 0, "wave_count": 1, "serialized": False, "capacity_affected_wall_time": False, "capacity_affected_eligibility": False},
            "retry_accounting": {"infrastructure_retries": 0, "infrastructure_retry_limit": 1, "semantic_repairs": 0, "semantic_repair_limit": 0},
            "source_order": ["child-a"],
            "children": [
                {
                    "child_id": "child-a",
                    "run_ref": self.child_path.relative_to(self.root).as_posix(),
                    "outcome": "accepted",
                    "cleanup": "complete",
                    "candidate_identity": candidate,
                    "strict_judge": False,
                }
            ],
            "active_dispatch": None,
            "role_history": [
                {
                    "role": "judge",
                    "dispatch_id": assignment["dispatch_id"],
                    "assignment_ref": assignment_ref,
                    "result_ref": result_ref,
                    "status": "completed",
                }
            ],
            "artifact_refs": [
                {"kind": "assignment", "path": assignment_ref, "sha256": assignment_digest},
                {"kind": "result", "path": result_ref, "sha256": result_digest},
            ],
            "integration": {
                "source_order": ["child-a"],
                "candidate_identity": candidate,
                "judge_assignment_ref": assignment_ref,
                "judge_assignment_digest": assignment_digest,
                "judge_result_ref": result_ref,
                "judge_result_digest": result_digest,
            },
            "acceptance": {
                "candidate_identity": candidate,
                "judge_result_ref": result_ref,
                "judge_result_digest": result_digest,
            },
            "blocker": None,
            "updated_at": "2026-08-01T00:00:00.000Z",
        }

    def _accepted_state(self) -> dict:
        return copy.deepcopy(self.pure_accepted_batch)

    def test_effective_concurrency_uses_all_three_caps(self) -> None:
        self.assertEqual(2, effective_concurrency(4, 2, 3))
        self.assertEqual(1, effective_concurrency(1, 8, 8))
        with self.assertRaises(BatchError):
            effective_concurrency(0, 2, 3)

    def test_current_capacity_includes_project_limit_even_without_settings(self) -> None:
        with patch.dict(CONFIG["execution"], max_concurrency=1):
            batch = self._accepted_state()
            for configured in (False, True):
                if configured:
                    batch["settings"] = execution_settings(CONFIG)
                batch["concurrency"].update(planned=2, achieved=2)
                with self.assertRaisesRegex(ExecutionValidationError, "project limits"):
                    validate_batch_run(batch)
                batch["concurrency"].update(planned=1, achieved=1)
                validate_batch_run(batch)
            batch.pop("settings")
            batch.pop("state_version")
            batch["concurrency"].update(planned=2, achieved=2)
            validate_batch_run(batch)

    def test_live_available_slots_reduce_planned_concurrency_without_substitution(self) -> None:
        batch = self._accepted_state()
        batch["concurrency"].update(
            {
                "planned": 1,
                "achieved": 1,
                "available_slots": 1,
                "wave_count": 1,
                "serialized": False,
                "capacity_affected_wall_time": True,
            }
        )
        validate_batch_run(batch)
        batch["concurrency"]["planned"] = 2
        with self.assertRaisesRegex(ExecutionValidationError, "available slots"):
            validate_batch_run(batch)

    def test_scheduler_fills_concurrent_capacity_without_persisting_role_slots(self) -> None:
        scheduled = schedule_child_dispatches(
            ["alpha", "beta", "gamma", "delta"],
            terminal_child_ids={"alpha"},
            active_child_ids={"beta"},
            effective_capacity=3,
        )
        self.assertEqual(["gamma", "delta"], scheduled)
        self.assertEqual(
            [],
            schedule_child_dispatches(
                ["alpha", "beta"],
                terminal_child_ids=set(),
                active_child_ids={"alpha", "beta"},
                effective_capacity=2,
            ),
        )
        with self.assertRaises(BatchError):
            schedule_child_dispatches(
                ["alpha"],
                terminal_child_ids={"unknown"},
                active_child_ids=set(),
                effective_capacity=1,
            )

    def test_independence_requires_disjoint_writes_and_no_dependencies(self) -> None:
        evidence = {
            "source_order": ["alpha", "beta"],
            "children": [
                {"child_id": "alpha", "writes": ["src/alpha"], "depends_on": []},
                {"child_id": "beta", "writes": ["src/beta"], "depends_on": []},
            ],
        }
        self.assertEqual(["alpha", "beta"], validate_independence_evidence(evidence))
        overlapping = copy.deepcopy(evidence)
        for path in ("src/alpha/file.txt", "./src/alpha", "src//alpha/./file", "../else", "C:/x"):
            overlapping["children"][1]["writes"] = [path]
            with self.subTest(path=path), self.assertRaises(BatchError):
                validate_independence_evidence(overlapping)
        dependent = copy.deepcopy(evidence)
        dependent["children"][1]["depends_on"] = ["alpha"]
        with self.assertRaises(BatchError):
            validate_independence_evidence(dependent)

    def test_merge_order_is_declared_and_independence_failure_stops_repair(self) -> None:
        batch = self._accepted_state()
        steps = deterministic_merge_steps(batch)
        self.assertEqual(["child-a"], [step.child_id for step in steps])
        self.assertEqual("invalid_independence", independence_failure(True, False))
        self.assertEqual("invalid_independence", independence_failure(False, True))
        self.assertIsNone(independence_failure(False, False))

    def test_integrated_acceptance_requires_fresh_exact_pass_and_child_runs(self) -> None:
        batch = self._accepted_batch()
        validate_batch_run(batch, repo_root=self.root)
        self.assertTrue(integrated_candidate_matches_acceptance(batch))
        stale = copy.deepcopy(batch)
        stale["integration"]["candidate_identity"]["candidate_tree"] = "f" * 40
        with self.assertRaises(ExecutionValidationError):
            validate_batch_run(stale, repo_root=self.root)
        mismatched_child = copy.deepcopy(batch)
        mismatched_child["children"][0]["candidate_identity"]["candidate_commit"] = "e" * 40
        with self.assertRaises(ExecutionValidationError):
            validate_batch_run(mismatched_child, repo_root=self.root)
        stale_history = copy.deepcopy(batch)
        stale_history["role_history"][-1]["status"] = "lost"
        with self.assertRaises(ExecutionValidationError):
            validate_batch_run(stale_history, repo_root=self.root)

        unrelated_path = self.root / "prompts/.pflow/wt/0000000000000000/int"
        git(
            self.root,
            "worktree",
            "add",
            "-b",
            "exec/unrelated-integration",
            str(unrelated_path),
            self.candidate["base_commit"],
        )
        (unrelated_path / "unrelated.txt").write_text("not integrated\n", encoding="utf-8")
        git(unrelated_path, "add", "unrelated.txt")
        unrelated_commit = commit_index(
            unrelated_path,
            "unrelated candidate",
            parent=self.candidate["base_commit"],
        )
        unrelated = candidate_from_git(
            self.root,
            base_commit=self.candidate["base_commit"],
            candidate_commit=unrelated_commit,
        )
        missing_child = copy.deepcopy(batch)
        missing_child["integration"]["candidate_identity"] = unrelated
        missing_child["acceptance"]["candidate_identity"] = unrelated
        with self.assertRaises(ExecutionValidationError):
            validate_batch_run(missing_child, repo_root=self.root)

    def test_integrated_judge_uses_shared_staged_relative_carrier(self) -> None:
        batch = self._accepted_batch()
        assignment_ref = batch["integration"]["judge_assignment_ref"]
        assignment_path = self.root / assignment_ref
        digest = batch["integration"]["judge_assignment_digest"]
        transport = stage_role_assignment(
            self.root,
            self.root,
            full_run_id=batch["batch_run_id"],
            dispatch_id="judge-integrated",
            authoritative_assignment_path=assignment_path,
            expected_sha256=digest,
        )
        self.assertEqual(".", transport.workspace_path)
        self.assertTrue((self.root / transport.assignment_path).is_file())
        self.assertNotIn(transport.assignment_path, {item["path"] for item in batch["artifact_refs"]})
        cleanup_role_inbox(
            self.root,
            full_run_id=batch["batch_run_id"],
            dispatch_id="judge-integrated",
        )
        self.assertFalse((self.root / transport.inbox_path).exists())

    def test_nonaccepted_batch_cleanup_is_independent(self) -> None:
        batch = self._accepted_state()
        batch["outcome"] = "blocked"
        batch["cleanup"] = "retained"
        batch["acceptance"] = None
        batch["blocker"] = "platform capacity unavailable"
        validate_batch_run(batch)

    def test_running_batch_rejects_an_uncorrelated_accepted_child_summary(self) -> None:
        batch = self._accepted_batch()
        batch["phase"] = "working"
        batch["outcome"] = "running"
        batch["cleanup"] = "pending"
        batch["active_dispatch"] = None
        batch["acceptance"] = None
        batch["blocker"] = None
        batch["children"][0]["candidate_identity"]["candidate_tree"] = "f" * 40
        with self.assertRaises(ExecutionValidationError):
            validate_batch_run(batch, repo_root=self.root)

    def test_strict_judge_propagates_to_every_child(self) -> None:
        batch = self._accepted_state()
        batch["strict_judge"] = True
        with self.assertRaisesRegex(ExecutionValidationError, "propagation"):
            validate_batch_run(batch)
        batch["children"][0]["strict_judge"] = True
        validate_batch_run(batch)

    def test_strict_judge_keeps_child_durability_and_integrated_audit_separate(self) -> None:
        batch = self._accepted_batch()
        batch["strict_judge"] = True
        batch["children"][0]["strict_judge"] = True
        with self.assertRaisesRegex(ExecutionValidationError, "Child run strict_judge"):
            validate_batch_run(batch, repo_root=self.root)
        assignment = __import__("json").loads(
            (self.root / batch["integration"]["judge_assignment_ref"]).read_text(encoding="utf-8")
        )
        self.assertEqual("integrated_full", assignment["audit_type"])
        self.assertFalse(assignment["strict_judge"])

    def test_worker_runtime_parses_persists_and_matches_child_runs(self) -> None:
        parsed = parse_worker_runtime_invocation(
            ["--model", "terra", "batch-index.md", "--effort", "high"]
        )
        self.assertEqual(("batch-index.md",), parsed.arguments)
        self.assertEqual(("terra", "high"), (parsed.worker_model, parsed.worker_effort))

        batch = self._accepted_batch()
        batch["worker_model"] = parsed.worker_model
        batch["worker_effort"] = parsed.worker_effort
        with self.assertRaisesRegex(ExecutionValidationError, "worker runtime"):
            validate_batch_run(batch, repo_root=self.root)

        child_run = copy.deepcopy(self.child_run)
        child_run["worker_model"] = parsed.worker_model
        child_run["worker_effort"] = parsed.worker_effort
        write_document(self.child_path, child_run)
        validate_batch_run(batch, repo_root=self.root)

        resumed = parse_worker_runtime_invocation(
            ["resume", "run.json"], resume_state=batch
        )
        self.assertEqual(("terra", "high"), (resumed.worker_model, resumed.worker_effort))
        with self.assertRaisesRegex(ExecutionValidationError, "worker effort conflicts"):
            parse_worker_runtime_invocation(
                ["resume", "run.json", "--effort", "medium"], resume_state=batch
            )

    def test_documented_batch_index_lint_accepts_valid_and_rejects_over_concurrency(self) -> None:
        fixture = REPO_ROOT / ".agents/skills/pexecbatch/tests/fixtures/valid-basic/batch-index.md"
        result = validate_batch_index_lint(fixture, repo_root=REPO_ROOT, max_concurrency=1)
        self.assertEqual(["alpha", "beta"], result["child_ids"])
        with self.assertRaisesRegex(BatchError, "exceeds"):
            validate_batch_index_lint(fixture, repo_root=REPO_ROOT, max_concurrency=3)

    def test_batch_index_lint_rejects_malformed_and_unsafe_documents(self) -> None:
        malformed = self.root / "malformed.md"
        malformed.write_text("batch_id: malformed\n", encoding="utf-8")
        with self.assertRaisesRegex(BatchError, "front matter"):
            validate_batch_index_lint(malformed, repo_root=REPO_ROOT, max_concurrency=1)

        fixture = REPO_ROOT / ".agents/skills/pexecbatch/tests/fixtures/valid-basic/batch-index.md"
        unsafe = self.root / "unsafe.md"
        text = fixture.read_text(encoding="utf-8").replace(
            "batch_id: valid-basic\n",
            "batch_id: valid-basic\ndepends_on: [alpha]\n",
            1,
        )
        unsafe.write_text(text, encoding="utf-8")
        with self.assertRaisesRegex(BatchError, "unsafe keys"):
            validate_batch_index_lint(unsafe, repo_root=REPO_ROOT, max_concurrency=1)


if __name__ == "__main__":
    unittest.main()
