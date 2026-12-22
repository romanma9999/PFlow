"""Regression checks use synthetic projects and no live model calls."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[4]
SKILLS = ROOT / ".agents/skills"
sys.path.insert(0, str(SKILLS / "_rflow_shared/scripts"))
from rflow_config import CAPS, role_settings, execution_settings, negotiate, resolve
from execution_runtime import ExecutionValidationError, effective_worker_runtime, CONFIG


class PortableTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / ".runtime/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        directory = tempfile.TemporaryDirectory(prefix="portable project ", dir=scratch)
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def write(self, name, body):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def setup_command(self, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, "-B", str(ROOT / ".agents/scripts/rinitrepo.py"), *args],
            cwd=self.repo, text=True))

    def test_empty_dry_run_and_idempotent_setup(self):
        self.assertIn("rflow.yml", self.setup_command("--dry-run")["changes"])
        self.assertEqual([".git"], os.listdir(self.repo))
        self.setup_command()
        self.assertFalse((self.repo / "specs").exists())
        self.assertFalse((self.repo / ".codex").exists())
        self.assertFalse(self.setup_command("--update")["changes"])
        before = {p: p.read_bytes() for p in self.repo.iterdir() if p.is_file()}
        self.setup_command("--validate")
        self.assertEqual("inherit", self.setup_command("--show-config")["roles"]["judge"]["model"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.repo.iterdir() if p.is_file()})

    def test_reports_sources_and_distinguishes_missing_capabilities(self):
        self.write("rflow.yml", "version: 1\ncapabilities: {parallel_execution: disabled}\n")
        self.write("rflow.local.yml", "version: 1\nexecution: {level: standard}\n")
        report = self.setup_command("--dry-run", "--observed", '{"multi_agent":false}')
        self.assertEqual(["rflow.yml", "rflow.local.yml"], report["configuration_sources"])
        decision = report["execution"]
        self.assertEqual(("standard", "basic"), (decision["requested_level"], decision["level"]))
        self.assertEqual(["parallel_execution"], decision["disabled"])
        self.assertEqual(["multi_agent"], decision["unavailable"])
        self.assertIn("independent_context", decision["unknown"])

    def test_mixed_project_no_implicit_command_execution(self):
        self.write("AGENTS.md", "Host instructions\n")
        self.write(".gitignore", "*.scratch\n")
        self.write("src/lib.py", "")
        self.write("src/ui.ts", "")
        self.write("package.json", '{"scripts":{"test":"touch unsafe"}}')
        self.write("pyproject.toml", "[tool.ruff]\n")
        info = self.setup_command()["discovery"]
        self.assertEqual([".py", ".ts"], info["languages"])
        self.assertEqual({"lint", "test", "test_python"}, set(info["suggested_commands"]))
        self.assertFalse((self.repo / "unsafe").exists())
        for name, prefix in (("AGENTS.md", "Host instructions"), (".gitignore", "*.scratch")):
            self.assertTrue((self.repo / name).read_text().startswith(prefix))
        self.assertIn("AGENTS.md", resolve(self.repo)["rules"])

    def test_model_inheritance_and_local_overrides(self):
        self.write("rflow.yml", "version: 1\nmodels: {default: primary, orchestrator: {effort: low}}")
        self.write("rflow.local.yml", "version: 1\nmodels: {executor: {model: cheap}}")
        roles = resolve(self.repo, overrides={"version": 1, "models": {"executor": {"effort": "high"}}})["roles"]
        self.assertEqual({"model": "cheap", "effort": "high"}, roles["executor"])
        self.assertEqual("primary", roles["judge"]["model"])
        self.assertEqual("low", roles["batch_orchestrator"]["effort"])

    def test_codex_generation_and_update(self):
        self.write("rflow.local.yml", "version: 1\nmodels: {judge: {model: personal}}")
        self.setup_command("--update", "--patch", '{"environment":{"platform":"codex"},"models":{"default":"project"}}')
        path = self.repo / ".codex/agents/rflow-judge.toml"
        self.assertEqual("project", tomllib.loads(path.read_text())["model"])
        self.assertFalse(self.setup_command("--update")["changes"])
        self.setup_command("--update", "--patch", '{"models":{"default":"other"}}')
        self.assertEqual("other", tomllib.loads(path.read_text())["model"])

    def test_copilot_roles_and_policy(self):
        project = {"version": 1, "environment": {"platform": "copilot"}}
        config = resolve(self.repo, project=project)
        for role, setting in config["roles"].items():
            model = "claude-opus-5.5" if role in ("planner", "judge") else "gpt-6.2-sol"
            self.assertEqual({"model": model, "effort": "inherit"}, setting)
        self.assertEqual("inherit", config["planner_effort_override"])
        self.assertEqual("basic", negotiate(config, {})["level"])
        full = dict.fromkeys(CAPS, True)
        self.assertEqual("standard", negotiate(config, full)["level"])
        self.assertEqual(1, negotiate(config, full)["concurrency"])
        self.assertTrue(role_settings(config, "judge", full, ["gpt-6.2-sol"])["blockers"])
        local = {"version": 1, "models": {"default": "sol", "executor": {"model": "opus"}},
                 "execution": {"level": "advanced"}}
        custom = resolve(self.repo, project=project, local=local)
        self.assertEqual("advanced", negotiate(custom, full)["level"])
        self.assertEqual("gpt-6.2-sol", custom["roles"]["planner"]["model"])
        self.assertEqual("claude-opus-5.5", custom["roles"]["executor"]["model"])

    def test_copilot_shared_profiles(self):
        patch = '{"environment":{"platform":"copilot"}}'
        self.write(".github/agents/team.agent.md", "Keep this")
        self.write("rflow.local.yml", "version: 1\nmodels: {judge: {model: personal}}")
        preview = self.setup_command("--dry-run", "--patch", patch)
        agents = self.repo / ".github/agents"
        self.assertFalse(list(agents.glob("rflow-*")))
        self.assertEqual(preview["changes"], self.setup_command("--update", "--patch", patch)["changes"])
        self.assertFalse(self.setup_command("--dry-run")["changes"])
        self.assertFalse((self.repo / ".codex").exists())
        self.assertEqual("Keep this", (agents / "team.agent.md").read_text())
        roles = resolve(self.repo, local={})["roles"]
        self.assertEqual(5, len(list(agents.glob("rflow-*.agent.md"))))
        for role, setting in roles.items():
            name = "rflow-" + role.replace("_", "-")
            profile = (agents / (name + ".agent.md")).read_text()
            header = yaml.safe_load(profile.split("---", 2)[1])
            self.assertEqual(name, header["name"])
            self.assertEqual(setting["model"], header["model"])
            if role == "judge":
                self.assertEqual(["read", "search"], header["tools"])
            self.assertEqual(role.endswith("_orchestrator"), "agent" in header["tools"])
        self.assertEqual(["judge"], self.setup_command("--validate")["profile_mismatches"])
        self.setup_command("--update", "--patch", '{"models":{"executor":{"model":"inherit"}}}')
        self.assertNotIn("model:", (agents / "rflow-executor.agent.md").read_text())
        self.assertFalse(self.setup_command("--update")["changes"])

    def test_copilot_preserves_profile_conflict(self):
        self.write(".github/agents/rflow-judge.agent.md", "Custom judge")
        result = subprocess.run([sys.executable, "-B", str(ROOT / ".agents/scripts/rinitrepo.py"),
                                 "--update", "--patch", '{"environment":{"platform":"copilot"}}'],
                                cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Copilot profile conflict", result.stderr)
        self.assertFalse((self.repo / "rflow.yml").exists())
        self.assertEqual("Custom judge", (self.repo / ".github/agents/rflow-judge.agent.md").read_text())

    def test_copilot_session_does_not_publish_profiles(self):
        with patch.dict(os.environ, {"RFLOW_PLATFORM": "copilot"}):
            self.assertEqual("copilot", self.setup_command()["environment"])
            self.assertFalse((self.repo / ".github").exists())
            self.assertEqual("claude-opus-5.5", resolve(self.repo)["roles"]["judge"]["model"])
            disabled = resolve(self.repo, project={"version": 1, "capabilities": {"model_selection": "disabled"}})
            self.assertTrue(all(role["model"] == "inherit" for role in disabled["roles"].values()))
            explicit = resolve(self.repo, project={"version": 1, "environment": {"platform": "generic"}})
            self.assertEqual("generic", explicit["environment"]["platform"])

    def assert_setup_error(self, message, *args):
        result = subprocess.run([sys.executable, "-B", str(ROOT / ".agents/scripts/rinitrepo.py"), *args],
                                cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn(message, result.stderr)

    def test_personal_copilot_switch_and_isolation(self):
        self.setup_command("--update", "--patch", '{"environment":{"platform":"copilot"},"models":{"judge":{"model":"team"}}}')
        agents = self.repo / ".github/agents"
        shared = {path: path.read_bytes() for path in self.repo.rglob("*")
                  if path.is_file() and ".git" not in path.parts}
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        for preset, planner, executor, judge in (
                ("laguna-gemma", "poolside/Laguna-S-2.1", "poolside/Laguna-S-2.1", "google/gemma-4-31B-it"),
                ("opus-sol", "claude-opus-5.5", "gpt-6.2-sol", "claude-opus-5.5")):
            example = ROOT / "docs/examples" / f"copilot-{preset}.yml"
            self.write("rflow.local.yml", example.read_text(encoding="utf-8"))
            preview = self.setup_command("--local-copilot", "--dry-run")
            self.assertEqual(5, len(preview["changes"]))
            if preset == "laguna-gemma":
                self.assertFalse(list(agents.glob("rflow-local-*")))
                self.assertEqual("disabled", resolve(self.repo)["capabilities"]["parallel_execution"])
            else:
                self.assert_setup_error("Missing or stale", "--validate")
            update = self.setup_command("--local-copilot", "--update")
            self.assertEqual(preview["changes"], update["changes"])
            self.assertFalse(self.setup_command("--local-copilot", "--dry-run")["changes"])
            self.assertEqual(1, update["execution"]["concurrency"])
            for role, name in update["copilot_agents"].items():
                path = self.repo / name
                header = yaml.safe_load(path.read_text().split("---", 2)[1])
                self.assertEqual("rflow-local-" + role.replace("_", "-"), header["name"])
                self.assertEqual({"judge": judge, "planner": planner}.get(role, executor), header["model"])
                self.assertEqual("required", header["model-policy"])
                if role == "judge":
                    self.assertEqual(["read", "search"], header["tools"])
            check = self.setup_command("--validate", "--role", "judge", "--available-model", judge)
            self.assertEqual(judge, check["role"]["requested"]["model"])
            self.assertNotIn("profile_mismatches", check)
            self.assert_setup_error("Unavailable model", "--local-copilot", "--validate",
                                    "--role", "executor", "--available-model", judge)
            self.assertEqual(shared, {path: path.read_bytes() for path in shared})
            self.assertEqual(b"", subprocess.check_output(
                ["git", "ls-files", "--others", "--exclude-standard"], cwd=self.repo))

    def test_personal_copilot_refuses_exposed_or_custom_files(self):
        self.write("rflow.local.yml", "version: 1\nenvironment: {platform: copilot}")
        args = ("--local-copilot", "--update")
        self.assert_setup_error("untracked and ignored", *args)
        self.assertFalse((self.repo / ".github").exists())
        self.write(".gitignore", "/rflow.local.yml\n/.github/agents/rflow-local-*.agent.md\n")
        judge = ".github/agents/rflow-local-judge.agent.md"
        self.write(judge, "Handwritten")
        self.assert_setup_error("profile conflict", *args)
        self.assertFalse((self.repo / ".github/agents/rflow-local-planner.agent.md").exists())
        subprocess.run(["git", "add", "-f", judge], cwd=self.repo, check=True)
        self.assert_setup_error("untracked and ignored", *args)
        self.assertEqual("Handwritten", (self.repo / judge).read_text())
        self.assert_setup_error("no shared patch", *args, "--patch", '{"version":1}')
        self.assertFalse((self.repo / "rflow.yml").exists())

    def test_catalog_profiles_and_single_checkout_selection(self):
        catalog = self.setup_command("list")
        self.assertEqual({"codex", "vscode-codex", "vscode-copilot", "copilot-desktop", "generic"},
                         set(catalog["configurations"]))
        self.write("rflow.yml", "version: 1\nenvironment: {platform: codex}\nexecution: {max_concurrency: 2}\n")
        self.write(".codex/agents/rflow-judge.toml", "unchanged")
        self.write(".github/agents/team.agent.md", "unchanged")
        self.setup_command("use", "codex-openai", "--dry-run")
        self.assertFalse((self.repo / "rflow.local.yml").exists())
        digests = set()
        for key, entry in catalog["configurations"].items():
            args = ("use", key, "--profile", "inherit")
            report = self.setup_command(*args)
            self.assertEqual(entry["adapter"], report["environment"])
            self.assertEqual(entry["host"], report["host"])
            self.assertEqual([], self.setup_command(*args, "--dry-run")["changes"])
            with patch.dict(os.environ, {"RFLOW_PLATFORM": "copilot"}):
                config = resolve(self.repo)
            self.assertEqual(key, config["configuration"])
            digests.add(execution_settings(config)["settings_sha256"])
            self.assertEqual(2 if entry["adapter"] != "copilot" else 1, config["execution"]["max_concurrency"])
            self.assertTrue(all(v["model"] == "inherit" for v in config["roles"].values()))
            self.assertEqual({"generic": 0, "copilot": 5, "codex": 4}[entry["adapter"]],
                             len(list(self.repo.rglob("rflow-local-*"))))
            self.assertEqual(5, len(self.setup_command("validate")["roles"]))
        self.assertEqual(5, len(digests))
        self.setup_command("reset")
        self.assertIsNone(resolve(self.repo)["configuration"])
        self.assertEqual("generic", resolve(self.repo)["environment"]["platform"])
        self.assertFalse(list(self.repo.rglob("rflow-local-*")))
        for name in (".codex/agents/rflow-judge.toml", ".github/agents/team.agent.md"):
            self.assertEqual("unchanged", (self.repo / name).read_text())

    def test_openweight_inventory_and_switching(self):
        args = ("use", "vscode-copilot-openweight", "--profile", "laguna-nemotron-gemma")
        self.assert_setup_error("verified provider IDs", *args)
        self.assertFalse((self.repo / ".gitignore").exists())
        args += ("--model", "laguna=local/Laguna-S-2.1", "--model", "gemma=Gemma 4 (local)",
                 "--model", "nemotron=local/nemotron")
        self.setup_command(*args)
        roles = self.setup_command("models")
        self.assertEqual("local/nemotron", roles["executor"]["model"])
        self.assertEqual("Gemma 4 (local)", roles["judge"]["model"])
        self.assertEqual("local/Laguna-S-2.1", roles["plan_orchestrator"]["model"])
        self.assertEqual("compact", resolve(self.repo)["context_mode"])
        self.assert_setup_error("Unavailable model", "validate", "--available-model", "local/nemotron")
        self.assertEqual("blocked", self.setup_command("doctor", "--available-model", "other")["status"])
        self.assertEqual("incomplete", self.setup_command("doctor")["installation"])
        self.setup_command("models", "--profile", "gemma")
        self.assertEqual("Gemma 4 (local)", resolve(self.repo)["roles"]["executor"]["model"])
        self.setup_command("use", "codex-openai", "--model", "openai=my-openai")
        agent = self.repo / ".codex/agents/rflow-local-judge.toml"
        self.assertEqual("my-openai", tomllib.loads(agent.read_text())["model"])
        self.assertNotIn("gemma", resolve(self.repo)["model_ids"])
        self.setup_command("use", "vscode-copilot-openweight", "--profile", "laguna-nemotron-gemma")
        self.assertEqual(roles, resolve(self.repo)["roles"])
        self.assertNotIn("local", subprocess.check_output(["git", "status", "--short"], cwd=self.repo, text=True))

    def test_catalog_extension_and_policy(self):
        self.write(".agents/model-profiles/new.yml", "version: 1\nid: new\ndefault: example\nroles: {}\n")
        entry = {"version": 1, "id": "new-client", "name": "New client", "host": "editor",
                 "adapter": "generic", "model_profiles": ["new"], "models": {"example": "provider/test"},
                 "defaults": {"context_mode": "standard", "model_profile": "new"}}
        self.write(".agents/configurations/new-client.yml", yaml.safe_dump(entry))
        self.setup_command("use", "new-client")
        self.assertEqual("provider/test", resolve(self.repo)["roles"]["executor"]["model"])
        self.assert_setup_error("choose a profile", "models", "--profile", "openai")
        self.write("rflow.yml", "version: 2\nexecution: {level: advanced, allow_fallback: false}")
        self.assert_setup_error("without fallback", "use", "copilot-desktop")
        self.assertEqual("new-client", resolve(self.repo)["configuration"])
        self.write(".agents/configurations/new-client.yml", yaml.safe_dump({**entry, "adapter": "bad"}))
        self.assert_setup_error("adapter", "list")

    def test_switch_guard_and_conflict(self):
        self.setup_command("use", "copilot-desktop")
        self.write("prompts/work/runs/r1/run.json", '{"phase":"working"}')
        self.assert_setup_error("Unfinished", "use", "generic")
        self.write("prompts/work/runs/r1/run.json", '{"phase":"terminal"}')
        name = ".github/agents/rflow-local-judge.agent.md"
        self.write(name, "custom")
        self.assert_setup_error("custom edits", "use", "generic")
        self.assertEqual("custom", (self.repo / name).read_text())
        self.assertEqual("copilot-desktop", resolve(self.repo)["configuration"])
        self.assertEqual("blocked", self.setup_command("doctor")["status"])

    def test_refuses_tracked_private_file_and_rolls_back_setup(self):
        self.write("rflow.local.yml", "version: 1\n")
        subprocess.run(["git", "add", "-f", "rflow.local.yml"], cwd=self.repo, check=True)
        self.assert_setup_error("untracked and ignored", "use", "copilot-desktop")
        self.assertEqual("version: 1\n", (self.repo / "rflow.local.yml").read_text())
        self.assertFalse((self.repo / "rflow.yml").exists())
        self.assertFalse((self.repo / ".gitignore").exists())

    def test_wizard_confirmation_and_reconcile(self):
        command = [sys.executable, "-B", str(ROOT / ".agents/scripts/rinitrepo.py"), "wizard"]
        for confirm in ("no", "yes"):
            result = subprocess.run(command, cwd=self.repo, input="1\n1\n" + confirm + "\n",
                                    text=True, capture_output=True)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Apply configuration?", result.stdout)
            self.assertEqual(confirm == "yes", (self.repo / "rflow.local.yml").exists())
        settings = yaml.safe_load((self.repo / "rflow.local.yml").read_text())
        self.assertEqual({"profile": "openai"}, settings["preferences"]["codex"])
        settings["preferences"]["codex"]["models"] = {"openai": "another"}
        self.write("rflow.local.yml", yaml.safe_dump(settings))
        self.assert_setup_error("Missing or stale", "validate")
        self.setup_command("update")
        self.assertEqual("another", self.setup_command("validate")["roles"]["judge"]["requested"]["model"])

    def test_selected_runtime_and_aliases(self):
        self.setup_command("use", "vscode-copilot-openweight", "--profile", "laguna-nemotron-gemma",
                           "--model", "laguna=local/planner", "--model", "gemma=local/reviewer",
                           "--model", "nemotron=local/worker")
        scripts = self.repo / ".agents/skills/_rflow_shared/scripts"
        shutil.copytree(SKILLS / "_rflow_shared/scripts", scripts)
        shutil.copy(SKILLS / "_rflow_shared/config.schema.json", scripts.parent)
        shutil.copytree(ROOT / ".agents/config", self.repo / ".agents/config")
        code = f"""
