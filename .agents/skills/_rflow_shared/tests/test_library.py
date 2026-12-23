"""Offline lifecycle tests with disposable product repositories."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import yaml

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from library import Library, compare, progressive_search
from library_change import prepare
from library_identity import trace, verify_links
from rflow_config import resolve
from speckit import Project

MANAGED = "version: 2\nlibrary: {mode: managed, provider: speckit}\n"
ADOPTION = {"owner": "Systems", "reason": "Adopt controlled sources", "constitution": "# Reviewed rules\n"}
CONTRACT = (SCRIPTS.parent / "project_definition_contract.md").read_text(encoding="utf-8")
PROJECT_BLOCK = "```rflow-project" + CONTRACT.split("```rflow-project")[1].split("```")[0] + "```\n"
SYSTEM = """# Cold storage

| ID | Requirement | Owner |
|---|---|---|
| SYS-01 | Raise an alarm above 8 °C | Product |

| ID | Requirement | SYS parents | Contracts |
|---|---|---|---|
| EL-01 | Sample a calibrated sensor | 01 | IF-01 |
| SW-01 | Deliver alarm within 5 s | 01 | IF-01 |

| Contract | Owner | Consumers | Version |
|---|---|---|---|
| IF-01 | EL | SW | 1 |

| SYS parent | Detailed requirements |
|---|---|
| SYS-01 | EL-01, SW-01 |

| Case | Lead | Verifies |
|---|---|---|
| V-01 | QA | EL-01, SW-01 |
"""


class LibraryTests(unittest.TestCase):
    def setUp(self):
        scratch = SCRIPTS.parents[3] / ".runtime/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.put("README.md", "# Fixture")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "Fixture")

    def publish(self, action, request):
        before = self.git("rev-parse", "HEAD")
        library = Library(self.root)
        preview = prepare(library, request, action)
        self.assertNotIn("candidate", preview)
        self.assertFalse(preview["blockers"])
        result = prepare(library, request, action, preview["digest"])
        self.assertEqual(before, self.git("rev-parse", "HEAD"))
        self.assertFalse(self.git("status", "--porcelain"))
        self.git("merge", "--ff-only", result["candidate"])
        return result

    def test_pure_search_without_provider_or_spec_kit(self):
        self.put("specs/001-native/spec.md", "- FR-001: A\n- FR-001: B\nTest: incomplete")
        self.put("specs/old/limits.md", "Emergency cooling")
        self.put(".specify/irrelevant.md", "# Other")
        code = """import sys
