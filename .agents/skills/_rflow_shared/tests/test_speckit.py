"""Exercise the file-based Spec Kit handoff without a host, network or model calls."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

SHARED = Path(__file__).resolve().parents[1]
SKILLS = SHARED.parent
SETUP = SKILLS.parent / "scripts/rinitrepo.py"
sys.path.insert(0, str(SHARED / "scripts"))
from speckit import Project, CheckFailure, trace_items


class SpecKitTests(unittest.TestCase):
    def setUp(self):
        scratch = SKILLS.parents[1] / ".runtime/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=scratch, prefix="Spec Kit ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        shutil.copytree(SHARED / "tests/fixtures/speckit-to-rflow", self.root, dirs_exist_ok=True)
        self.project = Project(self.root)
        self.feature = "001-login"
        self.spec = self.root / "specs/001-login/spec.md"

    def put(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def files(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def invoke(self, script, *args):
        return json.loads(subprocess.check_output([sys.executable, "-B", str(script), "--root",
                          str(self.root), *args], text=True, cwd=self.root, stderr=subprocess.PIPE))

    def prepare(self, feature, depends=None, resources=None):
        folder = self.project.folder(feature)
        if feature != self.feature:
            self.put(f"specs/{feature}/spec.md", self.spec.read_text())
        items = self.project.snapshot(feature)["items"]
        if depends or resources:
            self.put(f"{folder}/chunks.yml", yaml.safe_dump({
                feature: {"covers": list(items), "depends_on": depends or [], "resources": resources or []}}))
        index = self.project.sync(feature, "create", True)
        self.plan(feature, feature, items, index["spec_sha256"])

    def plan(self, feature, chunk, items, digest):
        tags = " ".join(f"[spec:{item}]" for item in items)
        template = (SKILLS / "rplan/tests/fixtures/lifecycle/additive-single.md").read_text()
        text = template.replace("Task Prompt additive behavior", tags)
        text = text.replace("criterion-telemetry-label", "criterion-" + chunk).replace(
            "check-telemetry-label", "check-" + chunk)
        text += f"\n## Spec Kit Trace\n\n- spec_sha256: {digest}\n"
        return self.put(f"{self.project.folder(feature)}/plan-{chunk}.md", text)

    def review(self, features, stage_id=None, groups=None, **kwargs):
        pending = self.project.stage(features, stage_id, groups, **kwargs)
        self.assertEqual("analysis_required", pending["state"])
        self.assertNotIn("stage_sha256", pending)
        request = pending["analysis"]
        report = {"inputs_sha256": request["inputs_sha256"], "reviewer": "fixture",
                  "plans": {path: "Synthetic ledger review" for path in request["plans"]},
                  "tasks": {f: {"non_native": "Handwritten fixture tasks"} for f in request["task_provenance"]},
                  "consistency": "Synthetic dependency and governance review", "findings": {}}
        return self.put(request["path"], yaml.safe_dump(report)), report

    def test_portable_preview_and_nonmutation(self):
        initial = self.files()
        script = SHARED / "scripts/speckit.py"
        preview = self.invoke(script, "create", self.feature)
        self.assertEqual(8, len(preview["added"]))
        self.assertEqual(initial, self.files())
        self.invoke(script, "create", self.feature, "--apply")
        self.assertEqual("current", self.invoke(script, "status", self.feature)["state"])
        for path, data in initial.items():
            self.assertEqual(data, (self.root / path).read_bytes())

    def test_sync_selects_import_refresh_and_noop_without_touching_sources(self):
        script = SHARED / "scripts/speckit.py"

        def sync(*args):
            return self.invoke(script, "sync", self.feature, *args)

        for state in ("missing", "stale"):
            before = self.files()
            preview = sync()
            self.assertEqual(state, preview["state"])
            self.assertEqual(before, self.files())
            result = sync("--apply", preview["sync_sha256"])
            self.assertEqual("current", result["state"])
            self.assertEqual(preview["spec_sha256"], self.project.read_index(self.feature)["spec_sha256"])
            index = Path(result["index"])
            self.assertEqual({index}, {path for path, data in self.files().items() if before.get(path) != data})
            current = sync()
            self.assertFalse(current["affected_chunks"])
            with patch("speckit.write") as write:
                self.project.sync(self.feature, "sync", True, expected_digest=current["sync_sha256"])
                write.assert_not_called()
            if state == "missing":
                self.spec.write_text(self.spec.read_text() + "\n- FR-003: Require lockout.\n")

    def test_sync_requires_review_of_current_sources_and_prior_index(self):
        p = self.project
        missing = p.sync(self.feature, "sync")
        self.spec.write_text(self.spec.read_text() + "\n- FR-003: Require lockout.\n")
        for digest in (None, missing["sync_sha256"]):
            with self.assertRaisesRegex(ValueError, "preview changed or missing"):
                p.sync(self.feature, "sync", True, expected_digest=digest)
        self.assertIsNone(p.read_index(self.feature))
        preview = p.sync(self.feature, "sync")
        p.sync(self.feature, "sync", True, expected_digest=preview["sync_sha256"])
        before = self.files()
        with self.assertRaisesRegex(ValueError, "preview changed or missing"):
            p.sync(self.feature, "sync", True, expected_digest=preview["sync_sha256"])
        self.assertEqual(before, self.files())

    def test_blocked_sync_preserves_last_good_index_and_plans(self):
        self.prepare(self.feature)
        self.spec.write_text(self.spec.read_text() + "\n[NEEDS CLARIFICATION: owner]\n")
        before = self.files()
        preview = self.project.sync(self.feature, "sync")
        self.assertTrue(preview["blockers"])
        with self.assertRaisesRegex(ValueError, "clarification"):
            self.project.sync(self.feature, "sync", True, expected_digest=preview["sync_sha256"])
        self.assertEqual(before, self.files())

    def test_configured_host_installation_stage_and_resume(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        script = SHARED / "scripts/speckit.py"
        for platform in ("codex", "copilot", "generic"):
            patch = json.dumps({"environment": {"platform": platform}})
            self.invoke(SETUP, "--update", "--patch", patch)
            self.assertFalse(self.invoke(SETUP, "--dry-run")["changes"])
            info = self.invoke(SETUP, "--validate")
            self.assertTrue(info["specifications"]["constitution_present"])
            self.assertEqual(platform, info["environment"])
            if platform == "codex":
                self.prepare(self.feature)
                self.review([self.feature])
            variants = ("copilot-opus-sol", "copilot-laguna-gemma") if platform == "copilot" else (platform,)
            for stage_id in variants:
                if platform == "copilot":
                    example = SKILLS.parents[1] / f"docs/examples/{stage_id}.yml"
                    self.put("rflow.local.yml", example.read_text())
                    agents = self.invoke(SETUP, "--local-copilot", "--update")["copilot_agents"]
                    self.assertEqual(5, len(agents))
                    self.invoke(SETUP, "--local-copilot", "--validate")
                preview = self.invoke(script, "stage", self.feature)
                result = self.invoke(script, "stage", self.feature, "--apply", preview["stage_sha256"])
                stage_id = Path(result["stage"]).name
                state = self.invoke(script, "resume", stage_id, "--expected-sha256", result["stage_sha256"])
                self.assertEqual("validated", state["state"])
            if platform == "copilot":
                (self.root / "rflow.local.yml").unlink()

    def test_idempotent_update_and_removed_requirement(self):
        p = self.project
        self.prepare(self.feature)
        before = self.files()
        self.assertFalse(p.sync(self.feature, "update", True)["affected_chunks"])
        self.assertEqual(before, self.files())
        text = self.spec.read_text()
        self.spec.write_text("\n".join(line for line in text.splitlines() if "FR-002" not in line))
        self.assertEqual(["FR-002"], p.sync(self.feature, "update")["removed"])
        self.spec.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            p.sync(self.feature, "update", True)
        self.assertIn("FR-002", p.read_index(self.feature)["items"])

    def test_disabled_and_conflicting_config(self):
        for config in ("specifications: {provider: other}", "specifications: {root: ../bad}",
                       "specifications: {root: prompts}", "specifications: {task_source: typo}",
                       "paths: {specs: designs}\nspecifications: {root: docs}"):
            self.put("rflow.yml", "version: 1\n" + config)
            with self.assertRaises(ValueError):
                Project(self.root)

    def test_specs_optional_and_custom_roots(self):
        self.put("rflow.yml", "version: 1\nfeatures: {specifications: false}")
        with self.assertRaisesRegex(ValueError, "Enable"):
            Project(self.root)
        self.put("rflow.yml", "version: 1\nspecifications: {root: designs}\npaths: {prompts: docs/tasks}")
        self.put("designs/alpha/spec.md", self.spec.read_text())
        project = Project(self.root)
        self.assertEqual("derive", project.snapshot("alpha")["task_source"])
        self.assertEqual("docs/tasks/flowspecs/alpha/index.yml", project.sync("alpha", "create", True)["index"])
        self.put("rflow.yml", "version: 1\nspecifications: {root: designs, task_source: required}")
        with self.assertRaisesRegex(ValueError, "tasks.md"):
            Project(self.root).snapshot("alpha")
        self.put("rflow.local.yml", "version: 1\nspecifications: {root: override}")
        with self.assertRaisesRegex(ValueError, "shared"):
            Project(self.root)

    def test_conflicts_and_missing_governance(self):
        for marker in ("[NEEDS CLARIFICATION: what policy?]", "[CONSTITUTION CONFLICT: credentials]",
                       "Constitution Check: FAILED"):
            self.put("specs/001-login/plan.md", marker)
            with self.assertRaisesRegex(ValueError, "unresolved"):
                self.project.sync(self.feature, "create", True)
        self.assertFalse((self.root / "prompts").exists())
        (self.root / ".specify/memory/constitution.md").unlink()
        with self.assertRaisesRegex(ValueError, "constitution"):
            Project(self.root)

    def test_parser_rejects_duplicate_and_unknown_ids(self):
        spec = self.spec.read_text()
        self.assertEqual(6, len(trace_items(spec + "\n```\n- FR-001: example\n```", None)))
        for tasks in ("- [ ] T001 [US9] bad", "- [ ] missing", "- [ ] T001 one\n- [x] T001 two"):
            with self.assertRaises(ValueError):
                trace_items(spec, tasks)
        with self.assertRaisesRegex(ValueError, "Duplicate FR"):
            trace_items(spec + "\n- FR-001: repeated", None)

    def test_update_marks_stale_without_destroying_evidence(self):
        p = self.project
        self.prepare(self.feature)
        self.prepare("beta")
        self.review([self.feature, "beta"], "launch")
        preview = p.stage([self.feature, "beta"], "launch")
        self.assertFalse((self.root / "prompts/specexec").exists())
        result = p.stage([self.feature, "beta"], "launch", apply=True)
        self.assertEqual(preview, result)
        digest = result["stage_sha256"]
        self.assertEqual("validated", p.verify("launch", digest)["state"])
        with self.assertRaisesRegex(ValueError, "recorded run"):
            p.verify("launch", "bad")
        self.spec.write_text(self.spec.read_text().replace("authenticate", "validate") + "\n- FR-003: Verify lockout.\n")
        before = self.files()
        change = p.sync(self.feature, "update")
        self.assertIn("FR-001", change["changed"])
        self.assertEqual(["FR-003"], change["added"])
        self.assertEqual(before, self.files())
        with self.assertRaisesRegex(ValueError, "stale index"):
            p.verify("launch", digest)
        p.sync(self.feature, "update", True)
        self.assertEqual("needs_review", p.sync(self.feature, "status")["coverage"][self.feature]["state"])
        self.assertEqual("planned", p.sync("beta", "status")["coverage"]["beta"]["state"])
        with self.assertRaisesRegex(ValueError, "stale Spec Kit Trace"):
            p.verify("launch", digest)
        for path, data in before.items():
            if path.as_posix() != change["index"]:
                self.assertEqual(data, (self.root / path).read_bytes())

    def test_contract_change_requires_downstream_plan_review(self):
        p = self.project
        self.prepare(self.feature)
        self.prepare("gateway", [self.feature])
        self.prepare("mobile", ["gateway"])
        features = [self.feature, "gateway", "mobile"]
        self.review(features, "before")
        p.stage(features, "before", apply=True)
        self.put("specs/001-login/contracts/login.md", "POST /login returns 403.")
        with self.assertRaisesRegex(ValueError, "stale index"):
            p.verify("before")
        for feature in features:
            updated = p.sync(feature, "update", True)
            self.assertEqual([feature], updated["affected_chunks"])
            with self.assertRaisesRegex(ValueError, "stale"):
                p.stage(features, "after")
            index = p.read_index(feature)
            self.plan(feature, feature, index["items"], index["spec_sha256"])
        self.review(features, "after")
        p.stage(features, "after", apply=True)
        self.assertEqual("validated", p.verify("after")["state"])
        with self.assertRaisesRegex(ValueError, "Stale|modified"):
            p.verify("before")

    def test_copy_and_contract_drift(self):
        self.prepare(self.feature)
        p = self.project
        self.review([self.feature], "first")
        stage = p.stage([self.feature], "first", apply=True)
        with self.assertRaisesRegex(ValueError, "overwrite"):
            p.stage([self.feature], "first", apply=True)
        copied = next(path for path in stage["paths"] if path.endswith(".md"))
        self.put(copied, "changed")
        with self.assertRaisesRegex(ValueError, "modified"):
            p.verify("first")
        self.put("specs/001-login/contracts/login.md", "Revised")
        self.assertEqual("stale", p.sync(self.feature, "status")["state"])

    def test_dependency_waves_and_cycles(self):
        p = self.project
        self.prepare("beta")
        self.prepare("alpha", ["beta"])
        for group in ([["alpha", "beta"]], [["alpha"], ["beta"]]):
            with self.assertRaisesRegex(ValueError, "previous wave"):
                p.stage(["alpha", "beta"], "ordered", group)
        self.review(["alpha", "beta"], "ordered")
        result = p.stage(["alpha", "beta"], "ordered", apply=True)
        self.assertEqual(["wave-001"], result["waves"][1]["dependencies"])
        self.assertEqual(["beta"], p.verify("ordered")["waves"][0]["chunk_ids"])
        self.prepare("x", ["y"])
        self.prepare("y", ["x"])
        with self.assertRaisesRegex(ValueError, "cycle"):
            p.stage(["x", "y"], "blocked")

    def test_feature_planning_and_execution_syntax(self):
        script = SHARED / "scripts/speckit.py"
        before = self.files()
        for flag, mode in (([], "plan"), (["--dry-run"], "preview"), (["--exec"], "execute")):
            request = self.invoke(script, "plan", self.feature, *flag)
            self.assertEqual(mode, request["mode"])
            self.assertEqual("missing", request["features"][0]["state"])
            self.assertEqual("unplanned", request["features"][0]["coverage"][self.feature]["state"])
        for args in (["plan", "old-stage", self.feature], ["plan", self.feature, "--autoplan"],
                     ["plan", self.feature, "--exec", "--dry-run"], ["plan", self.feature, "--exec", "--exec"],
                     ["plan", self.feature, self.feature], ["resolve", "resume", self.feature, "--dry-run"],
                     ["resolve", "../outside"], ["resolve", self.feature, "--exec"]):
            with self.assertRaises(subprocess.CalledProcessError):
                self.invoke(script, *args)
        self.assertEqual(before, self.files())

    def test_analysis_blocks_publication_and_binds_authorized_findings(self):
        from spec_execution import begin, resolve_execution
        p = self.project
        self.prepare(self.feature)
        features = [self.feature]
        script = SHARED / "scripts/speckit.py"
        before = self.files()
        with self.assertRaises(subprocess.CalledProcessError) as preview:
            self.invoke(script, "stage", self.feature)
        self.assertEqual(1, preview.exception.returncode)
        request = json.loads(preview.exception.output)
        self.assertEqual("analysis_required", request["state"])
        self.assertEqual([[self.feature]], request["analysis"]["waves"])
        self.assertNotIn("handoff", request)
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke(script, "stage", self.feature, "--apply", "bad", "--exec")
        self.assertEqual(before, self.files())

        path, report = self.review(features)
        clean = p.stage(features)
        finding = {"severity": "critical", "summary": "Failure creates a session",
                   "evidence": {"specs/001-login/spec.md": "FR-002", next(iter(report["plans"])): "Step 1"},
                   "recommendation": "Correct the failure branch"}
        report["findings"]["A1"] = finding
        decision = {"authority": "Owner", "reference": "review 42", "reason": "False positive, see negative case"}
        for severity in ("critical", "high"):
            finding["severity"] = severity
            path.write_text(yaml.safe_dump(report))
            self.assertIn("A1", p.stage(features)["blockers"][0])
            with self.assertRaisesRegex(ValueError, "A1"):
                p.stage(features, apply=True, expected=clean["stage_sha256"])
            self.assertFalse((self.root / "prompts/specexec").exists())
            finding["disposition"] = decision if severity == "critical" else {"authority": "Owner"}
            path.write_text(yaml.safe_dump(report))
            with self.assertRaises(ValueError):
                p.stage(features, apply=True)
            del finding["disposition"]

        path.write_text(yaml.safe_dump(report))
        decision["digest"] = p.stage(features)["analysis"]["high"]["A1"]
        finding["disposition"] = decision
        original = finding["summary"]
        finding["summary"] = "Changed finding"
        path.write_text(yaml.safe_dump(report))
        with self.assertRaisesRegex(ValueError, "Stale disposition"):
            p.stage(features, apply=True)
        finding["summary"] = original
        for level in ("medium", "low"):
            advisory = dict(finding, severity=level)
            del advisory["disposition"]
            report["findings"][level] = advisory
        path.write_text(yaml.safe_dump(report))
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            p.stage(features, apply=True, expected=clean["stage_sha256"])
        preview = p.stage(features)
        result = p.stage(features, apply=True, expected=preview["stage_sha256"])
        digest = result["stage_sha256"]
        target = result["stage"]
        copy = self.root / target / "analysis.yml"
        self.assertEqual(path.read_bytes(), copy.read_bytes())
        started = begin(p, [target], digest)
        copy.write_text("modified")
        with self.assertRaisesRegex(ValueError, "modified"):
            resolve_execution(p, ["resume", started["run"]])
        copy.write_bytes(path.read_bytes())
        self.assertEqual("resume", resolve_execution(p, ["resume", started["run"]])["action"])
        del finding["disposition"]
        path.write_text(yaml.safe_dump(report))
        for args in ([target], ["resume", started["run"]], ["chunk", self.feature, target], features):
            with self.assertRaisesRegex(ValueError, "A1"):
                resolve_execution(p, args)
        with self.assertRaisesRegex(ValueError, "A1"):
            begin(p, [target], digest)

    def test_analysis_requires_complete_current_evidence(self):
        p = self.project
        self.prepare("alpha")
        self.prepare("beta")
        features = ["alpha", "beta"]
        path, report = self.review(features)
        self.assertEqual({}, report["tasks"])
        for changed in ({"inputs_sha256": "old"}, {"reviewer": " "}, {"consistency": None},
                        {"plans": dict([next(iter(report["plans"].items()))])}, {"findings": []},
                        {"findings": {"A": {"severity": "other"}}},
                        {"findings": {"A": {"severity": "medium", "summary": "problem",
                                            "evidence": {"unknown.md": "ID"}, "recommendation": "fix"}}}):
            path.write_text(yaml.safe_dump({**report, **changed}))
            with self.assertRaises(ValueError):
                p.stage(features, apply=True)
        path.write_text(yaml.safe_dump(report) + "findings: {}\n")
        with self.assertRaisesRegex(ValueError, "unique"):
            p.stage(features)
        path.write_text(yaml.safe_dump(report))
        result = p.stage(features, apply=True)
        source = self.root / result["stage"] / "spec-execution-plan.yml"
        legacy = yaml.safe_load(source.read_bytes())
        del legacy["analysis"]
        source.write_text(yaml.safe_dump(legacy))
        with self.assertRaisesRegex(ValueError, "predates"):
            p.verify(source.parent.name)

    def test_native_analysis_requires_pinned_context_and_plan_review(self):
        import spec_analysis
        from library_text import sha
        p = self.project
        self.prepare(self.feature)
        features = [self.feature]
        path, report = self.review(features)
        self.assertIn(self.feature, report["tasks"])
        report["tasks"] = {}
        path.write_text(yaml.safe_dump(report))
        with self.assertRaisesRegex(ValueError, "provenance"):
            p.stage(features)
        with self.assertRaisesRegex(ValueError, "pinned Spec Kit"):
            spec_analysis.native_context(p, self.feature, None)
        kit = self.root / "kit"
        self.put("kit/.specify/extensions.yml", "hooks: {}")
        with self.assertRaisesRegex(ValueError, "custom"):
            spec_analysis.native_context(p, self.feature, kit)
        (kit / ".specify/extensions.yml").unlink()
        stub = """import json, os, sys
