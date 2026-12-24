"""Documentation checks run in development. Installed skills do not import the manual."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / ".agents/scripts"))
import refresh_documentation as docs


@unittest.skipUnless((ROOT / "docs/README.md").exists(), "Development documentation only")
class DocumentationTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / ".runtime/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_committed_references_and_links(self):
        subprocess.run([sys.executable, "-B", str(ROOT / ".agents/scripts/refresh_documentation.py"), "check"],
                       cwd=self.root, check=True)

    def test_invalid_examples_and_local_links_fail(self):
        for line in ("rplan --route missing", "rfinalize --spec --exec", "rexec --assurance strict task.md",
                     "rconfigrepo set defaults.global.spec true", "runknown --help"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                docs.check_examples(self.root, f"```text\n{line}\n```")
        with self.assertRaises(ValueError):
            docs.check_examples(self.root, "```yaml\nversion: 2\npaths: {prompts: ../outside}\n```")
        for target in ("missing.md", "README.md#missing-section", "../outside.md"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                docs.check_links(ROOT / "README.md", f"[link]({target})")
        with self.assertRaises(ValueError):
            docs.check_links(docs.SHARED / "README.md", "`missing_contract.md`")
        self.assertEqual([], list(self.root.iterdir()))

    def test_chunk_example_matches_provider(self):
        from speckit import chunk_map
        page = (docs.DOCS / "integrations/speckit.md").read_text(encoding="utf-8")
        block, = [body for lang, body in docs.FENCE.findall(page) if lang == "yaml"]
        chunk_map(docs.parse_mapping(block, "chunks"), "001-login", ["FR-001", "US1", "US1.S1", "FR-002", "SC-001"])

    def test_references_ignore_checkout_settings_and_reject_staleness(self):
        # Use a separate source copy so a broken generator cannot modify real docs.
        for name in (".agents", ".codex", "docs"):
            shutil.copytree(ROOT / name, self.root / name, ignore=shutil.ignore_patterns(
                "__pycache__", "rflow-local-*", "_rflow_env", "python-runtime.json"))
        for name in ("README.md", "AGENTS.md", "CHANGELOG.md", "requirements.txt"):
            shutil.copyfile(ROOT / name, self.root / name)
        (self.root / "rflow.local.yml").write_text("version: 2\npaths: {prompts: private-marker}\n")
        env = dict(os.environ, RFLOW_PLATFORM="invalid", RFLOW_PYTHON="invalid")
        cmd = [sys.executable, "-B", ".agents/scripts/refresh_documentation.py"]
        target = self.root / "docs/reference/settings.md"
        expected = target.read_bytes()
        target.write_text("outdated")
        result = subprocess.run([*cmd, "check"], cwd=self.root, env=env, capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Stale references", result.stderr)
        self.assertEqual("outdated", target.read_text())
        subprocess.run([*cmd, "refresh"], cwd=self.root, env=env, check=True)
        self.assertEqual(expected.replace(b"\r\n", b"\n"), target.read_bytes())
        self.assertNotIn("private-marker", target.read_text())

    def test_standalone_selection_without_manual(self):
        for name in ("scripts", "skills", "config"):
            shutil.copytree(ROOT / ".agents" / name, self.root / ".agents" / name,
                            ignore=shutil.ignore_patterns("__pycache__", "_rflow_env"))
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for script, args in (("rinitrepo", ["use", "generic"]),
                             ("rconfigrepo", ["explain", "rfinalize", "--exec"]),
                             ("rinitproject", ["menu", "--json"]),
                             ("refresh_skill_discovery", ["refresh"]),
                             ("check_standalone", [])):
            subprocess.run([sys.executable, "-B", f".agents/scripts/{script}.py", *args],
                           cwd=self.root, stdout=subprocess.DEVNULL, check=True)
        self.assertFalse((self.root / "docs").exists())


if __name__ == "__main__":
    unittest.main()