sys.path.insert(0, sys.argv[1])
sys.modules['speckit_provider'] = None
sys.modules['speckit'] = None
from library import Library
lib = Library('.')
assert lib.provider is None and not lib.receipt['nodes'] and not lib.receipt['blockers']
assert lib.search('cooling')['matches'][0]['path'] == 'specs/old/limits.md'
"""
        subprocess.run([sys.executable, "-B", "-c", code, str(SCRIPTS)], cwd=self.root, check=True)
        with self.assertRaisesRegex(ValueError, "managed"):
            prepare(Library(self.root), {}, "propose")

    def helper(self, *args, status=0):
        command = [sys.executable, "-B", str(SCRIPTS / "library.py"), "--root", str(self.root), *args]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(status, result.returncode, result.stderr or result.stdout)
        return result.stderr if status == 2 else json.loads(result.stdout)

    def test_progressive_recall_and_context(self):
        from unittest.mock import patch

        self.put("rflow.yml", "version: 2\npaths: {specs: policy}\n")
        index = "map.md"
        self.put(index, "| Alarm | policy/limits.md |\n")
        self.put("policy/limits.md", "# Temperature\nTrip above 8 C.\n")
        self.put("policy/field/a.markdown", "# Calibration\nSuppress alarm during service.\n")
        for i in range(250):
            self.put(f"policy/notes/{i}.md", "Separate domain.\n" * 100)
        config = resolve(self.root)
        baseline = Library(self.root)
        # Prove the progressive path skips eager document loads and receipt generation.
        with (patch.object(Path, "read_bytes", side_effect=AssertionError("eager load")),
                patch.object(Library, "describe", side_effect=AssertionError("receipt"))):
            page = progressive_search(self.root, config, "alarm", 0, index)
        self.assertEqual(page, self.helper("search", "alarm", "--progressive", "--index", index))
        self.assertEqual(252, page["files_searched"])
        self.assertNotIn("revision", page)
        self.assertEqual([("policy/limits.md", True), ("policy/field/a.markdown", False)],
                         [(hit["path"], hit["index_hint"]) for hit in page["matches"]])
        self.assertIn("Suppress alarm", page["matches"][1]["excerpt"])
        context = sum(len(hit["excerpt"].encode()) for hit in page["matches"])
        print(f"Discovery: {len(baseline.docs)} files, {sum(map(len, baseline.docs.values()))} source bytes, "
              f"{len(page['matches'])} passages, {context} excerpt bytes")
        self.assertLess(context, 400)
        self.assertIsNone(page["next"])

    def test_progressive_fallback_pagination_and_gaps(self):
        search = ("search", "cooling", "--progressive")
        self.assertEqual(0, self.helper(*search)["total"])
        for i in range(21):
            self.put(f"specs/{i}.md", "prefix " * 50 + "cooling\ncooling\n")
        page = self.helper(*search)
        self.assertEqual(20, page["next"])
        self.assertIn("cooling", page["matches"][0]["excerpt"])
        last = self.helper(*search, "--offset", str(page["next"]))
        self.assertIsNone(last["next"])
        self.assertEqual(21, len({hit["path"] for hit in page["matches"] + last["matches"]}))
        for contents in (None, "Cooling specs/absent.md"):
            if contents:
                self.put("specs/map.md", contents)
            result = self.helper(*search, "--index", "specs/map.md", status=1)
            self.assertTrue(result["blockers"])
            self.assertEqual(21, result["total"])
        self.assertIn("Unsafe", self.helper(*search, "--index", "../map.md", status=2))
        self.assertIn("Offset", self.helper(*search, "--offset", "-1", status=2))
        self.assertIn("--progressive", self.helper("search", "a", "--index", "map.md", status=2))
        self.put("rflow.yml", MANAGED)
        self.assertIn("pure only", self.helper(*search, status=2))
        self.assertIn("revision", self.helper("search", "cooling"))

    def exercise_publication(self, managed):
        flags = [] if managed else ["--pure"]
        if managed:
            self.put("rflow.yml", MANAGED)
        self.put(".gitignore", "/request.yml\n/before.json\n")
        self.commit()
        spec = "specs/sensor/spec.md"
        check = "specs/check.md"
        source = ("- FR-001: Signal above 8 C\n- SC-001: Deliver within 5 s\n"
                  "Test: V-01 | specs/check.md | sensor/FR-001, sensor/SC-001\n" if managed
                  else "Signal above 8 C. Deliver within 5 s.")
        request = {"owner": "Team", "reason": "Publish warning rule",
                   "edits": [{"path": spec, "new": source}, {"path": check, "new": "Verify above 8 C within 5 s."}]}
        command = ["propose", "request.yml", *flags]
        self.put("request.yml", yaml.safe_dump(request))
        initial = self.git("rev-parse", "HEAD")
        preview = self.helper(*command)
        self.assertIn("--- /dev/null", preview["diff"])
        self.assertNotIn("candidate", preview)
        self.assertEqual(initial, self.git("rev-parse", "HEAD"))
        self.assertFalse((self.root / "specs").exists())
        self.assertIn("Stale", self.helper(*command, "--approve", "wrong", status=2))
        self.assertFalse(self.git("status", "--porcelain"))
        if managed:
            self.assertIn("pure", self.helper(*command, "--pure", status=2))
        else:
            self.assertIn("managed", self.helper("propose", "request.yml", status=2))
        self.put("README.md", "New base")
        self.commit()
        self.assertIn("Stale", self.helper(*command, "--approve", preview["digest"], status=2))
        self.assertFalse((self.root / "specs").exists())

        def publish():
            pending = self.helper(*command)
            result = self.helper(*command, "--approve", pending["digest"])
            candidate = result.pop("candidate")
            self.assertEqual(pending, result)
            self.assertEqual(pending["base"], self.git("rev-parse", "HEAD"))
            self.assertEqual(pending["base"], self.git("rev-parse", candidate + "^"))
            self.assertFalse(self.git("status", "--porcelain"))
            self.git("merge", "--ff-only", candidate)
            self.assertEqual({spec, check}, set(self.git("diff", "--name-only", "HEAD^").splitlines()))

        publish()
        self.assertEqual(source, (self.root / spec).read_text())
        if managed:
            self.assertFalse(self.helper("verify-links")["blockers"])
            project = Project(self.root)
            self.assertEqual("missing", project.sync("sensor", "create")["state"])
            project.sync("sensor", "create", True)
            self.commit()
        before = self.helper("inspect")
        self.put("before.json", json.dumps(before))
        request["edits"] = [{"path": name, "old": "5 s", "new": "3 s"} for name in (spec, check)]
        self.put("request.yml", yaml.safe_dump(request))
        publish()
        self.assertEqual(source.replace("5 s", "3 s"), (self.root / spec).read_text())
        if managed:
            audit = self.helper("audit", "before.json")
            self.assertEqual(["sensor/SC-001"], audit["identities"]["changed"])
            self.assertFalse(self.helper("check", audit["after"])["blockers"])
            self.assertEqual("stale", project.sync("sensor", "update")["state"])
            self.assertFalse(self.git("status", "--porcelain"))
            index = project.sync("sensor", "update", True)["index"]
            self.assertEqual("current", project.sync("sensor", "status")["state"])
            self.assertEqual(index, self.git("diff", "--name-only"))
            self.assertFalse(list((self.root / "prompts").rglob("plan-*.md")))
        else:
            self.assertFalse((self.root / "prompts").exists())
            self.assertFalse((self.root / "rflow.yml").exists())
            self.assertFalse((self.root / ".rflow-retired.json").exists())

    def test_pure_git_publication(self):
        self.exercise_publication(False)

    def test_managed_git_publication(self):
        self.exercise_publication(True)

    def test_native_requires_pinned_kit_and_managed_mode(self):
        self.put(".gitignore", "/.runtime/\n")
        self.commit()
        self.assertIn("managed mode", self.helper("native-stage", "alarm", status=2))
        self.put("rflow.yml", MANAGED)
        self.commit()
        self.assertIn("pinned Spec Kit", self.helper("native-stage", "alarm", status=2))
        self.assertIn("feature folder", self.helper("native-stage", "../alarm", status=2))
        self.assertFalse((self.root / ".runtime").exists())

    def test_engineering_bootstrap_after_constitution(self):
        self.put("rflow.yml", MANAGED.replace("speckit", "speckit, engineering: true"))
        self.put(".specify/memory/constitution.md", "# Reviewed principles")
        self.assertEqual(Library(self.root).receipt["nodes"], {})
        self.put("specs/alarm/spec.md", "# No requirements")
        with self.assertRaisesRegex(ValueError, "reciprocal matrix"):
            Library(self.root)
        self.put("specs/alarm/spec.md", SYSTEM)
        self.assertIn("SYS-01", Library(self.root).receipt["nodes"])

    def test_reviewed_project_pure_publication_and_migration(self):
        self.commit()
        name = "specs/project.md"
        document = "# Project\n" + PROJECT_BLOCK
        request = {"owner": "Product", "reason": "Set target", "edits": [{"path": name, "new": document}]}
        library = Library(self.root)
        pending = prepare(library, request, "propose", pure=True)
        self.assertFalse((self.root / name).exists())
        request["edits"][0]["new"] = document.replace("target_trl: 6", "target_trl: 10")
        with self.assertRaisesRegex(ValueError, "TRL"):
            prepare(library, request, "propose", pure=True)
        request["edits"][0]["new"] = document + "Changed"
        with self.assertRaisesRegex(ValueError, "Stale"):
            prepare(library, request, "propose", pending["digest"], pure=True)
        request["edits"][0]["new"] = document
        result = prepare(library, request, "propose", pending["digest"], pure=True)
        self.git("merge", "--ff-only", result["candidate"])
        request["edits"] = [{"path": name, "old": document, "new": "# Lost policy"}]
        with self.assertRaisesRegex(ValueError, "Preserve"):
            prepare(Library(self.root), request, "propose", pure=True)
        with self.assertRaisesRegex(ValueError, "unchanged"):
            prepare(Library(self.root), ADOPTION, "migrate")
        self.publish("migrate", {**ADOPTION, "constitution": document, "reviews": {name: "Policy retained"}})
        self.assertEqual(document, (self.root / ".specify/memory/constitution.md").read_text())
        self.assertFalse((self.root / "specs/000-adoption").exists())

    def test_native_constitution_precedes_features_and_preserves_existing(self):
        from unittest.mock import patch
        import native_spec
        self.put(".gitignore", "/.runtime/\n")
        self.commit()
        self.assertIn("managed mode", self.helper("native-constitution", status=2))
        self.put("rflow.yml", MANAGED)
        other = "specs/other/spec.md"
        self.put(other, "# Existing feature")
        self.commit()
        with patch.object(native_spec, "ASSETS", {}):
            def stage(feature):
                return native_spec.stage(Library(self.root), feature, None)["stage"]

            def review(folder, digest=None):
                return prepare(Library(self.root), {"owner": "Product", "reason": "Review principles"},
                               "native-review", digest, stage_name=folder)

            name = native_spec.CONSTITUTION
            with self.assertRaisesRegex(ValueError, "rinitproject"):
                stage("alarm")
            self.put(name, "# [PROJECT_NAME] Constitution")
            self.commit()
            with self.assertRaisesRegex(ValueError, "rinitproject"):
                stage("alarm")
            self.put(name, "# Draft principles")
            self.commit()
            with self.assertRaisesRegex(ValueError, "Missing approval"):
                stage("alarm")
            folder = stage(None)
            self.assertEqual((self.root / folder / other).read_text(), "# Existing feature")
            target = self.put(folder + "/" + name, "```rflow-project\nscope: Incomplete\n```")
            with self.assertRaisesRegex(ValueError, "rflow-project"):
                review(folder)
            target.write_text("# Reviewed principles")
            first = review(folder)
            self.assertEqual((self.root / name).read_text(), "# Draft principles")
            self.assertFalse((self.root / native_spec.APPROVAL).exists())
            target.write_text("# Changed after review")
            with self.assertRaisesRegex(ValueError, "Stale"):
                review(folder, first["digest"])
            target.write_text("# Reviewed principles")
            self.git("merge", "--ff-only", review(folder, first["digest"])["candidate"])
            self.assertEqual((self.root / stage("alarm") / name).read_text(), "# Reviewed principles")
            with self.assertRaisesRegex(ValueError, "Stale native"):
                review(folder)
            amendment = stage(None)
            updated = "# Amended principles\n" + PROJECT_BLOCK
            self.put(amendment + "/" + name, updated)
            preview = review(amendment)
            self.assertEqual((self.root / name).read_text(), "# Reviewed principles")
            self.git("merge", "--ff-only", review(amendment, preview["digest"])["candidate"])
            self.assertEqual((self.root / stage("alarm") / name).read_text(), updated)
            removal = stage(None)
            self.put(removal + "/" + name, "# Lost project policy")
            with self.assertRaisesRegex(ValueError, "Preserve"):
                review(removal)
            self.put(name, "# Bypassed review")
            self.commit()
            with self.assertRaisesRegex(ValueError, "Missing approval"):
                stage("alarm")

    def test_custom_checklist_rows_require_unchecked_sequential_questions(self):
        from native_spec import reviewed_copy
        prior = b"- [x] CHK001 Is the unit defined?\r\n"
        added = b"\n- [ ] CHK002 Is the threshold inclusive?\n"
        ids, result = reviewed_copy("timing.md", prior, prior + added)
        self.assertEqual(["CHK002"], ids)
        self.assertEqual(prior + added.replace(b"[ ]", b"[x]"), result)
        for data in (prior, added, prior + added.replace(b"[ ]", b"[x]"),
                     prior + added.replace(b"002", b"003"), prior + added * 2,
                     prior + b"\n- [ ] CHK002\n", prior + b"\n- [ ] Missing ID\n",
                     prior + b"\n```\n" + added + b"```\n", prior + b"<!--" + added + b"-->"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                reviewed_copy("timing.md", prior, data)

    def test_native_domain_review_is_bound_to_exact_staged_outputs(self):
        from unittest.mock import patch
        import native_spec
        self.put(".gitignore", "/.runtime/\n")
        self.put("rflow.yml", MANAGED)
        self.put(native_spec.CONSTITUTION, "# Reviewed rules")
        self.commit()
        request = {"owner": "Product", "reason": "Alarm", "checklists": ["timing", "sensor"]}
        spec = "specs/alarm/spec.md"
        checks = "specs/alarm/checklists/"
        text = ("- FR-001: Signal above 8 C\n- SC-001: Within 5 s\n"
                "Test: V-01 | specs/alarm/spec.md::High sample | alarm/FR-001, alarm/SC-001\n"
                "High sample: 9 C triggers an alarm\n")
        asset = native_spec.CHECKLIST_SKILL
        kit = self.root / ".runtime/kit"
        self.put(".runtime/kit/" + asset, "fixture")
        with patch.object(native_spec, "ASSETS", {asset: native_spec.sha(b"fixture")}):
            def stage():
                result = native_spec.stage(Library(self.root), "alarm", kit, native_spec.sha(b"# Reviewed rules"))
                self.put(result["stage"] + "/.specify/feature.json", '{"feature_directory":"specs/alarm"}')
                return result["stage"]

            def review(digest=None, **options):
                return prepare(Library(self.root), {**request, **options}, "native-review", digest, stage_name=folder)

            folder = stage()
            self.assertEqual("fixture", (self.root / folder / asset).read_text())
            source = self.put(folder + "/" + spec, text)
            self.put(folder + "/" + checks + "requirements.md", "- [x] Reviewed")
            question = "- [ ] CHK001 Is the unit defined?\n"
            timing = self.put(folder + "/" + checks + "timing.md", question)
            sensor = self.put(folder + "/" + checks + "sensor.md", "- [ ] CHK001 Is accuracy specified?\n")
            for domains in ([], ["sensor"], ["sensor", "sensor"], ["../x"], ["requirements"], ["missing"]):
                with self.subTest(domains=domains), self.assertRaises(ValueError):
                    review(checklists=domains)
            with self.assertRaisesRegex(ValueError, "companions"):
                review(companions=[checks + "sensor.md"])
            with self.assertRaisesRegex(ValueError, "skip"):
                review(checklist_skip="minor")
            pending = review()
            self.assertEqual(2, sum("outstanding checklist item" in msg for msg in pending["blockers"]))
            with self.assertRaisesRegex(ValueError, "incomplete approval"):
                review(pending["digest"])
            decision = {"reviewer": "Systems QA", "digest": pending["native"]["stage"]["checklist_review"]["digest"]}
            request["checklist_review"] = decision
            preview = review()
            self.assertFalse(preview["blockers"])
            self.assertIn("+- [x] CHK001", preview["diff"])
            self.assertEqual(question, timing.read_text())
            with self.assertRaisesRegex(ValueError, "Stale"):
                review(pending["digest"])
            for target in (source, sensor):
                saved = target.read_text()
                target.write_text(saved + "\nChanged")
                with self.assertRaisesRegex(ValueError, "Stale"):
                    review(preview["digest"])
                target.write_text(saved)
            result = review(preview["digest"])
            self.assertFalse((self.root / spec).exists())
            self.assertIn("Systems QA", self.git("log", "-1", "--format=%B", result["candidate"]))
            self.git("merge", "--ff-only", result["candidate"])
            self.assertFalse(Project(self.root).snapshot("alarm")["blockers"])
            self.assertEqual(question.replace("[ ]", "[x]"), (self.root / checks / "timing.md").read_text())
            folder = stage()
            self.put(folder + "/" + spec, text + "\nEditorial clarification.\n")
            request = {"owner": "Product", "reason": "Wording"}
            with self.assertRaisesRegex(ValueError, "domains"):
                review()
            self.assertFalse(review(checklist_skip="No change to behavior or evidence")["blockers"])
            self.put(folder + "/" + spec, text.replace("5 s", "4 s"))
            with self.assertRaisesRegex(ValueError, "identities"):
                review(checklist_skip="Minor", amend=["alarm/SC-001"])
            self.put(folder + "/" + spec, text + "\nEditorial clarification.\n")
            self.put(folder + "/" + checks + "timing.md", question.replace("[ ]", "[x]") +
                     "- [ ] CHK002 Is the clock source defined?\n")
            with self.assertRaisesRegex(ValueError, "skip"):
                review(checklist_skip="No change")
            self.assertTrue(review(checklists=["timing"])["blockers"])
            self.put(folder + "/" + asset, "drift")
            with self.assertRaisesRegex(ValueError, "pinned"):
                review(checklists=["timing"])

    def test_native_review_preserves_bytes_and_rejects_drift(self):
        # Mechanical transport fixture. Actual upstream skills run separately.
        from unittest.mock import patch
        import native_spec
        self.put(".gitignore", "/.runtime/\n")
        self.put("rflow.yml", MANAGED)
        self.put(native_spec.CONSTITUTION, "# Reviewed rules")
        self.commit()
        name = "specs/alarm/spec.md"
        source = ("# Alarm\n- **FR-001**: Signal above 8 C\n- **SC-001**: Within 5 s\n"
                  "Test: T-01 | specs/alarm/spec.md::Planned case | alarm/FR-001, alarm/SC-001\n"
                  "Planned case: 9 C triggers an alarm\n")
        req = {"owner": "Product", "reason": "Alarm"}
        with patch.object(native_spec, "ASSETS", {}):
            def start():
                info = native_spec.stage(Library(self.root), "alarm", None,
                                         native_spec.sha(b"# Reviewed rules"))
                folder = info["stage"]
                self.put(folder + "/.specify/feature.json", '{"feature_directory":"specs/alarm"}')
                self.put(folder + "/specs/alarm/checklists/requirements.md", "- [x] Reviewed")
                return folder

            def review(digest=None):
                return prepare(Library(self.root), req, "native-review", digest, stage_name=folder)

            folder = start()
            rules = self.root / folder / native_spec.CONSTITUTION
            rules.write_text("Changed")
            with self.assertRaisesRegex(ValueError, "Staged constitution"):
                review()
            rules.write_text("# Reviewed rules")
            target = self.put(folder + "/" + name, source)
            self.put(folder + "/ignored.py", "ignored")
            req["checklist_skip"] = "New feature"
            with self.assertRaisesRegex(ValueError, "skip"):
                review()
            del req["checklist_skip"]
            self.put(folder + "/specs/alarm/checklists/timing.md", "- [ ] CHK001 Is timing defined?")
            req["checklists"] = ["timing"]
            pending = review()["native"]["stage"]["checklist_review"]
            req["checklist_review"] = {"reviewer": "Systems", "digest": pending["digest"]}
            preview = review()
            self.assertFalse(preview["blockers"])
            self.assertFalse((self.root / name).exists())
            self.assertFalse(self.git("status", "--porcelain"))
            target.write_text(source.replace("Planned case:", "Lost:"))
            decision = req.pop("checklist_review")
            self.assertIn("missing test selector", str(review()["blockers"]))
            req["checklist_review"] = decision
            with self.assertRaisesRegex(ValueError, "Stale"):
                review(preview["digest"])
            target.write_text(source)
            req["companions"] = ["../escape.md"]
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                review()
            del req["companions"]
            result = review(preview["digest"])
            self.assertFalse((self.root / name).exists())
            self.git("merge", "--ff-only", result["candidate"])
            self.assertEqual(source.encode(), (self.root / name).read_bytes())
            self.assertFalse((self.root / "ignored.py").exists())
            with self.assertRaisesRegex(ValueError, "Stale native"):
                review(preview["digest"])
            folder = start()
            del req["checklist_review"]
            target = self.root / folder / name
            self.assertEqual(source, target.read_text())
            timing = "specs/alarm/checklists/timing.md"
            self.put(folder + "/" + timing, (self.root / timing).read_text() +
                     "\n- [ ] CHK002 Is the revised delay quantified?")
            target.write_text(source.replace("5 s", "3 s"))
            with self.assertRaisesRegex(ValueError, "exact amended IDs"):
                review()
            req["amend"] = ["alarm/SC-001"]
            amendment = review()
            self.assertEqual(["alarm/SC-001"], amendment["identities"]["changed"])
            target.write_text(source.replace("5 s", "2 s"))
            with self.assertRaisesRegex(ValueError, "Stale"):
                review(amendment["digest"])
            target.write_text(source.replace("5 s", "3 s") + "- FR-003: Extra\n")
            with self.assertRaisesRegex(ValueError, "FR-002"):
                review()
            target.write_text(source.replace("5 s", "3 s") + "[NEEDS CLARIFICATION: scope]\n")
            self.assertTrue(review()["blockers"])
            self.assertEqual(source, (self.root / name).read_text())

    def test_policy_and_model_profiles(self):
        self.put("rflow.yml", MANAGED)
        for bad in ({"library": {"mode": "pure"}}, {"features": {"specifications": False}}):
            with self.assertRaisesRegex(ValueError, "shared"):
                resolve(self.root, overrides={"version": 2, **bad})
        for bad in ("library: {mode: pure, provider: speckit}", "library: {mode: managed}",
                    "features: {specifications: true}", "library: {mode: pure, engineering: true}"):
            with self.assertRaises(ValueError):
                resolve(self.root, project={"version": 2, **yaml.safe_load(bad)})
        self.put("specs/note.md", "alarm\n" * 24)
        revision = Library(self.root).receipt["revision"]
        for profile, models, size in (("laguna-gemma", {"laguna": "Laguna-S-2.1", "gemma": "Gemma-4"}, 4),
                                      ("gemma", {"gemma": "Gemma-4"}, 4),
                                      ("anthropic-openai", {}, 12), ("openai", {}, 12)):
            local = {"version": 2, "configuration": "vscode-copilot", "model_profile": profile}
            if models:
                local["models"] = models
            self.put("rflow.local.yml", yaml.safe_dump(local))
            lib = Library(self.root)
            self.assertEqual(revision, lib.receipt["revision"])
            items = {str(i): {} for i in range(24)}
            packets = lib.packets(items)["proposed"]
            self.assertEqual(size, len(packets[0]))
            self.assertEqual(list(items), sum(packets, []))
            hits = []
            page = lib.search("alarm")
            while True:
                hits.extend(page["matches"])
                if page["next"] is None:
                    break
                page = lib.search("alarm", page["next"])
            self.assertEqual(24, len(hits))

    def test_documented_engineering_example(self):
        doc = (SCRIPTS.parents[3] / "docs/library.md").read_text(encoding="utf-8")
        self.put("rflow.yml", MANAGED.replace("speckit", "speckit, engineering: true"))
        self.put("specs/thermal/spec.md", doc.split("```markdown\n")[1].split("```")[0])
        self.assertEqual(6, len(Project(self.root).snapshot("thermal")["items"]))

    def test_empty_migration_and_outage(self):
        self.commit()
        self.publish("migrate", ADOPTION)
        lib = Library(self.root)
        self.assertFalse((self.root / "specs").exists())
        self.assertEqual("already managed", prepare(lib, ADOPTION, "migrate")["state"])
        with self.assertRaisesRegex(ValueError, "unavailable"):
            lib.provider.template(self.root)
        self.assertEqual("managed", resolve(self.root)["library"]["mode"])
        (self.root / "rflow.yml").unlink()
        with self.assertRaisesRegex(ValueError, "Migrated"):
            resolve(self.root)

    def test_preserve_existing_library_drift_and_retry(self):
        name = "specs/old/emergency.md"
        self.put(name, "# Safety\nStop after 20 ms.\n")
        self.commit()
        request = {**ADOPTION, "reviews": {name: "Safety confirms timing and units"}}
        lib = Library(self.root)
        preview = prepare(lib, request, "migrate")
        self.put(name, "# Safety\nStop after 15 ms.\n")
        with self.assertRaisesRegex(ValueError, "clean"):
            prepare(lib, request, "migrate", preview["digest"])
        self.commit()
        with self.assertRaisesRegex(ValueError, "Stale"):
            prepare(Library(self.root), request, "migrate", preview["digest"])
        self.assertIsNone(Library(self.root).provider)
        old = (self.root / name).read_bytes()
        self.publish("migrate", request)
        self.assertEqual(old, (self.root / name).read_bytes())
        self.assertEqual(1, len(Project(self.root).snapshot("000-adoption")["items"]))
        self.assertEqual(name, Library(self.root).search("15 ms")["matches"][0]["path"])

    def test_reciprocal_engineering_trace(self):
        self.put("rflow.yml", MANAGED.replace("speckit", "speckit, engineering: true"))
        path = self.put("specs/001-alarm/spec.md", SYSTEM)
        self.assertEqual(5, len(Project(self.root).snapshot("001-alarm")["items"]))
        for old, new in (("EL-01, SW-01", "EL-01"), ("IF-01 | EL", "IF-02 | EL"),
                         ("SW-01 | Deliver", "EL-01 | Deliver"), ("01 | IF-01", "02 | IF-01"),
                         ("QA | EL-01, SW-01", "QA | SW-01")):
            path.write_text(SYSTEM.replace(old, new, 1), encoding="utf-8")
            with self.assertRaises(ValueError):
                Library(self.root)

    def test_alarm_lifecycle_and_unchanged_transitive_consumer(self):
        self.put("rflow.yml", MANAGED)
        self.commit()
        spec = "specs/001-alarm/spec.md"
        api = "specs/002-gateway/spec.md"
        app = "specs/003-mobile/spec.md"
        source = "- FR-001: Alarm above 8 C\n- SC-001: Notify within 5 s\n"
        request = {"owner": "Product", "reason": "Define alarm",
                   "edits": [{"path": spec, "new": source},
                             {"path": api, "new": f"Consumes: {spec}\n- FR-001: Forward alarm\n- SC-001: Preserve time"},
                             {"path": app, "new": f"Consumes: {api}\n- FR-001: Display alarm\n- SC-001: Show time"}]}
        self.publish("propose", request)
        b0 = Library(self.root).receipt
        self.put("alarm.py", "def alarm(c): return c >= 8")
        self.put("test_alarm.py", "from alarm import alarm\nassert not alarm(8) and alarm(8.1)")
        command = [sys.executable, "-B", "test_alarm.py"]
        broken = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertIn("AssertionError", broken.stderr)
        self.commit()
        self.put("alarm.py", "def alarm(c): return c > 8")
        subprocess.run(command, cwd=self.root, check=True)
        self.commit()
        self.assertEqual(b0, Library(self.root).receipt)
        change = {**request, "reason": "Tighter limit",
                  "edits": [{"path": spec, "old": "5 s", "new": "3 s"}]}
        lib = Library(self.root)
        preview = prepare(lib, change, "propose")
        self.assertEqual([api, app], preview["missing_reviews"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            prepare(lib, change, "propose", preview["digest"])
        change["reviews"] = {api: "Recheck queue latency", app: "Test supported old clients"}
        self.publish("propose", change)
        a1 = Library(self.root).receipt
        self.assertEqual([spec, api, app], compare(b0, a1)["review"])
        self.assertEqual(source, self.git("show", "HEAD~3:" + spec) + "\n")
        additions = {**request, "reason": "Add escalation",
                     "edits": [{"path": name, "old": "FR-001:", "new": f"FR-002: {action}\n- FR-001:"}
                               for name, action in ((spec, "Escalate"), (api, "Forward escalation"),
                                                    (app, "Display escalation"))]}
        additions["edits"].append({"path": "specs/trace.md", "new":
            "Test: V-ESC | acceptance.md | 001-alarm/FR-002, 002-gateway/FR-002, 003-mobile/FR-002"})
        self.publish("propose", additions)
        upstream = trace(Library(self.root).receipt["nodes"], "V-ESC")["sources"]
        self.assertEqual(4, len(upstream))
        for name in (spec, api, app):
            self.assertIn("FR-002", Project(self.root).snapshot(Path(name).parent.name)["items"])

    def test_trace_models_and_case_in_both_directions(self):
        self.put("rflow.yml", MANAGED.replace("speckit", "speckit, engineering: true"))
        model = "| Model | Owner | Satisfies |\n|---|---|---|\n| M-01 | Thermal | EL-01, SW-01 |"
        self.put("specs/thermal/spec.md", SYSTEM + "\n" + model)
        self.put("specs/trace.md", "Test: T-COLD | tests/cold.py::check_trip | V-01")
        lib = Library(self.root)
        self.assertIn("M-01", trace(lib.receipt["nodes"], "SYS-01")["dependants"])
        self.assertIn("SYS-01", trace(lib.receipt["nodes"], "T-COLD")["sources"])
        self.assertTrue(verify_links(self.root, lib.receipt)["blockers"])
        self.put("tests/cold.py", "def check_trip(): pass")
        self.assertFalse(verify_links(self.root, lib.receipt)["blockers"])

    def test_stable_ids_reorder_retire_and_never_reuse(self):
        self.put("rflow.yml", MANAGED)
        name = "specs/alpha/spec.md"
        a, b = "- FR-001: Notify", "- FR-002: Store"
        self.put(name, a + "\n" + b + "\n- SC-001: Delivered")
        self.put("specs/check.md", "Test: V-ALARM | tests/notify.py | alpha/FR-001, alpha/SC-001")
        self.commit()
        def request(old, new):
            return {"owner": "Team", "reason": "Update", "edits": [{"path": name, "old": old, "new": new}]}
        before = Library(self.root)
        self.publish("propose", {**request(a + "\n" + b, b + "\n" + a),
                                 "reviews": {"specs/check.md": "Reorder only"}})
        lib = Library(self.root)
        self.assertFalse(compare(before.receipt, lib.receipt)["identities"]["changed"])
        with self.assertRaisesRegex(ValueError, "retirement"):
            prepare(lib, request(b, "- FR-003: Store"), "propose")
        with self.assertRaisesRegex(ValueError, "swap"):
            prepare(lib, request(b + "\n" + a, "- FR-001: Store\n- FR-002: Notify"), "propose")
        with self.assertRaisesRegex(ValueError, "invalid verifies"):
            prepare(lib, request(a, "- FR-003: Notify"), "propose")
        retire = {**request(b, "Retired storage"), "retire": {"alpha/FR-002": {"reason": "No retention"}},
                  "reviews": {"specs/check.md": "Notification only"}}
        self.publish("propose", retire)
        with self.assertRaisesRegex(ValueError, "Retired ID reuse"):
            prepare(Library(self.root), request("Retired storage", b), "propose")

    def test_external_edits_and_monotonic_allocation(self):
        self.put("rflow.yml", MANAGED)
        path = self.put("specs/alpha/spec.md", "- FR-001: A\n- SC-001: B")
        self.put("specs/verification.md", "Test: V-01 | checks.py::test_a | alpha/FR-001, alpha/SC-001")
        self.put("checks.py", "def test_a(): pass")
        self.put(".rflow-retired.json", '{"alpha/FR-003":{"reason":"retired"}}')
        command = [sys.executable, "-B", str(SCRIPTS / "library.py"), "--root", str(self.root)]
        receipt = self.put("approved.json", subprocess.check_output(command + ["inspect"], text=True))
        result = json.loads(subprocess.check_output(command + ["next-id", "alpha/FR"]))
        self.assertEqual("alpha/FR-004", result["id"])
        audit = command + ["audit", str(receipt)]
        self.assertFalse(json.loads(subprocess.check_output(audit))["blockers"])
        path.write_text("- FR-001: A")
        rejected = subprocess.run(audit, capture_output=True, text=True)
        self.assertNotEqual(0, rejected.returncode)
        self.assertIn("invalid verifies", rejected.stderr)
        path.write_text("- FR-001: A\n- SC-001: B")
        (self.root / ".rflow-retired.json").unlink()
        rejected = subprocess.run(audit, capture_output=True, text=True)
        self.assertNotEqual(0, rejected.returncode)
        self.assertIn("Historical retirement", rejected.stderr)

    def test_native_checklist_literal_does_not_mask_unresolved_intent(self):
        self.put("rflow.yml", MANAGED)
        item = "- [x] No [NEEDS CLARIFICATION] markers remain"
        path = "specs/alpha/checklists/requirements.md"
        self.put(path, item)
        self.assertFalse(Library(self.root).receipt["blockers"])
        for text in (item.replace("[x]", "[ ]"), item + " [NEEDS CLARIFICATION: deadline]",
                     item + "\n[NEEDS CLARIFICATION]"):
            self.put(path, text)
            self.assertTrue(Library(self.root).receipt["blockers"])
        self.put(path, item)
        self.put("specs/alpha/spec.md", item)
        self.assertTrue(Library(self.root).receipt["blockers"])

    def test_progress_checklist_and_scope(self):
        self.put("rflow.yml", MANAGED)
        self.put("specs/alpha/spec.md", "- FR-001: Connect\n- SC-001: Ready")
        task = self.put("specs/alpha/tasks.md", "- [ ] T001 Connect")
        self.commit()
        before = Library(self.root).receipt
        task.write_text("- [x] T001 Connect")
        delta = compare(before, Library(self.root).receipt)
        self.assertFalse(delta["review"])
        self.assertEqual(["specs/alpha/tasks.md"], delta["progress"])
        task.write_text("- [x] T001 Connect\n```\n- [x] T002 Example\n```")
        example = Library(self.root).receipt
        task.write_text("- [x] T001 Connect\n```\n- [ ] T002 Example\n```")
        self.assertTrue(compare(example, Library(self.root).receipt)["review"])
        task.write_text("- [x] T001 Disconnect")
        self.assertTrue(compare(before, Library(self.root).receipt)["review"])
        self.put("specs/alpha/checklists/requirements.md", "- [ ] Verify contract")
        self.assertTrue(Project(self.root).snapshot("alpha")["blockers"])
        self.commit()
        for name in ("../outside.md", "specs/../README.md", "specs/alpha/spec.md", "README.md"):
            with self.assertRaises(ValueError):
                prepare(Library(self.root), {"owner": "A", "reason": "B", "edits": [
                    {"path": name, "new": "overwrite"}]}, "propose")


if __name__ == "__main__":
    unittest.main()
