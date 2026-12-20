from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[4]
PLAN_SCRIPTS = REPO_ROOT / ".agents/skills/pexecplan/scripts"
SHARED_TESTS = REPO_ROOT / ".agents/skills/_pflow_shared/tests"
for path in (PLAN_SCRIPTS, SHARED_TESTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from execution_test_helpers import (  # noqa: E402
    GitRepoSeed,
    git,
    initialize_git_repo,
    remove_test_path,
)
import worktree_lifecycle  # noqa: E402
from worktree_lifecycle import (  # noqa: E402
    WorktreeLifecycleError,
    cleanup_role_inbox,
    create_implementation_worktree,
    create_judge_checkout,
    judge_checkout_clean,
    registered_worktrees,
    remove_worktree,
    role_workspace_path,
    stage_role_assignment,
    validate_relative_transport_path,
    validate_role_worktree,
    worktree_layout,
)


TEST_ROOT = REPO_ROOT / ".runtime/tmp/worktree-lifecycle-tests"


class WorktreeLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo_seed = GitRepoSeed(TEST_ROOT)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.repo_seed.close()

    def setUp(self) -> None:
        copied = self.repo_seed.copy()
        self.root = copied.root
        self.commit = copied.candidate
        self.run_id = "worktree-current"

    def tearDown(self) -> None:
        if self.root.exists():
            for path in list(registered_worktrees(self.root)):
                resolved = Path(path)
                if resolved != self.root and self.root in resolved.parents:
                    git(self.root, "worktree", "remove", "--force", str(resolved))
            remove_test_path(self.root)

    def test_one_implementation_and_one_transient_detached_judge(self) -> None:
        implementation = create_implementation_worktree(
            self.root,
            full_run_id=self.run_id,
            branch="exec/worktree-current",
            start_commit=self.commit,
        )
        judge = create_judge_checkout(
            self.root,
            full_run_id=self.run_id,
            candidate_commit=self.commit,
        )
        layout = worktree_layout(self.run_id)
        validate_role_worktree(
            self.root,
            full_run_id=self.run_id,
            role="implementation",
            path=layout["implementation"],
            expected_head=self.commit,
        )
        validate_role_worktree(
            self.root,
            full_run_id=self.run_id,
            role="judge",
            path=layout["judge"],
            expected_head=self.commit,
        )
        self.assertTrue(judge_checkout_clean(judge, self.commit))
        with self.assertRaises(WorktreeLifecycleError):
            create_judge_checkout(self.root, full_run_id=self.run_id, candidate_commit=self.commit)
        removed = remove_worktree(
            self.root,
            full_run_id=self.run_id,
            role="judge",
            expected_head=self.commit,
        )
        self.assertEqual("complete", removed.state)
        self.assertFalse(judge.exists())
        (implementation / "dirty.txt").write_text("retain\n", encoding="utf-8")
        retained = remove_worktree(
            self.root,
            full_run_id=self.run_id,
            role="implementation",
            expected_head=self.commit,
        )
        self.assertEqual("retained", retained.state)
        self.assertTrue(implementation.exists())

    def _write_assignment(self, repository: Path, run_id: str, dispatch_id: str, payload: bytes) -> Path:
        path = repository / f"prompts/group/runs/{run_id}/assignments/{dispatch_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    def test_normal_repository_stages_exact_bytes_without_dirtying_role_worktrees(self) -> None:
        implementation = create_implementation_worktree(
            self.root,
            full_run_id=self.run_id,
            branch="exec/staging-normal",
            start_commit=self.commit,
        )
        judge = create_judge_checkout(
            self.root,
            full_run_id=self.run_id,
            candidate_commit=self.commit,
        )
        payload = b'{"kind":"worker_assignment","opaque":"exact bytes"}\r\n'
        source = self._write_assignment(self.root, self.run_id, "worker-1", payload)
        digest = hashlib.sha256(payload).hexdigest()

        transport = stage_role_assignment(
            self.root,
            self.root,
            full_run_id=self.run_id,
            dispatch_id="worker-1",
            authoritative_assignment_path=source,
            expected_sha256=digest,
        )

        self.assertEqual(".", transport.workspace_path)
        self.assertEqual(
            f"prompts/.pflow/wt/{hashlib.sha256(self.run_id.encode()).hexdigest()[:16]}/inbox/worker-1/assignment.json",
            transport.assignment_path,
        )
        staged = self.root / transport.assignment_path
        self.assertEqual(payload, staged.read_bytes())
        self.assertEqual(digest, hashlib.sha256(staged.read_bytes()).hexdigest())
        self.assertEqual("", git(implementation, "status", "--porcelain"))
        self.assertEqual("", git(judge, "status", "--porcelain"))
        for role in ("impl", "judge", "int"):
            self.assertFalse((self.root / f"prompts/.pflow/wt/{hashlib.sha256(self.run_id.encode()).hexdigest()[:16]}/{role}/assignment.json").exists())

        cleanup_role_inbox(self.root, full_run_id=self.run_id, dispatch_id="worker-1")
        self.assertFalse(staged.parent.exists())

    def test_nested_repository_coordinates_locate_first_dispatch_without_retry(self) -> None:
        repository = self.root / ".runtime/pflow-bench/runs/r1/repositories/task-a"
        _, nested_commit = initialize_git_repo(repository)
        nested_run = "nested-run"
        source = self._write_assignment(repository, nested_run, "worker-1", b"nested assignment\n")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()

        completed = subprocess.run(
            [
                sys.executable,
                str(PLAN_SCRIPTS / "worktree_lifecycle.py"),
                "stage-assignment",
                nested_run,
                "--workspace-root",
                ".",
                "--repo-root",
                ".runtime/pflow-bench/runs/r1/repositories/task-a",
                "--dispatch-id",
                "worker-1",
                "--assignment",
                source.relative_to(repository).as_posix(),
                "--sha256",
                digest,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(0, completed.returncode, completed.stderr or completed.stdout)
        coordinates = json.loads(completed.stdout)
        self.assertEqual(
            ".runtime/pflow-bench/runs/r1/repositories/task-a", coordinates["workspace_path"]
        )
        located = self.root / coordinates["workspace_path"] / coordinates["assignment_path"]
        self.assertTrue(located.is_file())
        self.assertEqual(digest, hashlib.sha256(located.read_bytes()).hexdigest())
        self.assertEqual(digest, coordinates["assignment_sha256"])
        self.assertEqual(nested_commit, git(repository, "rev-parse", "HEAD"))

    def test_resume_reuses_only_exact_inbox_and_restages_stale_content(self) -> None:
        payload = b"authoritative\n"
        source = self._write_assignment(self.root, self.run_id, "worker-1", payload)
        digest = hashlib.sha256(payload).hexdigest()
        first = stage_role_assignment(
            self.root, self.root, full_run_id=self.run_id, dispatch_id="worker-1",
            authoritative_assignment_path=source, expected_sha256=digest,
        )
        reused = stage_role_assignment(
            self.root, self.root, full_run_id=self.run_id, dispatch_id="worker-1",
            authoritative_assignment_path=source, expected_sha256=digest,
        )
        self.assertTrue(reused.reused)
        (self.root / first.assignment_path).write_bytes(b"stale\n")
        (self.root / first.inbox_path / "conflict.json").write_text("stale\n", encoding="utf-8")
        restaged = stage_role_assignment(
            self.root, self.root, full_run_id=self.run_id, dispatch_id="worker-1",
            authoritative_assignment_path=source, expected_sha256=digest,
        )
        self.assertFalse(restaged.reused)
        self.assertEqual(payload, (self.root / restaged.assignment_path).read_bytes())
        self.assertFalse((self.root / restaged.inbox_path / "conflict.json").exists())

        other_source = self._write_assignment(self.root, self.run_id, "worker-2", b"other\n")
        other = stage_role_assignment(
            self.root, self.root, full_run_id=self.run_id, dispatch_id="worker-2",
            authoritative_assignment_path=other_source,
            expected_sha256=hashlib.sha256(b"other\n").hexdigest(),
        )
        cleanup_role_inbox(self.root, full_run_id=self.run_id, dispatch_id="worker-1")
        self.assertTrue((self.root / other.assignment_path).exists())

    def test_invalid_coordinates_and_digest_fail_before_staging(self) -> None:
        invalid = ("", "/absolute", "C:/drive", "\\rooted", "../parent", "a/../b", "a//b", "a/./b")
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(WorktreeLifecycleError):
                validate_relative_transport_path(value, allow_dot=True)
        self.assertEqual(".", validate_relative_transport_path(".", allow_dot=True))
        with self.assertRaises(WorktreeLifecycleError):
            role_workspace_path(self.root / "other", self.root)

        source = self._write_assignment(self.root, self.run_id, "worker-1", b"authoritative\n")
        with self.assertRaisesRegex(WorktreeLifecycleError, "digest"):
            stage_role_assignment(
                self.root,
                self.root,
                full_run_id=self.run_id,
                dispatch_id="worker-1",
                authoritative_assignment_path=source,
                expected_sha256="0" * 64,
            )
        inbox = self.root / f"prompts/.pflow/wt/{hashlib.sha256(self.run_id.encode()).hexdigest()[:16]}/inbox/worker-1"
        self.assertFalse(inbox.exists())

        wrong_source = self._write_assignment(
            self.root, self.run_id, "wrong-dispatch", b"wrong source\n"
        )
        with self.assertRaisesRegex(WorktreeLifecycleError, "Authoritative assignment must use"):
            stage_role_assignment(
                self.root,
                self.root,
                full_run_id=self.run_id,
                dispatch_id="worker-1",
                authoritative_assignment_path=wrong_source,
                expected_sha256=hashlib.sha256(b"wrong source\n").hexdigest(),
            )

        with mock.patch.object(worktree_lifecycle, "_file_digest", return_value="f" * 64):
            with self.assertRaisesRegex(WorktreeLifecycleError, "Staged assignment digest mismatch"):
                stage_role_assignment(
                    self.root,
                    self.root,
                    full_run_id=self.run_id,
                    dispatch_id="worker-1",
                    authoritative_assignment_path=source,
                    expected_sha256=hashlib.sha256(b"authoritative\n").hexdigest(),
                )
        self.assertFalse(inbox.exists())


if __name__ == "__main__":
    unittest.main()
