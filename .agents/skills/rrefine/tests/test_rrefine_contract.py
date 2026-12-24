from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
SKILLS = ROOT / ".agents/skills"
SHARED = SKILLS / "_rflow_shared"


class RrefineContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill = (SKILLS / "rrefine/SKILL.md").read_text(encoding="utf-8")
        cls.auto = (SKILLS / "rrefine/auto_mode_details.md").read_text(encoding="utf-8")
        cls.auto_contract = (SHARED / "auto_application_contract.md").read_text(encoding="utf-8")

    def test_routing_and_flag_placement_are_explicit(self) -> None:
        self.assertIn("first routed command token is `rrefine`", self.skill)
        self.assertIn("explicit command token is\nthe only activation surface", self.skill)
        self.assertIn("`--auto` in any position after the command token", self.skill)
        self.assertIn("remove it before interpreting\nthe remaining focus", self.skill)
        self.assertNotIn("$" + "rrefine", self.skill)

    def test_candidate_resolution_covers_all_sources_and_missing_state(self) -> None:
        for marker in (
            "Prompt or task-definition text supplied directly",
            "whether\n   pre-finalization or finalized",
            "A clearly identified saved finalized prompt",
            "latest complete snapshot and\napply the current request as a delta",
            "An evaluative output never replaces that\nsnapshot",
            "If no understandable candidate exists, do not fabricate one",
            "recommend `rcreate`, `rclarify`, or `rfinalize`",
        ):
            self.assertIn(marker, self.skill)

    def test_rubric_depth_and_readiness_lenses_are_retained(self) -> None:
        for marker in (
            "4–6 criteria",
            "`Strong`, `Adequate`,\nor `Weak`",
            "1–3 most consequential gaps",
            "targeted recommendations matched to them",
            "measurable completion",
            "verification specificity",
            "expected evidence",
            "artifact or specification obligations",
            "external\ndependencies",
            "scope and dependency clarity",
            "planning-handoff constraints",
        ):
            self.assertIn(marker, self.skill)

    def test_refinement_depth_generic_input_and_no_op_are_retained(self) -> None:
        for marker in (
            "high-value prompt refinements",
            "Separate optional refinements from\ntrue readiness gaps",
            "objective, constraints, scope,\npriorities, assumptions, dependencies, acceptance criteria, artifact\nobligations, expected evidence, and verification obligations",
            "Distinguish\ntask-definition changes from prompt-only refinements",
            "For directly supplied prompt text without visible workflow history",
            "already clear and\nexecution-ready",
            "write `None` for material\nimprovements or gaps",
        ):
            self.assertIn(marker, self.skill)

    def test_plain_mode_is_interactive_non_applying_and_complete(self) -> None:
        self.assertIn("Plain `rrefine` is suggestion-only", self.skill)
        self.assertIn("Do not apply a recommendation", self.skill)
        self.assertIn("concrete `(A)`, `(B)`, and `(C)` options", self.skill)
        self.assertIn("one\nrecommended option and a short reason", self.skill)
        self.assertIn("`rclarify` shorthand", self.skill)
        for heading in (
            "### Rubric",
            "### Assessment",
            "### Top gaps",
            "### Recommendations",
            "### High-value improvements",
            "### Readiness gaps",
            "### Missing information",
            "### Recommended next step",
        ):
            self.assertIn(heading, self.skill)

    def test_auto_mode_applies_only_eligible_changes_and_preserves_no_op(self) -> None:
        self.assertIn("load `auto_mode_details.md` only when effective auto is true", self.skill)
        self.assertIn("exactly one complete integrated analysis of the pre-change candidate", self.auto)
        self.assertIn("eligible recommendations, defaults, and recommended choices", self.auto)
        self.assertIn("`_rflow_shared/auto_application_contract.md`", self.auto)
        self.assertIn("Do not recursively reassess", self.auto)
        self.assertIn("Keep user-dependent, goal-shaping, unsafe, or otherwise ineligible choices\nunresolved", self.auto)
        self.assertIn("full numbered ABC options", self.auto)
        self.assertIn("### Auto-applied changes", self.auto)
        self.assertIn("### Unresolved blockers and choices", self.auto)
        self.assertIn("no eligible\nmaterial refinement exists", self.auto)
        self.assertIn("only when it is routine or safely inferable", self.auto_contract)
        self.assertIn("without changing the user's goal,\nexplicit constraints", self.auto_contract)
        self.assertIn("Make every material auto-applied decision visible", self.auto_contract)

    def test_required_and_forbidden_artifacts_have_final_workspace_state(self) -> None:
        for path in (
            SKILLS / "rrefine/SKILL.md",
            SKILLS / "rrefine/auto_mode_details.md",
        ):
            self.assertTrue(path.is_file(), path.as_posix())
            self.assertGreater(path.stat().st_size, 0, path.as_posix())

        for legacy in ("p" + "rubric", "p" + "improve"):
            self.assertFalse((SKILLS / legacy).exists())

    def test_handoffs_and_discovery_use_one_current_owner(self) -> None:
        for path in (
            SHARED / "prompt_definition_core.md",
            SHARED / "role_ownership_contract.md",
            SHARED / "task_definition_handoff_contract.md",
            SKILLS / "rclarify/SKILL.md",
            SKILLS / "rfinalize/SKILL.md",
        ):
            self.assertIn("rrefine", path.read_text(encoding="utf-8"), path.as_posix())

        manifest = json.loads((ROOT / ".agents/skill_discovery_manifest.json").read_text(encoding="utf-8"))
        names = {item["name"] for item in manifest["skills"]}
        self.assertIn("rrefine", names)
        for legacy in ("p" + "rubric", "p" + "improve"):
            self.assertNotIn(legacy, names)


if __name__ == "__main__":
    unittest.main()
