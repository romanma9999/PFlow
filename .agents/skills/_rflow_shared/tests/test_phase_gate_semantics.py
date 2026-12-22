from __future__ import annotations

import json
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SKILLS = REPO_ROOT / ".agents/skills"


class PhaseGateSemanticsTests(unittest.TestCase):
    def test_planning_phase_manifest_remains_valid_and_execution_uses_state_dimensions(self) -> None:
        planning = json.loads((SKILLS / "rplan/phase_gates.json").read_text(encoding="utf-8"))
        self.assertGreater(len(planning["phase_gates"]), 0)
        execution_schema = json.loads(
            (SKILLS / "_rflow_shared/schemas/execution_run.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(["working", "judging", "terminal"], execution_schema["properties"]["phase"]["enum"])
        self.assertEqual(["running", "accepted", "failed", "blocked"], execution_schema["properties"]["outcome"]["enum"])
        self.assertEqual(["pending", "in_progress", "complete", "retained"], execution_schema["properties"]["cleanup"]["enum"])


if __name__ == "__main__":
    unittest.main()