import sys
sys.path.insert(0, {str(scripts)!r})
from rflow_runtime.roles import parse_worker_runtime_invocation, worker_spawn_parameters, CONFIG
from rflow_config import execution_settings
request = parse_worker_runtime_invocation([])
assert request.worker_model == "nemotron"
params = worker_spawn_parameters(dict(worker_model=request.worker_model, worker_effort=request.worker_effort,
                                      settings=execution_settings(CONFIG)))
assert params["model"] == "local/worker", params
assert params["agent_type"] == "rflow-local-executor"
assert "reasoning_effort" not in params
"""
        subprocess.run([sys.executable, "-B", "-c", code], cwd=self.repo, check=True)

    def test_shared_policy_and_personal_selection_are_independent(self):
        self.write("rflow.yml", "version: 2\nlibrary: {mode: managed, provider: speckit}\n")
        self.write("rflow.local.yml", "version: 1\nfeatures: {specifications: false}\n")
        with self.assertRaisesRegex(ValueError, "shared"):
            resolve(self.repo)
        (self.repo / "rflow.local.yml").unlink()
        self.setup_command("init")
        shared = {name: (self.repo / name).read_bytes() for name in ("AGENTS.md", ".gitignore", "rflow.yml")}
        self.assertIn(b"Spec Kit", shared["AGENTS.md"])
        for name in ("copilot-desktop", "codex", "generic"):
            self.setup_command("use", name)
            self.assertTrue(resolve(self.repo)["features"]["specifications"])
            for path, body in shared.items():
                self.assertEqual(body, (self.repo / path).read_bytes())

    def test_active_run_protects_shared_edits_and_prior_ignore_rules(self):
        self.setup_command("--update", "--patch", '{"paths":{"prompts":"docs/tasks"}}')
        self.setup_command("use", "generic")
        original = (self.repo / "rflow.yml").read_bytes()
        path = "docs/tasks/work/runs/one/run.json"
        self.write(path, '{"phase":"working"}')
        move = '{"paths":{"prompts":"tasks"}}'
        for op in ("--dry-run", "--update"):
            for patch_value in (move, '{"execution":{"max_repairs":1}}'):
                self.assert_setup_error("Unfinished", op, "--patch", patch_value)
        self.assertEqual(original, (self.repo / "rflow.yml").read_bytes())
        self.write(path, '{"phase":"terminal","cleanup":"pending"}')
        self.assert_setup_error("Unfinished", "reset")
        self.write(path, '{"phase":"terminal","cleanup":"complete"}')
        self.setup_command("--update", "--patch", move)
        subprocess.run(["git", "check-ignore", "-q", "--", path], cwd=self.repo, check=True)
        self.write(path, '{"phase":"judging"}')
        self.assert_setup_error("Unfinished", "use", "codex")

    def test_codex_effort_is_consistent_across_consumers(self):
        self.setup_command("use", "codex")
        self.assert_setup_error("Unsupported pinned effort", "validate", "--available-effort", "medium")
        args = ("use", "codex", "--available-effort", "medium")
        preview = self.setup_command(*args, "--dry-run")
        result = self.setup_command(*args)
        self.assertEqual(preview["changes"], result["changes"])
        self.assertIn("inherit", result["notice"])
        config = resolve(self.repo)
        self.assertEqual("inherit", config["planner_effort_override"])
        self.assertEqual(config["roles"], self.setup_command("show", "--section", "settings")["roles"])
        for role, setting in config["roles"].items():
            self.assertEqual("inherit", setting["effort"])
            self.assertEqual(setting, result["roles"][role]["requested"])
        for path in (self.repo / ".codex/agents").glob("rflow-local-*.toml"):
            self.assertNotIn("model_reasoning_effort", tomllib.loads(path.read_text()))
        self.setup_command("validate", "--available-effort", "medium")
        self.assertEqual([], self.setup_command(*args, "--dry-run")["changes"])
        self.write("rflow.yml", "version: 2\nexecution: {allow_fallback: false}\n")
        self.assert_setup_error("Unsupported pinned effort", "use", "vscode-codex", "--available-effort", "medium")

    def test_preferences_remember_profiles_and_custom_assignments(self):
        args = ("use", "vscode-copilot", "--profile", "laguna-nemotron-gemma", "--model", "laguna=local/L",
                "--model", "nemotron=local/N", "--model", "gemma=local/G")
        self.setup_command(*args)
        before = execution_settings(resolve(self.repo))
        self.assertEqual([], self.setup_command("use", "vscode-copilot")["changes"])
        self.setup_command("use", "generic", "--profile", "custom", "--model", "default=provider/default",
                           "--model", "judge=provider/judge")
        roles = resolve(self.repo)["roles"]
        self.assertEqual("provider/default", roles["planner"]["model"])
        self.assertEqual("provider/judge", roles["judge"]["model"])
        self.setup_command("reset")
        self.setup_command("use", "vscode-copilot")
        self.assertEqual(before, execution_settings(resolve(self.repo)))
        self.assertEqual("local/N", resolve(self.repo)["roles"]["executor"]["model"])
        self.setup_command("use", "generic")
        self.assertEqual(roles, resolve(self.repo)["roles"])

    def test_legacy_selection_and_inactive_extension(self):
        self.write("rflow.local.yml", """version: 2
