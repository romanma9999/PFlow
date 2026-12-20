from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
PFINALIZE = ROOT / ".agents/skills/pfinalize"


class PfinalizeDelegationModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill = (PFINALIZE / "SKILL.md").read_text(encoding="utf-8")
        cls.details = (PFINALIZE / "delegation_mode_details.md").read_text(
            encoding="utf-8"
        )
        cls.exec_branch = cls.details.split("## Direct execution branch", 1)[1]
        cls.details_compact = " ".join(cls.details.split())
        cls.exec_compact = " ".join(cls.exec_branch.split())

    def test_standalone_and_existing_delegation_modes_are_preserved(self) -> None:
        self.assertIn("return the standalone finalized prompt", self.skill)
        self.assertRegex(
            self.details,
            r"\| `--save` \| Delegate the raw prompt to `psavefinal`, then stop\s+\|",
        )
        self.assertRegex(
            self.details,
            r"\| `--plan` \| Delegate to `psavefinal`, then `pplan`\s+\|",
        )

    def test_exec_saves_and_verifies_before_exact_path_execution(self) -> None:
        save = self.exec_branch.index("delegate the raw prompt to `psavefinal` first")
        verify = self.exec_branch.index("existing Post-save verification (R10)")
        execute = self.exec_branch.index("Invoke plain `pexec <saved-prompt-path>`")
        self.assertLess(save, verify)
        self.assertLess(verify, execute)
        self.assertIn("exact path returned by the successful save", self.exec_compact)
        self.assertIn("Do not reconstruct the prompt", self.exec_branch)

    def test_exec_never_plans_or_falls_back_to_planning(self) -> None:
        self.assertIn("do not invoke `pexec` or `pplan`", self.exec_compact)
        self.assertIn("invoke `pplan`", self.exec_branch)
        self.assertIn("Do not fall back to planning", self.exec_branch)
        self.assertNotIn("pplan --exec", self.details)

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
            "If `pexec` fails or blocks, preserve and report the saved prompt path",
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

    def test_exec_uses_normal_pexec_defaults(self) -> None:
        self.assertIn("normal implicit-auto review-cycle decision", self.exec_compact)
        self.assertIn("add `--verify`", self.exec_branch)


if __name__ == "__main__":
    unittest.main()
