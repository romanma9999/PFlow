from __future__ import annotations

import copy
import json
import re
import sys
import unittest
import uuid
from pathlib import Path


BENCH = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = BENCH / "scripts"
SHARED_TESTS = ROOT / ".agents/skills/_rflow_shared/tests"
for path in (SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_test_helpers import remove_test_path  # noqa: E402
import validate_suite as suite_validator  # noqa: E402
from benchlib import schema_errors  # noqa: E402
from validate_suite import validate_suite  # noqa: E402


class SuiteStaticTests(unittest.TestCase):
    def test_complete_suite_validates_without_launching_cases(self) -> None:
        runs = ROOT / ".runtime/rflow-bench/runs"
        before = sorted(path.name for path in runs.iterdir()) if runs.is_dir() else []
        self.assertEqual([], validate_suite())
        after = sorted(path.name for path in runs.iterdir()) if runs.is_dir() else []
        self.assertEqual(before, after)

    def test_simple_case_has_no_planning_fixture_or_dispatch_contract(self) -> None:
        case = json.loads((BENCH / "cases/simple/case.json").read_text(encoding="utf-8"))
        wrapper = (ROOT / ".agents/skills/rbench/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual("direct", case["expected_route"])
        self.assertNotIn("routing_fixture", case)
        self.assertFalse((BENCH / "cases/simple/routing-assessment.json").exists())
        self.assertIn("never invokes `rplan`", wrapper)
        controller = (BENCH / "scripts/controller.py").read_text(encoding="utf-8")
        self.assertIn("direct_without_planning_ok", controller)
        self.assertIn("route_ok and prompt_ok and direct_without_planning_ok", controller)

    def test_completed_planning_handback_requires_recommendation_projection(self) -> None:
        fixture = json.loads(
            (
                ROOT
                / ".agents/skills/_rflow_shared/tests/fixtures/current-execution/rbench_dispatch_evidence.json"
            ).read_text(encoding="utf-8")
        )
        fixture["status"] = "completed"
        fixture.pop("lifecycle_reason")
        fixture["artifact_paths"] = ["prompts/direct-handoff.json"]
        self.assertTrue(any("routing_recommendation" in item for item in schema_errors(
            fixture, "dispatch-evidence.schema.json"
        )))
        valid = copy.deepcopy(fixture)
        valid["routing_recommendation"] = {
            "execution": "rexec prompts/direct-handoff.json",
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
        self.assertEqual([], schema_errors(valid, "dispatch-evidence.schema.json"))

    def test_completed_direct_handback_proves_both_auto_outcomes_and_no_terminal_verify(self) -> None:
        fixture = json.loads(
            (
                ROOT
                / ".agents/skills/_rflow_shared/tests/fixtures/current-execution/rbench_dispatch_evidence.json"
            ).read_text(encoding="utf-8")
        )
        fixture.update({
            "phase": "execution",
            "role": "direct_executor",
            "status": "completed",
            "artifact_paths": [".rbench/direct-candidate.json"],
            "authority": {
                "accepted_semantic_pass": False,
                "authoritative_judge_verdict": False,
                "exact_candidate": True,
                "all_children_accepted": False,
                "integrated_audit": False,
            },
            "candidate_identity": json.loads(
                (
                    ROOT
                    / ".agents/skills/_rflow_shared/tests/fixtures/current-execution/candidate_identity.json"
                ).read_text(encoding="utf-8")
            ),
            "direct_execution": {
                "fix_cycle_mode": "implicit_auto",
                "auto_decision": {
                    "additional_cycle": "run",
                    "reason": "A concrete integration assumption remained uncertain.",
                },
                "fix_cycles_selected": 1,
                "fix_cycles_completed": 1,
                "verify_requested": False,
                "verification_completed": False,
                "last_cycle_changed_files": True,
                "unresolved_risks": [],
            },
        })
        fixture.pop("lifecycle_reason")
        self.assertEqual([], schema_errors(fixture, "dispatch-evidence.schema.json"))

        skipped = copy.deepcopy(fixture)
        skipped["direct_execution"].update({
            "auto_decision": {
                "additional_cycle": "skip",
                "reason": "The implementation and checks resolved cleanly.",
            },
            "fix_cycles_selected": 0,
            "fix_cycles_completed": 0,
            "last_cycle_changed_files": False,
        })
        self.assertEqual([], schema_errors(skipped, "dispatch-evidence.schema.json"))
        impossible_skip = copy.deepcopy(skipped)
        impossible_skip["direct_execution"]["last_cycle_changed_files"] = True
        self.assertTrue(schema_errors(impossible_skip, "dispatch-evidence.schema.json"))

        incomplete = copy.deepcopy(fixture)
        incomplete["direct_execution"]["fix_cycles_completed"] = 0
        self.assertTrue(any("fix_cycles_completed" in item for item in schema_errors(
            incomplete, "dispatch-evidence.schema.json"
        )))
        missing = copy.deepcopy(fixture)
        missing["direct_execution"].pop("auto_decision")
        self.assertTrue(schema_errors(missing, "dispatch-evidence.schema.json"))
        mismatched = copy.deepcopy(skipped)
        mismatched["direct_execution"]["fix_cycles_selected"] = 1
        self.assertTrue(any("fix_cycles_selected" in item for item in schema_errors(
            mismatched, "dispatch-evidence.schema.json"
        )))
        verified = copy.deepcopy(fixture)
        verified["direct_execution"]["verify_requested"] = True
        self.assertTrue(any("verify_requested" in item for item in schema_errors(
            verified, "dispatch-evidence.schema.json"
        )))
        blocked = copy.deepcopy(fixture)
        blocked.update({"status": "blocked", "lifecycle_reason": "deadline_expired"})
        blocked["direct_execution"].update({
            "auto_decision": None,
            "fix_cycles_selected": 0,
            "fix_cycles_completed": 0,
            "last_cycle_changed_files": False,
        })
        self.assertEqual([], schema_errors(blocked, "dispatch-evidence.schema.json"))
        completed_without_decision = copy.deepcopy(fixture)
        completed_without_decision["direct_execution"].update({
            "auto_decision": None,
            "fix_cycles_selected": 0,
            "fix_cycles_completed": 0,
            "last_cycle_changed_files": False,
        })
        self.assertTrue(schema_errors(
            completed_without_decision, "dispatch-evidence.schema.json"
        ))

    def test_wrapper_is_discoverable_and_backing_suite_is_not(self) -> None:
        wrapper = ROOT / ".agents/skills/rbench/SKILL.md"
        self.assertTrue(wrapper.is_file())
        discovery = (ROOT / ".agents/scripts/refresh_skill_discovery.py").read_text(encoding="utf-8")
        self.assertIn("skill_dir.name.startswith", discovery)
        self.assertTrue(BENCH.name.startswith("_"))
        manifest = json.loads((ROOT / ".agents/skill_discovery_manifest.json").read_text(encoding="utf-8"))
        names = {item["name"] for item in manifest["skills"]}
        self.assertIn("rbench", names)
        self.assertNotIn("_rflow_bench", names)

    def test_scripts_do_not_dispatch_agents_or_expose_a_local_rflow_cli(self) -> None:
        joined = "\n".join(path.read_text(encoding="utf-8") for path in sorted(SCRIPTS.glob("*.py")))
        for forbidden in ("spawn_agent", "collaboration.", "rexecplan(", "rexecbatch("):
            self.assertNotIn(forbidden, joined)
        self.assertNotRegex(joined, r"subprocess\.(?:run|Popen)\([^\n]+\br(?:plan|exec|verify)\b")

    def test_normal_hooks_do_not_launch_rbench(self) -> None:
        hook_paths = [ROOT / ".pre-commit-config.yaml", *(ROOT / ".github").rglob("*.yml"), *(ROOT / ".github").rglob("*.yaml")]
        launch = re.compile(r"\brbench\s+(?:simple|hard|extra-hard|all|compare|tune)\b|controller\.py\s+(?:start|compare|tune)")
        for path in hook_paths:
            if path.is_file():
                self.assertIsNone(launch.search(path.read_text(encoding="utf-8")), str(path))

    def test_candidate_authority_cannot_overlap_controller(self) -> None:
        suite = json.loads((BENCH / "suite.json").read_text(encoding="utf-8"))
        for allowed in suite["candidate_allowlist"]:
            for forbidden in suite["candidate_forbidden"]:
                self.assertFalse(allowed == forbidden or allowed.startswith(forbidden + "/") or forbidden.startswith(allowed + "/"))

    def test_public_seed_trees_contain_no_evaluator_authority(self) -> None:
        for seed in sorted((BENCH / "cases").glob("*/seed")):
            names = {path.name.lower() for path in seed.rglob("*")}
            self.assertNotIn("reference", names)
            self.assertNotIn("rubric.json", names)
            self.assertNotIn("oracle.py", names)

    def test_extra_hard_public_csv_contract_preserves_literal_lf(self) -> None:
        prompt = (BENCH / "cases/extra-hard/prompt.md").read_text(encoding="utf-8")
        seed_test = (BENCH / "cases/extra-hard/seed/csv_exporter/tests/test_csv_exporter.py").read_text(
            encoding="utf-8"
        )

        self.assertIn(r"LF (`\n`) line endings", prompt)
        self.assertIn("CRLF\nand bare CR inside string field values to LF", prompt)
        self.assertIn("test_normalizes_record_and_embedded_newlines_to_lf", seed_test)

    def test_contract_coverage_fails_closed_for_missing_and_dangling_mappings(self) -> None:
        scratch = ROOT / ".runtime/tmp" / f"coverage-{uuid.uuid4().hex}"
        seed = scratch / "cases/fixture/seed/tests"
        seed.mkdir(parents=True)
        (scratch / "cases/fixture/prompt.md").write_text("public requirement\n", encoding="utf-8")
        (seed / "test_public.py").write_text("def test_public_behavior():\n    pass\n", encoding="utf-8")
        (scratch / "cases/fixture/oracle.py").write_text(
            "RBENCH_BEHAVIORS = ('public-behavior', 'oracle-only')\n", encoding="utf-8"
        )
        coverage = {
            "kind": "rbench_contract_coverage",
            "case_id": "fixture-case",
            "behaviors": [{
                "behavior_id": "public-behavior",
                "public_prompt_anchor": "missing anchor",
                "public_test": {"path": "cases/fixture/seed/tests/test_public.py", "test_id": "test_public_behavior"},
                "rubric_criterion_id": "criterion",
                "judge_criterion_id": "judge-public",
                "judge_check": {"check_id": "check-public", "procedure": "Run the public test.", "expected_observation": "The behavior passes."},
            }],
        }
        (scratch / "cases/fixture/contract-coverage.json").write_text(json.dumps(coverage), encoding="utf-8")
        case = {
            "case_id": "fixture-case",
            "coverage": {"path": "cases/fixture/contract-coverage.json"},
            "oracle": {"path": "cases/fixture/oracle.py"},
            "prompt": {"path": "cases/fixture/prompt.md"},
            "seed": {"path": "cases/fixture/seed"},
        }
        rubric = {"criteria": [{"criterion_id": "criterion"}]}
        try:
            original = suite_validator.BENCH_ROOT
            suite_validator.BENCH_ROOT = scratch
            errors = suite_validator._validate_contract_coverage(
                scratch / "cases/fixture/case.json", case, rubric
            )
            self.assertTrue(any("oracle behavior IDs and coverage map differ" in item for item in errors))
            self.assertTrue(any("public prompt anchor is missing" in item for item in errors))
        finally:
            suite_validator.BENCH_ROOT = original
            remove_test_path(scratch)


if __name__ == "__main__":
    unittest.main()
