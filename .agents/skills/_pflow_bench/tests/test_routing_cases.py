from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
BENCH = Path(__file__).resolve().parents[1]
ROUTER = ROOT / ".agents/skills/pplan/scripts/routing_validator.py"
spec = importlib.util.spec_from_file_location("pbench_route_validator", ROUTER)
assert spec and spec.loader
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


class FixedRoutingCaseTests(unittest.TestCase):
    def test_fixed_cases_select_expected_semantic_routes(self) -> None:
        expected = {"hard": "single", "extra-hard": "independent_batch"}
        for level, route in expected.items():
            assessment = json.loads((BENCH / f"cases/{level}/routing-assessment.json").read_text(encoding="utf-8"))
            actual, reasons = router.decide_route(assessment)
            self.assertEqual(route, actual, reasons)

    def test_hard_case_is_cohesive_due_to_context_continuity_risk(self) -> None:
        assessment = json.loads((BENCH / "cases/hard/routing-assessment.json").read_text(encoding="utf-8"))
        self.assertEqual("high", assessment["context_continuity"]["risk"])
        self.assertEqual("single", assessment["base_route"])
        self.assertEqual("none", assessment["recommendation"]["decomposition"])
        self.assertFalse(assessment["batch_plausibility"]["no_visible_correctness_coupling"])

    def test_extra_hard_has_complete_pairwise_and_whole_set_proof(self) -> None:
        gate_path = ROOT / ".agents/skills/pplan/scripts/independence_gate.py"
        gate_spec = importlib.util.spec_from_file_location("pbench_independence_gate", gate_path)
        assert gate_spec and gate_spec.loader
        gate = importlib.util.module_from_spec(gate_spec)
        gate_spec.loader.exec_module(gate)
        assessment = gate.read_document(BENCH / "cases/extra-hard/independence-assessment.yml")
        self.assertEqual([], gate.validate_assessment(assessment))
        self.assertEqual(3, len(assessment["pairwise"]))
        self.assertEqual(9, len(assessment["whole_set"]))

    def test_simple_case_is_fixed_direct_without_pplan_fixture(self) -> None:
        case = json.loads((BENCH / "cases/simple/case.json").read_text(encoding="utf-8"))
        self.assertEqual("direct", case["expected_route"])
        self.assertNotIn("routing_fixture", case)
        self.assertFalse((BENCH / "cases/simple/routing-assessment.json").exists())
        self.assertEqual(
            "immediately_before_direct_execution_dispatch",
            case["timing_boundaries"]["start"],
        )

    def test_complexity_changes_effort_but_not_hard_route(self) -> None:
        assessment = json.loads((BENCH / "cases/hard/routing-assessment.json").read_text(encoding="utf-8"))
        assessment["recommendation"]["task_complexity"] = "hard"
        assessment["recommendation"]["reasoning_effort"] = "high"
        route, _ = router.decide_route(assessment)
        self.assertEqual("single", route)

    def test_case_recommendations_cover_supported_effort_tiers(self) -> None:
        expected = {
            "hard": ("hard", "high", "high"),
            "extra-hard": ("extra hard", "xhigh", "high"),
        }
        for level, values in expected.items():
            assessment = json.loads((BENCH / f"cases/{level}/routing-assessment.json").read_text(encoding="utf-8"))
            recommendation = assessment["recommendation"]
            self.assertEqual(values, (
                recommendation["task_complexity"],
                recommendation["reasoning_effort"],
                recommendation["context_continuity_risk"],
            ))
            self.assertEqual("gpt-5.6-sol", recommendation["model"])

    def test_direct_execution_modes_preserve_authority_boundaries(self) -> None:
        skill = (ROOT / ".agents/skills/pexec/SKILL.md").read_text(encoding="utf-8")
        evidence = (ROOT / ".agents/skills/pexec/evidence_reporting_details.md").read_text(encoding="utf-8")
        loop = (ROOT / ".agents/skills/pexec/execution_loop_details.md").read_text(encoding="utf-8")
        self.assertIn("Plain\n`pexec` never launches a judge", skill)
        self.assertIn("permits exactly one fresh\nterminal `pverify` audit", skill)
        self.assertIn("distinct generic worker with zero history", loop)
        self.assertIn("Genuine uncertainty selects `run`", loop)
        self.assertIn("must not claim or\nimply semantic acceptance", loop)
        self.assertIn("never represent them as a semantic verdict", evidence)
        self.assertIn("does not become `pexec`-authored acceptance", evidence)


if __name__ == "__main__":
    unittest.main()