configuration: vscode-copilot-openweight
model_profile: laguna-gemma
models: {laguna: local/L, gemma: local/G}
model_ids: {codex-openai: {openai: my-model}}
""")
        before = self.setup_command("show")
        self.assertEqual("local/G", before["roles"]["judge"]["model"])
        self.assertEqual("compact", before["context_mode"])
        self.setup_command("use", "codex")
        self.assertEqual("my-model", resolve(self.repo)["roles"]["judge"]["model"])
        self.write(".agents/configurations/broken.yml", "invalid: [")
        self.assert_setup_error("invalid YAML", "list")
        self.setup_command("use", "vscode-copilot")
        self.assertEqual(before["roles"], resolve(self.repo)["roles"])
        self.assertEqual("vscode-copilot", yaml.safe_load((self.repo / "rflow.local.yml").read_text())["active"])

    def test_wizard_keep_and_readable_output(self):
        self.setup_command("use", "copilot-desktop")
        helper = [sys.executable, "-B", str(ROOT / ".agents/scripts/rinitrepo.py")]
        local = self.repo / "rflow.local.yml"
        before = local.read_bytes()
        result = subprocess.run([*helper, "wizard"], cwd=self.repo, text=True, input="\n",
                                capture_output=True, check=True)
        self.assertIn("Keep current settings", result.stdout)
        self.assertNotIn("Apply configuration?", result.stdout)
        self.assertEqual(before, local.read_bytes())
        self.assertIn("anthropic-openai", subprocess.check_output([*helper, "show", "--text"], cwd=self.repo, text=True))
        self.assertEqual("copilot-desktop", self.setup_command("show", "--json")["configuration"])

    def test_configuration_errors(self):
        for body in ["[", "version: 3", "version: 1\nversion: 1", "unknown: 1",
                     "version: 1\ninvalid: true", "version: 1\nmodels: {judge: {effort: extreme}}",
                     "version: 1\nexecution: {max_concurrency: false}",
                     "version: 1\npaths: {prompts: ../escape}",
                     "version: 1\npaths: {runtime: prompts/a}",
                     "version: 1\npaths: {reports: 'C:/projects'}",
                     "version: 1\nverification: {commands: {test: 'unsafe'}}",
                     "version: 1\ncapabilities: {multi_agent: disabled, parallel_execution: enabled}"]:
            self.write("rflow.yml", body)
            with self.subTest(body=body), self.assertRaises(ValueError):
                resolve(self.repo)

    def test_local_cannot_weaken_review(self):
        self.write("rflow.yml", "version: 1\nverification: {independent_review: required}")
        self.write("rflow.local.yml", "version: 1\nverification: {independent_review: preferred}")
        with self.assertRaises(ValueError):
            resolve(self.repo)

    def test_shared_execution_level_bounds_personal_and_invocation_preferences(self):
        full = dict.fromkeys(CAPS, True)
        for source in ("local", "overrides"):
            for shared, requested, fallback, expected in (
                ("standard", "auto", True, "standard"),
                ("basic", "advanced", True, None),
                ("advanced", "basic", False, None),
                ("advanced", "standard", True, "standard"),
                ("auto", "advanced", True, "advanced"),
            ):
                with self.subTest(source=source, shared=shared, requested=requested):
                    project = {"version": 1, "execution": {"level": shared, "allow_fallback": fallback}}
                    layer = {source: {"version": 1, "execution": {"level": requested}}}
                    if expected is None:
                        with self.assertRaisesRegex(ValueError, "execution.level"):
                            resolve(self.repo, project=project, **layer)
                    else:
                        config = resolve(self.repo, project=project, **layer)
                        self.assertEqual(expected, negotiate(config, full)["level"])

    def test_readme_generic_copy_install(self):
        for directory in ("scripts", "skills", "config"):
            shutil.copytree(ROOT / ".agents" / directory, self.repo / ".agents" / directory,
                            ignore=shutil.ignore_patterns("__pycache__"))
        install = (ROOT / "README.md").read_text(encoding="utf-8").split("## Install")[1].split("## ")[0]
        refresh = "python -B .agents/scripts/refresh_skill_discovery.py refresh"
        self.assertIn(refresh, install)
        for args in (["rinitrepo.py", "--dry-run"], ["rinitrepo.py"], ["rinitrepo.py", "use", "generic"],
                     ["rinitrepo.py", "--validate"],
                     ["refresh_skill_discovery.py", "refresh"], ["check_standalone.py"]):
            subprocess.run([sys.executable, "-B", ".agents/scripts/" + args[0], *args[1:]],
                           cwd=self.repo, check=True, stdout=subprocess.DEVNULL)
        self.assertFalse((self.repo / ".codex").exists())
        self.assertEqual("unverified", self.setup_command("doctor")["status"])

    def test_negotiation(self):
        full = dict.fromkeys(CAPS, True)
        config = resolve(self.repo)
        self.assertEqual("advanced", negotiate(config, full)["level"])
        self.assertEqual("basic", negotiate(config, {})["level"])
        for cap in CAPS:
            result = negotiate(config, dict(full, **{cap: False}))
            expected = "basic" if cap in ("multi_agent", "independent_context") else (
                "advanced" if cap == "model_selection" else "standard")
            self.assertEqual(expected, result["level"])
        self.write("rflow.yml", "version: 1\nverification: {independent_review: required}")
        self.assertIn("independent review", negotiate(resolve(self.repo), {})["blockers"])

    def test_unavailable_model_and_effort(self):
        config = resolve(self.repo, project={"version": 1, "models": {"default": "custom"}})
        result = role_settings(config, "judge", {}, ["other"], ["low"])
        self.assertTrue(result["blockers"])
        self.assertEqual("inherit", result["requested"]["effort"])
        self.assertTrue(result["notes"])
        self.assertTrue(role_settings(config, "executor", {"model_selection": False})["blockers"])

    def test_no_fallback_or_independent_context(self):
        config = resolve(self.repo, project={"version": 1, "execution": {"level": "advanced", "allow_fallback": False}})
        self.assertEqual(["advanced"], negotiate(config, {})["blockers"])
        disabled = resolve(self.repo, project={"version": 1, "capabilities": {"parallel_execution": "disabled"}})
        self.assertEqual(1, disabled["execution"]["max_concurrency"])
        self.assertEqual("standard", negotiate(disabled, dict.fromkeys(CAPS, True))["level"])

    def test_feature_and_check_settings(self):
        self.write("rflow-specs.yml", "existing: keep")
        self.assertFalse(self.setup_command("--dry-run")["features"]["specifications"])
        self.write("specs/001-login/spec.md", "# Account login")
        self.setup_command("--update", "--patch", '{"verification":{"commands":{"unit":["test","--fast"]}}}')
        config = resolve(self.repo)
        self.assertFalse(config["features"]["specifications"])
        self.assertFalse(config["features"]["benchmarks"])
        self.assertEqual(["test", "--fast"], config["verification"]["commands"]["unit"])
        self.assertEqual("existing: keep", (self.repo / "rflow-specs.yml").read_text())
        self.write("rflow.local.yml", "version: 1\nverification: {commands: {unit: [different]}}")
        with self.assertRaises(ValueError):
            resolve(self.repo)

    def test_language_detection(self):
        for name, content, command in (("pyproject.toml", "[tool.pytest]", "test_python"),
                                       ("package.json", '{"scripts":{"test":"example"}}', "test")):
            self.write(name, content)
            self.assertIn(command, self.setup_command("--dry-run")["discovery"]["suggested_commands"])
            (self.repo / name).unlink()

    def test_unsafe_symlink_is_rejected_before_writing(self):
        if os.name == "nt":
            self.skipTest("symlink privileges vary")
        (self.repo / ".gitignore").symlink_to(self.repo.parent / "elsewhere")
        with self.assertRaises(subprocess.CalledProcessError):
            self.setup_command()
        self.assertFalse((self.repo / "rflow.yml").exists())

    def test_resume_identity(self):
        state = {"settings": execution_settings(CONFIG)}
        effective_worker_runtime(state)
        state["settings"] = execution_settings(resolve(self.repo, project={"version": 1, "models": {"default": "different"}}))
        with self.assertRaises(ExecutionValidationError):
            effective_worker_runtime(state)

    def test_custom_layout_and_portable_client(self):
        for directory in ("_rflow_shared", "reditjson", "rexecplan", "rplan"):
            shutil.copytree(SKILLS / directory, self.repo / ".agents/skills" / directory,
                            ignore=shutil.ignore_patterns("tests", "__pycache__"))
        self.write("rflow.yml", """version: 1
