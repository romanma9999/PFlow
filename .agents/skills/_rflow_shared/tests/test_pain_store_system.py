from __future__ import annotations

from datetime import datetime, timezone
import json
import subprocess
import sys
import unittest
import uuid
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SKILLS = REPO_ROOT / ".agents/skills"
SHARED = SKILLS / "_rflow_shared"
SHARED_SCRIPTS = SHARED / "scripts"
SHARED_TESTS = SHARED / "tests"
SCRATCH = REPO_ROOT / ".runtime/tmp/rflow-pain-store-tests"
for path in (SHARED_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    PainStoreWriteError,
    create_pain_record,
    resolve_pain_store_path,
    validate_material_events,
)
from unittest.mock import patch
from rflow_project import CONFIG
from execution_runtime import record_lesson
from execution_test_helpers import remove_test_path  # noqa: E402


class PainStoreSystemTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(CONFIG["features"], lessons_learned=True))
        self.scratch = SCRATCH / uuid.uuid4().hex
        self.store = self.scratch / ".agents/skills/_rflow_env"
        self.scratch.mkdir(parents=True)

    def tearDown(self) -> None:
        remove_test_path(self.scratch)
        try:
            SCRATCH.rmdir()
        except OSError:
            pass

    def test_qualification_disposition_and_record_shape_are_explicit(self) -> None:
        contract = (SHARED / "pain_store_contract.md").read_text(encoding="utf-8")
        normalized_contract = " ".join(contract.split())
        for required in (
            "materially affected",
            "would help rflow maintainers",
            "normal task complexity",
            "ordinary implementation bugs",
            "expected test failures",
            "vague preferences",
            "routine successful retries",
            "repository-specific design disagreements",
            "status `solved`",
            "`unresolved`",
            "exactly one final Markdown file",
            "Never include raw prompts",
        ):
            self.assertIn(required, normalized_contract)
        self.assertEqual(
            (REPO_ROOT / ".agents/skills/_rflow_env").resolve(),
            resolve_pain_store_path(REPO_ROOT),
        )

    def test_disabled_skips_resolution_and_enabled_failure_is_a_warning(self):
        with patch("rflow_runtime.lessons.resolve_pain_store_path", side_effect=PermissionError) as resolve:
            with patch.dict(CONFIG["features"], lessons_learned=False):
                self.assertIsNone(record_lesson(self.scratch))
                resolve.assert_not_called()
            self.assertIn("warning", record_lesson(self.scratch))
            resolve.assert_called_once()
        self.assertIn("warning", record_lesson(self.scratch))

    def test_owner_store_failure_never_requires_worker_access(self):
        from execution_runtime import pain_store_launch_context
        observation = dict(role="worker", run_id="run", slug="slow", title="Tool outage",
                           pain="Build tool unavailable", impact="Lost a build", status="unresolved")
        with patch("rflow_runtime.lessons.resolve_pain_store_path", return_value=self.store):
            created = record_lesson(self.scratch, **observation)
            self.assertTrue((self.scratch / created["refs"][0]).is_file())
            with patch.object(Path, "open", side_effect=PermissionError):
                warning = record_lesson(self.scratch, **observation)
                self.assertIn("warning", warning)
            self.assertEqual({}, pain_store_launch_context("worker"))
            self.assertEqual({}, pain_store_launch_context("judge"))
            self.assertIn("warning", record_lesson(self.scratch, **dict(observation, role="judge")))
        self.assertEqual(1, len(list(self.store.glob("*.md"))))

    def test_create_new_collision_allocates_a_nonce_without_overwrite(self) -> None:
        moment = datetime(2026, 8, 8, 12, 34, 56, 789000, tzinfo=timezone.utc)
        first = create_pain_record(
            self.store.resolve(),
            role="review-worker",
            run_id="direct",
            slug="tool-friction",
            title="Tool launch was unexpectedly unavailable",
            pain="The normal launch path failed before the review could start.",
            impact="The review required a bounded alternate launch attempt.",
            status="unresolved",
            part="cycle-1",
            evidence=".runtime/tmp/launch-safe.log",
            now=moment,
            nonce_factory=lambda: "aaaaaaaa",
        )
        first_path = self.scratch / first["refs"][0]
        first_bytes = first_path.read_bytes()
        nonces = iter(("aaaaaaaa", "bbbbbbbb"))
        second = create_pain_record(
            self.store.resolve(),
            role="review-worker",
            run_id="direct",
            slug="tool-friction",
            title="Tool launch was unexpectedly unavailable",
            pain="The normal launch path failed before the review could start.",
            impact="The review required a bounded alternate launch attempt.",
            status="solved",
            resolution="The alternate launch completed and its result was validated.",
            part="cycle-1",
            now=moment,
            nonce_factory=lambda: next(nonces),
        )
        second_path = self.scratch / second["refs"][0]

        self.assertNotEqual(first, second)
        self.assertEqual(first_bytes, first_path.read_bytes())
        self.assertTrue(second_path.is_file())
        self.assertRegex(
            first_path.name,
            r"^20260808T123456789Z-review-worker-direct-tool-friction-[0-9a-f]{8}\.md$",
        )
        first_text = first_bytes.decode("utf-8")
        self.assertTrue(first_text.startswith("# "))
        self.assertNotIn("---", first_text)
        self.assertIn("Status: unresolved", first_text)
        self.assertIn("Resolution: No validated solution was found.", first_text)
        self.assertIn("Status: solved", second_path.read_text(encoding="utf-8"))
        validate_material_events([first, second])

    def test_canonical_write_failure_emits_no_event_or_fallback(self) -> None:
        self.store.parent.mkdir(parents=True)
        self.store.write_text("not a directory\n", encoding="utf-8")
        with self.assertRaises(PainStoreWriteError):
            create_pain_record(
                self.store.resolve(),
                role="worker",
                run_id="run-1",
                slug="write-friction",
                title="Canonical write failed",
                pain="The canonical directory could not be created.",
                impact="The worker could not publish terminal output.",
                status="unresolved",
                nonce_factory=lambda: "1234abcd",
            )
        self.assertEqual([], list(self.scratch.rglob("*.md")))

    def test_malformed_or_payload_bearing_events_fail_closed(self) -> None:
        path = ".agents/skills/_rflow_env/20260808-worker-run-friction-1234abcd.md"
        valid = {"type": "pain_file_created", "summary": "Pain file created", "refs": [path]}
        self.assertEqual([valid], validate_material_events([valid]))
        for invalid in (
            {**valid, "payload": "raw transcript"},
            {**valid, "refs": ["/absolute/pain.md"]},
            {**valid, "refs": [".agents/skills/_rflow_env/../pain.md"]},
            {**valid, "refs": [".agents/skills/_rflow_env/nested/pain.md"]},
            {**valid, "type": "other"},
            {**valid, "summary": "Pain text leaked"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ExecutionValidationError):
                validate_material_events([invalid])

    def test_required_artifacts_ignore_rule_and_no_legacy_store_machinery(self) -> None:
        required = (
            SHARED / "pain_store_contract.md",
            SHARED / "schemas/pain_file_created_event.schema.json",
            SHARED / "tests/test_pain_store_system.py",
            SKILLS / "rexec/tests/test_direct_execution_flow.py",
            SKILLS / "rexecplan/tests/test_pain_store_integration.py",
            SKILLS / "rexecplan/tests/fixtures/pain-summary-cases.json",
        )
        for path in required:
            self.assertTrue(path.is_file(), path)
            self.assertGreater(path.stat().st_size, 0, path)

        ignored = subprocess.run(
            [
                "git",
                "-C",
                str(REPO_ROOT),
                "check-ignore",
                "-q",
                "--",
                ".agents/skills/_rflow_env/example.md",
            ],
            check=False,
        )
        self.assertEqual(0, ignored.returncode)
        tracked = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "ls-files", ".agents/skills/_rflow_env"],
            text=True,
        )
        self.assertEqual("", tracked)
        for forbidden in (
            SKILLS / "_rflow_env/index.json",
            SKILLS / "_rflow_env/manifest.json",
            SKILLS / "_rflow_env/remedy_index.yml",
            SKILLS / "_rflow_env/pain/registry.json",
        ):
            self.assertFalse(forbidden.exists(), forbidden)

    def test_runtime_schemas_have_no_pain_payload_or_absolute_store_field(self) -> None:
        for schema_name in (
            "worker_result.schema.json",
            "execution_run.schema.json",
            "judge_assignment.schema.json",
            "judge_result.schema.json",
        ):
            schema = json.loads((SHARED / "schemas" / schema_name).read_text(encoding="utf-8"))
            serialized = json.dumps(schema, sort_keys=True)
            self.assertNotIn("pain_content", serialized, schema_name)
            self.assertNotIn("pain_store_path", serialized, schema_name)


if __name__ == "__main__":
    unittest.main()
