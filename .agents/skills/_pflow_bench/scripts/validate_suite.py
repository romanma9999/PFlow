#!/usr/bin/env python3
"""Validate all tracked pbench authority without executing benchmark cases."""

from __future__ import annotations

import json
import ast
import sys
from pathlib import Path

from jsonschema.validators import validator_for

from benchlib import BENCH_ROOT, REPO_ROOT, BenchError, load_json, path_digest, safe_join, schema_errors


def _oracle_behavior_ids(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(target, ast.Name) and target.id == "PBENCH_BEHAVIORS" for target in node.targets):
            continue
        value = ast.literal_eval(node.value)
        if not isinstance(value, (list, tuple)) or any(not isinstance(item, str) or not item for item in value):
            raise ValueError("PBENCH_BEHAVIORS must be a non-empty literal string list or tuple")
        return list(value)
    raise ValueError("oracle must declare PBENCH_BEHAVIORS")


def _validate_contract_coverage(case_path: Path, case: dict, rubric: dict) -> list[str]:
    errors: list[str] = []
    coverage_path = safe_join(BENCH_ROOT, case["coverage"]["path"])
    coverage = load_json(coverage_path)
    errors.extend(f"{case_path}: coverage {item}" for item in schema_errors(coverage, "contract-coverage.schema.json"))
    if errors:
        return errors
    if coverage.get("case_id") != case.get("case_id"):
        errors.append(f"{case_path}: coverage case_id mismatch")
    behaviors = coverage["behaviors"]
    behavior_ids = [item["behavior_id"] for item in behaviors]
    criterion_ids = [item["judge_criterion_id"] for item in behaviors]
    check_ids = [item["judge_check"]["check_id"] for item in behaviors]
    for label, values in (("behavior_id", behavior_ids), ("judge_criterion_id", criterion_ids), ("judge check_id", check_ids)):
        if len(values) != len(set(values)):
            errors.append(f"{case_path}: duplicate coverage {label}")
    oracle_path = safe_join(BENCH_ROOT, case["oracle"]["path"])
    try:
        oracle_ids = _oracle_behavior_ids(oracle_path)
        if len(oracle_ids) != len(set(oracle_ids)) or set(oracle_ids) != set(behavior_ids):
            errors.append(f"{case_path}: oracle behavior IDs and coverage map differ")
    except (SyntaxError, ValueError) as exc:
        errors.append(f"{case_path}: cannot validate oracle behaviors: {exc}")
    prompt = safe_join(BENCH_ROOT, case["prompt"]["path"]).read_text(encoding="utf-8")
    rubric_ids = {item.get("criterion_id") for item in rubric.get("criteria", [])}
    seed_root = safe_join(BENCH_ROOT, case["seed"]["path"])
    for behavior in behaviors:
        behavior_id = behavior["behavior_id"]
        if behavior["public_prompt_anchor"] not in prompt:
            errors.append(f"{case_path}: {behavior_id} public prompt anchor is missing")
        test_path = safe_join(BENCH_ROOT, behavior["public_test"]["path"])
        try:
            test_path.relative_to(seed_root)
        except ValueError:
            errors.append(f"{case_path}: {behavior_id} public test is outside the seed tree")
            continue
        if not test_path.is_file():
            errors.append(f"{case_path}: {behavior_id} public test file is missing")
        elif f"def {behavior['public_test']['test_id']}(" not in test_path.read_text(encoding="utf-8"):
            errors.append(f"{case_path}: {behavior_id} public test ID is missing")
        if behavior["rubric_criterion_id"] not in rubric_ids:
            errors.append(f"{case_path}: {behavior_id} rubric criterion is missing")
    return errors


