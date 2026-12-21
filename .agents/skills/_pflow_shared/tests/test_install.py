"""Exercise real installations without invoking a host or project code."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import install


class InstallationTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / ".runtime/tmp"
        scratch.mkdir(exist_ok=True, parents=True)
        directory = tempfile.TemporaryDirectory(dir=scratch, prefix="new project ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True)

    def test_install_preserves_host_and_verifies(self):
        (self.root / "AGENTS.md").write_text("Existing instructions")
        (self.root / "pflow.local.yml").write_text("version: 1")
        preview = install.install(self.root, dry_run=True)
        self.assertFalse((self.root / ".agents").exists())
        self.assertEqual(preview["changes"], install.install(self.root)["changes"])
        self.assertFalse(install.install(self.root, check=True)["changes"])
        self.assertFalse((self.root / ".codex").exists())
        self.assertEqual("version: 1", (self.root / "pflow.local.yml").read_text())
        self.assertTrue((self.root / "AGENTS.md").read_text().startswith("Existing instructions"))
        self.git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "--allow-empty", "-qm", "init")
        subprocess.run([sys.executable, "-B", ".agents/scripts/check_standalone.py"], cwd=self.root, check=True)
        for script in ("_pflow_shared/scripts/validate_flowspec_workflow.py", "_pflow_bench/scripts/controller.py"):
            args = ["validate"] if script.endswith("controller.py") else []
            subprocess.run([sys.executable, "-B", ".agents/skills/" + script, *args], cwd=self.root, check=True)
        cmd = [sys.executable, "-B", ".agents/scripts/doctor.py", "--json"]
        before = set(self.root.rglob("*"))
        checks = json.loads(subprocess.check_output(cmd, cwd=self.root))
        self.assertEqual(before, set(self.root.rglob("*")))
        self.assertIn("UNKNOWN", {c["status"] for c in checks})
        (self.root / ".agents/skill_discovery_manifest.json").write_text("{}")
        result = subprocess.run(cmd, cwd=self.root, capture_output=True)
        self.assertEqual(1, result.returncode)
        self.assertIn("BLOCKED", {c["status"] for c in json.loads(result.stdout)})

    def test_interrupted_install(self):
        replace = install.replace
        def interrupt(path, data):
            if path.name == "doctor.py":
                raise KeyboardInterrupt()
            replace(path, data)
        with patch.object(install, "replace", interrupt), self.assertRaises(KeyboardInterrupt):
            install.install(self.root)
        self.assertFalse(any(p.is_file() for p in (self.root / ".agents").rglob("*")))
        install.install(self.root, codex=True)
        self.assertFalse(install.install(self.root, check=True)["changes"])

    def test_upgrade_and_conflict(self):
        name = ".agents/scripts/doctor.py"
        old = install.payload(self.root, False)
        old[name] = b"old"
        with patch.object(install, "payload", return_value=old):
            install.install(self.root)
        with self.assertRaises(ValueError):
            install.install(self.root)
        self.assertIn(name, install.install(self.root, upgrade=True)["changes"])
        path = self.root / name
        path.write_bytes(b"custom")
        with self.assertRaises(ValueError):
            install.install(self.root, upgrade=True)
        self.assertEqual(b"custom", path.read_bytes())


if __name__ == "__main__":
    unittest.main()
