"""Behavioral tests of the public settings and workflow boundaries."""
import copy
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
SKILLS = ROOT / ".agents/skills"
sys.path[:0] = [str(ROOT / ".agents/scripts"), str(SKILLS / "_rflow_shared/scripts"),
                str(SKILLS / "rplan/tests"), str(SKILLS / "rexec/scripts")]
import rconfigrepo as api
from rflow_config import SCHEMA, execution_settings, resolve
from rflow_flags import SKILLS as WORKFLOWS, defaults_schema, hint, resolve_flags
from rflow_runtime import lessons, roles
from rflow_runtime.documents import ExecutionValidationError
from test_direct_routing import router, routing_assessment
import direct_execution_runtime as direct


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / ".gitignore").write_text("/rflow.local.yml\n")
        self.local = self.root / "rflow.local.yml"
        self.shared = self.root / "rflow.yml"

    def command(self, *args):
        return api.run(self.root, list(args))

    def flags(self, *args):
        return self.command("explain", *args)["values"]

    def test_registry_matches_schema_and_discovery(self):
        self.assertEqual(defaults_schema(), json.loads(SCHEMA.read_text())["properties"]["defaults"])
        manifest = json.loads((ROOT / ".agents/skill_discovery_manifest.json").read_bytes())
        hints = {s["name"]: s["argument_hint"] for s in manifest["skills"]}
        self.assertIn("rconfigrepo", hints)
        for name in WORKFLOWS.keys() - {"rbench", "rexecspecs"}:
            self.assertIn(hint(name), hints[name])

    def test_precedence_reset_and_explain(self):
        self.command("set", "defaults.global.route", "single", "defaults.skills.rfinalize.route", "direct", "--project")
        self.command("set", "defaults.global.route", "auto")
        self.assertEqual("auto", self.flags("rfinalize", "--exec")["route"])
        self.command("set", "defaults.skills.rfinalize.route", "direct")
        self.assertEqual("direct", self.flags("rfinalize", "--exec")["route"])
        self.assertEqual("single", self.flags("rfinalize", "--exec", "--route", "single")["route"])
        self.assertIn("rflow.local.yml", self.command("explain", "route")["rfinalize"]["source"])
        self.command("reset", "defaults.skills.rfinalize.route")
        self.assertEqual("auto", self.flags("rfinalize", "--exec")["route"])
        self.command("reset")
        self.assertEqual("direct", self.flags("rfinalize", "--exec")["route"])
        self.assertEqual("single", self.flags("rplan")["route"])

    def test_personal_execution_is_reversible_and_spec_is_explicit(self):
        self.command("set", "defaults.global.exec", "true", "defaults.skills.rrefine.auto", "true")
        self.assertTrue(self.flags("rfinalize")["exec"])
        self.assertFalse(self.flags("rfinalize", "--no-exec")["exec"])
        self.assertFalse(self.flags("rfinalize", "--spec")["exec"])
        self.assertFalse(self.flags("rfinalize", "--plan")["exec"])
        self.assertFalse(self.flags("rplan", "--dry-run")["exec"])
        self.assertFalse(self.flags("rrefine", "--no-auto")["auto"])
        self.assertTrue(self.flags("rrefine")["auto"])
        with self.assertRaises(ValueError):
            self.command("set", "defaults.skills.rfinalize.spec", "true")

    def test_reject_shared_or_tracked_execution(self):
        for key in ("exec", "auto"):
            with self.assertRaises(ValueError):
                self.command("set", "defaults.global." + key, "true", "--project")
        self.shared.write_text("version: 1\ndefaults: {global: {exec: true}}")
        with self.assertRaises(ValueError):
            resolve(self.root)
        self.shared.write_text("version: 1\n")
        self.command("set", "defaults.global.exec", "true")
        subprocess.run(["git", "add", "-f", self.local.name], cwd=self.root, check=True)
        with self.assertRaises(ValueError):
            resolve(self.root)

    def test_dry_run_and_failed_request_write_nothing(self):
        original = (self.root / ".gitignore").read_bytes()
        args = ("set", "paths.prompts", "engineering/prompts", "lessons.recording", "true")
        self.assertTrue(self.command("--dry-run", *args)["dry_run"])
        with self.assertRaises(ValueError):
            self.command(*args, "defaults.global.route", "bad")
        self.assertFalse(self.local.exists() or self.shared.exists())
        self.assertEqual(original, (self.root / ".gitignore").read_bytes())
        self.command(*args)
        self.assertEqual("engineering/prompts", self.command("show", "paths")["prompts"])
        self.assertFalse(self.command(*args)["changes"])

    def test_rollback_and_old_prompt_preservation(self):
        prompt = self.root / "prompts/task.md"
        prompt.parent.mkdir()
        prompt.write_text("old")
        original = api.active.replace

        def fail_local(root, name, data):
            if name == "rflow.local.yml":
                raise OSError("simulated write failure")
            original(root, name, data)

        with patch.object(api.active, "replace", fail_local), self.assertRaises(OSError):
            self.command("set", "paths.prompts", "new", "lessons.recording", "false")
        self.assertEqual("/rflow.local.yml\n", (self.root / ".gitignore").read_text())
        self.assertFalse(self.shared.exists())
        self.command("set", "paths.prompts", "new")
        self.assertEqual("old", prompt.read_text())

    def test_frozen_run_settings_allow_future_preferences(self):
        run = self.root / "prompts/g/runs/a/run.json"
        run.parent.mkdir(parents=True)
        run.write_text('{"phase":"working"}')
        before = execution_settings(resolve(self.root))
        self.command("set", "defaults.global.model", "terra", "defaults.global.max_concurrency", "2",
                     "defaults.skills.rexecplan.assurance", "strict", "lessons.recording", "true")
        config = resolve(self.root)
        self.assertEqual(before, execution_settings(config))
        with patch.object(roles, "CONFIG", config):
            new = roles.parse_worker_runtime_invocation(["plan.md"])
            self.assertEqual("terra", new.worker_model)
            self.assertIn("--strict-judge", new.arguments)
            old = {"settings": before, "worker_model": "sol", "worker_effort": "low", "strict_judge": False}
            saved = roles.parse_worker_runtime_invocation(["resume", "run.json"], resume_state=old)
            self.assertEqual(("sol", "low"), (saved.worker_model, saved.worker_effort))
            self.assertNotIn("--strict-judge", saved.arguments)
            with self.assertRaises(ExecutionValidationError):
                roles.parse_worker_runtime_invocation(["resume", "run.json", "--assurance", "strict"], resume_state=old)
        with self.assertRaisesRegex(ValueError, "Unfinished"):
            self.command("set", "paths.prompts", "new")
        self.assertFalse(self.shared.exists())

    def test_lesson_controls_are_independent(self):
        self.command("set", "lessons.recording", "false", "lessons.retrieval", "true")
        record = self.root / lessons.PAIN_STORE_RELATIVE / "lesson.md"
        record.parent.mkdir(parents=True)
        record.write_text("previous observation")
        with patch.object(lessons, "CONFIG", resolve(self.root)):
            self.assertIsNone(lessons.record_lesson(self.root))
            self.assertEqual(record.read_text(), lessons.read_lesson(self.root, record.name, role="direct"))
            with self.assertRaises(ExecutionValidationError):
                lessons.read_lesson(self.root, record.name, role="judge")
        self.command("set", "lessons.retrieval", "false")
        with patch.object(lessons, "CONFIG", resolve(self.root)):
            self.assertIsNone(lessons.read_lesson(self.root, record.name, role="direct"))
        self.assertTrue(record.exists())

    def test_invalid_combinations_and_duplicate_aliases(self):
        for case in ("rplan --dry-run --exec", "rplan --route direct --assurance accept",
                     "rfinalize --exec --save", "rfinalize --spec --no-save",
                     "rplan --single --route auto", "rexec --verify --assurance verify",
                     "rexecbatch --max-concurrency 0", "rexecplan --unknown",
                     "rexecplan --strict-judge --strict-judge", "rplan --plan-group ../escape"):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.flags(*case.split())

    def test_legacy_shortcuts_and_direct_source_preservation(self):
        self.assertEqual(self.flags("rfinalize", "--direct"), self.flags("rfinalize", "--exec", "--route", "direct"))
        self.assertEqual(self.flags("rfinalize", "--plan-exec"), self.flags("rfinalize", "--exec"))
        self.command("set", "defaults.skills.rexec.fix_cycles", "2")
        with patch.object(direct, "CONFIG", resolve(self.root)):
            result = direct.parse_rexec_text("rexec --assurance verify ## Objective\n--fix-cycles 3")
            self.assertEqual(2, result.fix_cycles)
            self.assertTrue(result.verify)
            self.assertEqual("## Objective\n--fix-cycles 3", result.source)

    def test_router_binds_options_and_rejects_unproven_batch(self):
        draft = routing_assessment()
        for key in ("selected_route", "base_route"):
            del draft[key]
        draft["recommendation"] = {"reason": "test", "task_complexity": "medium"}
        draft["workflow_options"] = ["--route", "single", "--assurance", "strict", "--model", "terra"]
        result, _ = router._compose(draft, False, "prompts/p.md")
        self.assertEqual("rexecplan --assurance strict --model terra prompts/p.md",
                         router.recommendation_projection(result)["execution"])
        changed = copy.deepcopy(result)
        changed["recommendation"]["execution"] = "rexecplan prompts/p.md"
        with self.assertRaises(router.RoutingError):
            router.decide_route(changed)
        draft["workflow_options"] = ["--route", "batch"]
        with self.assertRaisesRegex(router.RoutingError, "independence"):
            router._compose(draft, False, "prompts/batch-index.md")

    def test_policy_and_scopes(self):
        self.command("set", "verification.independent_review", "required")
        with self.assertRaises(ValueError):
            self.command("set", "defaults.skills.rexec.assurance", "development")
        with self.assertRaises(ValueError):
            self.command("set", "paths.prompts", "elsewhere", "--local")
        with self.assertRaises(ValueError):
            self.command("set", "defaults.skills.rexec.route", "direct")


if __name__ == "__main__":
    unittest.main()
