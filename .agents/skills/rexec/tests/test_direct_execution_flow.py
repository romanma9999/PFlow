from __future__ import annotations

import copy
import hashlib
import sys
import unittest
import uuid
from unittest.mock import patch
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
REXEC_SCRIPTS = ROOT / ".agents/skills/rexec/scripts"
SHARED_SCRIPTS = ROOT / ".agents/skills/_rflow_shared/scripts"
SHARED_TESTS = ROOT / ".agents/skills/_rflow_shared/tests"
for path in (REXEC_SCRIPTS, SHARED_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from direct_execution_runtime import (  # noqa: E402
    cleanup_exact_candidate,
    collect_direct_pain_paths,
    direct_execution_evidence,
    DirectExecutionOptions,
    DirectExecutionValidationError,
    materialize_exact_candidate,
    next_direct_action,
    parse_rexec_invocation,
    parse_rexec_text,
    render_direct_pain_summary,
    review_worker_launch_context,
    terminal_verifier_launch_context,
    validate_auto_cycle_decision,
    validate_review_cycle_assignment,
    validate_review_cycle_result,
    validate_terminal_verification,
    workspace_fingerprint,
)
from execution_runtime import candidate_from_git  # noqa: E402
from execution_test_helpers import (  # noqa: E402
    GitRepoSeed,
    git,
    judge_assignment,
    judge_result,
    remove_test_path,
    repair_required_result,
)


CRITERIA = [{
    "id": "criterion-1",
    "source": "Definition of Done",
    "text": "The requested behavior is complete.",
    "verification_horizon": "regression",
    "check_ids": ["check-1"],
    "failure_action": "Repair the gap.",
}]
CHECKS = [{
    "id": "check-1",
    "kind": "command",
    "procedure": "run focused tests",
    "expected_observation": "Focused tests pass.",
    "evidence_class": "direct",
    "stage": "candidate",
    "lifecycle": "retained",
    "failure_action": "Stop on failure.",
}]


def review_assignment(
    index: int = 1,
    *,
    role: str | None = None,
    nested_invocation: str | None = None,
) -> dict:
    return {
        "kind": "rexec_review_cycle_assignment",
        "cycle_index": index,
        "role_instance_id": role or f"review-{index}",
        "history_inherited": False,
        "fork_turns": "none",
        "task": "Implement the authoritative task.",
        "current_workspace_state": "workspace-fingerprint",
        "applicable_rules": ["AGENTS.md", ".agents/skills/rexec/SKILL.md"],
        "acceptance_criteria": copy.deepcopy(CRITERIA),
        "required_checks": copy.deepcopy(CHECKS),
        "instructions": [
            "Review every criterion, fix scoped gaps, rerun checks, and return direct evidence."
        ],
        "nested_invocation": nested_invocation,
    }


def review_result(
    index: int = 1,
    *,
    role: str | None = None,
    status: str = "completed",
    changed_files: list[str] | None = None,
    criterion_status: str = "satisfied",
    check_status: str = "passed",
    blockers: list[str] | None = None,
    residual_risks: list[str] | None = None,
    material_events: list[dict] | None = None,
) -> dict:
    return {
        "kind": "rexec_review_cycle_result",
        "cycle_index": index,
        "role_instance_id": role or f"review-{index}",
        "status": status,
        "changed_files": [] if changed_files is None else changed_files,
        "criterion_evidence": [{
            "criterion_id": "criterion-1",
            "status": criterion_status,
            "direct_evidence": "Inspected the current implementation against the criterion.",
        }],
        "check_results": [{
            "check_id": "check-1",
            "status": check_status,
            "direct_evidence": "The focused check outcome was observed directly.",
        }],
        "material_events": [] if material_events is None else material_events,
        "blockers": [] if blockers is None else blockers,
        "residual_risks": [] if residual_risks is None else residual_risks,
    }


class DirectExecutionFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.seed = GitRepoSeed(ROOT / ".runtime/tmp" / f"rexec-tests-{uuid.uuid4().hex}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.seed.close()
        cls.seed.test_root.rmdir()

    def fresh_repo(self):
        repo = self.seed.copy()
        self.addCleanup(remove_test_path, repo.root)
        return repo

    def test_default_and_explicit_invocation_modes(self) -> None:
        default = parse_rexec_invocation(["rexec", "prompt.md"])
        self.assertEqual(
            DirectExecutionOptions("implicit_auto", None, False, "prompt.md"), default
        )
        self.assertEqual(
            DirectExecutionOptions("explicit_numeric", 0, True, "handoff.json"),
            parse_rexec_invocation(["--fix-cycles", "0", "--verify", "handoff.json"]),
        )
        self.assertEqual(
            DirectExecutionOptions("explicit_numeric", 3, True, "cohesive plan.md"),
            parse_rexec_invocation(["--verify", "--fix-cycles", "3", "cohesive", "plan.md"]),
        )

    def test_prompt_text_is_opaque_after_options(self):
        task = "## Objective\nDon't alter  spacing or --verify.\n\n```\n--fix-cycles 4\n```\n"
        result = parse_rexec_text("rexec --fix-cycles 0 --verify " + task)
        self.assertEqual(DirectExecutionOptions("explicit_numeric", 0, True, task), result)

    def test_invalid_fix_cycle_values_and_option_shapes_are_rejected(self) -> None:
        invalid = (
            ["--fix-cycles"],
            ["--fix-cycles", "-1", "prompt.md"],
            ["--fix-cycles", "1.5", "prompt.md"],
            ["--fix-cycles", "many", "prompt.md"],
            ["--fix-cycles", "1", "--fix-cycles", "2", "prompt.md"],
            ["--verify", "--verify", "prompt.md"],
            ["--unknown", "prompt.md"],
            [],
            ["prompt.md", "--verify"],
        )
        for argv in invalid:
            with self.subTest(argv=argv), self.assertRaises(DirectExecutionValidationError):
                parse_rexec_invocation(argv)

    def test_review_assignment_is_fresh_complete_and_non_recursive(self) -> None:
        assignment = review_assignment()
        validate_review_cycle_assignment(
            assignment,
            authoritative_task=assignment["task"],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
            expected_cycle_index=1,
        )
        nested = review_assignment(nested_invocation="rexec --fix-cycles 0 prompt.md")
        validate_review_cycle_assignment(
            nested,
            authoritative_task=nested["task"],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
            expected_cycle_index=1,
        )
        for invocation in ("rexec prompt.md", "rexec --fix-cycles 0 --verify prompt.md"):
            invalid = review_assignment(nested_invocation=invocation)
            with self.subTest(invocation=invocation), self.assertRaises(DirectExecutionValidationError):
                validate_review_cycle_assignment(
                    invalid,
                    authoritative_task=invalid["task"],
                    acceptance_criteria=CRITERIA,
                    required_checks=CHECKS,
                    expected_cycle_index=1,
                )

    def test_review_assignment_rejects_history_reuse_and_prior_prose(self) -> None:
        reused = review_assignment(role="review-old")
        with self.assertRaisesRegex(DirectExecutionValidationError, "distinct fresh agent"):
            validate_review_cycle_assignment(
                reused,
                authoritative_task=reused["task"],
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
                prior_role_instance_ids=["review-old"],
            )
        polluted = review_assignment()
        polluted["prior_agent_prose"] = "The previous worker thought this was fine."
        with self.assertRaisesRegex(DirectExecutionValidationError, "prior-agent context"):
            validate_review_cycle_assignment(
                polluted,
                authoritative_task=polluted["task"],
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
            )

    def test_clean_cycle_requires_no_changes_full_evidence_checks_and_no_risk(self) -> None:
        clean = review_result()
        self.assertTrue(validate_review_cycle_result(
            clean,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
            expected_cycle_index=1,
        ))
        for changed in (
            review_result(changed_files=["src/fix.py"]),
            review_result(residual_risks=["An edge case remains unreviewed."]),
            review_result(criterion_status="unsatisfied"),
            review_result(check_status="failed"),
        ):
            with self.subTest(result=changed):
                self.assertFalse(validate_review_cycle_result(
                    changed,
                    acceptance_criteria=CRITERIA,
                    required_checks=CHECKS,
                    expected_cycle_index=1,
                ))

    def test_invalid_or_incomplete_cycle_evidence_fails_closed(self) -> None:
        missing = review_result()
        missing["criterion_evidence"] = []
        with self.assertRaisesRegex(DirectExecutionValidationError, "every criterion"):
            validate_review_cycle_result(
                missing,
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
            )
        failed = review_result(status="failed", check_status="failed")
        with self.assertRaisesRegex(DirectExecutionValidationError, "must report a blocker"):
            validate_review_cycle_result(
                failed,
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
            )

    def test_review_pain_events_are_path_only_and_routing_neutral(self) -> None:
        event = {
            "type": "pain_file_created",
            "summary": "Pain file created",
            "refs": [".agents/skills/_rflow_env/20260808-review-direct-friction-abcd1234.md"],
        }
        observed = review_result(material_events=[event])
        self.assertTrue(validate_review_cycle_result(
            observed,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
            expected_cycle_index=1,
        ))
        self.assertEqual("report", next_direct_action(
            DirectExecutionOptions("explicit_numeric", 1, False, "prompt.md"),
            main_status="completed",
            cycle_results=[observed],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        malformed = review_result(material_events=[{
            "type": "pain_file_created",
            "summary": "Pain file created",
            "refs": ["C:/private/pain.md"],
        }])
        with self.assertRaisesRegex(DirectExecutionValidationError, "material_events"):
            validate_review_cycle_result(
                malformed,
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
            )
        payload = review_result()
        payload["pain_content"] = "raw pain payload"
        with self.assertRaisesRegex(DirectExecutionValidationError, "out-of-band pain context"):
            validate_review_cycle_result(
                payload,
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
            )

    def test_review_worker_gets_transient_store_but_terminal_judge_does_not(self) -> None:
        store = (ROOT / ".runtime/tmp/rexec-pain-context/.agents/skills/_rflow_env").resolve()
        context = review_worker_launch_context(store)
        self.assertEqual({}, context)
        self.assertEqual({}, terminal_verifier_launch_context())
        assignment = review_assignment()
        assignment["PAIN_STORE_PATH"] = str(store)
        with self.assertRaisesRegex(DirectExecutionValidationError, "out-of-band pain context"):
            validate_review_cycle_assignment(
                assignment,
                authoritative_task=assignment["task"],
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                expected_cycle_index=1,
            )

    def test_direct_summary_aggregates_without_scanning_or_payloads(self) -> None:
        owner_event = {
            "type": "pain_file_created",
            "summary": "Pain file created",
            "refs": [".agents/skills/_rflow_env/20260808-owner-direct-friction-11111111.md"],
        }
        worker_event = {
            "type": "pain_file_created",
            "summary": "Pain file created",
            "refs": [".agents/skills/_rflow_env/20260808-review-direct-friction-22222222.md"],
        }
        cycles = [review_result(material_events=[worker_event, owner_event])]
        self.assertEqual(
            [owner_event["refs"][0], worker_event["refs"][0]],
            collect_direct_pain_paths([owner_event], cycles),
        )
        self.assertEqual(
            "Pain files created:\n" + owner_event["refs"][0] + "\n" + worker_event["refs"][0],
            render_direct_pain_summary([owner_event], cycles),
        )
        self.assertEqual("", render_direct_pain_summary([], []))

    def test_explicit_zero_and_positive_counts_run_exactly(self) -> None:
        zero = DirectExecutionOptions("explicit_numeric", 0, False, "prompt.md")
        self.assertEqual("report", next_direct_action(
            zero,
            main_status="completed",
            cycle_results=[],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        one = DirectExecutionOptions("explicit_numeric", 1, False, "prompt.md")
        self.assertEqual("review_cycle", next_direct_action(
            one,
            main_status="completed",
            cycle_results=[],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        self.assertEqual("report", next_direct_action(
            one,
            main_status="completed",
            cycle_results=[review_result(changed_files=["src/fix.py"])],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        multiple = DirectExecutionOptions("explicit_numeric", 3, False, "prompt.md")
        dirty = review_result(1, changed_files=["src/fix.py"])
        self.assertEqual("review_cycle", next_direct_action(
            multiple,
            main_status="completed",
            cycle_results=[dirty],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        clean = review_result(2)
        self.assertEqual("review_cycle", next_direct_action(
            multiple,
            main_status="completed",
            cycle_results=[dirty, clean],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))

        self.assertEqual("report", next_direct_action(
            multiple,
            main_status="completed",
            cycle_results=[dirty, clean, review_result(3)],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))

    def test_auto_skip_run_and_one_cycle_maximum(self) -> None:
        options = DirectExecutionOptions("implicit_auto", None, False, "prompt.md")
        self.assertEqual("auto_cycle_decision", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        skip = {"additional_cycle": "skip", "reason": "The checked implementation resolved cleanly."}
        run = {"additional_cycle": "run", "reason": "One integration assumption remains uncertain."}
        self.assertEqual("report", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[],
            auto_decision=skip,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        self.assertEqual("review_cycle", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[],
            auto_decision=run,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        self.assertEqual("report", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[review_result(changed_files=["src/fix.py"])],
            auto_decision=run,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        with self.assertRaisesRegex(DirectExecutionValidationError, "selected count"):
            next_direct_action(
                options,
                main_status="completed",
                cycle_results=[review_result(1), review_result(2)],
                auto_decision=run,
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
            )

    def test_auto_decision_is_required_valid_concise_and_non_semantic(self) -> None:
        for decision in (
            None,
            {},
            {"additional_cycle": "maybe", "reason": "Uncertain."},
            {"additional_cycle": "run", "reason": ""},
            {"additional_cycle": "skip", "reason": "The candidate is accepted."},
        ):
            with self.subTest(decision=decision), self.assertRaises(DirectExecutionValidationError):
                validate_auto_cycle_decision(decision)

    def test_failed_or_blocked_main_pass_never_decides_or_reviews(self) -> None:
        options = DirectExecutionOptions("implicit_auto", None, False, "prompt.md")
        for status in ("failed", "blocked"):
            self.assertEqual("report_failure", next_direct_action(
                options,
                main_status=status,
                cycle_results=[],
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
            ))
            with self.assertRaisesRegex(DirectExecutionValidationError, "No auto decision"):
                next_direct_action(
                    options,
                    main_status=status,
                    cycle_results=[],
                    auto_decision={"additional_cycle": "skip", "reason": "No cycle needed."},
                    acceptance_criteria=CRITERIA,
                    required_checks=CHECKS,
                )

    def test_failed_cycle_prohibits_later_dispatch(self) -> None:
        options = DirectExecutionOptions("explicit_numeric", 3, True, "prompt.md")
        failed = review_result(
            1,
            status="failed",
            check_status="failed",
            blockers=["The check cannot pass safely."],
        )
        self.assertEqual("report_failure", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[failed],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        with self.assertRaisesRegex(DirectExecutionValidationError, "stop later cycles"):
            next_direct_action(
                options,
                main_status="completed",
                cycle_results=[failed, review_result(2)],
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
            )

    def test_verification_is_terminal_explicit_and_deadline_safe(self) -> None:
        verified = DirectExecutionOptions("explicit_numeric", 1, True, "prompt.md")
        self.assertEqual("terminal_verification", next_direct_action(
            verified,
            main_status="completed",
            cycle_results=[review_result()],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        self.assertEqual("report", next_direct_action(
            verified,
            main_status="completed",
            cycle_results=[review_result()],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
            verification_count=1,
        ))
        self.assertEqual("report_blocked_deadline", next_direct_action(
            verified,
            main_status="completed",
            cycle_results=[],
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
            work_deadline_reached=True,
        ))
        with self.assertRaisesRegex(DirectExecutionValidationError, "explicit --verify"):
            next_direct_action(
                DirectExecutionOptions("explicit_numeric", 0, False, "prompt.md"),
                main_status="completed",
                cycle_results=[],
                acceptance_criteria=CRITERIA,
                required_checks=CHECKS,
                verification_count=1,
            )

    def test_verify_follows_both_auto_outcomes_without_reconsideration(self) -> None:
        options = DirectExecutionOptions("implicit_auto", None, True, "prompt.md")
        skip = {"additional_cycle": "skip", "reason": "All observed behavior is directly supported."}
        run = {"additional_cycle": "run", "reason": "A boundary assumption remains uncertain."}
        self.assertEqual("terminal_verification", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[],
            auto_decision=skip,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))
        self.assertEqual("terminal_verification", next_direct_action(
            options,
            main_status="completed",
            cycle_results=[review_result(changed_files=["src/fix.py"])],
            auto_decision=run,
            acceptance_criteria=CRITERIA,
            required_checks=CHECKS,
        ))

    def test_current_evidence_projection_records_mode_decision_and_counts(self) -> None:
        auto = DirectExecutionOptions("implicit_auto", None, False, "prompt.md")
        decision = {"additional_cycle": "run", "reason": "A concrete integration doubt remains."}
        projection = direct_execution_evidence(
            auto,
            auto_decision=decision,
            cycle_results=[review_result(changed_files=["src/fix.py"])],
            verification_completed=False,
        )
        self.assertEqual("implicit_auto", projection["fix_cycle_mode"])
        self.assertEqual(1, projection["fix_cycles_selected"])
        self.assertEqual(1, projection["fix_cycles_completed"])
        self.assertEqual(decision, projection["auto_decision"])
        explicit = direct_execution_evidence(
            DirectExecutionOptions("explicit_numeric", 2, False, "prompt.md"),
            auto_decision=None,
            cycle_results=[review_result(1)],
            verification_completed=False,
        )
        self.assertIsNone(explicit["auto_decision"])
        self.assertEqual(2, explicit["fix_cycles_selected"])
        with self.assertRaisesRegex(DirectExecutionValidationError, "explicit --verify"):
            direct_execution_evidence(
                auto,
                auto_decision={
                    "additional_cycle": "skip",
                    "reason": "The observed implementation resolved cleanly.",
                },
                cycle_results=[],
                verification_completed=True,
            )
        failed = direct_execution_evidence(
            auto,
            auto_decision=None,
            cycle_results=[],
            verification_completed=False,
            main_status="blocked",
        )
        self.assertIsNone(failed["auto_decision"])
        self.assertEqual(0, failed["fix_cycles_selected"])
        self.assertEqual(0, failed["fix_cycles_completed"])

    def test_terminal_rverify_result_is_exact_fresh_and_candidate_bound(self) -> None:
        repo = self.fresh_repo()
        candidate = candidate_from_git(repo.root, base_commit=repo.base, candidate_commit=repo.candidate)
        base_tree = git(repo.root, "rev-parse", f"{repo.base}^{{tree}}")
        run_id = "direct-terminal-fixture"
        short_id = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        assignment = judge_assignment(candidate, run_id, short_id, base_tree=base_tree)
        result = judge_result(assignment)
        self.assertEqual("PASS", validate_terminal_verification(
            assignment,
            result,
            authoritative_task=assignment["task"],
            acceptance_criteria=assignment["acceptance_criteria"],
            required_checks=assignment["required_checks"],
            applicable_rules=assignment["instructions"],
            candidate_before=candidate,
            candidate_after=candidate,
            workspace_fingerprint_before="a" * 64,
            workspace_fingerprint_after="a" * 64,
            prior_role_instance_ids=["review-1"],
            require_checkout=False,
        ))
        failed = repair_required_result(assignment)
        self.assertEqual("FAIL", validate_terminal_verification(
            assignment,
            failed,
            authoritative_task=assignment["task"],
            acceptance_criteria=assignment["acceptance_criteria"],
            required_checks=assignment["required_checks"],
            applicable_rules=assignment["instructions"],
            candidate_before=candidate,
            candidate_after=candidate,
            workspace_fingerprint_before="a" * 64,
            workspace_fingerprint_after="a" * 64,
            prior_role_instance_ids=["review-1"],
            require_checkout=False,
        ))

    def test_terminal_verification_rejects_mutation_reuse_and_non_initial_audit(self) -> None:
        repo = self.fresh_repo()
        candidate = candidate_from_git(repo.root, base_commit=repo.base, candidate_commit=repo.candidate)
        base_tree = git(repo.root, "rev-parse", f"{repo.base}^{{tree}}")
        run_id = "direct-terminal-invalid"
        short_id = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        assignment = judge_assignment(candidate, run_id, short_id, base_tree=base_tree)
        result = judge_result(assignment)
        with self.assertRaisesRegex(DirectExecutionValidationError, "mutation"):
            validate_terminal_verification(
                assignment,
                result,
                authoritative_task=assignment["task"],
                acceptance_criteria=assignment["acceptance_criteria"],
                required_checks=assignment["required_checks"],
                applicable_rules=assignment["instructions"],
                candidate_before=candidate,
                candidate_after=candidate,
                workspace_fingerprint_before="a" * 64,
                workspace_fingerprint_after="b" * 64,
                prior_role_instance_ids=[],
                require_checkout=False,
            )
        with self.assertRaisesRegex(DirectExecutionValidationError, "distinct"):
            validate_terminal_verification(
                assignment,
                result,
                authoritative_task=assignment["task"],
                acceptance_criteria=assignment["acceptance_criteria"],
                required_checks=assignment["required_checks"],
                applicable_rules=assignment["instructions"],
                candidate_before=candidate,
                candidate_after=candidate,
                workspace_fingerprint_before="a" * 64,
                workspace_fingerprint_after="a" * 64,
                prior_role_instance_ids=[assignment["role_instance_id"]],
                require_checkout=False,
            )
        delta = copy.deepcopy(assignment)
        delta["audit_type"] = "delta"
        with self.assertRaisesRegex(DirectExecutionValidationError, "initial_full"):
            validate_terminal_verification(
                delta,
                result,
                authoritative_task=delta["task"],
                acceptance_criteria=delta["acceptance_criteria"],
                required_checks=delta["required_checks"],
                applicable_rules=delta["instructions"],
                candidate_before=candidate,
                candidate_after=candidate,
                workspace_fingerprint_before="a" * 64,
                workspace_fingerprint_after="a" * 64,
                prior_role_instance_ids=[],
                require_checkout=False,
            )

    def test_failed_candidate_creation_can_retry_with_same_run_id(self) -> None:
        repo = self.fresh_repo()
        (repo.root / ".git/info/exclude").write_text(".runtime/\nprompts/\n", encoding="utf-8")
        options = dict(base_commit=repo.base, run_id="retry")
        with self.assertRaisesRegex(DirectExecutionValidationError, "missing.txt"):
            materialize_exact_candidate(repo.root, task_owned_paths=["missing.txt"], **options)
        with patch("direct_execution_runtime.candidate_from_git", side_effect=RuntimeError("late failure")):
            with self.assertRaisesRegex(RuntimeError, "late failure"):
                materialize_exact_candidate(repo.root, task_owned_paths=["tracked.txt"], **options)
        result = materialize_exact_candidate(repo.root, task_owned_paths=["tracked.txt"], **options)
        with self.assertRaisesRegex(DirectExecutionValidationError, "already exists"):
            materialize_exact_candidate(repo.root, task_owned_paths=["tracked.txt"], **options)
        cleanup_exact_candidate(repo.root, result, verdict_reference_durable=True)

    def test_rollback_retains_dirty_checkout_and_reports_cleanup_failure(self) -> None:
        repo = self.fresh_repo()
        (repo.root / ".git/info/exclude").write_text(".runtime/\nprompts/\n", encoding="utf-8")
        short = hashlib.sha256(b"dirty").hexdigest()[:16]
        checkout = repo.root / "prompts/.rflow/wt" / short / "judge"

        def interrupt(*args, **kwargs):
            (checkout / "untracked").write_bytes(b"preserve me")
            raise RuntimeError("interrupted")

        with patch("direct_execution_runtime.candidate_from_git", side_effect=interrupt):
            with self.assertRaisesRegex(RuntimeError, "interrupted") as failure:
                materialize_exact_candidate(
                    repo.root, base_commit=repo.base, task_owned_paths=["tracked.txt"], run_id="dirty"
                )
        self.assertIn("Dirty candidate checkout", failure.exception.__notes__[0])
        self.assertEqual(b"preserve me", (checkout / "untracked").read_bytes())

    def test_workspace_fingerprint_tracks_executable_bit(self) -> None:
        repo = self.fresh_repo()
        path = repo.root / "tracked.txt"
        mode = path.stat().st_mode
        before = workspace_fingerprint(repo.root, ["tracked.txt"])
        path.chmod(mode ^ 0o100)
        if (path.stat().st_mode ^ mode) & 0o100 == 0:
            self.skipTest("Executable bit unavailable")
        self.assertNotEqual(before, workspace_fingerprint(repo.root, ["tracked.txt"]))

    def test_candidate_rejects_git_pathspec_expansion(self):
        repo = self.fresh_repo()
        (repo.root / "other.txt").write_text("unrelated")
        for value in ("*.txt", ":(glob)**/*.txt", ":!tracked.txt", "tracked.tx?", "[ot]*"):
            with self.subTest(value=value), self.assertRaisesRegex(DirectExecutionValidationError, "literal"):
                materialize_exact_candidate(repo.root, base_commit=repo.base, task_owned_paths=[value],
                                            run_id="literal-test")
        self.assertEqual("unrelated", (repo.root / "other.txt").read_text())
        self.assertEqual("", git(repo.root, "diff", "--cached", "--name-only"))

    def test_exact_candidate_materialization_preserves_head_index_and_unrelated_work(self) -> None:
        repo = self.fresh_repo()
        (repo.root / ".git/info/exclude").write_text(".runtime/\nprompts/\n", encoding="utf-8")
        (repo.root / "unrelated.txt").write_text("user staged work\n", encoding="utf-8")
        git(repo.root, "add", "unrelated.txt")
        (repo.root / "tracked.txt").write_text("final direct implementation\n", encoding="utf-8")
        head_before = git(repo.root, "rev-parse", "HEAD")
        index_before = git(repo.root, "write-tree")
        status_before = git(repo.root, "status", "--porcelain=v1", "--untracked-files=all")

        materialized = materialize_exact_candidate(
            repo.root,
            base_commit=repo.base,
            task_owned_paths=["tracked.txt"],
            run_id=f"direct-materialize-{uuid.uuid4().hex}",
        )

        self.assertEqual(head_before, git(repo.root, "rev-parse", "HEAD"))
        self.assertEqual(index_before, git(repo.root, "write-tree"))
        self.assertEqual(status_before, git(repo.root, "status", "--porcelain=v1", "--untracked-files=all"))
        checkout = repo.root / materialized.checkout_path
        self.assertEqual("final direct implementation\n", (checkout / "tracked.txt").read_text(encoding="utf-8"))
        self.assertEqual("", git(repo.root, "ls-tree", "--name-only", materialized.candidate_identity["candidate_commit"], "unrelated.txt"))
        self.assertEqual(
            materialized.candidate_identity["candidate_commit"],
            git(repo.root, "rev-parse", materialized.candidate_ref),
        )
        with self.assertRaisesRegex(DirectExecutionValidationError, "verdict reference is durable"):
            cleanup_exact_candidate(
                repo.root,
                materialized,
                verdict_reference_durable=False,
            )
        self.assertEqual(
            {"checkout": "removed", "candidate_ref": "removed", "runtime": "removed"},
            cleanup_exact_candidate(
                repo.root,
                materialized,
                verdict_reference_durable=True,
            ),
        )
        self.assertFalse(checkout.exists())
        with self.assertRaises(RuntimeError):
            git(repo.root, "rev-parse", materialized.candidate_ref)


if __name__ == "__main__":
    unittest.main()
