from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SKILLS = REPO_ROOT / ".agents" / "skills"
VALIDATOR = SKILLS / "_pflow_shared" / "scripts" / "validate_phase_gates.py"
FIXTURES = SKILLS / "_pflow_shared" / "tests" / "fixtures" / "phase-gates"


def run_validator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class PhaseGateSelectionTests(unittest.TestCase):
    def test_existing_validation_output_is_unchanged(self) -> None:
        manifest = ".agents/skills/_pflow_shared/tests/fixtures/phase-gates/valid-minimal.json"
        result = run_validator(manifest)

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(
            f"OK: {manifest} (1 gates, 1 checks)",
            result.stdout.strip(),
        )

    def test_selection_emits_only_matching_gates_and_exact_manifest_hash(self) -> None:
        manifest = ".agents/skills/pplan/phase_gates.json"
        manifest_path = REPO_ROOT / manifest
        result = run_validator(
            "--select",
            "--phase",
            "mode-selection",
            "--lifecycle",
            "entry",
            manifest,
        )

        self.assertEqual(0, result.returncode, result.stderr)
        projection = json.loads(result.stdout)
        selected_gates = projection["selected_gates"]

        self.assertEqual("phase_gate_selection", projection["kind"])
        self.assertEqual(manifest, projection["manifest"])
        self.assertEqual("pplan", projection["skill"])
        self.assertEqual(
            hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            projection["manifest_sha256"],
        )
        self.assertEqual(
            {"phase": "mode-selection", "lifecycle": "entry"},
            projection["selection"],
        )
        self.assertEqual(3, projection["selected_gate_count"])
        self.assertEqual(5, projection["selected_check_count"])
        self.assertEqual(
            {
                "pplan-context-route-selection",
                "pplan-batch-plausibility",
                "pplan-batch-mode-selection",
            },
            {gate["id"] for gate in selected_gates},
        )
        self.assertTrue(
            all(
                gate["phase"] == "mode-selection"
                and gate["lifecycle"] == "entry"
                for gate in selected_gates
            )
        )
        self.assertNotIn("semantics", projection)
        self.assertNotIn("pplan-artifact-handoff", result.stdout)
        self.assertLess(len(result.stdout.encode("utf-8")), manifest_path.stat().st_size)

    def test_selection_validates_complete_manifest_before_projection(self) -> None:
        manifest = FIXTURES / "invalid-placeholder.json"
        result = run_validator(
            "--select",
            "--phase",
            "fixture",
            "--lifecycle",
            "entry",
            str(manifest.relative_to(REPO_ROOT)),
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("vague placeholder wording", result.stderr)
        self.assertEqual("", result.stdout)

    def test_selection_fails_closed_when_no_gate_matches(self) -> None:
        manifest = ".agents/skills/_pflow_shared/tests/fixtures/phase-gates/valid-minimal.json"
        result = run_validator(
            "--select",
            "--phase",
            "missing-phase",
            "--lifecycle",
            "entry",
            manifest,
        )

        self.assertEqual(1, result.returncode)
        self.assertIn("selection matched no gates", result.stderr)
        self.assertEqual("", result.stdout)

    def test_selection_requires_one_manifest_phase_and_lifecycle(self) -> None:
        manifest = ".agents/skills/_pflow_shared/tests/fixtures/phase-gates/valid-minimal.json"
        cases = (
            (("--select", "--phase", "fixture", "--lifecycle", "entry"), "exactly one"),
            (("--select", manifest, "--lifecycle", "entry"), "non-empty --phase"),
            (("--select", manifest, "--phase", "fixture"), "requires --lifecycle"),
            ((manifest, "--phase", "fixture"), "valid only with --select"),
        )

        for args, expected in cases:
            with self.subTest(args=args):
                result = run_validator(*args)
                self.assertEqual(2, result.returncode)
                self.assertIn(expected, result.stderr)

    def test_phase_gate_selector_remains_for_planning_only(self) -> None:
        planning = (SKILLS / "pplan/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("phase_gates.json", planning)
        self.assertIn("selector", planning)
        for skill in ("pexec", "pexecplan", "pexecbatch", "pstate", "pverify"):
            text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertNotIn("phase_gates.json", text, skill)
            self.assertFalse((SKILLS / skill / "phase_gates.json").exists(), skill)


if __name__ == "__main__":
    unittest.main()
