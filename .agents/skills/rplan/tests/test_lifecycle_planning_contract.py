from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
import uuid
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
VALIDATOR = REPO_ROOT / ".agents" / "skills" / "rplan" / "scripts" / "validate_plan_shape.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "lifecycle"
PHASE_GATES = REPO_ROOT / ".agents" / "skills" / "rplan" / "phase_gates.json"
REXECPLAN = REPO_ROOT / ".agents" / "skills" / "rexecplan"
TEST_ROOT = REPO_ROOT / ".runtime/tmp/rplan-criteria-ledger-tests"


class TestLifecyclePlanningContract(unittest.TestCase):
    def run_validator(
        self,
        fixture_name: str,
        *,
        lifecycle: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(VALIDATOR), str(FIXTURES / fixture_name)]
        if lifecycle:
            command.append("--check-lifecycle-proof")
        return subprocess.run(
            command,
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_lifecycle_single_plan_requires_direct_positive_and_negative_proof(self) -> None:
        result = self.run_validator("lifecycle-single-valid.md")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("lifecycle proof=validated", result.stdout)

    def test_isolated_replacement_and_symbol_scan_do_not_prove_cutover(self) -> None:
        result = self.run_validator("lifecycle-single-isolated-only.md")

        self.assertEqual(result.returncode, 1)
        self.assertIn("positive reachability check must start", result.stderr)
        self.assertIn("negative removal check must cover behavioral reachability", result.stderr)
        self.assertIn("cannot be the sole negative", result.stderr)

    def test_additive_plan_remains_lightweight(self) -> None:
        result = self.run_validator("additive-single.md")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("lifecycle proof=not triggered", result.stdout)

    def test_checks_must_correlate_to_named_new_and_former_targets(self) -> None:
        result = self.run_validator("lifecycle-single-unnamed-targets.md")

        self.assertEqual(result.returncode, 1)
        self.assertIn("must identify the intended replacement target", result.stderr)
        self.assertIn("must identify the former or forbidden residual", result.stderr)

    def test_default_mode_skips_optional_lifecycle_validation(self) -> None:
        result = self.run_validator(
            "lifecycle-single-isolated-only.md",
            lifecycle=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("lifecycle proof=not checked", result.stdout)

    def test_phase_gates_block_criteria_and_artifact_boundaries(self) -> None:
        manifest = json.loads(PHASE_GATES.read_text(encoding="utf-8"))
        check_ids = {
            check["id"]
            for gate in manifest["phase_gates"]
            for check in gate["checks"]
        }

        self.assertIn("rplan-direct-repository-evidence-inspected", check_ids)
        self.assertIn("rplan-independence-gate-complete", check_ids)
        self.assertIn("rplan-cohesive-plan-shape-valid", check_ids)
        self.assertIn("rplan-batch-shape-valid", check_ids)
        self.assertIn("rplan-assignment-ids-derived", check_ids)

    def test_assignment_projection_is_derived_from_the_validated_ledger(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(VALIDATOR),
                str(FIXTURES / "lifecycle-single-valid.md"),
                "--check-lifecycle-proof",
                "--emit-assignment-projection",
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, result.returncode, result.stderr)
        projection = json.loads(result.stdout)
        self.assertEqual(
            ["criterion-new-route", "criterion-old-route-absent"],
            [item["id"] for item in projection["acceptance_criteria"]],
        )
        self.assertEqual(
            ["check-new-route", "check-old-route-absent"],
            [item["id"] for item in projection["required_checks"]],
        )
        self.assertEqual([], projection["run_scoped_check_ids"])
        self.assertEqual("regression", projection["acceptance_criteria"][0]["verification_horizon"])
        self.assertEqual("candidate", projection["required_checks"][0]["stage"])
        self.assertEqual("retained", projection["required_checks"][0]["lifecycle"])
        self.assertRegex(projection["criteria_ledger_sha256"], r"^[0-9a-f]{64}$")

    def test_plan_validation_stays_at_the_rplan_creation_boundary(self) -> None:
        for name in ("SKILL.md", "source_resolution_details.md"):
            with self.subTest(path=name):
                text = (REXECPLAN / name).read_text(encoding="utf-8")
                self.assertNotIn("rplan/scripts/validate_plan_shape.py", text)

        self.assertFalse((REXECPLAN / "phase_gates.json").exists())
        execution_contract = (REXECPLAN / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("validate_plan_shape.py", execution_contract)

    def test_one_run_scoped_check_may_prove_multiple_task_only_criteria(self) -> None:
        source = (FIXTURES / "additive-single.md").read_text(encoding="utf-8")
        match = re.search(r"```json\n(?P<body>\{.*?\})\n```", source, re.DOTALL)
        self.assertIsNotNone(match)
        ledger = json.loads(match.group("body"))
        ledger["criteria"][0]["verification_horizon"] = "task_only"
        second = dict(ledger["criteria"][0])
        second["criterion_id"] = "criterion-telemetry-materialized"
        second["source"] = "Task Prompt materialization"
        second["condition"] = "The task-only telemetry artifact is materialized."
        ledger["criteria"].append(second)
        ledger["checks"][0]["lifecycle"] = "run_scoped"
        replacement = "```json\n" + json.dumps(ledger, indent=2) + "\n```"
        body = source[: match.start()] + replacement + source[match.end() :]
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        path = TEST_ROOT / f"{uuid.uuid4().hex}.md"
        try:
            path.write_text(body, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(VALIDATOR), str(path), "--emit-assignment-projection"],
                cwd=REPO_ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            projection = json.loads(result.stdout)
            self.assertEqual(["check-telemetry-label"], projection["run_scoped_check_ids"])
            self.assertEqual(2, len(projection["acceptance_criteria"]))
        finally:
            path.unlink(missing_ok=True)

    def test_missing_or_semantically_incomplete_ledger_is_rejected(self) -> None:
        source = (FIXTURES / "additive-single.md").read_text(encoding="utf-8")
        without_ledger = re.sub(
            r"\n## Criteria Ledger\n.*?(?=\n## Execution Steps)",
            "",
            source,
            flags=re.DOTALL,
        )
        supporting_only = source.replace(
            '"evidence_class": "direct"',
            '"evidence_class": "supporting"',
        )
        unknown_check = source.replace(
            '"check_ids": ["check-telemetry-label"]',
            '"check_ids": ["check-missing"]',
        )
        run_scoped_only_regression = source.replace(
            '"lifecycle": "retained"',
            '"lifecycle": "run_scoped"',
        )
        inspection_with_retained_asset = source.replace(
            '"kind": "command"',
            '"kind": "inspection"',
        )
        ci_only_direct = source.replace(
            '"stage": "candidate"',
            '"stage": "ci"',
        )
        old_format = source.replace(
            '      "verification_horizon": "regression",\n',
            "",
        ).replace(
            '      "stage": "candidate",\n',
            "",
        ).replace(
            '      "lifecycle": "retained",\n',
            "",
        )

        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        cases = (
            (without_ledger, "missing '## Criteria Ledger'"),
            (supporting_only, "requires at least one direct check"),
            (unknown_check, "references unknown checks"),
            (run_scoped_only_regression, "survives run-scoped cleanup"),
            (inspection_with_retained_asset, "'none' was expected"),
            (ci_only_direct, "requires direct evidence before the deferred CI gate"),
            (old_format, "'stage' is a required property"),
        )
        for body, expected in cases:
            with self.subTest(expected=expected):
                path = TEST_ROOT / f"{uuid.uuid4().hex}.md"
                try:
                    path.write_text(body, encoding="utf-8")
                    result = subprocess.run(
                        [sys.executable, str(VALIDATOR), str(path)],
                        cwd=REPO_ROOT,
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(1, result.returncode)
                    self.assertIn(expected, result.stderr)
                finally:
                    path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
