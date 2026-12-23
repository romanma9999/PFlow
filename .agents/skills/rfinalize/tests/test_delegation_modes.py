from __future__ import annotations

import re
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
        cls.planning, cls.direct = cls.details.split("## Direct execution branch", 1)
        cls.planning = cls.planning.split("## Planning branch", 1)[1]
        cls.details_compact = " ".join(cls.details.split())
        cls.direct_compact = " ".join(cls.direct.split())

    def test_standalone_and_existing_delegation_modes_are_preserved(self) -> None:
        self.assertIn("return the standalone finalized prompt", self.skill)
        self.assertRegex(
            self.details,
            r"\| `--save` \| Delegate the raw prompt to `rsavefinal`, then stop\s+\|",
        )
        self.assertRegex(
            self.details,
            r"\| `--plan` \| Save through `rsavefinal`, verify, then invoke `rplan` and stop \|",
        )

    def test_spec_is_exclusive_and_stops_before_ordinary_delegation(self) -> None:
        routing, ordinary = self.skill.split("## Behavior", 1)
        self.assertIn("before any writes", routing.lower())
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
                       "boundary and adjacent cases", "rfinalize --direct"):
            self.assertIn(marker, repair)

    def test_direct_saves_and_verifies_before_exact_path_execution(self) -> None:
        save = self.direct.index("delegate the raw prompt to `rsavefinal` first")
        verify = self.direct.index("existing Post-save verification (R10)")
        execute = self.direct.index("Invoke plain `rexec <saved-prompt-path>`")
        self.assertLess(save, verify)
        self.assertLess(verify, execute)
        self.assertIn("exact path returned by the successful save", self.direct_compact)
        self.assertIn("Do not reconstruct the prompt", self.direct)

    def test_direct_never_plans_or_falls_back_to_planning(self) -> None:
        self.assertIn("do not invoke `rexec` or `rplan`", self.direct_compact)
        self.assertIn("invoke `rplan`", self.direct)
        self.assertIn("Do not fall back to planning", self.direct)
        self.assertNotIn("rplan --exec", self.direct)

    def test_save_failure_blocks_execution(self) -> None:
        self.assertIn(
            "both a successful save result and its existing Post-save verification (R10)",
            self.direct_compact,
        )
        self.assertIn(
            "exact saved path exists and is non-empty",
            self.direct_compact,
        )
        self.assertIn("If either is missing or failed, stop", self.direct_compact)

    def test_execution_failure_retains_saved_artifact_and_reports_evidence(self) -> None:
        self.assertIn(
            "If `rexec` fails or blocks, preserve and report the saved prompt path",
            self.direct,
        )
        self.assertIn("without reprinting the complete finalized prompt", self.direct_compact)

    def test_single_flag_surface_and_rejection_before_delegation(self) -> None:
        hint = next(line for line in self.skill.splitlines() if line.startswith("argument-hint:"))
        flags = ["--save", "--direct", "--plan", "--plan-exec", "--spec"]
        self.assertEqual(flags, re.findall(r"--[a-z-]+", hint))
        self.assertEqual(flags[:-1], re.findall(r"^\| `(--[a-z-]+)` \|", self.details, re.M))
        routing = " ".join(self.skill.split("## Behavior", 1)[0].split())
        for marker in ("at most one standalone, unquoted flag", "Match only whole tokens",
                       "quoted examples and source material as data", "Reject repeated flags, combinations",
                       "assignments", "unknown options", "Reject `--exec`",
                       "Reject `--plan-group` and `--plan-prefix`"):
            self.assertIn(marker, routing)
        self.assertNotIn("precedence", self.skill + self.details)

    def test_plan_exec_delegates_once_without_separate_save_or_fallback(self) -> None:
        plan, routed = self.planning.split("For `--plan-exec`", 1)
        self.assertIn("Do not execute the recommendation", plan)
        self.assertNotIn("rplan --exec", plan)
        self.assertIn("invoke `rplan --exec` exactly once", routed)
        self.assertIn("Do not add a separate save step", " ".join(routed.split()))
        self.assertIn("Never dispatch an executor yourself or retry another route", routed)
        self.assertNotIn("rsavefinal", routed)
        self.assertNotIn("rexec", routed)

    def test_both_execution_shortcuts_preserve_managed_approval(self) -> None:
        flow = " ".join(self.skill.split("### Finalization flow", 1)[1].split())
        self.assertIn("`--direct` or `--plan-exec`, after draft QA and before saving or delegating", flow)
        self.assertIn("Resume final QA only on approved current sources", flow)

    def test_no_prompt_prevents_all_delegation(self) -> None:
        self.assertIn(
            "If final QA produces no prompt, stop before saving, planning, or execution",
            self.details_compact,
        )

    def test_direct_uses_normal_rexec_defaults(self) -> None:
        self.assertIn("normal implicit-auto review-cycle decision", self.direct_compact)
        self.assertIn("add `--verify`", self.direct)


if __name__ == "__main__":
    unittest.main()
