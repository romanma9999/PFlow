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
SETUP = SKILLS.parent / "scripts/pinitrepo.py"
sys.path.insert(0, str(SHARED / "scripts"))
from speckit import Project, CheckFailure, trace_items


class SpecKitTests(unittest.TestCase):
    def test_sync_rejects_concurrent_edit_and_restores_audit(self):
        import speckit
        tasks, args = self.accepted_tasks("automatic")
        before = tasks.read_bytes()
        original = speckit.write

        def concurrent(path, data, **options):
            if path == tasks:
                tasks.write_bytes(before + b"concurrent edit")
            original(path, data, **options)

        with patch.object(speckit, "write", concurrent), self.assertRaisesRegex(ValueError, "Concurrent"):
            self.project.sync_tasks(*args, apply=True)
        self.assertEqual(before + b"concurrent edit", tasks.read_bytes())
        self.assertFalse(list(self.root.rglob("task-progress-*.json")))

    def accepted_tasks(self, mode="manual", wrong_stage=False):
        import execution_test_helpers as helpers
        from execution_runtime import candidate_from_git, file_digest
        from speckit import shape
        path = self.root / "pflow.yml"
        path.write_text(path.read_text() + f"  task_sync: {mode}\n")
        tasks = self.spec.parent / "tasks.md"
        tasks.write_bytes(tasks.read_bytes().replace(b"\n", b"\r\n"))
        self.project = Project(self.root)
        self.prepare(self.feature)
        plan = self.root / self.project.folder(self.feature) / f"plan-{self.feature}.md"
        text = plan.read_text().replace("criterion-001-login", "AC-01").replace("check-001-login", "check-1")
        text = text.replace("Add optional telemetry label", "Verify login")
        text = text.replace("Add an optional telemetry label to the existing helper while preserving current behavior.",
                            "Implement and test sign-in.")
        text = text.replace("The optional telemetry label is supported without changing current behavior.",
                            "Sign-in correctly handles valid and invalid credentials without logging passwords.")
        text = text.replace("Run the focused helper test with and without the optional label.",
                            "Test correct and incorrect credentials and inspect the logs.")
        text = text.replace("Add the optional label and run the focused helper test.", "Implement and test login.")
        text = text.replace("the label or compatibility behavior", "authentication")
        plan.write_text(text)
        stage = self.project.stage([self.feature], "sample", apply=True)["stage_sha256"]
        base, commit = helpers.initialize_git_repo(self.root)
        candidate = candidate_from_git(self.root, base_commit=base, candidate_commit=commit)
        original = helpers.judge_assignment
        projection = shape.assignment_projection(shape.parse_criteria_ledger(text, "login")[0])
        def assigned(*args, **kwargs):
            result = original(*args, **kwargs)
            for name in ("acceptance_criteria", "required_checks", "run_scoped_check_ids"):
                result[name] = projection[name]
            digest = "0"*64 if wrong_stage else stage
            result["instructions"].append(f"PFlow stage {digest} chunk {self.feature} plan {file_digest(plan)}")
            result["assignment_digest"] = helpers.digest_without_assignment_digest(result)
            return result
        with patch.object(helpers, "judge_assignment", assigned):
            run, run_path = helpers.accepted_run(self.root, candidate, "login")
        run["execution_kind"] = "plan"
        helpers.write_document(run_path, run)
        args = ("sample", stage, self.feature, self.feature, run_path.relative_to(self.root).as_posix(), ["T001"])
        return tasks, args

    def test_manual_task_sync_and_integrity(self):
        tasks, args = self.accepted_tasks()
        before = self.files()
        preview = self.project.sync_tasks(*args)
        with self.assertRaises(ValueError):
            self.project.sync_tasks(*args, apply=True)
        self.assertEqual(before, self.files())
        self.project.sync_tasks(*args, apply=True, authorize=preview["approval"])
        self.assertEqual(tasks.read_bytes(), before[tasks.relative_to(self.root)].replace(b"[ ] T001", b"[x] T001"))
        self.assertEqual(["T001"], self.project.sync(self.feature, "status")["synchronized"])
        self.assertFalse(self.project.sync_tasks(*args, apply=True)["applied"])
        self.project.verify("sample", args[1])
        tasks.write_bytes(tasks.read_bytes().replace(b"[ ] T002", b"[x] T002"))
        with self.assertRaises(ValueError):
            self.project.verify("sample", args[1])

    def test_automatic_sync_and_changed_inputs(self):
        tasks, args = self.accepted_tasks("automatic")
        with self.assertRaises(ValueError):
            self.project.sync_tasks(*args[:-1], ["T001", "T001"], apply=True)
        with self.assertRaises(ValueError):
            self.project.sync_tasks(*args[:-1], ["T404"], apply=True)
        self.project.sync_tasks(*args, apply=True)
        self.project.sync_tasks(*args[:-1], ["T002"], apply=True)
        self.project.verify("sample", args[1])
        self.assertEqual(2, tasks.read_bytes().count(b"[x]"))
        self.spec.write_text(self.spec.read_text() + "\nA new obligation")
        with self.assertRaises(ValueError):
            self.project.verify("sample", args[1])

    def test_reject_unrelated_or_unverified_run(self):
        tasks, args = self.accepted_tasks("automatic", wrong_stage=True)
        before = tasks.read_bytes()
        with self.assertRaisesRegex(ValueError, "Judge assignment"):
            self.project.sync_tasks(*args, apply=True)
        path = self.root / args[4]
        run = json.loads(path.read_bytes())
        run["outcome"] = "failed"
        path.write_text(json.dumps(run))
        with self.assertRaises(ValueError):
            self.project.sync_tasks(*args, apply=True)
        self.assertEqual(before, tasks.read_bytes())

    def test_disabled_sync(self):
        with self.assertRaisesRegex(ValueError, "disabled"):
            self.project.sync_tasks("sample", "digest", self.feature, self.feature, "missing", ["T001"])

    def setUp(self):
        scratch = SKILLS.parents[1] / ".runtime/tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=scratch, prefix="Spec Kit ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        shutil.copytree(SHARED / "tests/fixtures/speckit-to-pflow", self.root, dirs_exist_ok=True)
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
                          str(self.root), *args], text=True, cwd=self.root))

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
        template = (SKILLS / "pplan/tests/fixtures/lifecycle/additive-single.md").read_text()
        text = template.replace("Task Prompt additive behavior", tags)
        text = text.replace("criterion-telemetry-label", "criterion-" + chunk).replace(
            "check-telemetry-label", "check-" + chunk)
        text += f"\n## Spec Kit Trace\n\n- spec_sha256: {digest}\n"
        return self.put(f"{self.project.folder(feature)}/plan-{chunk}.md", text)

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
            variants = ("copilot-opus-sol", "copilot-laguna-gemma") if platform == "copilot" else (platform,)
            for stage_id in variants:
                if platform == "copilot":
                    example = SKILLS.parents[1] / f"docs/examples/{stage_id}.yml"
                    self.put("pflow.local.yml", example.read_text())
                    agents = self.invoke(SETUP, "--local-copilot", "--update")["copilot_agents"]
                    self.assertEqual(5, len(agents))
                    self.invoke(SETUP, "--local-copilot", "--validate")
                result = self.invoke(script, "stage", stage_id, self.feature, "--apply")
                state = self.invoke(script, "resume", stage_id, "--expected-sha256", result["stage_sha256"])
                self.assertEqual("validated", state["state"])
            if platform == "copilot":
                (self.root / "pflow.local.yml").unlink()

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
            self.put("pflow.yml", "version: 1\n" + config)
            with self.assertRaises(ValueError):
                Project(self.root)

    def test_specs_optional_and_custom_roots(self):
        self.put("pflow.yml", "version: 1\nfeatures: {specifications: false}")
        with self.assertRaisesRegex(ValueError, "Enable"):
            Project(self.root)
        self.put("pflow.yml", "version: 1\nspecifications: {root: designs}\npaths: {prompts: docs/tasks}")
        self.put("designs/alpha/spec.md", self.spec.read_text())
        project = Project(self.root)
        self.assertEqual("derive", project.snapshot("alpha")["task_source"])
        self.assertEqual("docs/tasks/flowspecs/alpha/index.yml", project.sync("alpha", "create", True)["index"])
        self.put("pflow.yml", "version: 1\nspecifications: {root: designs, task_source: required}")
        with self.assertRaisesRegex(ValueError, "tasks.md"):
            Project(self.root).snapshot("alpha")
        self.put("pflow.local.yml", "version: 1\nspecifications: {root: override}")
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

    def test_copy_and_contract_drift(self):
        self.prepare(self.feature)
        p = self.project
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
        self.prepare("alpha", ["beta"])
        self.prepare("beta")
        for group in ([["alpha", "beta"]], [["alpha"], ["beta"]]):
            with self.assertRaisesRegex(ValueError, "previous wave"):
                p.stage(["alpha", "beta"], "ordered", group)
        result = p.stage(["alpha", "beta"], "ordered", apply=True)
        self.assertEqual(["wave-001"], result["waves"][1]["dependencies"])
        self.assertEqual(["beta"], p.verify("ordered")["waves"][0]["chunk_ids"])
        self.prepare("x", ["y"])
        self.prepare("y", ["x"])
        with self.assertRaisesRegex(ValueError, "cycle"):
            p.stage(["x", "y"], "blocked")

    def test_independent_wave_requires_evidence(self):
        p = self.project
        self.prepare("alpha")
        self.prepare("beta")
        group = ["alpha", "beta"]
        with self.assertRaises(FileNotFoundError):
            p.stage(group, "parallel", [group])
        fixture = SKILLS / "pexecbatch/tests/fixtures/valid-basic"
        base = "prompts/specexec/parallel/waves/wave-001"
        for name in ("batch-source-order.yml", "independence-assessment.yml"):
            text = (fixture / name).read_text()
            for i, child in enumerate(group, 1):
                text = text.replace(f".agents/skills/pexecbatch/tests/fixtures/valid-basic/plans/0{i}-{child}/",
                                    f"prompts/flowspecs/{child}/")
            text = text.replace(".agents/skills/pexecbatch/tests/fixtures/valid-basic/batch-index.md",
                                f"{base}/batch-source-order.yml")
            self.put(f"{base}/{name}", text)
        with self.assertRaisesRegex(ValueError, "Batch Child Metadata"):
            p.stage(group, "parallel", [group])
        for i, child in enumerate(group, 1):
            plan = self.root / f"prompts/flowspecs/{child}/plan-{child}.md"
            batch = (fixture / f"plans/0{i}-{child}/plan-{child}.md").read_text()
            section = batch.split("## Batch Child Metadata")[1].split("## Scope Boundaries")[0]
            plan.write_text(plan.read_text() + "\n## Batch Child Metadata" + section)
        p.stage(group, "parallel", [group], apply=True)
        self.assertEqual(2, p.verify("parallel")["waves"][0]["wave_safe_max_concurrency"])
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
        self.assertEqual(2, len(p.stage([self.feature], "split")["waves"]))
        try:
            (self.root / "specs/001-login/contracts/unsafe.md").symlink_to(self.spec)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "symlink"):
            p.snapshot(self.feature)


if __name__ == "__main__":
    unittest.main()
