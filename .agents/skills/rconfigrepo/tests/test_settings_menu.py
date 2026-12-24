"""Exercise the real keyboard bindings using an in-memory terminal."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = ROOT / ".agents/scripts"
sys.path.insert(0, str(SCRIPTS))
from settings_menu import Preferences, Project, Setup, active, prefs, resolve, SKILLS
from terminal_menu import application, dialog, edit

DOWN, UP, HOME, END, ENTER = "\x1b[B", "\x1b[A", "\x1b[H", "\x1b[F", "\r"
CONFIRM = "s" + END + ENTER


class SettingsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.local = self.root / active.LOCAL
        self.shared = self.root / prefs.PROJECT

    def keys(self, menu, keys):
        with create_pipe_input() as pipe:
            ui = application(menu, input=pipe, output=DummyOutput())
            # Cancel if a regression leaves us on an unexpected screen.
            pipe.send_text(keys + "\x03")
            return ui.run()

    def initialize(self):
        self.keys(Setup(self.root), CONFIRM + END + ENTER)
        self.assertTrue(self.shared.exists())

    def test_setup_then_change_preference(self):
        result = self.keys(Setup(self.root), ENTER + HOME + ENTER + CONFIRM +
                           ENTER + ENTER + DOWN + ENTER + CONFIRM)
        self.assertIn("Saved", result)
        c = resolve(self.root)
        self.assertEqual(("codex", "openai"), (c["configuration"], c["model_profile"]))
        self.assertTrue(c["lessons"]["recording"])
        self.assertTrue((self.root / ".codex/agents/rflow-local-judge.toml").is_file())

    def test_cancel_discards_preview(self):
        self.keys(Setup(self.root), ENTER + HOME + ENTER + "s")
        self.assertEqual({".git"}, {p.name for p in self.root.iterdir()})
        self.initialize()
        before = self.shared.read_bytes()
        self.keys(Preferences(self.root), ENTER + ENTER + DOWN + ENTER + "s")
        self.assertEqual(before, self.shared.read_bytes())
        self.assertFalse(self.local.exists())

    def test_real_route_picker_and_reset(self):
        self.initialize()
        menu = Preferences(self.root)
        route = [f.title for f in menu.fields()["rfinalize"]].index("--route")
        path = DOWN * list(menu.fields()).index("rfinalize") + ENTER + DOWN * route + ENTER
        self.keys(menu, path + DOWN + ENTER + CONFIRM)
        self.assertEqual("direct", prefs.run(self.root, ["explain", "rfinalize", "--exec"])["values"]["route"])
        self.assertEqual("auto", prefs.run(self.root, ["explain", "rplan"])["values"]["route"])
        self.keys(Preferences(self.root), path + END + ENTER + CONFIRM)
        self.assertEqual("auto", prefs.run(self.root, ["explain", "rfinalize"])["values"]["route"])

    def test_input_edits_path(self):
        self.initialize()
        self.keys(Preferences(self.root), DOWN + ENTER + ENTER + "\x15engineering/prompts" + ENTER + CONFIRM)
        self.assertEqual("engineering/prompts", resolve(self.root)["paths"]["prompts"])

    def test_setup_custom_models_and_managed_selection(self):
        menu = Setup(self.root)
        menu.change(menu.fields()["Host and models"][0], "generic")
        menu.change(menu.fields()["Host and models"][1], "custom")
        fields = {f.key: f for f in menu.fields()["Host and models"]}
        menu.change(fields["library"], "managed")
        with self.assertRaisesRegex(ValueError, "provider IDs"):
            menu.review()
        menu.change(fields["models.default"], "team-model")
        menu.review()
        self.assertFalse(self.shared.exists())
        menu.save()
        self.assertEqual("team-model", resolve(self.root)["roles"]["executor"]["model"])
        self.assertEqual("managed", resolve(self.root)["library"]["mode"])
        self.assertEqual("readonly", Setup(self.root).fields()["Host and models"][-1].kind)

    def test_undo_host_drops_dependent_edits_only(self):
        menu = Setup(self.root)
        group = "Host and models"
        host = menu.fields()[group][0]
        menu.change(menu.fields()[group][-1], "managed")
        menu.change(host, "generic")
        menu.change(menu.fields()[group][1], "custom")
        menu.change(menu.fields()[group][2], "test-model")
        picker = edit(menu, host)
        first = next(picker)
        self.assertEqual("Undo change", first.rows[-1][0])
        with self.assertRaises(StopIteration):
            picker.send(len(first.rows) - 1)
        self.assertEqual({"library": "managed"}, menu.pending)
        self.assertFalse(self.local.exists())

    def test_back_from_setup_returns_to_preferences(self):
        flow = dialog(Preferences(self.root))
        first = next(flow)
        option = next(i for i, row in enumerate(first.rows) if row[0] == "Environment and models")
        self.assertEqual(Setup.title, flow.send(option).title)
        self.assertEqual(first.title, flow.send(None).title)
        self.assertFalse(self.shared.exists())

    def test_visible_options_and_scopes(self):
        self.initialize()
        key = "defaults.skills.rfinalize.route"
        prefs.run(self.root, ["set", key, "single", "--project"])
        prefs.run(self.root, ["set", key, "direct"])
        menu = Preferences(self.root)
        groups = menu.fields()
        for skill, names in SKILLS.items():
            self.assertEqual(set(names) - {"spec"}, {f.key.split(".")[-1] for f in groups[skill]})
        row = next(f for f in groups["rfinalize"] if f.key == key)
        self.assertEqual("direct", row.value)
        self.assertEqual(("auto", "direct", "single", "batch"), row.choices)
        menu.scope = prefs.PROJECT
        group = {f.key: f for f in menu.fields()["rfinalize"]}
        self.assertEqual("single", group[key].value)
        self.assertNotIn("defaults.skills.rfinalize.exec", group)

    def test_stale_preview_and_invalid_change_never_apply(self):
        self.initialize()
        menu = Preferences(self.root)
        menu.pending["execution.max_concurrency"] = 0
        with self.assertRaises(ValueError):
            menu.review()
        menu.pending["execution.max_concurrency"] = 2
        menu.review()
        self.shared.write_text("version: 2\n")
        with self.assertRaisesRegex(ValueError, "Files changed"):
            menu.save()
        self.assertEqual("version: 2\n", self.shared.read_text())

    def test_new_project_answers_do_not_write(self):
        menu = Project(self.root)
        result = self.keys(menu, ENTER + DOWN * 2 + ENTER + DOWN * 5 + ENTER + CONFIRM)
        self.assertEqual("create", result["intent"])
        self.assertEqual(6, result["answers"]["target_trl"])
        self.assertIn("scope", result["open_decisions"])
        self.assertEqual({".git"}, {p.name for p in self.root.iterdir()})

    def test_existing_project_requires_amendment_and_preserves_source(self):
        example = (ROOT / ".agents/skills/_rflow_shared/project_definition_contract.md").read_bytes()
        body = b"# Policy\n```rflow-project\n" + example.split(b"```rflow-project\n")[1].split(b"```")[0] + b"```\n"
        path = self.root / "specs/project.md"
        path.parent.mkdir()
        path.write_bytes(body)
        menu = Project(self.root)
        self.assertEqual("review", menu.intent)
        self.assertFalse(next(dialog(menu)).review)
        result = self.keys(menu, END + UP + ENTER + HOME + ENTER + DOWN * 2 + ENTER + DOWN + ENTER + CONFIRM)
        self.assertEqual("amend", result["intent"])
        self.assertEqual(7, result["answers"]["target_trl"])
        self.assertEqual([], result["open_decisions"])
        self.assertEqual(body, path.read_bytes())

    def test_project_constraints_and_source_change(self):
        menu = Project(self.root)
        menu.pending.update(target_trl=6, ultimate_target_trl=4)
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            menu.review()
        menu.pending.update(ultimate_target_trl=9)
        menu.review()
        (self.root / "specs").mkdir()
        (self.root / "specs/project.md").write_text("New definition")
        with self.assertRaisesRegex(ValueError, "definition changed"):
            menu.save()

    def test_multi_select_and_custom_deliverable(self):
        menu = Project(self.root)
        picker = edit(menu, menu.fields()["Scope and readiness targets"][1])
        next(picker)
        picker.send(0)
        picker.send(1)
        with self.assertRaises(StopIteration):
            picker.send(len(menu.disciplines) + 1)
        self.assertEqual(["software", "embedded"], menu.pending["disciplines"])
        add = edit(menu, menu.fields()["Deliverables"][-1])
        next(add)
        add.send("Interface agreement")
        with self.assertRaises(StopIteration):
            add.send("QA approves before integration")
        self.assertIn("Interface agreement", menu.review()["answers"]["deliverables"])

    def test_noninteractive_commands(self):
        for name in ("rinitrepo", "rconfigrepo", "rinitproject"):
            cmd = [sys.executable, "-B", str(SCRIPTS / (name + ".py")), "menu"]
            failed = subprocess.run(cmd, cwd=self.root, capture_output=True, input="", text=True)
            self.assertIn("own terminal", failed.stderr)
            index = subprocess.check_output([*cmd, "--json", "--group", "*"], cwd=self.root)
            self.assertTrue(json.loads(index)["groups"])
        self.assertEqual({".git"}, {p.name for p in self.root.iterdir()})


if __name__ == "__main__":
    unittest.main()
