"""Real Git and conditional publication with deterministic host observations."""

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SHARED = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SHARED / "scripts"), str(SHARED.parent / "reditjson/scripts")]

from execution_test_helpers import (GitRepoSeed, git, lifecycle_event, judge_assignment,
                                    judge_result, remove_test_path, worker_assignment, worker_result, write_document)
from execution_runtime import (ExecutionValidationError, candidate_from_git, document_digest, file_digest,
                               freeze_source, next_action, validate_execution_run, validate_judge_exchange,
                               validate_worker_assignment)
from rflow_runtime.criteria import projection_ledger
from rflow_project import CONFIG
from rflow_config import execution_settings
from reditjson_engine import replace_document, ReditjsonError


class IntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = GitRepoSeed(SHARED.parents[2] / ".runtime/tmp/integrity")

    @classmethod
    def tearDownClass(cls):
        cls.seed.close()

    def setUp(self):
        repo = self.seed.copy()
        self.root = repo.root
        registry = Path(".agents/skills/reditjson/rflow_json_registry.json")
        (repo.root / registry).parent.mkdir(parents=True)
        (repo.root / registry).write_bytes((SHARED.parents[2] / registry).read_bytes())
        self.addCleanup(remove_test_path, repo.root)
        self.candidate = candidate_from_git(repo.root, base_commit=repo.base, candidate_commit=repo.candidate)
        run_id = "fixture-run"
        short = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        self.worker = worker_assignment(self.candidate, run_id, short, group="fixtures")
        self.judge = judge_assignment(self.candidate, run_id, short, group="fixtures",
                                      base_tree=git(repo.root, "rev-parse", repo.base + "^{tree}"))
        self.judge["task"] = self.worker["task"]
        self.judge["assignment_digest"] = document_digest(self.judge, omit=("assignment_digest",))
        self.plan = repo.root / "plan.md"
        self.plan.write_text("## Task Prompt\n" + self.worker["task"] + "\n## Criteria Ledger\n```json\n"
                             + json.dumps(projection_ledger(self.worker)) + "\n```\n")
        state = json.loads((SHARED / "tests/fixtures/current-execution/execution_run.json").read_bytes())
        state.update(state_version=3, repository_id=self.candidate["repository_id"], base_commit=repo.base,
                     base_tree=self.judge["base_identity"]["base_tree"], settings=execution_settings(CONFIG),
                     source=freeze_source(self.plan, repo.root, self.judge["artifact_obligations"]))
        state["implementation"]["expected_head"] = repo.base
        self.path = self.root / state["run_folder"] / "run.json"
        self.state = state
        self.publish(state)

    def publish(self, state, expected=None):
        return replace_document(repo_root=self.root, target=self.path.relative_to(self.root).as_posix(),
                                document=state, expected_digest=expected or (
                                    file_digest(self.path) if self.path.exists() else "absent"),
                                request_id="test-publication", scope_roots=[self.path.parent])

    def test_ordered_merge_rejects_extra_edits_and_wrong_order(self):
        from execution_test_helpers import commit_index
        from rflow_runtime.candidates import validate_integration_git
        first, base = self.candidate["candidate_commit"], self.candidate["base_commit"]
        git(self.root, "checkout", "--detach", base)
        (self.root / "second.txt").write_text("second")
        git(self.root, "add", "second.txt")
        second = commit_index(self.root, "second", parent=base)
        git(self.root, "checkout", "--detach", first)
        git(self.root, "merge", "--no-ff", "-m", "ordered merge", second)
        batch = {"children": [{"candidate_identity": {"candidate_commit": c}} for c in (first, second)],
                 "integration": {"candidate_identity": {"candidate_commit": git(self.root, "rev-parse", "HEAD")}}}
        validate_integration_git(self.root, batch, verify_tree=True)
        batch["children"].reverse()
        with self.assertRaises(ExecutionValidationError):
            validate_integration_git(self.root, batch)
        batch["children"].reverse()
        (self.root / "second.txt").write_text("extra edit")
        git(self.root, "commit", "-am", "edited", "--amend")
        batch["integration"]["candidate_identity"]["candidate_commit"] = git(self.root, "rev-parse", "HEAD")
        with self.assertRaises(ExecutionValidationError):
            validate_integration_git(self.root, batch, verify_tree=True)

    def test_digest_is_not_authority(self):
        for original in (self.worker, self.judge):
            for field, delta in (("acceptance_criteria", {"check_ids": ["missing"]}),
                                 ("acceptance_criteria", {"text": "weakened"}),
                                 ("required_checks", {"evidence_class": "supporting"}),
                                 ("required_checks", {"stage": "ci"}),
                                 ("required_checks", {"expected_observation": "changed"}),
                                 ("required_checks", {"lifecycle": "run_scoped"}),
                                 ("required_checks", {"failure_action": "ignore"})):
                a = copy.deepcopy(original)
                a[field][0].update(delta)
                a["assignment_digest"] = document_digest(a, omit=("assignment_digest",))
                with self.subTest(delta=delta), self.assertRaises(ExecutionValidationError):
                    if original is self.worker:
                        validate_worker_assignment(a, repo_root=self.root)
                    else:
                        validate_judge_exchange(a, judge_result(a), repo_root=self.root)

    def test_resume_drift_and_history(self):
        old = self.state
        with patch.dict(CONFIG["execution"], max_repairs=0):
            validate_execution_run(old, repo_root=self.root, historical=True)
            self.assertEqual("blocked", next_action(old, root=self.root)["action"])
        self.plan.write_text("changed")
        self.assertEqual("blocked", next_action(old, root=self.root)["action"])
        with self.assertRaises(ReditjsonError):
            self.publish(dict(old, source=dict(old["source"], sha256="0" * 64)))

    def test_budget_and_rotation(self):
        state = self.state
        state["lifecycle"]["verdict"] = {"decision": "REPAIR_REQUIRED"}
        self.assertEqual("worker", next_action(state)["role"])
        state["retry_accounting"]["semantic_repair_limit"] = 0
        self.assertEqual("publish_terminal_failure", next_action(state)["action"])
        state["lifecycle"]["verdict"]["decision"] = "FULL_AUDIT_REQUIRED"
        self.assertEqual("reactivate_resident_judge_for_required_full", next_action(state)["action"])
        state["strict_judge"] = True
        self.assertEqual("replace_with_fresh_required_full_judge", next_action(state)["action"])
        state["role_history"] = [dict(role="judge", status="lost", audit_type="required_full")]
        self.assertEqual("reconstruct_judge", next_action(state)["action"])
        state["retry_accounting"]["infrastructure_retries"] = 1
        self.assertEqual("publish_terminal_failure", next_action(state)["action"])
        state["lifecycle"]["deadline_at"] = "2000-01-01T00:00:00.000Z"
        self.assertEqual("publish_deadline_termination", next_action(state)["action"])

    def dispatch(self, role, assignment):
        state = self.state
        life = state["lifecycle"]
        resident = life["resident_" + role]
        resident["state"] = resident["instances"][-1]["state"] = "active"
        dispatch = assignment["dispatch_id"]
        ref = state["run_folder"] + "/assignments/" + dispatch + ".json"
        digest = write_document(self.root / ref, assignment)
        state["artifact_refs"].append(dict(kind="assignment", path=ref, sha256=digest))
        event = lifecycle_event("dispatch_published", role=role, role_instance_id=resident["current_instance_id"],
                                dispatch_id=dispatch, reason="Dispatch")
        life["events"].append(event)
        active = {k: event[k] for k in ("role", "logical_role_id", "role_instance_id", "dispatch_id", "transition_id")}
        active.update(assignment_ref=ref, assignment_digest=assignment["assignment_digest"],
                      expected_parent=(assignment["expected_parent"] if role == "worker" else
                                       assignment["candidate_identity"]["parent_commit"]),
                      audit_type=assignment.get("audit_type"))
        state["active_dispatch"] = active
        receipt = self.publish(state)
        self.assertEqual(dispatch, receipt["authorized"]["dispatch_id"])
        replay = self.publish(state, "absent")
        self.assertTrue(replay["replayed"])
        self.assertNotIn("authorized", replay)
        self.assertEqual("reconcile_dispatch", next_action(state, root=self.root)["action"])

    def result(self, result):
        state = self.state
        active = state.pop("active_dispatch")
        state["active_dispatch"] = None
        ref = state["run_folder"] + "/results/" + active["dispatch_id"] + ".json"
        digest = write_document(self.root / ref, result)
        self.assertEqual("ingest_result", next_action(json.loads(self.path.read_bytes()), root=self.root)["action"])
        state["artifact_refs"].append(dict(kind="result", path=ref, sha256=digest))
        resident = state["lifecycle"]["resident_" + active["role"]]
        resident["state"] = resident["instances"][-1]["state"] = "parked"
        active.pop("assignment_digest")
        active.pop("expected_parent")
        state["role_history"].append(dict(active, result_ref=ref, status="completed",
                                          decision="ACCEPT" if active["role"] == "judge" else None))
        return ref, digest

    def test_lost_worker_recovers_clean_candidate_without_repeat(self):
        state = self.state
        impl = self.root / state["implementation"]["path"]
        git(self.root, "worktree", "add", "-b", state["implementation"]["branch"], str(impl), state["base_commit"])
        self.dispatch("worker", self.worker)
        active = state["active_dispatch"]
        state["active_dispatch"] = None
        worker = state["lifecycle"]["resident_worker"]
        worker["state"] = worker["instances"][0]["state"] = "parked"
        event = {k: v for k, v in active.items() if k not in ("assignment_digest", "expected_parent")}
        event.update(result_ref=None, status="lost", decision=None, reason_code="agent_service_interrupted")
        state["role_history"].append(event)
        (impl / "unknown").write_text("unfinished")
        with self.assertRaisesRegex(ReditjsonError, "Ambiguous"):
            self.publish(state)
        (impl / "unknown").unlink()
        git(impl, "merge", "--ff-only", self.candidate["candidate_commit"])
        with self.assertRaisesRegex(ReditjsonError, "Recover"):
            self.publish(state)
        event.update(status="completed")
        event.pop("reason_code")
        state.update(candidate=self.candidate, candidate_attempt=1, phase="judging")
        state["implementation"]["expected_head"] = self.candidate["candidate_commit"]
        self.publish(state)
        self.assertEqual("initial_full", next_action(state)["audit"])

    def test_reconstruction_consumes_budget_and_protects_history(self):
        state = self.state
        impl = self.root / state["implementation"]["path"]
        git(self.root, "worktree", "add", "-b", state["implementation"]["branch"], str(impl), state["base_commit"])
        self.dispatch("worker", self.worker)
        self.result(worker_result(self.worker, status="failed"))
        state["role_history"][0].update(status="failed", reason_code="agent_service_interrupted")
        self.publish(state)
        self.assertEqual("reconstruct_worker", next_action(state)["action"])
        with self.assertRaises(ReditjsonError):
            self.publish(dict(state, role_history=[]))
        resident = state["lifecycle"]["resident_worker"]
        resident["instances"][0].update(state="closed", closed_at=state["updated_at"])
        resident["instances"].append(dict(resident["instances"][0], original_instance_id="worker-1",
                                          instance_id="worker-2", closed_at=None, state="active"))
        resident.update(current_instance_id="worker-2", reconstruction_count=1)
        state["lifecycle"]["events"].append(lifecycle_event("role_reconstructed", role="worker",
                                           role_instance_id="worker-2", reason="Original stopped"))
        second = dict(self.worker, role_instance_id="worker-2", role_session="reconstructed", dispatch_id="retry")
        second["assignment_digest"] = document_digest(second, omit=("assignment_digest",))
        state["retry_accounting"]["infrastructure_retries"] = 1
        self.dispatch("worker", second)
        self.result(worker_result(second, status="failed"))
        state["role_history"][-1].update(status="failed", reason_code="agent_service_interrupted")
        wrong = copy.deepcopy(state)
        wrong["retry_accounting"]["infrastructure_retries"] = 0
        with self.assertRaises(ReditjsonError):
            self.publish(wrong)
        self.publish(state)
        self.assertEqual("publish_terminal_failure", next_action(state)["action"])

    def initial_turns(self):
        state = self.state
        impl = self.root / state["implementation"]["path"]
        git(self.root, "worktree", "add", "-b", state["implementation"]["branch"], str(impl), state["base_commit"])
        self.dispatch("worker", self.worker)
        git(impl, "merge", "--ff-only", self.candidate["candidate_commit"])
        self.result(worker_result(self.worker, candidate=self.candidate))
        state.update(candidate=self.candidate, candidate_attempt=1, phase="judging")
        state["implementation"]["expected_head"] = self.candidate["candidate_commit"]
        self.publish(state)
        self.assertEqual("initial_full", next_action(state)["audit"])
        checkout = self.judge["checkout"]
        git(self.root, "worktree", "add", "--detach", checkout["path"], checkout["expected_head"])
        state["judge"].update(active=True, path=checkout["path"], expected_head=checkout["expected_head"])
        self.dispatch("judge", self.judge)

    def test_rejection_repair_and_delta_are_bound_to_the_original_source(self):
        from execution_test_helpers import commit_index, repair_required_result
        state = self.state
        self.initial_turns()
        result = repair_required_result(self.judge)
        ref, digest = self.result(result)
        state["role_history"][-1]["decision"] = "REPAIR_REQUIRED"
        state["judge"].update(active=False, path=None, expected_head=None)
        state["phase"] = "working"
        life = state["lifecycle"]
        life["events"].append(lifecycle_event("verdict_published", role="judge", role_instance_id="judge-1",
                                              dispatch_id="judge-1", reason="Rejected"))
        life["verdict"] = dict(artifact_ref=ref, sha256=digest, dispatch_id="judge-1", judge_id="judge",
                               role_instance_id="judge-1", audit_type="initial_full", decision="REPAIR_REQUIRED",
                               reason=result["verdict_payload"]["decision_reason"],
                               active_finding_ids=["finding-1"], active_criterion_ids=["AC-01"])
        self.publish(state)
        short = Path(state["worktree_root"]).name
        repair = worker_assignment(self.candidate, state["run_id"], short, repair=True, group="fixtures",
                                   verdict_ref=ref, verdict_digest=digest)
        bad = copy.deepcopy(repair)
        bad["acceptance_criteria"][0]["text"] = "weakened"
        bad["assignment_digest"] = document_digest(bad, omit=("assignment_digest",))
        with self.assertRaises(ExecutionValidationError):
            validate_worker_assignment(bad, repo_root=self.root)
        self.dispatch("worker", repair)
        impl = self.root / state["implementation"]["path"]
        (impl / "tracked.txt").write_text("fixed")
        git(impl, "add", "tracked.txt")
        head = commit_index(impl, "repair", parent=self.candidate["candidate_commit"])
        self.result(worker_result(repair, current_commit=head))
        life["events"].append(lifecycle_event("repair_published", role="worker", role_instance_id="worker-1",
                                              dispatch_id="worker-2", reason="Repaired"))
        life.update(verdict=None, candidate_transition=dict(previous_commit=self.candidate["candidate_commit"],
                                                            current_commit=head))
        state["implementation"]["expected_head"] = head
        state["retry_accounting"]["semantic_repairs"] = 1
        current = candidate_from_git(self.root, base_commit=state["base_commit"], candidate_commit=head)
        state.update(candidate_attempt=2, candidate=current, phase="judging")
        self.publish(state)
        self.assertEqual("delta", next_action(state)["audit"])
        delta = judge_assignment(current, state["run_id"], short, group="fixtures", base_tree=state["base_tree"],
                                 previous_candidate=self.candidate, audit_type="delta",
                                 prior_verdict={"artifact_ref": ref, "sha256": digest},
                                 active_finding_ids=["finding-1"], active_criterion_ids=["AC-01"])
        delta.update(task=self.worker["task"], dispatch_id="judge-delta")
        delta["assignment_digest"] = document_digest(delta, omit=("assignment_digest",))
        checkout = delta["checkout"]
        git(self.root / checkout["path"], "checkout", "--detach", head)
        state["judge"].update(active=True, path=checkout["path"], expected_head=head)
        self.dispatch("judge", delta)
        validate_judge_exchange(delta, judge_result(delta), repo_root=self.root)

    def test_real_git_simulated_host_and_interrupted_acceptance(self):
        state = self.state
        self.initial_turns()
        result = judge_result(self.judge)
        ref, digest = self.result(result)
        state["judge"].update(active=False, path=None, expected_head=None)
        life = state["lifecycle"]
        life["events"].append(lifecycle_event("verdict_published", role="judge", role_instance_id="judge-1",
                                              dispatch_id="judge-1", reason="Ingested"))
        life["verdict"] = dict(artifact_ref=ref, sha256=digest, dispatch_id="judge-1", judge_id="judge",
                               role_instance_id="judge-1", audit_type="initial_full", decision="ACCEPT",
                               reason=result["verdict_payload"]["decision_reason"],
                               active_finding_ids=[], active_criterion_ids=[])
        self.publish(state)
        self.assertEqual("publish_candidate_acceptance", next_action(state, root=self.root)["action"])
        previous = copy.deepcopy(state)
        assignment = state["artifact_refs"][-2]
        state.update(phase="terminal", outcome="accepted", acceptance=dict(candidate_identity=self.candidate,
                     judge_assignment_ref=assignment["path"], judge_assignment_digest=assignment["sha256"],
                     judge_result_ref=ref, judge_result_digest=digest))
        life["terminal_reason"] = "accepted"
        for role in ("resident_worker", "resident_judge"):
            life[role]["state"] = "closed"
            life[role]["instances"][0].update(state="closed", closed_at=state["updated_at"])
        for kind in ("candidate_accepted", "terminal_published"):
            life["events"].append(lifecycle_event(kind, role="orchestrator", role_instance_id=None, reason="Done"))
        self.publish(state)
        self.assertEqual("finish_cleanup", next_action(state)["action"])
        with self.assertRaises(ReditjsonError):
            self.publish(previous)
        self.publish(dict(state, cleanup="retained"))
        with self.assertRaises(ReditjsonError):
            self.publish(dict(state, cleanup="complete"), expected="0" * 64)


if __name__ == "__main__":
    unittest.main()
