from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
SKILLS = ROOT / ".agents/skills"
SHARED = SKILLS / "_rflow_shared"


class FinalizedTaskDefinitionFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contract = (SHARED / "task_definition_handoff_contract.md").read_text(
            encoding="utf-8"
        )
        cls.finalize = (SKILLS / "rfinalize/SKILL.md").read_text(encoding="utf-8")
        cls.finalize_modes = (SKILLS / "rfinalize/delegation_mode_details.md").read_text(
            encoding="utf-8"
        )
        cls.plan = (SKILLS / "rplan/SKILL.md").read_text(encoding="utf-8")
        cls.generation = (SKILLS / "rplan/generation_details.md").read_text(
            encoding="utf-8"
        )
        cls.exec_skill = (SKILLS / "rexec/SKILL.md").read_text(encoding="utf-8")
        cls.exec_source = (SKILLS / "rexec/source_resolution_details.md").read_text(
            encoding="utf-8"
        )

    @staticmethod
    def compact(text: str) -> str:
        return " ".join(text.split())

    def test_project_type_routes_before_execution_and_survives_handoffs(self) -> None:
        create = (SKILLS / "rcreate/SKILL.md").read_text(encoding="utf-8")
        core = (SHARED / "prompt_definition_core.md").read_text(encoding="utf-8")
        init = (SKILLS / "rinitrepo/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`rcreate --constitution` option is retired", create)
        self.assertIn("repeats, assignments or combinations", create)
        self.assertIn("Suggest `rinitproject`", create)
        self.assertIn("exported or restored task-definition snapshot", core)
        self.assertIn("original binding", core)
        self.assertIn("legacy `task_type: constitution`", core)
        for skill in ("rinitproject", "rclarify", "rrefine", "rfinalize"):
            definition = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("task_type: project_definition", definition)
        self.assertLess(self.finalize.index("has `task_type: project_definition`"),
                        self.finalize.index("### Flag routing"))
        self.assertIn("Reject the default executable prompt", self.finalize)
        self.assertIn("Do not author or invoke a native constitution during init", init)
        for skill in ("rplan", "rexec", "rsavefinal", "rexecplan", "rexecbatch", "rplanspecs", "rexecspecs"):
            definition = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("task_type: project_definition", definition)
            self.assertIn("stop before side effects", definition)

    def test_shared_contract_owns_one_normalized_projection(self) -> None:
        self.assertEqual(1, self.contract.count("## Finalized task-definition projection"))
        for heading in (
            "`## Objective`",
            "`## Scope Boundaries`",
            "`## Definition of Done`",
            "`## Verification`",
        ):
            self.assertIn(heading, self.contract)
        self.assertIn("stable criterion IDs", self.contract)
        self.assertIn("Successful `rfinalize` QA is the task-definition trust boundary", self.contract)

    def test_rfinalize_is_the_producer_and_emits_no_parallel_authority(self) -> None:
        self.assertIn("### Authoritative task projection", self.finalize)
        self.assertIn("sole downstream task authority", self.finalize)
        self.assertIn("Avoid a second task summary or alternate criteria list", self.finalize)
        self.assertIn("not a second task-definition authority", self.compact(self.finalize))

    def test_rfinalize_plan_branch_passes_exact_saved_prompt(self) -> None:
        planning = self.finalize_modes.split("## Planning branch", 1)[1].split(
            "## Direct execution branch", 1
        )[0]
        self.assertIn("Post-save verification (R10)", planning)
        self.assertIn("exact saved prompt path", self.compact(planning))
        self.assertIn("sole semantic task input", planning)
        self.assertNotIn("conversation history", planning.split("Do not", 1)[0])

    def test_rplan_requires_rfinalize_and_only_enriches(self) -> None:
        self.assertIn("always\nruns after a successful `rfinalize`", self.plan)
        self.assertIn("never create or\nrepair the task definition locally", self.plan)
        self.assertIn("reuse the finalized objective", self.plan)
        self.assertIn("Copy every finalized criterion ID and condition unchanged", self.plan)
        self.assertIn("exactly once", self.plan)
        self.assertIn("Reuse the finalized criterion IDs and semantic conditions unchanged", self.generation)
        self.assertIn("must not restate the finalized objective", self.generation)

    def test_rexec_trusts_semantics_but_keeps_integrity_checks(self) -> None:
        self.assertIn("Treat the\nfinalized task-definition projection", self.exec_skill)
        self.assertIn("Do not review its readiness", self.exec_skill)
        self.assertIn("not semantic\ntask-definition validation", self.exec_skill)
        self.assertIn("Trust the\nselected source's finalized task-definition semantics unchanged", self.exec_source)
        self.assertIn("validate only its canonical digest", self.exec_source)
        self.assertNotIn("Validate task boundaries before editing", self.exec_skill)
        self.assertNotIn("Fail closed when two candidate task sources conflict", self.exec_source)

    def test_rplan_entry_gate_enforces_reuse_without_redefinition(self) -> None:
        gates = json.loads((SKILLS / "rplan/phase_gates.json").read_text(encoding="utf-8"))
        checks = {
            check["id"]: check
            for gate in gates["phase_gates"]
            for check in gate["checks"]
        }
        check = checks["rplan-finalized-task-projection-present"]
        self.assertIn("sole semantic task input", check["check"])
        self.assertIn("without reconstruction or semantic revalidation", check["check"])
        self.assertIn("request rfinalize", check["on_fail"])


if __name__ == "__main__":
    unittest.main()
