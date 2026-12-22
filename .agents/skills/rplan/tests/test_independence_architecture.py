from __future__ import annotations

import copy
import importlib.util
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
GATE_PATH = REPO_ROOT / ".agents/skills/rplan/scripts/independence_gate.py"
spec = importlib.util.spec_from_file_location("independence_gate", GATE_PATH)
assert spec and spec.loader
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


ALPHA_EVIDENCE = ".agents/skills/rexecbatch/tests/fixtures/_plans/alpha-plan.md"
BETA_EVIDENCE = ".agents/skills/rexecbatch/tests/fixtures/_plans/beta-plan.md"


def proof(ref: str = ALPHA_EVIDENCE) -> dict[str, object]:
    return {"status": "proven", "evidence_refs": [ref]}


def valid_assessment() -> dict[str, object]:
    whole = {
        field: proof()
        for field in (
            "order_independence",
            "stable_preexisting_interfaces",
            "no_cross_child_inputs",
            "no_unresolved_shared_invariants",
            "independently_meaningful_acceptance",
            "failure_isolation",
            "disjoint_semantic_ownership",
            "deterministic_semantics_free_integration",
            "material_parallel_benefit",
        )
    }
    return {
        "kind": "independence_assessment",
        "batch_id": "valid-batch",
        "repository_evidence": [ALPHA_EVIDENCE, BETA_EVIDENCE],
        "safe_max_concurrency": 2,
        "children": [
            {
                "plan_id": "alpha",
                "semantic_write_scopes": ["src/alpha"],
                "artifact_outputs": ["artifacts/alpha.json"],
                "mutable_resources": ["resource-alpha"],
                "verification_scope": "Alpha fixture verification.",
                "acceptance_refs": ["criterion-alpha"],
                "verification_refs": ["test-alpha"],
                "failure_boundary": "Alpha may fail without changing beta.",
                "evidence_refs": [ALPHA_EVIDENCE],
            },
            {
                "plan_id": "beta",
                "semantic_write_scopes": ["src/beta"],
                "artifact_outputs": ["artifacts/beta.json"],
                "mutable_resources": ["resource-beta"],
                "verification_scope": "Beta fixture verification.",
                "acceptance_refs": ["criterion-beta"],
                "verification_refs": ["test-beta"],
                "failure_boundary": "Beta may fail without changing alpha.",
                "evidence_refs": [BETA_EVIDENCE],
            },
        ],
        "pairwise": [
            {
                "left": "alpha",
                "right": "beta",
                "order_independent": True,
                "stable_interfaces": True,
                "no_cross_child_inputs": True,
                "no_unresolved_shared_invariants": True,
                "independently_meaningful_acceptance": True,
                "failure_isolation": True,
                "disjoint_ownership": True,
                "deterministic_integration": True,
                "material_parallel_benefit": True,
                "evidence_refs": [ALPHA_EVIDENCE, BETA_EVIDENCE],
            }
        ],
        "whole_set": whole,
    }


class IndependencePlanningTests(unittest.TestCase):
    def test_ownership_is_compared_by_repository_path_components(self) -> None:
        assessment = valid_assessment()
        for path in ("./src/alpha", r"src\.\alpha\new", "src//alpha/x", ".", "../src", "C:/src", "/abs"):
            with self.subTest(path=path):
                assessment["children"][1]["semantic_write_scopes"] = [path]
                self.assertEqual("not_independent", gate.decide_mode(assessment)[0])
        assessment["children"][1]["semantic_write_scopes"] = ["./src/alpha2/new"]
        self.assertEqual("independent_batch", gate.decide_mode(assessment)[0])

    def test_complicated_coupled_task_rejects_batch(self) -> None:
        assessment = valid_assessment()
        assessment["children"][1]["semantic_write_scopes"] = ["src/alpha/shared"]
        mode, reasons = gate.decide_mode(
            assessment,
            complexity="extra hard",
            file_count=120,
            compaction_risk="high",
        )
        self.assertEqual("not_independent", mode)
        self.assertTrue(any("overlap" in reason for reason in reasons))

    def test_complexity_file_count_and_compaction_cannot_trigger_batch(self) -> None:
        mode, reasons = gate.decide_mode(
            None,
            complexity="extra hard",
            file_count=1000,
            compaction_risk="extreme",
        )
        self.assertEqual("not_independent", mode)
        self.assertIn("independence evidence is absent", reasons[0])

    def test_incomplete_or_unknown_independence_rejects_batch(self) -> None:
        assessment = valid_assessment()
        assessment["whole_set"]["failure_isolation"] = {
            "status": "unknown",
            "evidence_refs": [ALPHA_EVIDENCE],
        }
        mode, reasons = gate.decide_mode(assessment)
        self.assertEqual("not_independent", mode)
        self.assertTrue(reasons)

    def test_valid_independent_set_selects_batch(self) -> None:
        mode, reasons = gate.decide_mode(valid_assessment())
        self.assertEqual("independent_batch", mode)
        self.assertEqual([], reasons)

    def test_whole_set_shared_invariant_vetoes_disjoint_pairs(self) -> None:
        assessment = valid_assessment()
        assessment["whole_set"]["no_unresolved_shared_invariants"] = {
            "status": "unknown",
            "evidence_refs": [ALPHA_EVIDENCE],
        }
        mode, reasons = gate.decide_mode(assessment)
        self.assertEqual("not_independent", mode)
        self.assertTrue(any("proven" in reason for reason in reasons))

    def test_pairwise_shared_invariant_vetoes_batch(self) -> None:
        assessment = valid_assessment()
        assessment["pairwise"][0]["no_unresolved_shared_invariants"] = False
        mode, reasons = gate.decide_mode(assessment)
        self.assertEqual("not_independent", mode)
        self.assertTrue(any("True was expected" in reason for reason in reasons))

    def test_cross_field_semantic_ownership_overlap_vetoes_batch(self) -> None:
        assessment = valid_assessment()
        assessment["children"][1]["artifact_outputs"] = ["src/alpha/generated.json"]
        mode, reasons = gate.decide_mode(assessment)
        self.assertEqual("not_independent", mode)
        self.assertTrue(any("semantic ownership" in reason for reason in reasons))

    def test_single_override_prohibits_decomposition(self) -> None:
        mode, reasons = gate.decide_mode(valid_assessment(), force_single=True)
        self.assertEqual("single", mode)
        self.assertIn("explicitly required", reasons[0])

    def test_assessment_copy_does_not_mutate_on_validation(self) -> None:
        assessment = valid_assessment()
        before = copy.deepcopy(assessment)
        self.assertEqual([], gate.validate_assessment(assessment))
        self.assertEqual(before, assessment)


if __name__ == "__main__":
    unittest.main()
