from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
SKILLS = ROOT / ".agents/skills"
SHARED = SKILLS / "_pflow_shared"


class ProgressiveDisclosureTests(unittest.TestCase):
    def test_prompt_workflow_owners_remain_bounded(self) -> None:
        router = (SHARED / "prompt_workflow_conventions.md").read_text(encoding="utf-8")
        core = (SHARED / "prompt_definition_core.md").read_text(encoding="utf-8")
        ownership = (SHARED / "role_ownership_contract.md").read_text(encoding="utf-8")
        auto = (SHARED / "auto_application_contract.md").read_text(encoding="utf-8")
        self.assertLess(len(router.encode()), 1500)
        self.assertIn("prompt_definition_core.md", router)
        self.assertIn("auto_application_contract.md", router)
        self.assertIn("role_ownership_contract.md", router)
        self.assertIn("## Command Token Invocation", core)
        self.assertIn("## Role boundaries", ownership)
        self.assertIn("# Pflow Auto-Application Contract", auto)

    def test_prompt_handoff_semantics_are_unchanged(self) -> None:
        text = " ".join((SHARED / "prompt_definition_core.md").read_text(encoding="utf-8").split())
        for marker in (
            "### Snapshot and Delta Loading",
            "latest complete successful state-bearing output",
            "Absence from a compact snapshot never means deletion",
            "do not create or persist a new artifact automatically",
        ):
            self.assertIn(marker, text)

    def test_prompt_modes_still_defer_branch_details(self) -> None:
        cases = (
            ("prefine", "auto_mode_details.md", "Perform exactly one complete integrated analysis"),
            ("pfinalize", "delegation_mode_details.md", "| `--save` |"),
        )
        for skill, detail, marker in cases:
            skill_text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
            detail_text = (SKILLS / skill / detail).read_text(encoding="utf-8")
            self.assertIn(detail, skill_text)
            self.assertNotIn(marker, skill_text)
            self.assertIn(marker, detail_text)

    def test_execution_isolation_occurs_at_assignment_boundary(self) -> None:
        isolation = (SHARED / "agent_isolation_contract.md").read_text(encoding="utf-8")
        plan = (SKILLS / "pexecplan/SKILL.md").read_text(encoding="utf-8")
        executor = (SKILLS / "pexecplan/executor_runtime_contract.md").read_text(encoding="utf-8")
        judge = (SKILLS / "pverify/judge_runtime_contract.md").read_text(encoding="utf-8")
        self.assertIn("fork_turns=none", isolation)
        self.assertIn("Create one zero-history", plan)
        self.assertIn("reuse/park", plan)
        self.assertIn("complete run context", executor)
        self.assertIn("complete run context", judge)
        for text in (executor, judge):
            self.assertNotIn("run.json` or immutable orchestration artifacts directly", text)

    def test_execution_surfaces_do_not_use_phase_manifest_as_isolation(self) -> None:
        execution_skills = ("pexec", "pexecplan", "pexecbatch", "pstate", "pverify")
        for skill in execution_skills:
            self.assertFalse((SKILLS / skill / "phase_gates.json").exists(), skill)
            self.assertNotIn("phase_gates.json", (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((SKILLS / "pplan/phase_gates.json").is_file())

    def test_pplan_stages_context_base_route_before_independence_material(self) -> None:
        plan = (SKILLS / "pplan/SKILL.md").read_text(encoding="utf-8")
        self.assertLess(plan.index("direct_route_contract.md"), plan.index("independence_contract.md"))
        self.assertIn("context-selected `base_route`", plan)
        self.assertIn("retained base route", plan)
        self.assertIn("Implementation plans: 0", plan)
        self.assertIn("Recommended execution: pexec <handoff-path>", plan)
        self.assertIn("Recommended model: <resolved planner model>", plan)
        self.assertIn("Context-continuity risk:", plan)

    def test_prompt_workflow_has_no_duplicate_normative_paragraphs(self) -> None:
        paths = (
            SHARED / "prompt_workflow_conventions.md",
            SHARED / "prompt_definition_core.md",
            SHARED / "auto_application_contract.md",
            SHARED / "role_ownership_contract.md",
        )
        owners: dict[str, set[str]] = {}
        for path in paths:
            for paragraph in re.split(r"\n\s*\n", path.read_text(encoding="utf-8")):
                normalized = re.sub(r"\s+", " ", paragraph.strip())
                if len(normalized) >= 80 and not normalized.startswith("|"):
                    owners.setdefault(normalized, set()).add(path.name)
        self.assertEqual({}, {text: paths for text, paths in owners.items() if len(paths) > 1})


if __name__ == "__main__":
    unittest.main()
