from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / ".agents/skills/_rflow_shared/tests"))
from execution_test_helpers import materialize_direct_handoff  # noqa: E402

ROUTER_PATH = ROOT / ".agents/skills/rplan/scripts/routing_validator.py"
HANDOFF_PATH = ROOT / ".agents/skills/rplan/scripts/validate_direct_handoff.py"
FIXTURE_PROMPT_PATH = ".agents/skills/rplan/tests/fixtures/direct/finalized-prompt.md"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


router = load_module("routing_validator", ROUTER_PATH)
handoff = load_module("validate_direct_handoff", HANDOFF_PATH)


def routing_assessment() -> dict[str, object]:
    return {
        "kind": "rplan_routing_assessment",
        "context_continuity": {
            "risk": "low",
            "confidence": "high",
            "rationale": "The bounded implementation and verification surface can remain active without material context loss.",
            "repository_and_specification_surface": ["one implementation module", "one focused test module"],
            "expected_exploration_and_implementation_breadth": "narrow",
            "expected_verification_and_debugging_load": "light",
            "context_loss_likelihood": "low",
            "repository_evidence": [FIXTURE_PROMPT_PATH],
        },
        "formal_acceptance_requested": False,
        "explicit_override": "none",
        "base_route": "direct",
        "batch_plausibility": {
            "multiple_cohesive_outcomes": False,
            "apparently_disjoint_ownership": False,
            "no_visible_correctness_coupling": True,
            "material_parallel_benefit": False,
            "repository_evidence": [FIXTURE_PROMPT_PATH],
        },
        "independence_assessment_path": None,
        "selected_route": "direct",
        "recommendation": {
            "execution": "rexec prompts/test-direct-handoff.json",
            "model": "gpt-6.2-sol",
            "reasoning_effort": "medium",
            "task_complexity": "medium",
            "context_continuity_risk": "low",
            "assessment_confidence": "high",
            "assurance_level": "direct development evidence",
            "reason": "Low context-continuity risk is supported by the focused repository surface.",
            "decomposition": "none",
            "acceptance_advisory": None,
        },
    }


def select_single(
    assessment: dict[str, object],
    *,
    risk: str = "moderate",
    confidence: str = "high",
) -> None:
    assessment["context_continuity"]["risk"] = risk
    assessment["context_continuity"]["confidence"] = confidence
    assessment["context_continuity"]["context_loss_likelihood"] = risk if risk != "low" else "moderate"
    assessment["base_route"] = "single"
    assessment["selected_route"] = "single"
    recommendation = assessment["recommendation"]
    recommendation["execution"] = "rexecplan prompts/test-plan.md"
    recommendation["context_continuity_risk"] = risk
    recommendation["assessment_confidence"] = confidence
    recommendation["assurance_level"] = "judge-backed acceptance"


class ContextFirstRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        (ROOT / ".runtime/tmp").mkdir(parents=True, exist_ok=True)

    def test_materialized_direct_handoff_fixture_validates(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as folder:
            repo = Path(folder)
            fixture = materialize_direct_handoff(repo)
            self.assertEqual([], handoff.validate_handoff(fixture, repo))

    def test_direct_projection_relationships(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as folder:
            repo = Path(folder)
            path = materialize_direct_handoff(repo)
            for defect, expected in (
                ("criterion", "duplicate criterion_id"), ("check", "duplicate check_id"),
                ("missing", "unknown checks"), ("orphan", "not referenced"),
                ("inventory", "run_scoped_check_ids"), ("scope", "present and absent"),
            ):
                with self.subTest(defect=defect):
                    doc = json.loads(path.read_bytes())
                    projection = doc["criteria_projection"]
                    criteria = projection["acceptance_criteria"]
                    checks = projection["required_checks"]
                    if defect == "criterion":
                        criteria[1]["id"] = criteria[0]["id"]
                    elif defect == "check":
                        checks[1]["id"] = checks[0]["id"]
                    elif defect == "missing":
                        criteria[0]["check_ids"] = ["missing"]
                    elif defect == "orphan":
                        criteria.pop()
                    elif defect == "inventory":
                        projection["run_scoped_check_ids"] = [checks[0]["id"]]
                    else:
                        doc["scope"]["required_absent"] = doc["scope"]["required_present"]
                    doc["handoff_sha256"] = handoff.canonical_digest(doc)
                    self.assertIn(expected, " ".join(handoff.validate_handoff_document(doc, path, repo)))

    def test_failed_seal_preserves_draft_for_retry(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as folder:
            repo = Path(folder)
            path = materialize_direct_handoff(repo)
            doc = json.loads(path.read_bytes())
            doc["handoff_sha256"] = "0" * 64
            original = json.dumps(doc).encode()
            path.write_bytes(original)
            prompt = repo / doc["finalized_prompt"]["path"]
            content = prompt.read_bytes()
            prompt.write_bytes(b"changed")
            command = [sys.executable, str(HANDOFF_PATH.with_name("seal_direct_handoff.py")),
                       str(path), "--repo-root", str(repo)]
            self.assertIn(b"prompt digest mismatch", subprocess.run(command, capture_output=True).stderr)
            self.assertEqual(original, path.read_bytes())
            prompt.write_bytes(content)
            subprocess.run(command, check=True, capture_output=True)
            sealed = path.read_bytes()
            self.assertEqual([], handoff.validate_handoff(path, repo))
            self.assertIn(b"refusing to reseal", subprocess.run(command, capture_output=True).stderr)
            self.assertEqual(sealed, path.read_bytes())

    def test_low_context_risk_selects_direct(self) -> None:
        route, _ = router.decide_route(routing_assessment())
        self.assertEqual("direct", route)

    def test_moderate_and_high_context_risk_select_one_cohesive_plan(self) -> None:
        for risk in ("moderate", "high"):
            assessment = routing_assessment()
            select_single(assessment, risk=risk)
            route, reasons = router.decide_route(assessment)
            self.assertEqual("single", route)
            self.assertTrue(any(risk in reason for reason in reasons))
            self.assertEqual("none", assessment["recommendation"]["decomposition"])

    def test_valid_conservative_uncertainty_selects_single(self) -> None:
        assessment = routing_assessment()
        select_single(assessment, risk="low", confidence="low")
        route, reasons = router.decide_route(assessment)
        self.assertEqual("single", route)
        self.assertTrue(any("conservatively uncertain" in reason for reason in reasons))

    def test_malformed_or_incomplete_context_evidence_fails(self) -> None:
        assessment = routing_assessment()
        del assessment["context_continuity"]["rationale"]
        with self.assertRaises(router.RoutingError):
            router.decide_route(assessment)

    def test_single_override_forces_one_cohesive_plan(self) -> None:
        assessment = routing_assessment()
        assessment["explicit_override"] = "single"
        assessment["selected_route"] = "single"
        assessment["recommendation"]["execution"] = "rexecplan prompts/test-plan.md"
        assessment["recommendation"]["assurance_level"] = "judge-backed acceptance"
        route, reasons = router.decide_route(assessment, force_single=True)
        self.assertEqual("single", route)
        self.assertTrue(any("explicitly required" in reason for reason in reasons))

    def test_cross_component_scope_does_not_independently_veto_direct(self) -> None:
        assessment = routing_assessment()
        assessment["context_continuity"]["repository_and_specification_surface"] = [
            "service and CLI components with a shared invariant"
        ]
        assessment["context_continuity"]["expected_exploration_and_implementation_breadth"] = "broad"
        route, _ = router.decide_route(assessment)
        self.assertEqual("direct", route)

    def test_durable_acceptance_preserves_base_but_requires_a_plan(self) -> None:
        assessment = routing_assessment()
        assessment["formal_acceptance_requested"] = True
        with self.assertRaisesRegex(router.RoutingError, "single"):
            router.decide_route(assessment)
        assessment["selected_route"] = "single"
        assessment["recommendation"].update(execution="rexecplan prompts/plan.md",
                                            assurance_level="judge-backed acceptance")
        self.assertEqual("single", router.decide_route(assessment)[0])

    def test_terminal_verification_requires_verified_command_in_all_modes(self) -> None:
        assessment = routing_assessment()
        assessment["terminal_verification_requested"] = True
        rec = assessment["recommendation"]
        rec["assurance_level"] = "terminal verification"
        with self.assertRaises(router.RoutingError):
            router.decide_route(assessment)
        rec["execution"] = "rexec --verify prompts/test-direct-handoff.json"
        for mode in ("normal", "dry-run", "exec"):
            self.assertEqual(rec, router.recommendation_projection(assessment, mode))

    def test_unavailable_independent_context_blocks_verified_execution(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as tmp:
            root = Path(tmp)
            materialize_direct_handoff(root)
            (root / "rflow.yml").write_text("version: 1\nenvironment: {platform: codex}\n"
                                           "capabilities: {independent_context: disabled}\n")
            assessment = routing_assessment()
            self.assertEqual("direct", router.decide_route(assessment, repo_root=root)[0])
            assessment["terminal_verification_requested"] = True
            assessment["recommendation"].update(execution="rexec --verify prompts/test-direct-handoff.json",
                                                assurance_level="terminal verification")
            with self.assertRaisesRegex(router.RoutingError, "independent_context"):
                router.recommendation_projection(assessment, "exec", repo_root=root)

    def test_external_handoff_uses_target_assessment_and_policy(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as tmp:
            root = Path(tmp)
            path = materialize_direct_handoff(root)
            document = json.loads(path.read_bytes())
            routing = root / document["routing"]["assessment_path"]
            assessment = json.loads(routing.read_bytes())
            config = root / "rflow.yml"
            config.write_text("version: 1\nenvironment: {platform: generic}\n"
                              "verification: {independent_review: required}\n")
            self.assertTrue(handoff.validate_handoff(path, root))
            rec = assessment["recommendation"]
            rec.update(model="inherit", assurance_level="terminal verification",
                       execution="rexec --verify " + path.relative_to(root).as_posix())

            def save():
                routing.write_text(json.dumps(assessment))
                document["routing"]["assessment_sha256"] = hashlib.sha256(routing.read_bytes()).hexdigest()
                document["handoff_sha256"] = handoff.canonical_digest(document)
                path.write_text(json.dumps(document))

            save()
            self.assertEqual([], handoff.validate_handoff(path, root))
            rec["execution"] = "rexec " + path.relative_to(root).as_posix()
            rec["assurance_level"] = "direct development evidence"
            save()
            self.assertIn("--verify", " ".join(handoff.validate_handoff(path, root)))
            rec["assurance_level"] = "terminal verification"
            rec["execution"] = "rexec --verify prompts/wrong.json"
            save()
            self.assertTrue(handoff.validate_handoff(path, root))
            rec["execution"] = "rexec --verify " + path.relative_to(root).as_posix()
            assessment["selected_route"] = "single"
            save()
            self.assertTrue(handoff.validate_handoff(path, root))

    def test_failed_seal_is_unchanged_and_retryable(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as tmp:
            root = Path(tmp)
            path = materialize_direct_handoff(root)
            document = json.loads(path.read_bytes())
            document["handoff_sha256"] = "0" * 64
            path.write_text(json.dumps(document))
            original = path.read_bytes()
            prompt = root / document["finalized_prompt"]["path"]
            content = prompt.read_bytes()
            prompt.write_text("stale")

            def seal():
                return subprocess.run([sys.executable, str(HANDOFF_PATH.with_name("seal_direct_handoff.py")),
                                       path.relative_to(root), "--repo-root", str(root)],
                                      cwd=ROOT, capture_output=True, text=True)

            self.assertNotEqual(0, seal().returncode)
            self.assertEqual(original, path.read_bytes())
            prompt.write_bytes(content)
            result = seal()
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([], handoff.validate_handoff(path, root))
            sealed = path.read_bytes()
            self.assertNotEqual(0, seal().returncode)
            self.assertEqual(sealed, path.read_bytes())
            self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_batch_command_matches_proof_config_and_index(self) -> None:
        fixture = ROOT / ".agents/skills/_rflow_bench/cases/extra-hard/routing-assessment.json"
        assessment = json.loads(fixture.read_bytes())
        rec = assessment["recommendation"]
        rec["execution"] = rec["execution"].replace(" 3 ", " 99 ")
        with self.assertRaisesRegex(router.RoutingError, "concurrency"):
            router.decide_route(assessment)
        with tempfile.TemporaryDirectory(dir=ROOT / ".runtime/tmp") as tmp:
            root = Path(tmp)
            shutil.copytree(fixture.parent, root / fixture.parent.relative_to(ROOT))
            (root / "rflow.yml").write_text("version: 1\nenvironment: {platform: codex}\n"
                                           "execution: {max_concurrency: 2}\npaths: {prompts: custom}\n")
            proof = assessment["independence_assessment_path"]
            target = root / "custom/test/independence-assessment.yml"
            target.parent.mkdir(parents=True)
            shutil.copyfile(root / proof, target)
            assessment["independence_assessment_path"] = target.relative_to(root).as_posix()
            for cap in (1, 2):
                rec["execution"] = f"rexecbatch --max-concurrency {cap} custom/test/batch-index.md"
                self.assertEqual("independent_batch", router.decide_route(assessment, repo_root=root)[0])
            for cap, group in ((3, "test"), (2, "other"), (1, "../test")):
                rec["execution"] = f"rexecbatch --max-concurrency {cap} custom/{group}/batch-index.md"
                with self.assertRaises(router.RoutingError):
                    router.decide_route(assessment, repo_root=root)

    def test_safety_attributes_are_not_post_authorization_route_fields(self) -> None:
        assessment = routing_assessment()
        assessment["context_continuity"]["rationale"] = (
            "Authorization permitted safeguarded external state; the active working set remains bounded."
        )
        self.assertEqual("direct", router.decide_route(assessment)[0])
        assessment["no_external_or_destructive_state"] = True
        with self.assertRaises(router.RoutingError):
            router.decide_route(assessment)

    def test_complexity_changes_effort_without_changing_route(self) -> None:
        assessment = routing_assessment()
        assessment["recommendation"]["task_complexity"] = "extra hard"
        assessment["recommendation"]["reasoning_effort"] = "xhigh"
        self.assertEqual("direct", router.decide_route(assessment)[0])

    def test_failed_batch_plausibility_returns_to_direct_base(self) -> None:
        assessment = routing_assessment()
        assessment["batch_plausibility"]["multiple_cohesive_outcomes"] = True
        route, reasons = router.decide_route(assessment)
        self.assertEqual("direct", route)
        self.assertTrue(any("retained context-selected base route: direct" in item for item in reasons))

    def test_missing_complete_batch_proof_returns_to_direct_base(self) -> None:
        assessment = routing_assessment()
        for field in router.BATCH_FIELDS:
            assessment["batch_plausibility"][field] = True
        route, reasons = router.decide_route(assessment)
        self.assertEqual("direct", route)
        self.assertTrue(any("independence evidence is absent" in item for item in reasons))

    def test_failed_complete_batch_proof_returns_to_direct_base(self) -> None:
        assessment = routing_assessment()
        for field in router.BATCH_FIELDS:
            assessment["batch_plausibility"][field] = True
        assessment["independence_assessment_path"] = FIXTURE_PROMPT_PATH
        route, reasons = router.decide_route(assessment)
        self.assertEqual("direct", route)
        self.assertTrue(any("retained context-selected base route: direct" in item for item in reasons))

    def test_derive_and_validate_share_route_and_limits(self) -> None:
        batch = json.loads((ROOT / ".agents/skills/_rflow_bench/cases/extra-hard/routing-assessment.json").read_bytes())
        with patch.dict(router.CONFIG["execution"], max_concurrency=1):
            with self.assertRaisesRegex(router.RoutingError, "concurrency exceeds"):
                router.decide_route(batch)
            direct = routing_assessment()
            direct["terminal_verification_requested"] = True
            single = routing_assessment()
            single["explicit_override"] = "single"
            for doc, artifact, command in (
                (batch, "prompts/batch-index.md", "rexecbatch --max-concurrency 1"),
                (single, "prompts/plan.md", "rexecplan"),
                (direct, "prompts/handoff.json", "rexec --verify"),
                (dict(direct, formal_acceptance_requested=True), "prompts/durable.md", "rexecplan"),
            ):
                draft = {k: v for k, v in doc.items() if k not in {"base_route", "selected_route"}}
                draft["recommendation"] = {k: doc["recommendation"][k] for k in ("reason", "task_complexity")}
                result, _ = router._compose(draft, False, artifact)
                self.assertEqual(f"{command} {artifact}", router.recommendation_projection(result)["execution"])
                with self.assertRaises(router.RoutingError):
                    router.decide_route(draft)
        batch["recommendation"]["execution"] = "rexecbatch --max-concurrency 99 batch-index.md"
        with self.assertRaisesRegex(router.RoutingError, "concurrency exceeds"):
            router.decide_route(batch)

    def test_dry_run_can_derive_and_validate_without_files(self) -> None:
        draft = routing_assessment()
        del draft["selected_route"], draft["base_route"]
        draft["recommendation"] = {"task_complexity": "hard", "reason": "Bounded scope"}
        command = [sys.executable, "-B", str(ROUTER_PATH), "-", "--mode", "dry-run"]
        result = subprocess.run(command + ["--derive", "prompts/task.json"],
                                input=json.dumps(draft), text=True, capture_output=True, check=True)
        check = subprocess.run(command + ["--json"], input=result.stdout,
                               text=True, capture_output=True, check=True)
        self.assertEqual("rexec prompts/task.json", json.loads(check.stdout)["recommendation"]["execution"])

    def test_proven_independence_selects_batch_from_single_base(self) -> None:
        fixture = ROOT / ".agents/skills/_rflow_bench/cases/extra-hard/routing-assessment.json"
        assessment = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertEqual("independent_batch", router.decide_route(assessment)[0])

    def test_proven_independence_selects_batch_from_direct_base(self) -> None:
        fixture = ROOT / ".agents/skills/_rflow_bench/cases/extra-hard/routing-assessment.json"
        assessment = json.loads(fixture.read_text(encoding="utf-8"))
        assessment["context_continuity"]["risk"] = "low"
        assessment["context_continuity"]["context_loss_likelihood"] = "low"
        assessment["base_route"] = "direct"
        assessment["recommendation"]["context_continuity_risk"] = "low"
        self.assertEqual("independent_batch", router.decide_route(assessment)[0])

    def test_recommendation_is_identical_for_normal_dry_run_and_exec(self) -> None:
        assessment = routing_assessment()
        projections = [
            router.recommendation_projection(assessment, mode)
            for mode in ("normal", "dry-run", "exec")
        ]
        self.assertEqual(projections[0], projections[1])
        self.assertEqual(projections[1], projections[2])

    def test_inconsistent_retained_route_fails_validation(self) -> None:
        assessment = routing_assessment()
        assessment["selected_route"] = "single"
        with self.assertRaisesRegex(router.RoutingError, "selected_route"):
            router.decide_route(assessment)

    def test_direct_handoff_detects_tampering(self) -> None:
        prompt_path = FIXTURE_PROMPT_PATH
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True).strip()
        runtime_root = ROOT / ".runtime"
        runtime_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runtime_root) as tmp:
            path = Path(tmp) / "handoff.json"
            handoff_path = path.relative_to(ROOT).as_posix()
            assessment_path = (Path(tmp) / "routing-assessment.json").relative_to(ROOT).as_posix()
            assessment = routing_assessment()
            assessment["recommendation"]["execution"] = f"rexec {handoff_path}"
            (ROOT / assessment_path).write_text(json.dumps(assessment), encoding="utf-8")
            document = {
                "kind": "direct_execution_handoff",
                "created_at_utc": "2026-08-02T00:00:00.000Z",
                "finalized_prompt": {
                    "path": prompt_path,
                    "sha256": hashlib.sha256((ROOT / prompt_path).read_bytes()).hexdigest(),
                },
                "repository": {"identity": "fixture", "base_commit": commit, "base_tree": tree},
                "scope": {
                    "semantic_write_scopes": ["src/canonical_slug.py"],
                    "required_present": ["src/canonical_slug.py"],
                    "required_absent": [],
                },
                "criteria_projection": {
                    "criteria_ledger_sha256": "1" * 64,
                    "acceptance_criteria": [{
                        "id": "slug-behavior",
                        "source": "Definition of Done",
                        "text": "Slug behavior is correct.",
                        "verification_horizon": "regression",
                        "check_ids": ["slug-tests"],
                        "failure_action": "Reject incorrect behavior.",
                    }],
                    "required_checks": [{
                        "id": "slug-tests",
                        "kind": "command",
                        "procedure": "Run slug tests.",
                        "expected_observation": "Tests pass.",
                        "evidence_class": "direct",
                        "stage": "candidate",
                        "lifecycle": "retained",
                        "failure_action": "Reject a failing candidate.",
                    }],
                    "run_scoped_check_ids": [],
                },
                "routing": {
                    "selected_route": "direct",
                    "assessment_path": assessment_path,
                    "assessment_sha256": hashlib.sha256((ROOT / assessment_path).read_bytes()).hexdigest(),
                },
                "handoff_sha256": "0" * 64,
            }
            from rflow_runtime.criteria import canonical_digest, projection_ledger
            projection = document["criteria_projection"]
            projection["criteria_ledger_sha256"] = canonical_digest(projection_ledger(projection))
            document["handoff_sha256"] = handoff.canonical_digest(document)
            path.write_text(json.dumps(document), encoding="utf-8")
            self.assertEqual([], handoff.validate_handoff(path, ROOT))
            tampered = copy.deepcopy(document)
            tampered["scope"]["semantic_write_scopes"] = ["src/other.py"]
            path.write_text(json.dumps(tampered), encoding="utf-8")
            self.assertTrue(any("handoff_sha256" in item for item in handoff.validate_handoff(path, ROOT)))


if __name__ == "__main__":
    unittest.main()
