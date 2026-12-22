from __future__ import annotations

import os
import stat
import sys
import unittest
import uuid
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_rflow_shared/tests"
for path in (SHARED_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_test_helpers import GitRepoSeed, git, remove_test_path  # noqa: E402
from run_rflow_tests import (  # noqa: E402
    TEST_PATHS,
    changed_files_from_git,
    discover_test_files,
    extract_test_count,
    normalize_changed_path,
    relative_path,
    resolve_requested_tests,
    run_test_file,
    schedule_test_files,
    select_tests_for_changes,
)


SCRATCH_ROOT = REPO_ROOT / ".runtime/tmp/rflow-test-infrastructure"


class RflowTestInfrastructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = SCRATCH_ROOT / uuid.uuid4().hex
        self.root.mkdir(parents=True)

    def tearDown(self) -> None:
        remove_test_path(self.root)

    def test_readonly_cleanup_is_verified(self) -> None:
        target = self.root / "readonly/nested.txt"
        target.parent.mkdir()
        target.write_text("fixture\n", encoding="utf-8")
        os.chmod(target, stat.S_IREAD)
        remove_test_path(target.parent)
        self.assertFalse(target.parent.exists())

    def test_git_seed_copies_have_private_mutable_state(self) -> None:
        seed = GitRepoSeed(self.root / "repos")
        left = seed.copy()
        right = seed.copy()
        try:
            (left.root / "tracked.txt").write_text("left only\n", encoding="utf-8")
            git(left.root, "add", "tracked.txt")
            git(left.root, "config", "test.private", "left")
            self.assertEqual("candidate\n", (right.root / "tracked.txt").read_text(encoding="utf-8"))
            self.assertEqual("candidate\n", (seed.root / "tracked.txt").read_text(encoding="utf-8"))
            self.assertNotEqual(git(left.root, "status", "--porcelain"), git(right.root, "status", "--porcelain"))
            self.assertNotIn("test.private", git(right.root, "config", "--list"))
        finally:
            remove_test_path(left.root)
            remove_test_path(right.root)
            seed.close()

    def test_discovery_excludes_benchmark_seed_projects(self) -> None:
        discovered = discover_test_files()
        relative = {relative_path(path) for path in discovered}
        self.assertIn(
            ".agents/skills/_rflow_shared/tests/test_rflow_test_infrastructure.py",
            relative,
        )
        self.assertIn(
            ".agents/skills/rexecplan/tests/test_execution_architecture.py",
            relative,
        )
        self.assertFalse(any("_rflow_bench/cases/" in path for path in relative))

    def test_longest_first_schedule_and_requested_paths_fail_closed(self) -> None:
        discovered = discover_test_files()
        scheduled = schedule_test_files(discovered)
        self.assertTrue(relative_path(scheduled[0]).endswith("test_execution_architecture.py"))
        with self.assertRaisesRegex(ValueError, "not discovered"):
            resolve_requested_tests(["unknown/test_missing.py"], discovered)
        with self.assertRaisesRegex(ValueError, "duplicates"):
            resolve_requested_tests(
                [relative_path(discovered[0]), relative_path(discovered[0])],
                discovered,
            )

    def test_child_result_requires_a_real_positive_test_count(self) -> None:
        passing = self.root / "test_passing.py"
        passing.write_text(
            "import unittest\n"
            "class Passing(unittest.TestCase):\n"
            "    def test_one(self): self.assertTrue(True)\n"
            "    def test_two(self): self.assertEqual(2, 1 + 1)\n"
            "if __name__ == '__main__': unittest.main()\n",
            encoding="utf-8",
        )
        result = run_test_file(
            passing,
            repo_root=self.root,
            run_id="runner-fixture",
            timeout_seconds=10,
        )
        self.assertTrue(result.passed, result.stderr)
        self.assertEqual(2, result.tests)
        self.assertEqual(2, extract_test_count(result.stdout, result.stderr))

    def test_known_document_change_avoids_unrelated_worker_suite(self) -> None:
        discovered = discover_test_files()
        selection = select_tests_for_changes([".agents/skills/reditjson/SKILL.md"], discovered)
        relative = {relative_path(path) for path in selection.paths}
        self.assertFalse(selection.full_suite)
        self.assertEqual(
            {
                TEST_PATHS["shared_phase_selection"],
                TEST_PATHS["shared_progressive"],
                TEST_PATHS["shared_rule"],
            },
            relative,
        )
        self.assertNotIn(TEST_PATHS["reditjson_worker"], relative)

    def test_executable_and_transitive_shared_changes_select_all_known_consumers(self) -> None:
        discovered = discover_test_files()
        worker = select_tests_for_changes(
            [".agents/skills/reditjson/scripts/reditjson_worker.py"],
            discovered,
        )
        self.assertFalse(worker.full_suite)
        self.assertEqual(
            {
                TEST_PATHS["bench_controller"],
                TEST_PATHS["reditjson"],
                TEST_PATHS["reditjson_worker"],
            },
            {relative_path(path) for path in worker.paths},
        )
        registry = select_tests_for_changes(
            [".agents/skills/reditjson/rflow_json_registry.json"],
            discovered,
        )
        self.assertEqual(
            {relative_path(path) for path in worker.paths},
            {relative_path(path) for path in registry.paths},
        )

        shared = select_tests_for_changes(
            [".agents/skills/_rflow_shared/scripts/execution_runtime.py"],
            discovered,
        )
        relative = {relative_path(path) for path in shared.paths}
        self.assertFalse(shared.full_suite)
        for key in ("rexecplan", "rexecbatch", "reditjson_worker", "rstate"):
            self.assertIn(TEST_PATHS[key], relative)

    def test_runtime_modules_select_the_same_consumers_as_the_public_api(self) -> None:
        discovered = discover_test_files()
        scripts = ".agents/skills/_rflow_shared/scripts/"
        api = select_tests_for_changes([scripts + "execution_runtime.py"], discovered)
        module = select_tests_for_changes([scripts + "rflow_runtime/evidence.py"], discovered)
        self.assertFalse(module.full_suite)
        self.assertEqual(api.paths, module.paths)
        selected = {relative_path(path) for path in module.paths}
        for key in ("check_evidence", "rexec", "worktree"):
            self.assertIn(TEST_PATHS[key], selected)

    def test_rexec_documents_and_runtime_select_direct_mode_consumers(self) -> None:
        discovered = discover_test_files()
        document = select_tests_for_changes([".agents/skills/rexec/SKILL.md"], discovered)
        document_paths = {relative_path(path) for path in document.paths}
        self.assertFalse(document.full_suite)
        for key in (
            "bench_controller",
            "bench_routing",
            "rexec",
            "shared_phase_selection",
            "shared_progressive",
            "shared_rule",
        ):
            self.assertIn(TEST_PATHS[key], document_paths)

        runtime = select_tests_for_changes(
            [".agents/skills/rexec/scripts/direct_execution_runtime.py"], discovered
        )
        self.assertFalse(runtime.full_suite)
        self.assertEqual(
            {TEST_PATHS["bench_controller"], TEST_PATHS["bench_routing"], TEST_PATHS["rexec"]},
            {relative_path(path) for path in runtime.paths},
        )

    def test_changed_test_selects_itself_and_multiple_changes_form_a_union(self) -> None:
        discovered = discover_test_files()
        document_only = select_tests_for_changes(
            [".agents/skills/reditjson/SKILL.md"],
            discovered,
        )
        selection = select_tests_for_changes(
            [
                TEST_PATHS["rstate"],
                ".agents/skills/reditjson/SKILL.md",
                TEST_PATHS["rstate"],
            ],
            discovered,
        )
        relative = {relative_path(path) for path in selection.paths}
        self.assertFalse(selection.full_suite)
        self.assertIn(TEST_PATHS["rstate"], relative)
        self.assertIn(TEST_PATHS["shared_progressive"], relative)
        self.assertEqual(4, len(relative))
        self.assertTrue(
            {relative_path(path) for path in document_only.paths}.issubset(relative),
            "adding a changed path must never remove an already selected test",
        )

    def test_empty_unknown_critical_and_incomplete_mappings_fail_closed(self) -> None:
        discovered = discover_test_files()
        cases = (
            [],
            ["src/new-unmapped-runtime.py"],
            [".agents/skills/_rflow_shared/scripts/run_rflow_tests.py"],
            [".agents/skills/_rflow_shared/schemas/execution_run.schema.json"],
        )
        for changed in cases:
            with self.subTest(changed=changed):
                selection = select_tests_for_changes(changed, discovered)
                self.assertTrue(selection.full_suite)
                self.assertEqual(len(discovered), len(selection.paths))

        incomplete = [path for path in discovered if relative_path(path) != TEST_PATHS["rstate"]]
        selection = select_tests_for_changes(
            [".agents/skills/_rflow_shared/scripts/execution_runtime.py"],
            incomplete,
        )
        self.assertTrue(selection.full_suite)
        self.assertTrue(any("undiscovered" in reason for reason in selection.reasons))

    def test_changed_paths_reject_absolute_and_traversal_inputs(self) -> None:
        self.assertEqual(".agents/skills/rstate/SKILL.md", normalize_changed_path("./.agents\\skills/rstate/SKILL.md"))
        for value in ("../outside.py", "/absolute.py", "C:/absolute.py", "nested//empty.py"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_changed_path(value)

    def test_git_change_detection_includes_tracked_and_untracked_files(self) -> None:
        seed = GitRepoSeed(self.root / "changed-from")
        try:
            (seed.root / "tracked.txt").write_text("working tree change\n", encoding="utf-8")
            (seed.root / "untracked.txt").write_text("untracked\n", encoding="utf-8")
            changed = changed_files_from_git("HEAD", repo_root=seed.root)
            self.assertEqual(["tracked.txt", "untracked.txt"], changed)
            with self.assertRaisesRegex(ValueError, "cannot determine"):
                changed_files_from_git("missing-reference", repo_root=seed.root)
        finally:
            seed.close()


if __name__ == "__main__":
    unittest.main()
