from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
RFINALIZE = ROOT / ".agents/skills/rfinalize"


class RfinalizeDelegationModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill = (RFINALIZE / "SKILL.md").read_text(encoding="utf-8")
        cls.details = (RFINALIZE / "delegation_mode_details.md").read_text(
            encoding="utf-8"
        )
        cls.exec_branch = cls.details.split("## Direct execution branch", 1)[1]
        cls.details_compact = " ".join(cls.details.split())
        cls.exec_compact = " ".join(cls.exec_branch.split())

    def test_standalone_and_existing_delegation_modes_are_preserved(self) -> None:
        self.assertIn("return the standalone finalized prompt", self.skill)
        self.assertRegex(
            self.details,
            r"\| `--save` \| Delegate the raw prompt to `rsavefinal`, then stop\s+\|",
        )
        self.assertRegex(
            self.details,
            r"\| `--plan` \| Delegate to `rsavefinal`, then `rplan`\s+\|",
        )

    def test_spec_is_exclusive_and_stops_before_ordinary_delegation(self) -> None:
        routing, ordinary = self.skill.split("## Behavior", 1)
        self.assertIn("before any writes", routing.lower())
        for option in ("--save", "--plan", "--exec", "--plan-group", "--plan-prefix", "--spec="):
            self.assertIn(option, routing)
        self.assertIn("specification_mode.md", routing)
        self.assertNotIn("specification_mode.md", ordinary)
        mode = " ".join((RFINALIZE / "specification_mode.md").read_text(encoding="utf-8").split())
        for marker in ("Stop for explicit owner approval", "exact complete diff", "On drift",
                       "published, reconciliation blocked", "Never replay", "hold or rejection",
                       "Index synchronization", "audit BASELINE.json", "verify-links", "--approve DIGEST"):
            self.assertIn(marker, mode)
        self.assertIn("no executable Prompt", " ".join(routing.split()))

    def test_repair_boundary_is_shared_by_definition_and_execution(self) -> None:
        skills = RFINALIZE.parent
        for role in ("rcreate", "rfinalize", "rexec"):
            body = (skills / role / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("spec_contract.md", body)
            self.assertIn("defect", body)
        contract = (skills / "_rflow_shared/spec_contract.md").read_text(encoding="utf-8")
        repair = " ".join(contract.split("### Defect repair")[1].split("## Spec Index")[0].split())
        for marker in ("Spec edits required: no", "stop before editing", "initial bytes",
                       "boundary and adjacent cases", "rfinalize --exec"):
            self.assertIn(marker, repair)

    def test_exec_saves_and_verifies_before_exact_path_execution(self) -> None:
        save = self.exec_branch.index("delegate the raw prompt to `rsavefinal` first")
        verify = self.exec_branch.index("existing Post-save verification (R10)")
        execute = self.exec_branch.index("Invoke plain `rexec <saved-prompt-path>`")
        self.assertLess(save, verify)
        self.assertLess(verify, execute)
        self.assertIn("exact path returned by the successful save", self.exec_compact)
        self.assertIn("Do not reconstruct the prompt", self.exec_branch)

    def test_exec_never_plans_or_falls_back_to_planning(self) -> None:
        self.assertIn("do not invoke `rexec` or `rplan`", self.exec_compact)
        self.assertIn("invoke `rplan`", self.exec_branch)
        self.assertIn("Do not fall back to planning", self.exec_branch)
        self.assertNotIn("rplan --exec", self.details)

    def test_save_failure_blocks_execution(self) -> None:
        self.assertIn(
            "both a successful save result and its existing Post-save verification (R10)",
            self.exec_compact,
        )
        self.assertIn(
            "exact saved path exists and is non-empty",
            self.exec_compact,
        )
        self.assertIn("If either is missing or failed, stop", self.exec_compact)

    def test_execution_failure_retains_saved_artifact_and_reports_evidence(self) -> None:
        self.assertIn(
            "If `rexec` fails or blocks, preserve and report the saved prompt path",
            self.exec_branch,
        )
        self.assertIn("without reprinting the complete finalized prompt", self.exec_compact)

    def test_combined_flag_precedence_is_explicit(self) -> None:
        self.assertIn("`--exec` > `--plan` > `--save`", self.details_compact)
        self.assertIn("`--save --plan` is `--plan`", self.details_compact)
        self.assertIn(
            "`--exec --save` and `--exec --plan` are `--exec`",
            self.details_compact,
        )

    def test_planning_only_options_are_rejected_under_exec(self) -> None:
        self.assertIn("Planning-only options", self.details)
        self.assertIn("`--plan-group`", self.details)
        self.assertIn("`--plan-prefix`", self.details)
        self.assertIn("invalid when `--exec` selects the branch", self.details)

    def test_no_prompt_prevents_all_delegation(self) -> None:
        self.assertIn(
            "If final QA produces no prompt, stop before saving, planning, or execution",
            self.details_compact,
        )

    def test_exec_uses_normal_rexec_defaults(self) -> None:
        self.assertIn("normal implicit-auto review-cycle decision", self.exec_compact)
        self.assertIn("add `--verify`", self.exec_branch)


if __name__ == "__main__":
    unittest.main()