def validate_case(case_path: Path) -> list[str]:
    errors: list[str] = []
    case = load_json(case_path)
    errors.extend(schema_errors(case, "case.schema.json"))
    if errors:
        return [f"{case_path}: {error}" for error in errors]
    case_dir = case_path.parent
    artifact_fields = ["prompt", "seed", "reference", "rubric", "oracle", "coverage"]
    if "routing_fixture" in case:
        artifact_fields.append("routing_fixture")
    for field in artifact_fields:
        entry = case[field]
        path = safe_join(BENCH_ROOT, entry["path"])
        if not path.exists():
            errors.append(f"{case_path}: missing {field}: {entry['path']}")
        elif path_digest(path) != entry["sha256"]:
            errors.append(f"{case_path}: {field} digest mismatch")
    rubric = load_json(safe_join(BENCH_ROOT, case["rubric"]["path"]))
    errors.extend(f"{case_path}: rubric {item}" for item in schema_errors(rubric, "rubric.schema.json"))
    if rubric.get("case_id") != case.get("case_id"):
        errors.append(f"{case_path}: rubric case_id mismatch")
    criterion_ids = [item.get("criterion_id") for item in rubric.get("criteria", [])]
    if len(criterion_ids) != len(set(criterion_ids)):
        errors.append(f"{case_path}: duplicate rubric criterion_id")
    errors.extend(_validate_contract_coverage(case_path, case, rubric))
    oracle = safe_join(BENCH_ROOT, case["oracle"]["path"])
    try:
        compile(oracle.read_text(encoding="utf-8"), str(oracle), "exec")
    except SyntaxError as exc:
        errors.append(f"{case_path}: oracle does not compile: {exc}")
    if case["level"] == "simple":
        if case["expected_route"] != "direct":
            errors.append(f"{case_path}: simple mode must use the fixed direct route")
        if "routing_fixture" in case:
            errors.append(f"{case_path}: simple mode must not carry a pplan routing fixture")
    else:
        fixture = safe_join(BENCH_ROOT, case["routing_fixture"]["path"])
        # The pinned fixture is checksum-checked above. Project its recommendation
        # through the installed host policy without rewriting benchmark authority.
        sys.path.insert(0, str(REPO_ROOT / ".agents/skills/pplan/scripts"))
        from pflow_config import concurrency_limit
        from pflow_project import CONFIG, PATHS
        from routing_validator import RoutingError, decide_route, planner_settings
        assessment = load_json(fixture)
        recommendation = assessment["recommendation"]
        recommendation.update(planner_settings(recommendation["task_complexity"]))
        parts = recommendation["execution"].split()
        if parts[-1].startswith("prompts/"):
            parts[-1] = PATHS["prompts"] + parts[-1][len("prompts"):]
        if parts[:2] == ["pexecbatch", "--max-concurrency"] and parts[2].isdigit():
            parts[2] = str(concurrency_limit(int(parts[2]), CONFIG["execution"]["max_concurrency"]))
        recommendation["execution"] = " ".join(parts)
        try:
            actual, _ = decide_route(assessment)
            if actual != case["expected_route"]:
                errors.append(f"{case_path}: unexpected routing fixture result {actual}")
        except RoutingError as exc:
            errors.append(f"{case_path}: routing fixture failed: {exc}")
    if case_dir.name != case["level"]:
        errors.append(f"{case_path}: level does not match case directory")
    return errors


def validate_suite() -> list[str]:
    errors: list[str] = []
    wrapper = REPO_ROOT / ".agents/skills/pbench/SKILL.md"
    if not wrapper.is_file():
        errors.append("discoverable pbench wrapper is missing")
    suite = load_json(BENCH_ROOT / "suite.json")
    errors.extend(schema_errors(suite, "suite.schema.json"))
    baseline = load_json(safe_join(BENCH_ROOT, suite["baseline_profile"]))
    errors.extend(schema_errors(baseline, "configuration.schema.json"))
    search = load_json(safe_join(BENCH_ROOT, suite["default_search_space"]))
    errors.extend(schema_errors(search, "search-space.schema.json"))
    matrix = load_json(BENCH_ROOT / "profiles/smoke-matrix.json")
    errors.extend(schema_errors(matrix, "matrix.schema.json"))
    for configuration in matrix.get("configurations", []):
        errors.extend(schema_errors(configuration, "configuration.schema.json"))
    for path in sorted((BENCH_ROOT / "schemas").glob("*.schema.json")):
        try:
            schema = load_json(path)
            validator_for(schema).check_schema(schema)
        except Exception as exc:
            errors.append(str(exc))
    cases = [safe_join(BENCH_ROOT, raw) for raw in suite.get("cases", [])]
    if {path.parent.name for path in cases} != {"simple", "hard", "extra-hard"}:
        errors.append("suite must declare exactly simple, hard, and extra-hard cases")
    for case_path in cases:
        errors.extend(validate_case(case_path))
    for allowed in suite.get("candidate_allowlist", []):
        if any(allowed == forbidden or allowed.startswith(forbidden + "/") or forbidden.startswith(allowed + "/") for forbidden in suite.get("candidate_forbidden", [])):
            errors.append(f"candidate allowlist overlaps controller authority: {allowed}")
    return errors


def main() -> int:
    try:
        errors = validate_suite()
    except (BenchError, OSError, json.JSONDecodeError) as exc:
        errors = [str(exc)]
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("OK: pbench suite, cases, schemas, profiles, routes, and authority boundaries validate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
