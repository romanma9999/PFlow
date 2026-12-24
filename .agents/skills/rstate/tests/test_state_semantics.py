from __future__ import annotations

import hashlib
import io
from unittest.mock import patch
import json
import subprocess
import sys
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
RSTATE_SCRIPTS = REPO_ROOT / ".agents/skills/rstate/scripts"
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_rflow_shared/tests"
for path in (RSTATE_SCRIPTS, SHARED_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_runtime import repository_identity  # noqa: E402
from execution_test_helpers import git, initialize_git_repo, remove_test_path  # noqa: E402
import state_semantics
from state_semantics import resume_point_state, summarize_state, validate_state_document  # noqa: E402


TEST_ROOT = REPO_ROOT / ".runtime/tmp/rstate-current-tests"


class StateSemanticsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.test_dir = TEST_ROOT / uuid.uuid4().hex
        self.test_dir.mkdir(parents=True)
        self.head = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True).strip()
        self.tree = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD^{tree}"], text=True).strip()

    def tearDown(self) -> None:
        remove_test_path(self.test_dir)

    def execution_state(self) -> dict:
        run_id = "state-current"
        short_id = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        return {
            "kind": "execution_run",
            "run_id": run_id,
            "execution_kind": "plan",
            "repository_id": repository_identity(REPO_ROOT),
            "base_commit": self.head,
            "base_tree": self.tree,
            "run_folder": f"prompts/state/runs/{run_id}",
            "worktree_root": f"prompts/.rflow/wt/{short_id}",
            "phase": "working",
            "outcome": "running",
            "cleanup": "pending",
            "candidate_attempt": 0,
            "retry_accounting": {"infrastructure_retries": 0, "infrastructure_retry_limit": 1, "semantic_repairs": 0, "semantic_repair_limit": 2},
            "implementation": {"branch": "exec/state-current", "path": f"prompts/.rflow/wt/{short_id}/impl", "expected_head": self.head, "dirty": False},
            "judge": {"active": False, "path": None, "expected_head": None, "infrastructure_failures": 0},
            "active_dispatch": None,
            "candidate": None,
            "role_history": [],
            "artifact_refs": [{"kind": "log", "path": "logs/private.json", "sha256": "a" * 64}],
            "acceptance": None,
            "blocker": None,
            "updated_at": "2026-08-01T00:00:00.000Z",
        }

    def batch_state(self) -> dict:
        run_id = "batch-state"
        short_id = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        return {
            "kind": "batch_run",
            "batch_run_id": run_id,
            "repository_id": repository_identity(REPO_ROOT),
            "run_folder": f"prompts/state/runs/{run_id}",
            "worktree_root": f"prompts/.rflow/wt/{short_id}",
            "phase": "working",
            "outcome": "running",
            "cleanup": "pending",
            "concurrency": {"user_cap": 4, "independence_safe_cap": 2, "platform_capacity": 3, "effective": 2, "planned": 2, "achieved": 0, "available_slots": 3, "slot_wait_ms": 0.0, "degraded": True, "reason": "capacity_degraded", "reap_supported": False, "completed_nodes_reaped": 0, "wave_count": 1, "serialized": False, "capacity_affected_wall_time": False, "capacity_affected_eligibility": False},
            "retry_accounting": {"infrastructure_retries": 0, "infrastructure_retry_limit": 1, "semantic_repairs": 0, "semantic_repair_limit": 0},
            "source_order": ["child-a"],
            "children": [{"child_id": "child-a", "run_ref": "prompts/children/runs/child-a/run.json", "outcome": "running", "cleanup": "pending", "candidate_identity": None}],
            "active_dispatch": None,
            "role_history": [],
            "artifact_refs": [],
            "integration": None,
            "acceptance": None,
            "blocker": None,
            "updated_at": "2026-08-01T00:00:00.000Z",
        }

    def test_summary_hashes_the_snapshot_it_validated(self) -> None:
        path = self.test_dir / "run.json"
        state = self.batch_state()
        original = json.dumps(state).encode()
        path.write_bytes(original)

        def update_after_validation(document, **kwargs):
            kind = validate_state_document(document, **kwargs)
            state["concurrency"]["achieved"] = 1
            path.write_text(json.dumps(state), encoding="utf-8")
            return kind

        with patch.object(state_semantics, "validate_state_document", update_after_validation), \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(0, state_semantics.main(["summarize", str(path), "--json"]))
        envelope = json.loads(output.getvalue())
        self.assertEqual(0, envelope["projection"]["concurrency"]["achieved"])
        self.assertEqual(hashlib.sha256(original).hexdigest(), envelope["state"]["sha256"])

    def test_execution_summary_is_bounded_and_read_only(self) -> None:
        state = self.execution_state()
        self.assertEqual("execution_run", validate_state_document(state))
        summary = summarize_state(state)
        self.assertEqual("working", summary["phase"])
        self.assertEqual(0, summary["candidate_attempt"])
        self.assertEqual(0, summary["retry_accounting"]["semantic_repairs"])
        self.assertNotIn("artifact_refs", summary)
        self.assertNotIn("role_history", summary)
        self.assertEqual("blocked", resume_point_state(state)["action"])
        self.assertFalse(summary["strict_judge"])
        self.assertEqual("sol", summary["worker_runtime"]["worker_model"])
        self.assertEqual("gpt-6.2-sol", summary["worker_runtime"]["worker_runtime_model"])
        self.assertEqual("medium", summary["worker_runtime"]["worker_effort"])

    def test_execution_summary_projects_explicit_worker_runtime(self) -> None:
        state = self.execution_state()
        state["worker_model"] = "terra"
        state["worker_effort"] = "max"
        summary = summarize_state(state)
        self.assertEqual(
            {
                "worker_model": "terra",
                "worker_runtime_model": "gpt-5.6-terra",
                "worker_effort": "max",
            },
            summary["worker_runtime"],
        )

    def test_terminal_resume_reports_cleanup_without_continuing(self) -> None:
        state = self.execution_state()
        state["phase"] = "terminal"
        state["outcome"] = "blocked"
        state["cleanup"] = "retained"
        state["blocker"] = "ambiguous implementation worktree"
        validate_state_document(state)
        resume = resume_point_state(state)
        self.assertEqual("none", resume["action"])
        self.assertIsNone(resume["owner"])

    def test_judging_resume_can_dispatch_when_no_judge_is_active(self) -> None:
        repo = self.test_dir / "repo"
        base, head = initialize_git_repo(repo)
        candidate = {
            "kind": "candidate_identity",
            "repository_id": repository_identity(repo),
            "base_commit": base,
            "parent_commit": base,
            "candidate_commit": head,
            "candidate_tree": git(repo, "rev-parse", "HEAD^{tree}"),
        }
        state = self.execution_state()
        state["repository_id"] = candidate["repository_id"]
        state["base_commit"] = base
        state["base_tree"] = git(repo, "rev-parse", f"{base}^{{tree}}")
        state["phase"] = "judging"
        state["candidate_attempt"] = 1
        state["candidate"] = candidate
        state["implementation"]["expected_head"] = head
        validate_state_document(state)
        self.assertEqual("blocked", resume_point_state(state)["action"])

        batch = self.batch_state()
        batch["repository_id"] = candidate["repository_id"]
        batch["phase"] = "judging"
        batch["integration"] = {
            "source_order": ["child-a"],
            "candidate_identity": candidate,
            "judge_assignment_ref": "prompts/state/runs/batch-state/assignments/judge-integrated.json",
            "judge_assignment_digest": "a" * 64,
            "judge_result_ref": None,
            "judge_result_digest": None,
        }
        with self.assertRaises(state_semantics.ExecutionValidationError):
            validate_state_document(batch)
        batch["children"][0].update(outcome="accepted", candidate_identity=candidate)
        validate_state_document(batch)
        self.assertEqual(
            "blocked",
            resume_point_state(batch)["action"],
        )

    def test_resume_routes_published_verdicts_strict_escalation_and_deadline(self) -> None:
        state = self.execution_state()
        state["phase"] = "judging"
        state["strict_judge"] = False
        state["state_version"] = 3
        state["lifecycle"] = {
            "deadline_at": None,
            "verdict": {"decision": "FULL_AUDIT_REQUIRED"},
        }
        self.assertEqual(
            "reactivate_resident_judge_for_required_full",
            resume_point_state(state)["action"],
        )
        state["strict_judge"] = True
        self.assertEqual(
            "replace_with_fresh_required_full_judge",
            resume_point_state(state)["action"],
        )
        state["lifecycle"]["verdict"]["decision"] = "ACCEPT"
        self.assertEqual("publish_candidate_acceptance", resume_point_state(state)["action"])
        state["lifecycle"]["verdict"]["decision"] = "REPAIR_REQUIRED"
        self.assertEqual(
            "reactivate_resident_worker_for_repair",
            resume_point_state(state)["action"],
        )
        state["lifecycle"]["verdict"] = None
        state["lifecycle"]["deadline_at"] = "2026-08-01T00:00:00.000Z"
        self.assertEqual(
            "publish_deadline_termination",
            resume_point_state(
                state,
                now=datetime(2026, 8, 1, 0, 0, 1, tzinfo=timezone.utc),
            )["action"],
        )

    def test_batch_projection_contains_only_compact_child_summaries(self) -> None:
        state = self.batch_state()
        self.assertEqual("batch_run", validate_state_document(state))
        summary = summarize_state(state)
        self.assertEqual(2, summary["concurrency"]["effective"])
        self.assertEqual(2, summary["concurrency"]["planned"])
        self.assertEqual(0, summary["retry_accounting"]["infrastructure_retries"])
        self.assertEqual(["child-a"], [child["child_id"] for child in summary["children"]])
        self.assertNotIn("run_ref", summary["children"][0])

    def test_cli_binds_projection_to_source_digest(self) -> None:
        state_path = self.test_dir / "run.json"
        state_path.write_text(json.dumps(self.execution_state()), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(RSTATE_SCRIPTS / "state_semantics.py"), "summarize", str(state_path), "--repo-root", str(REPO_ROOT), "--json"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
        output = json.loads(completed.stdout)
        self.assertEqual(64, len(output["state"]["sha256"]))
        self.assertEqual("execution_run", output["state"]["kind"])


if __name__ == "__main__":
    unittest.main()
