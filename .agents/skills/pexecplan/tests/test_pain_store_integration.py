from __future__ import annotations

import copy
import json
import re
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED = REPO_ROOT / ".agents/skills/_pflow_shared"
PEXECPLAN = REPO_ROOT / ".agents/skills/pexecplan"
SHARED_SCRIPTS = SHARED / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    current_invocation_pain_paths,
    invocation_pain_baseline,
    mirror_material_events,
    pain_store_launch_context,
    render_pain_files_created,
    validate_execution_run,
    validate_material_events,
)


def event(path: str) -> dict:
    return {
        "type": "pain_file_created",
        "summary": "Pain file created",
        "refs": [path],
    }


class PainStoreIntegrationTests(unittest.TestCase):
    def running_state(self) -> dict:
        path = SHARED / "tests/fixtures/current-execution/execution_run.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_current_schemas_require_only_path_events(self) -> None:
        worker_schema = json.loads(
            (SHARED / "schemas/worker_result.schema.json").read_text(encoding="utf-8")
        )
        run_schema = json.loads(
            (SHARED / "schemas/execution_run.schema.json").read_text(encoding="utf-8")
        )
        self.assertIn("material_events", worker_schema["required"])
        current_required = run_schema["allOf"][0]["then"]["required"]
        self.assertIn("material_events", current_required)
        self.assertIn("material_events", run_schema["properties"])
        for schema_name in ("judge_assignment.schema.json", "judge_result.schema.json"):
            schema = json.loads((SHARED / "schemas" / schema_name).read_text(encoding="utf-8"))
            self.assertNotIn("material_events", schema.get("properties", {}))
            self.assertNotIn("pain_store_path", schema.get("properties", {}))

    def test_path_only_event_validation_rejects_payloads_and_unsafe_paths(self) -> None:
        valid = event(
            ".agents/skills/_pflow_env/20260808-worker-run-friction-1234abcd.md"
        )
        self.assertEqual([valid], validate_material_events([valid]))
        invalid = (
            {**valid, "status": "solved"},
            {**valid, "refs": ["C:/private/pain.md"]},
            {**valid, "refs": [".agents/skills/_pflow_env/../pain.md"]},
            {**valid, "refs": [".agents/skills/_pflow_env/nested/pain.md"]},
            {**valid, "refs": [valid["refs"][0], ".agents/skills/_pflow_env/two.md"]},
            {**valid, "summary": "Pain: secret payload"},
        )
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ExecutionValidationError):
                validate_material_events([value])

    def test_worker_events_mirror_idempotently_outside_semantic_lifecycle(self) -> None:
        run = self.running_state()
        old = event(
            ".agents/skills/_pflow_env/20260801-worker-old-friction-11111111.md"
        )
        new = event(
            ".agents/skills/_pflow_env/20260808-worker-new-friction-22222222.md"
        )
        run["material_events"] = [old]
        baseline = invocation_pain_baseline(run)
        lifecycle_before = copy.deepcopy(run["lifecycle"]["events"])
        artifacts_before = copy.deepcopy(run["artifact_refs"])
        self.assertEqual([new], mirror_material_events(run, [old, new]))
        self.assertEqual([], mirror_material_events(run, [new]))
        self.assertEqual(lifecycle_before, run["lifecycle"]["events"])
        self.assertEqual(artifacts_before, run["artifact_refs"])
        self.assertEqual(
            [new["refs"][0]],
            current_invocation_pain_paths(
                run["material_events"], baseline_paths=baseline
            ),
        )
        validate_execution_run(run)

    def test_worker_only_launch_context_and_judge_carrier_exclusion(self) -> None:
        store = (
            REPO_ROOT / ".runtime/tmp/pexecplan-pain/.agents/skills/_pflow_env"
        ).resolve()
        self.assertEqual(
            {"PAIN_STORE_PATH": str(store)},
            pain_store_launch_context("worker", store),
        )
        for role in (
            "judge",
            "delta_judge",
            "required_full_judge",
            "strict_replacement_judge",
            "reconstructed_judge",
            "terminal_verifier",
        ):
            with self.subTest(role=role):
                self.assertEqual({}, pain_store_launch_context(role))
                with self.assertRaisesRegex(ExecutionValidationError, "must omit"):
                    pain_store_launch_context(role, store)

        template = (PEXECPLAN / "role_dispatch_prompt_template.md").read_text(
            encoding="utf-8"
        )
        worker_section, judge_section = re.split(
            r"(?m)^## Judge assignment carrier$", template
        )
        self.assertIn("PAIN_STORE_PATH", worker_section)
        self.assertNotIn("PAIN_STORE_PATH", judge_section)
        delegation = (PEXECPLAN / "delegation_details.md").read_text(encoding="utf-8")
        normalized_delegation = " ".join(delegation.split())
        for lifecycle in ("initial work", "repair", "resident reactivation", "worker reconstruction"):
            self.assertIn(lifecycle, normalized_delegation)

    def test_resume_summary_fixtures_report_only_current_invocation(self) -> None:
        cases = json.loads(
            (PEXECPLAN / "tests/fixtures/pain-summary-cases.json").read_text(
                encoding="utf-8"
            )
        )
        for case in cases:
            with self.subTest(case=case["name"]):
                events = [event(path) for path in case["current_paths"]]
                paths = current_invocation_pain_paths(
                    events, baseline_paths=case["baseline_paths"]
                )
                self.assertEqual(case["expected"], render_pain_files_created(paths))

    def test_absolute_store_path_cannot_enter_durable_run_json(self) -> None:
        run = self.running_state()
        run["PAIN_STORE_PATH"] = str(
            (REPO_ROOT / ".agents/skills/_pflow_env").resolve()
        )
        with self.assertRaises(ExecutionValidationError):
            validate_execution_run(run)


if __name__ == "__main__":
    unittest.main()