assert sys.argv[1:] == ['--json', '--require-spec', '--require-tasks', '--include-tasks']
assert os.environ['SPECIFY_FEATURE_NO_PERSIST'] == '1'
folder = os.path.abspath(os.environ['SPECIFY_FEATURE_DIRECTORY'])
print(json.dumps({'FEATURE_DIR': folder, 'AVAILABLE_DOCS': ['tasks.md']}))
"""
        check = self.put(f"kit/{spec_analysis.CHECK}", stub)
        self.put(f"kit/{spec_analysis.SKILL}", "Analyze fixture")
        pins = {spec_analysis.CHECK: sha(check.read_bytes()), spec_analysis.SKILL: sha(b"Analyze fixture")}
        with patch.object(spec_analysis, "ANALYZE", pins):
            path, report = self.review(features)
            before = self.files()
            ready = spec_analysis.native_context(p, self.feature, kit)
            self.assertEqual("awaiting native analysis", ready["state"])
            root = self.root / ready["stage"]
            for name in ("spec.md", "plan.md", "tasks.md", "data-model.md"):
                self.assertEqual(before[Path("specs/001-login") / name], (root / "specs/001-login" / name).read_bytes())
            self.assertEqual(before, {f: data for f, data in self.files().items() if not (self.root / f).is_relative_to(root)})
            native = {"native_sha256": "stale", "provenance": "Tasks generation record", "result": "Fixture result"}
            report["tasks"][self.feature] = native
            path.write_text(yaml.safe_dump(report))
            with self.assertRaisesRegex(ValueError, "native Analyze"):
                p.stage(features)
            native["native_sha256"] = ready["native_sha256"]
            path.write_text(yaml.safe_dump(dict(report, plans={})))
            with self.assertRaisesRegex(ValueError, "reviewed plan"):
                p.stage(features)
            path.write_text(yaml.safe_dump(report))
            self.assertEqual("preview", p.stage(features)["state"])

    def test_derive_never_requests_native_analysis(self):
        self.put("rflow.yml", "version: 1\nspecifications: {task_source: derive}")
        self.project = Project(self.root)
        self.prepare(self.feature)
        self.assertEqual([], self.project.stage([self.feature])["analysis"]["task_provenance"])
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke(SHARED / "scripts/speckit.py", "native-analysis", self.feature)

    def test_generated_stage_is_stable_bound_and_immutable(self):
        from spec_execution import resolve_execution
        p = self.project
        self.prepare("beta")
        self.prepare("alpha", ["beta"])
        self.review(["alpha", "beta"])
        before = self.files()
        preview = p.stage(["beta", "alpha"])
        self.assertEqual(before, self.files())
        first = p.stage(["alpha", "beta"], apply=True, expected=preview["stage_sha256"])
        self.assertEqual(preview["stage"], first["stage"])
        self.assertRegex(first["stage"], r"^prompts/specexec/alpha-[a-f0-9]{12}$")
        stage = self.root / first["stage"]
        prior = self.files()
        self.assertEqual("reused", p.stage(["beta", "alpha"], apply=True)["state"])
        self.assertEqual(first["stage"], resolve_execution(p, ["beta", "alpha"])["stage"])
        self.assertEqual(prior, self.files())
        with self.assertRaisesRegex(ValueError, "No prepared"):
            resolve_execution(p, ["alpha"])
        path = self.root / "prompts/flowspecs/alpha/plan-alpha.md"
        path.write_text("Reviewed detail.\n" + path.read_text())
        with self.assertRaisesRegex(ValueError, "Stale"):
            resolve_execution(p, ["alpha", "beta"])
        self.assertEqual("analysis_required", p.stage(["alpha", "beta"])["state"])
        self.review(["alpha", "beta"])
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            p.stage(["alpha", "beta"], apply=True, expected=preview["stage_sha256"])
        second = p.stage(["beta", "alpha"], apply=True)
        self.assertNotEqual(first["stage"], second["stage"])
        self.assertEqual(second["stage"], resolve_execution(p, ["alpha", "beta"])["stage"])
        for name, data in prior.items():
            if (self.root / name).is_relative_to(stage):
                self.assertEqual(data, (self.root / name).read_bytes())
        copy = next((self.root / second["stage"]).rglob("plan-alpha.md"))
        copy.write_text("corrupt")
        with self.assertRaisesRegex(ValueError, "modified"):
            p.stage(["alpha", "beta"], apply=True)
        self.assertEqual("corrupt", copy.read_text())

    def test_resolution_requires_unique_current_stage_and_valid_scope(self):
        from spec_execution import resolve_execution
        p = self.project
        self.prepare("alpha")
        self.prepare("beta")
        self.review(["alpha", "beta"])
        self.review(["alpha", "beta"], groups=[["beta"], ["alpha"]])
        first = p.stage(["alpha", "beta"], apply=True)
        second = p.stage(["alpha", "beta"], groups=[["beta"], ["alpha"]], apply=True)
        self.assertNotEqual(first["stage"], second["stage"])
        with self.assertRaisesRegex(ValueError, "Multiple current stages"):
            resolve_execution(p, ["alpha", "beta"])
        self.assertEqual("preview", resolve_execution(p, ["wave", "wave-001", first["stage"], "--dry-run"])["action"])
        self.assertEqual({"chunk": "alpha"}, resolve_execution(p, ["chunk", "alpha", second["stage"]])["selection"])
        for mode in ("wave", "chunk"):
            with self.assertRaisesRegex(ValueError, "Unknown"):
                resolve_execution(p, [mode, "bad", second["stage"]])

    def test_exec_handoff_and_partial_resume_keep_exact_scope(self):
        self.prepare(self.feature)
        self.review([self.feature])
        script = SHARED / "scripts/speckit.py"
        preview = self.invoke(script, "stage", self.feature)
        self.assertNotIn("handoff", preview)
        digest = preview["stage_sha256"]
        args = ("stage", self.feature, "--apply", digest)
        published = self.invoke(script, *args)
        self.assertNotIn("handoff", published)
        stage = published["stage"]
        reused = self.invoke(script, *args, "--exec")
        self.assertEqual({"skill": "rexecspecs", "target": stage, "stage_sha256": digest}, reused["handoff"])
        self.assertEqual("start", self.invoke(script, "resolve", stage)["action"])
        self.assertFalse((self.root / stage / "runs").exists())
        started = self.invoke(script, "begin", digest, "wave", "wave-001", stage)
        record = self.root / started["run"] / "spec-run.yml"
        data = yaml.safe_load(record.read_text())
        record.write_text(yaml.safe_dump(dict(data, status="interrupted")))
        resume = self.invoke(script, "resolve", "resume", self.feature)
        self.assertEqual({"wave": "wave-001"}, resume["selection"])
        record.write_text(yaml.safe_dump(dict(data, selection={})))
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke(script, "resolve", "resume", self.feature)
        record.write_text(yaml.safe_dump(dict(data, status="completed")))
        self.assertEqual("review_overlap", self.invoke(script, "resolve", stage)["action"])
        self.assertEqual("already_completed", self.invoke(script, "resolve", "wave", "wave-001", stage)["action"])

    def test_wave_source_is_bound_to_reviewed_stage(self):
        from execution_runtime import freeze_source, ExecutionValidationError
        self.prepare(self.feature)
        self.review([self.feature])
        stage = self.project.stage([self.feature], apply=True)
        plan = next((self.root / stage["stage"] / "waves").glob("*/plans/*/*.md"))
        self.assertEqual(stage["stage_sha256"], freeze_source(plan, self.root)["stage_sha256"])
        self.spec.write_text(self.spec.read_text() + "\n- FR-003: changed.\n")
        with self.assertRaises(ExecutionValidationError):
            freeze_source(plan, self.root)

    def test_bound_run_resolution_resume_and_repeat(self):
        from spec_execution import begin, resolve_execution
        p = self.project
        self.prepare(self.feature)
        self.review([self.feature])
        result = p.stage([self.feature], apply=True)
        target = [self.feature]
        digest = result["stage_sha256"]
        before = self.files()
        self.assertTrue(resolve_execution(p, [*target, "--dry-run"])["dry_run"])
        with self.assertRaises(ValueError):
            begin(p, target, "0" * 64)
        self.assertEqual(before, self.files())
        started = begin(p, target, digest)
        self.assertEqual("offer_resume", begin(p, target, digest)["action"])
        self.assertEqual(started["run"], resolve_execution(p, ["resume", self.feature])["run"])
        self.assertEqual("resume", resolve_execution(p, ["resume", started["run"]])["action"])
        record = self.root / started["run"] / "spec-run.yml"
        data = yaml.safe_load(record.read_text())
        record.write_text(yaml.safe_dump(dict(data, stage_sha256="0" * 64)))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            resolve_execution(p, ["resume", self.feature])
        record.write_text(yaml.safe_dump(dict(data, status="completed")))
        self.assertEqual("already_completed", begin(p, target, digest)["action"])
        with self.assertRaisesRegex(ValueError, "resumable"):
            resolve_execution(p, ["resume", self.feature])
        self.assertNotEqual(started["run"], begin(p, target, digest, repeat=True)["run"])
        self.spec.write_text(self.spec.read_text() + "\n- FR-003: Drift.\n")
        with self.assertRaisesRegex(ValueError, "stale"):
            resolve_execution(p, ["resume", self.feature])

    def test_independent_wave_requires_evidence(self):
        p = self.project
        self.prepare("alpha")
        self.prepare("beta")
        group = ["alpha", "beta"]
        with self.assertRaises(FileNotFoundError):
            p.stage(group, "parallel", [group])
        fixture = SKILLS / "rexecbatch/tests/fixtures/valid-basic"
        base = "prompts/specexec/parallel/waves/wave-001"
        for name in ("batch-source-order.yml", "independence-assessment.yml"):
            text = (fixture / name).read_text()
            for i, child in enumerate(group, 1):
                text = text.replace(f".agents/skills/rexecbatch/tests/fixtures/valid-basic/plans/0{i}-{child}/",
                                    f"prompts/flowspecs/{child}/")
            text = text.replace(".agents/skills/rexecbatch/tests/fixtures/valid-basic/batch-index.md",
                                f"{base}/batch-source-order.yml")
            self.put(f"{base}/{name}", text)
        with self.assertRaisesRegex(ValueError, "Batch Child Metadata"):
            p.stage(group, "parallel", [group])
        for i, child in enumerate(group, 1):
            plan = self.root / f"prompts/flowspecs/{child}/plan-{child}.md"
            batch = (fixture / f"plans/0{i}-{child}/plan-{child}.md").read_text()
            section = batch.split("## Batch Child Metadata")[1].split("## Scope Boundaries")[0]
            plan.write_text(plan.read_text() + "\n## Batch Child Metadata" + section)
        self.review(group, "parallel", [group])
        p.stage(group, "parallel", [group], apply=True)
        p.limit = 1
        wave = p.verify("parallel")["waves"][0]
        self.assertEqual(2, wave["wave_safe_max_concurrency"])
        self.assertEqual(1, wave["max_concurrency"])
        proofs = "prompts/flowspecs/alpha/proofs"
        shutil.copytree(self.root / base, self.root / proofs / "wave-001")
        auto = p.stage(group, groups=[group], proofs_root=proofs, apply=True)
        self.assertEqual(1, auto["waves"][0]["max_concurrency"])
        self.assertEqual("reused", p.stage(group, groups=[group], proofs_root=proofs, apply=True)["state"])
        self.put(f"{proofs}/wave-001/independence-assessment.yml", "invalid: true")
        self.assertEqual("validated", p.verify(Path(auto["stage"]).name)["state"])
        self.put(f"{base}/independence-assessment.yml", "safe_max_concurrency: 2\n")
        with self.assertRaises(CheckFailure):
            p.verify("parallel")

    def test_resource_conflict_and_coverage(self):
        self.prepare("alpha", resources=["cache"])
        self.prepare("beta", resources=["cache"])
        with self.assertRaisesRegex(ValueError, "Shared resources"):
            self.project.stage(["alpha", "beta"], "blocked", [["alpha", "beta"]])
        path = self.root / "prompts/flowspecs/alpha/plan-alpha.md"
        path.write_text(path.read_text().replace("[spec:FR-001]", ""))
        with self.assertRaisesRegex(ValueError, "FR-001"):
            self.project.stage(["alpha"], "blocked")
        self.put("prompts/flowspecs/alpha/chunks.yml", "alpha: {covers: [FR-001]}")
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.project.sync("alpha", "update")

    def test_split_feature_and_invalid_paths(self):
        p = self.project
        items = list(p.snapshot(self.feature)["items"])
        for name in ("../escape", "bad/name", ".git"):
            with self.assertRaises(ValueError):
                p.snapshot(name)
        mapping = {"foundation": {"covers": items[:3]}, "rest": {"covers": items[3:], "depends_on": ["foundation"]}}
        self.put("prompts/flowspecs/001-login/chunks.yml", yaml.safe_dump(mapping))
        digest = p.sync(self.feature, "create", True)["spec_sha256"]
        for chunk, fields in mapping.items():
            self.plan(self.feature, chunk, fields["covers"], digest)
        self.review([self.feature], "split")
        self.assertEqual(2, len(p.stage([self.feature], "split")["waves"]))
        try:
            (self.root / "specs/001-login/contracts/unsafe.md").symlink_to(self.spec)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "symlink"):
            p.snapshot(self.feature)


if __name__ == "__main__":
    unittest.main()
