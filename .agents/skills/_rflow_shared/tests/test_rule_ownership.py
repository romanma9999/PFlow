from __future__ import annotations

import json
import re
import sys
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
SHARED = ROOT / ".agents/skills/_rflow_shared"
SCHEMAS = SHARED / "schemas"
CODEX_AGENTS = ROOT / ".codex/agents"
SHARED_SCRIPTS = SHARED / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from execution_runtime import (  # noqa: E402
    DEFAULT_SCHEMA_STORE,
    EXECUTION_SCHEMAS,
    read_json,
    validate_judge_assignment,
    validate_worker_assignment,
)


class RuleOwnershipTests(unittest.TestCase):
    def test_current_format_policy_and_execution_owners_are_canonical(self) -> None:
        ownership = (SHARED / "role_ownership_contract.md").read_text(encoding="utf-8")
        architecture = (SHARED / "execution_architecture_contract.md").read_text(encoding="utf-8")
        self.assertIn("## Current-format-only maintenance policy", ownership)
        self.assertIn("| `rbench`", ownership)
        self.assertIn("direct handoff", ownership)
        self.assertIn("sole team manager", architecture)
        self.assertIn("reditjson", architecture)
        self.assertIn("never authorize acceptance", architecture)

    def test_review_discovery_and_advisory_handoff(self) -> None:
        manifest = json.loads((ROOT / ".agents/skill_discovery_manifest.json").read_text(encoding="utf-8"))
        review, = [item for item in manifest["skills"] if item["name"] == "rreview"]
        self.assertEqual("[target] [review instructions]", review["argument_hint"])
        self.assertIn("read-only", review["description"])
        skill = (ROOT / review["path"]).read_text(encoding="utf-8")
        ownership = (SHARED / "role_ownership_contract.md").read_text(encoding="utf-8")
        owner, = [line for line in ownership.splitlines() if line.startswith("| `rreview`")]
        self.assertIn("advisory findings", owner)
        self.assertIn("Never issue a judge verdict or grant acceptance", skill)
        example = "rcreate Address R1 and R3 from this review."
        self.assertIn(example, skill)
        self.assertIn(example, (ROOT / "README.md").read_text(encoding="utf-8"))
        create = (SHARED.parent / "rcreate/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("selected IDs", create)
        self.assertIn("`rreview`", create)

    def test_dispatch_carrier_has_immutable_coordinates_and_worker_only_pain_context(self) -> None:
        carrier = (ROOT / ".agents/skills/rexecplan/role_dispatch_prompt_template.md").read_text(encoding="utf-8")
        self.assertEqual(
            {"workspace_path", "assignment_path", "assignment_sha256", "pain_store_path"},
            set(re.findall(r"\{([^}]+)\}", carrier)),
        )
        worker, judge = re.split(r"(?m)^## Judge assignment carrier$", carrier)
        self.assertIn("zero inherited history", worker)
        self.assertIn("Use Workspace path as workdir", worker)
        self.assertIn("pain_store_path", worker)
        self.assertNotIn("pain_store_path", judge)
        self.assertNotIn("owner token", carrier.lower())

    def test_assignment_transport_is_non_authoritative_and_shared_by_batch_judge(self) -> None:
        architecture = (SHARED / "execution_architecture_contract.md").read_text(encoding="utf-8")
        evidence = (SHARED / "execution_evidence_contract.md").read_text(encoding="utf-8")
        isolation = (SHARED / "agent_isolation_contract.md").read_text(encoding="utf-8")
        batch = (ROOT / ".agents/skills/rexecbatch/verification_merge_details.md").read_text(encoding="utf-8")
        self.assertIn("inbox/<dispatch-id>/assignment.json", architecture)
        self.assertIn("never an `artifact_ref`", architecture)
        self.assertIn("does not rehash the staged", architecture)
        self.assertIn("sole assignment authority", evidence)
        self.assertIn("normalized relative", isolation)
        self.assertIn("Workspace path, relative staged Assignment path", isolation)
        self.assertIn("shared", batch)
        self.assertIn("stage-assignment", batch)

    def test_custom_agent_profiles_have_current_unique_boundaries(self) -> None:
        expected = {
            "rflow-plan-orchestrator.toml": ("rflow_plan_orchestrator", True, "rexecplan/SKILL.md"),
            "rflow-batch-orchestrator.toml": ("rflow_batch_orchestrator", True, "rexecbatch/SKILL.md"),
            "rflow-executor.toml": ("rflow_executor", False, "executor_runtime_contract.md"),
            "rflow-judge.toml": ("rflow_judge", False, "judge_runtime_contract.md"),
        }
        self.assertEqual(set(expected), {path.name for path in CODEX_AGENTS.glob("*.toml")})
        for filename, (name, multi_agent, entrypoint) in expected.items():
            text = (CODEX_AGENTS / filename).read_text(encoding="utf-8")
            self.assertIn(f'name = "{name}"', text)
            self.assertIn(entrypoint, text)
            self.assertIn(f"multi_agent = {str(multi_agent).lower()}", text)
            if filename in {"rflow-executor.toml", "rflow-judge.toml"}:
                self.assertIn("resident", text.lower())
                self.assertIn("zero", text.lower())

        executor = tomllib.loads((CODEX_AGENTS / "rflow-executor.toml").read_text(encoding="utf-8"))
        judge = tomllib.loads((CODEX_AGENTS / "rflow-judge.toml").read_text(encoding="utf-8"))
        self.assertNotIn("model", executor)
        self.assertNotIn("model_reasoning_effort", executor)
        self.assertEqual("gpt-6.2-sol", judge["model"])
        self.assertEqual("xhigh", judge["model_reasoning_effort"])
        runtime_docs = (CODEX_AGENTS / "README.md").read_text(encoding="utf-8")
        self.assertIn("does not pin `model`", runtime_docs)
        self.assertIn("worker-only `--model`", runtime_docs)

    def test_exact_execution_schema_set_and_all_offline_refs_resolve(self) -> None:
        expected_files = {f"{name}.schema.json" for name in EXECUTION_SCHEMAS}
        self.assertTrue(expected_files <= {path.name for path in SCHEMAS.glob("*.schema.json")})
        for name in EXECUTION_SCHEMAS:
            DEFAULT_SCHEMA_STORE.validator(name)

    def test_materialized_current_fixtures_validate(self) -> None:
        fixture_root = SHARED / "tests/fixtures/current-execution"
        self.assertEqual(
            {f"{name}.json" for name in EXECUTION_SCHEMAS},
            {path.name for path in fixture_root.glob("*.json")},
        )
        for name in EXECUTION_SCHEMAS:
            document = read_json(fixture_root / f"{name}.json")
            DEFAULT_SCHEMA_STORE.validate(document, name)
        validate_worker_assignment(read_json(fixture_root / "worker_assignment.json"))
        validate_judge_assignment(read_json(fixture_root / "judge_assignment.json"))

    def test_rfinalize_rules_remain_single_owned(self) -> None:
        skill = (ROOT / ".agents/skills/rfinalize/SKILL.md").read_text(encoding="utf-8")
        details = (ROOT / ".agents/skills/rfinalize/delegation_mode_details.md").read_text(encoding="utf-8")
        joined = skill + "\n" + details
        self.assertEqual(1, joined.count("review the implementation, fix"))
        self.assertNotIn("| `--save` |", skill)
        self.assertNotIn("rplan --exec", skill)
        self.assertEqual(1, details.count("invoke `rplan --exec` exactly once"))
        self.assertEqual(1, joined.count("Invoke plain `rexec <saved-prompt-path>`"))


if __name__ == "__main__":
    unittest.main()
