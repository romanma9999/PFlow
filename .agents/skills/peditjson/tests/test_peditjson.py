from __future__ import annotations

import json
import subprocess
import sys
import unittest
import uuid
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = REPO_ROOT / ".agents/skills/peditjson/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_pflow_shared/tests"
for path in (SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_test_helpers import remove_test_path  # noqa: E402
from peditjson_engine import classify_path, execute, execute_batch  # noqa: E402


TEST_ROOT = REPO_ROOT / ".runtime/tmp/peditjson-current-tests"


class PeditjsonMechanicsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.test_root = TEST_ROOT / uuid.uuid4().hex
        self.test_root.mkdir(parents=True)

    def tearDown(self) -> None:
        remove_test_path(self.test_root)

    def relative(self, path: Path) -> str:
        return path.relative_to(REPO_ROOT).as_posix()

    def test_generic_operations_and_ordered_batch_reuse_engine(self) -> None:
        target = self.test_root / "target.json"
        target.write_text('{"items":[],"value":1}\n', encoding="utf-8")
        first = execute(["set", "--repo-root", str(REPO_ROOT), "--file", self.relative(target), "--pointer", "/value", "--value-json", "2"])
        self.assertEqual(0, first.returncode, first.result)
        batch = execute_batch(
            [
                {"id": "append", "argv": ["append", "--file", self.relative(target), "--pointer", "/items", "--value-json", '"a"']},
                {"id": "read", "argv": ["get", "--file", self.relative(target), "--pointer", "/items"]},
            ],
            repo_root=REPO_ROOT,
        )
        self.assertEqual(0, batch.returncode)
        self.assertEqual(["a"], batch.results[-1]["result"]["value"])
        self.assertEqual(
            first.result["engine_instance_id"],
            batch.results[-1]["result"]["engine_instance_id"],
        )

    def test_one_shot_cli_cannot_mutate_protected_execution_json(self) -> None:
        run_id = f"protected-{uuid.uuid4().hex}"
        run_folder = REPO_ROOT / "prompts/peditjson-tests/runs" / run_id
        try:
            run_folder.mkdir(parents=True)
            target = run_folder / "run.json"
            target.write_text('{"kind":"unknown"}\n', encoding="utf-8")
            result = execute(["format", "--repo-root", str(REPO_ROOT), "--file", target.relative_to(REPO_ROOT).as_posix()])
            self.assertNotEqual(0, result.returncode)
            self.assertEqual("operation_forbidden", result.result["issues"][0]["code"])
        finally:
            remove_test_path(run_folder)

    def test_batch_is_ordered_and_fail_fast(self) -> None:
        target = self.test_root / "ordered.json"
        target.write_text('{"value":0}\n', encoding="utf-8")
        batch = execute_batch(
            [
                {"id": "first", "argv": ["set", "--file", self.relative(target), "--pointer", "/value", "--value-json", "1"]},
                {"id": "bad", "argv": ["get", "--file", self.relative(target), "--pointer", "/missing"]},
                {"id": "never", "argv": ["set", "--file", self.relative(target), "--pointer", "/value", "--value-json", "3"]},
            ],
            repo_root=REPO_ROOT,
        )
        self.assertNotEqual(0, batch.returncode)
        self.assertTrue(batch.stopped_early)
        self.assertEqual(1, json.loads(target.read_text(encoding="utf-8"))["value"])

    def test_direct_role_artifact_paths_select_the_exact_current_schema(self) -> None:
        root = "prompts/group/runs/current"
        expected = {
            f"{root}/assignments/worker-1.json": "worker_assignment",
            f"{root}/assignments/judge-1.json": "judge_assignment",
            f"{root}/results/worker-1.json": "worker_result",
            f"{root}/results/judge-1.json": "judge_result",
            f"{root}/results/candidate-1.json": "candidate_identity",
        }
        for path, schema_name in expected.items():
            classification = classify_path(REPO_ROOT, path)
            self.assertTrue(classification.protected)
            self.assertEqual(schema_name, classification.schema_name)


if __name__ == "__main__":
    unittest.main()