environment: {platform: generic}
paths: {runtime: .local/state, prompts: docs/tasks, lessons: .local/state/notes}
models: {default: custom, executor: {model: fast}}
""")
        self.setup_command()
        self.repo = self.repo.rename(self.repo.with_name(self.repo.name + "-moved"))
        self.addCleanup(shutil.rmtree, self.repo)
        env = {**os.environ, "PATH": str(Path(sys.executable).parent), "RFLOW_PYTHON": sys.executable}
        client = str(self.repo / ".agents/skills/reditjson/scripts/reditjson_client.py")
        run_id = "smoke"
        short = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        ns = f"docs/tasks/.rflow/wt/{short}"
        folder = "docs/tasks/example/runs/smoke"
        def call(action, **kwargs):
            command = [sys.executable, client, action, "--full-run-id", run_id]
            if action != "request":
                command.extend(["--execution-kind", "plan", "--run-folder", folder, "--worktree-namespace", ns])
            return subprocess.run(command, cwd=self.repo, env=env, text=True,
                                  timeout=25, capture_output=True, **kwargs)
        code = """
import sys
sys.path[:0] = ['.agents/skills/'+k+'/scripts' for k in ['_rflow_shared','reditjson','rexecplan','rplan']]
from execution_runtime import worker_runtime_config, DEFAULT_SCHEMA_STORE
from worktree_lifecycle import central_root
from reditjson_engine import classify_path
from pathlib import Path
from rflow_project import CONFIG
assert worker_runtime_config()['worker_runtime_model'] == 'fast'
assert CONFIG['roles']['planner']['model'] == 'custom'
assert central_root('smoke').startswith('docs/tasks/.rflow/wt/')
assert classify_path(Path.cwd(),'docs/tasks/a/runs/smoke/run.json').protected
schema=DEFAULT_SCHEMA_STORE.validator('execution_run').schema
assert schema['properties']['run_folder']['pattern'].startswith('^docs/tasks/')
"""
        subprocess.run([sys.executable, "-c", code], cwd=self.repo, env=env, check=True)
        preflight = call("preflight")
        self.assertEqual(0, preflight.returncode, preflight.stderr)
        start = call("start")
        self.assertEqual(0, start.returncode, start.stderr)
        meta = json.loads(start.stdout)
        endpoint = Path(meta["endpoint_file"])
        try:
            self.assertTrue(endpoint.is_relative_to(self.repo / ".local/state"))
            env["REDITJSON_OWNER_TOKEN"] = "invalid"
            denied = call("request", input='{"mode":"status"}')
            self.assertEqual("worker_auth", json.loads(denied.stdout)["error"]["code"])
            env["REDITJSON_OWNER_TOKEN"] = meta["owner_token"]
            target = ns + "/impl/hello.json"
            (self.repo / target).parent.mkdir(parents=True)
            payload = json.dumps(dict(mode="replace", request_id="replace-example-001",
                                      target=target, expected_digest="absent", document={"hello": 1}))
            for _ in range(2):
                result = call("request", input=payload)
                self.assertEqual(0, result.returncode, result.stderr + result.stdout[:140])
            self.assertEqual({"hello": 1}, json.loads((self.repo / target).read_text()))
        finally:
            env["REDITJSON_OWNER_TOKEN"] = meta["owner_token"]
            call("request", input='{"mode":"shutdown"}', check=True)
            for _ in range(50):
                if not endpoint.exists():
                    break
                time.sleep(0.02)
            self.assertFalse(endpoint.exists())


if __name__ == "__main__":
    unittest.main()
