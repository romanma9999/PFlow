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
sys.path.insert(0, str(SKILLS / "_pflow_shared/scripts"))
from pflow_config import execution_policy, CAPS, role_settings, execution_settings, negotiate, resolve
from execution_runtime import ExecutionValidationError, effective_worker_runtime, CONFIG


class PortableTests(unittest.TestCase):
    def test_machine_requests_and_origins(self):
        self.setup_command()
        shared = (self.repo / "pflow.yml").read_bytes()
        for preset, judge in (("copilot-opus-sol", "claude-opus-5.5"),
                              ("copilot-laguna-gemma", "google/gemma-4-31B-it")):
            args = ("--local-copilot", "--personal-preset", preset, "--personal-patch",
                    '{"capabilities":{"parallel_execution":"disabled"}}')
            before = self.setup_command("--dry-run", *args)
            self.assertEqual(before["changes"], self.setup_command("--update", *args)["changes"])
            self.assertFalse(self.setup_command("--dry-run", *args)["changes"])
            self.assertEqual(judge, self.setup_command("--show-config", "--section", "roles")["judge"]["model"])
            source = self.setup_command("--show-config", "--section", "origins")
            self.assertEqual("pflow.local.yml", source["explicit"]["models.judge.model"])
            self.assertEqual(shared, (self.repo / "pflow.yml").read_bytes())
            self.setup_command("--validate", "--local-copilot")

    def test_recovery_policy(self):
        from copy import deepcopy
        legacy = execution_settings(CONFIG, legacy=True)
        effective_worker_runtime({"settings": legacy})
        changed = deepcopy(CONFIG)
        changed["paths"]["reports"] = "new-reports"
        effective_worker_runtime({"settings": execution_settings(changed)})
        with self.assertRaises(ExecutionValidationError):
            effective_worker_runtime({"settings": execution_settings(changed, legacy=True)})
        changed["execution"]["max_concurrency"] = 1
        effective_worker_runtime({"settings": execution_settings(changed)})
        changed["execution"]["max_repairs"] = 0
        with self.assertRaises(ExecutionValidationError):
            effective_worker_runtime({"settings": execution_settings(changed)})

    def test_level_ceiling_and_strict_fallback(self):
        for ceiling, level in (("basic", "advanced"), ("standard", "auto"), ("advanced", "basic")):
            project = {"version": 1, "execution": {"level": ceiling, "allow_fallback": False}}
            for key in ("local", "overrides"):
                with self.assertRaises(ValueError):
                    resolve(self.repo, project=project, **{key: {"version": 1, "execution": {"level": level}}})

    def test_route_readiness(self):
        config = resolve(self.repo, project={"version": 1, "environment": {"platform": "generic"}})
        self.assertEqual(["direct"], execution_policy(config, {})["eligible_routes"])
        full = dict.fromkeys(CAPS, True)
        for route in ("single", "independent_batch", "verify"):
            self.assertFalse(execution_policy(config, full, route=route)["blockers"])
            self.assertTrue(execution_policy(config, {}, route=route)["blockers"])
        full["persistent_agents"] = False
        self.assertEqual(["direct", "verify"], execution_policy(config, full)["eligible_routes"])
        config["verification"]["independent_review"] = "required"
        self.assertTrue(execution_policy(config, full, route="direct")["blockers"])

    def test_missing_role_without_role_filter(self):
        self.setup_command("--update", "--patch", '{"environment":{"platform":"copilot"}}')
        with self.assertRaises(subprocess.CalledProcessError):
            self.setup_command("--validate", "--available-model", "gpt-6.2-sol")
        self.setup_command("--validate", "--available-model", "gpt-6.2-sol", "--available-model", "claude-opus-5.5")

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
            [sys.executable, "-B", str(ROOT / ".agents/scripts/pinitrepo.py"), *args],
            cwd=self.repo, text=True))

    def test_empty_dry_run_and_idempotent_setup(self):
        self.assertIn("pflow.yml", self.setup_command("--dry-run")["changes"])
        self.assertEqual([".git"], os.listdir(self.repo))
        self.setup_command()
        self.assertFalse((self.repo / "specs").exists())
        self.assertFalse((self.repo / ".codex").exists())
        self.assertFalse(self.setup_command("--update")["changes"])
        before = {p: p.read_bytes() for p in self.repo.iterdir() if p.is_file()}
        self.setup_command("--validate")
        self.assertEqual("inherit", self.setup_command("--show-config")["roles"]["judge"]["model"])
        self.assertEqual(before, {p: p.read_bytes() for p in self.repo.iterdir() if p.is_file()})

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
        self.write("pflow.yml", "version: 1\nmodels: {default: primary, orchestrator: {effort: low}}")
        self.write("pflow.local.yml", "version: 1\nmodels: {executor: {model: cheap}}")
        roles = resolve(self.repo, overrides={"version": 1, "models": {"executor": {"effort": "high"}}})["roles"]
        self.assertEqual({"model": "cheap", "effort": "high"}, roles["executor"])
        self.assertEqual("primary", roles["judge"]["model"])
        self.assertEqual("low", roles["batch_orchestrator"]["effort"])

    def test_codex_generation_and_update(self):
        self.write("pflow.local.yml", "version: 1\nmodels: {judge: {model: personal}}")
        self.setup_command("--update", "--patch", '{"environment":{"platform":"codex"},"models":{"default":"project"}}')
        path = self.repo / ".codex/agents/pflow-judge.toml"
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
        self.write("pflow.local.yml", "version: 1\nmodels: {judge: {model: personal}}")
        preview = self.setup_command("--dry-run", "--patch", patch)
        agents = self.repo / ".github/agents"
        self.assertFalse(list(agents.glob("pflow-*")))
        self.assertEqual(preview["changes"], self.setup_command("--update", "--patch", patch)["changes"])
        self.assertFalse(self.setup_command("--dry-run")["changes"])
        self.assertFalse((self.repo / ".codex").exists())
        self.assertEqual("Keep this", (agents / "team.agent.md").read_text())
        roles = resolve(self.repo, local={})["roles"]
        self.assertEqual(5, len(list(agents.glob("pflow-*.agent.md"))))
        for role, setting in roles.items():
            name = "pflow-" + role.replace("_", "-")
            profile = (agents / (name + ".agent.md")).read_text()
            header = yaml.safe_load(profile.split("---", 2)[1])
            self.assertEqual(name, header["name"])
            self.assertEqual(setting["model"], header["model"])
            if role == "judge":
                self.assertEqual(["read", "search"], header["tools"])
            self.assertEqual(role.endswith("_orchestrator"), "agent" in header["tools"])
        self.assertEqual(["judge"], self.setup_command("--validate")["profile_mismatches"])
        self.setup_command("--update", "--patch", '{"models":{"executor":{"model":"inherit"}}}')
        self.assertNotIn("model:", (agents / "pflow-executor.agent.md").read_text())
        self.assertFalse(self.setup_command("--update")["changes"])

    def test_copilot_preserves_profile_conflict(self):
        self.write(".github/agents/pflow-judge.agent.md", "Custom judge")
        result = subprocess.run([sys.executable, "-B", str(ROOT / ".agents/scripts/pinitrepo.py"),
                                 "--update", "--patch", '{"environment":{"platform":"copilot"}}'],
                                cwd=self.repo, capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Copilot profile conflict", result.stderr)
        self.assertFalse((self.repo / "pflow.yml").exists())
        self.assertEqual("Custom judge", (self.repo / ".github/agents/pflow-judge.agent.md").read_text())

    def test_copilot_session_does_not_publish_profiles(self):
        with patch.dict(os.environ, {"PFLOW_PLATFORM": "copilot"}):
            self.assertEqual("copilot", self.setup_command()["environment"])
            self.assertFalse((self.repo / ".github").exists())
            self.assertEqual("claude-opus-5.5", resolve(self.repo)["roles"]["judge"]["model"])
            disabled = resolve(self.repo, project={"version": 1, "capabilities": {"model_selection": "disabled"}})
            self.assertTrue(all(role["model"] == "inherit" for role in disabled["roles"].values()))
            explicit = resolve(self.repo, project={"version": 1, "environment": {"platform": "generic"}})
            self.assertEqual("generic", explicit["environment"]["platform"])

    def assert_setup_error(self, message, *args):
        result = subprocess.run([sys.executable, "-B", str(ROOT / ".agents/scripts/pinitrepo.py"), *args],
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
            self.write("pflow.local.yml", example.read_text(encoding="utf-8"))
            preview = self.setup_command("--local-copilot", "--dry-run")
            self.assertEqual(5, len(preview["changes"]))
            if preset == "laguna-gemma":
                self.assertFalse(list(agents.glob("pflow-local-*")))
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
                self.assertEqual("pflow-local-" + role.replace("_", "-"), header["name"])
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
        self.write("pflow.local.yml", "version: 1\nenvironment: {platform: copilot}")
        args = ("--local-copilot", "--update")
        self.assert_setup_error("untracked and ignored", *args)
        self.assertFalse((self.repo / ".github").exists())
        self.write(".gitignore", "/pflow.local.yml\n/.github/agents/pflow-local-*.agent.md\n")
        judge = ".github/agents/pflow-local-judge.agent.md"
        self.write(judge, "Handwritten")
        self.assert_setup_error("profile conflict", *args)
        self.assertFalse((self.repo / ".github/agents/pflow-local-planner.agent.md").exists())
        subprocess.run(["git", "add", "-f", judge], cwd=self.repo, check=True)
        self.assert_setup_error("untracked and ignored", *args)
        self.assertEqual("Handwritten", (self.repo / judge).read_text())
        self.assert_setup_error("no shared patch", *args, "--patch", '{"version":1}')
        self.assertFalse((self.repo / "pflow.yml").exists())

    def test_configuration_errors(self):
        for body in ["[", "version: 2", "version: 1\nversion: 1", "unknown: 1",
                     "version: 1\ninvalid: true", "version: 1\nmodels: {judge: {effort: extreme}}",
                     "version: 1\nexecution: {max_concurrency: false}",
                     "version: 1\npaths: {prompts: ../escape}",
                     "version: 1\npaths: {runtime: prompts/a}",
                     "version: 1\npaths: {reports: 'C:/projects'}",
                     "version: 1\nverification: {commands: {test: 'unsafe'}}",
                     "version: 1\ncapabilities: {multi_agent: disabled, parallel_execution: enabled}"]:
            self.write("pflow.yml", body)
            with self.subTest(body=body), self.assertRaises(ValueError):
                resolve(self.repo)

    def test_local_cannot_weaken_review(self):
        self.write("pflow.yml", "version: 1\nverification: {independent_review: required}")
        self.write("pflow.local.yml", "version: 1\nverification: {independent_review: preferred}")
        with self.assertRaises(ValueError):
            resolve(self.repo)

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
        self.write("pflow.yml", "version: 1\nverification: {independent_review: required}")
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
        self.write("pflow-specs.yml", "existing: keep")
        self.assertFalse(self.setup_command("--dry-run")["features"]["specifications"])
        self.write("specs/001-login/spec.md", "# Account login")
        self.setup_command("--update", "--patch", '{"verification":{"commands":{"unit":["test","--fast"]}}}')
        config = resolve(self.repo)
        self.assertTrue(config["features"]["specifications"])
        self.assertFalse(config["features"]["benchmarks"])
        self.assertEqual(["test", "--fast"], config["verification"]["commands"]["unit"])
        self.assertEqual("existing: keep", (self.repo / "pflow-specs.yml").read_text())
        self.write("pflow.local.yml", "version: 1\nverification: {commands: {unit: [different]}}")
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
        self.assertFalse((self.repo / "pflow.yml").exists())

    def test_resume_identity(self):
        state = {"settings": execution_settings(CONFIG)}
        effective_worker_runtime(state)
        state["settings"] = execution_settings(resolve(self.repo, project={"version": 1, "models": {"default": "different"}}))
        with self.assertRaises(ExecutionValidationError):
            effective_worker_runtime(state)

    def test_custom_layout_and_portable_client(self):
        for directory in ("_pflow_shared", "peditjson", "pexecplan", "pplan"):
            shutil.copytree(SKILLS / directory, self.repo / ".agents/skills" / directory,
                            ignore=shutil.ignore_patterns("tests", "__pycache__"))
        self.write("pflow.yml", """version: 1
environment: {platform: generic}
paths: {runtime: .local/state, prompts: docs/tasks, lessons: .local/state/notes}
models: {default: custom, executor: {model: fast}}
""")
        self.setup_command()
        self.repo = self.repo.rename(self.repo.with_name(self.repo.name + "-moved"))
        self.addCleanup(shutil.rmtree, self.repo)
        env = {**os.environ, "PATH": str(Path(sys.executable).parent), "PFLOW_PYTHON": sys.executable}
        client = str(self.repo / ".agents/skills/peditjson/scripts/peditjson_client.py")
        run_id = "smoke"
        short = hashlib.sha256(run_id.encode()).hexdigest()[:16]
        ns = f"docs/tasks/.pflow/wt/{short}"
        folder = "docs/tasks/example/runs/smoke"
        def call(action, **kwargs):
            command = [sys.executable, client, action, "--full-run-id", run_id]
            if action != "request":
                command.extend(["--execution-kind", "plan", "--run-folder", folder, "--worktree-namespace", ns])
            return subprocess.run(command, cwd=self.repo, env=env, text=True,
                                  timeout=25, capture_output=True, **kwargs)
        code = """
import sys
sys.path[:0] = ['.agents/skills/'+k+'/scripts' for k in ['_pflow_shared','peditjson','pexecplan','pplan']]
from execution_runtime import worker_runtime_config, DEFAULT_SCHEMA_STORE
from worktree_lifecycle import central_root
from peditjson_engine import classify_path
from pathlib import Path
from pflow_project import CONFIG
assert worker_runtime_config()['worker_runtime_model'] == 'fast'
assert CONFIG['roles']['planner']['model'] == 'custom'
assert central_root('smoke').startswith('docs/tasks/.pflow/wt/')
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
            env["PEDITJSON_OWNER_TOKEN"] = "invalid"
            denied = call("request", input='{"mode":"status"}')
            self.assertEqual("worker_auth", json.loads(denied.stdout)["error"]["code"])
            env["PEDITJSON_OWNER_TOKEN"] = meta["owner_token"]
            target = ns + "/impl/hello.json"
            (self.repo / target).parent.mkdir(parents=True)
            payload = json.dumps(dict(mode="replace", request_id="replace-example-001",
                                      target=target, expected_digest="absent", document={"hello": 1}))
            for _ in range(2):
                result = call("request", input=payload)
                self.assertEqual(0, result.returncode, result.stderr + result.stdout[:140])
            self.assertEqual({"hello": 1}, json.loads((self.repo / target).read_text()))
        finally:
            env["PEDITJSON_OWNER_TOKEN"] = meta["owner_token"]
            call("request", input='{"mode":"shutdown"}', check=True)
            for _ in range(50):
                if not endpoint.exists():
                    break
                time.sleep(0.02)
            self.assertFalse(endpoint.exists())


if __name__ == "__main__":
    unittest.main()
