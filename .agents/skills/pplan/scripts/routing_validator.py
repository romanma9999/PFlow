#!/usr/bin/env python3
"""Validate context-first pplan routing and its retained recommendation."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from json_schema_registry import SchemaRegistryError, build_validator  # noqa: E402
from pflow_project import CONFIG
from pflow_config import execution_policy
from pflow_yaml import YamlSubsetError, safe_load  # noqa: E402


ROUTING_SCHEMA = REPO_ROOT / ".agents/skills/_pflow_shared/schemas/pplan_routing_assessment.schema.json"
INDEPENDENCE_GATE = Path(__file__).with_name("independence_gate.py")
BATCH_FIELDS = (
    "multiple_cohesive_outcomes",
    "apparently_disjoint_ownership",
    "no_visible_correctness_coupling",
    "material_parallel_benefit",
)
REASONING_BY_COMPLEXITY = {
    "medium": "medium",
    "hard": "high",
    "extra hard": "xhigh",
}
DIRECT_COMMAND = re.compile(r"^pexec [^\s]+\.json$")
SINGLE_COMMAND = re.compile(r"^pexecplan [^\s]+\.md$")
BATCH_COMMAND = re.compile(
    r"^pexecbatch --max-concurrency [1-9][0-9]* [^\s]*batch-index\.md$"
)


class RoutingError(RuntimeError):
    """Raised when routing evidence or its retained projection is invalid."""


def _load_independence_gate() -> Any:
    spec = importlib.util.spec_from_file_location("pflow_independence_gate", INDEPENDENCE_GATE)
    if spec is None or spec.loader is None:
        raise RoutingError("cannot load canonical independence gate")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _repo_file(raw: str) -> Path:
    path = (REPO_ROOT / raw).resolve()
    try:
        path.relative_to(REPO_ROOT)
    except ValueError as exc:
        raise RoutingError(f"path escapes repository: {raw}") from exc
    if not path.is_file():
        raise RoutingError(f"repository evidence is missing: {raw}")
    return path


def read_document(path: Path) -> dict[str, Any]:
    try:
        value = safe_load(path.read_text(encoding="utf-8"))
    except (OSError, YamlSubsetError) as exc:
        raise RoutingError(f"unreadable routing assessment: {exc}") from exc
    if not isinstance(value, dict):
        raise RoutingError("routing assessment must be a mapping")
    return value


def validate_document(document: dict[str, Any]) -> list[str]:
    """Return structural and repository-evidence errors without choosing a route."""
    try:
        validator = build_validator(ROUTING_SCHEMA)
    except SchemaRegistryError as exc:
        return [str(exc)]
    errors = sorted(validator.iter_errors(document), key=lambda item: list(item.path))
    messages = [
        "$" + "".join(f"[{part!r}]" for part in error.path) + f": {error.message}"
        for error in errors
    ]
    if messages:
        return messages
    evidence = list(document["context_continuity"]["repository_evidence"])
    evidence.extend(document["batch_plausibility"]["repository_evidence"])
    for ref in sorted(set(evidence)):
        try:
            _repo_file(str(ref))
        except RoutingError as exc:
            messages.append(str(exc))
    return messages


def context_selected_base_route(document: dict[str, Any]) -> tuple[str, str]:
    """Select the automatic direct/single base solely from context continuity."""
    context = document["context_continuity"]
    if context["risk"] == "low" and context["confidence"] != "low":
        return "direct", "low context-continuity risk is supported with sufficient confidence"
    if context["risk"] == "low":
        return "single", "low-risk evidence has low confidence, so continuity is conservatively uncertain"
    return "single", f"{context['risk']} context-continuity risk selects the durable cohesive workflow"


def _route_after_batch_proof(document: dict[str, Any], base_route: str) -> tuple[str, list[str]]:
    if document["explicit_override"] == "single":
        return "single", ["single mode was explicitly required; decomposition was not considered"]

    plausibility = document["batch_plausibility"]
    failed = [field for field in BATCH_FIELDS if plausibility[field] is not True]
    if failed:
        return base_route, [
            "batch plausibility was not established: " + ", ".join(failed),
            f"retained context-selected base route: {base_route}",
        ]

    assessment_path = document["independence_assessment_path"]
    if not assessment_path:
        return base_route, [
            "complete structured independence evidence is absent",
            f"retained context-selected base route: {base_route}",
        ]
    try:
        gate = _load_independence_gate()
        assessment = gate.read_document(_repo_file(str(assessment_path)))
        mode, reasons = gate.decide_mode(assessment)
    except Exception as exc:  # The canonical gate supplies its own detailed failures.
        return base_route, [
            f"independence proof failed: {exc}",
            f"retained context-selected base route: {base_route}",
        ]
    if mode == "independent_batch":
        return mode, ["complete repository-backed independence proof passed"]
    return base_route, list(reasons) + [f"retained context-selected base route: {base_route}"]


def planner_settings(complexity: str) -> dict[str, str]:
    return {"model": CONFIG["roles"]["planner"]["model"],
            "reasoning_effort": CONFIG["planner_effort_override"] or REASONING_BY_COMPLEXITY[complexity]}


def _recommendation_errors(document: dict[str, Any], route: str) -> list[str]:
    recommendation = document["recommendation"]
    context = document["context_continuity"]
    errors: list[str] = []
    expected = {
        **planner_settings(recommendation["task_complexity"]),
        "context_continuity_risk": context["risk"],
        "assessment_confidence": context["confidence"],
        "assurance_level": (
            "direct development evidence" if route == "direct" else "judge-backed acceptance"
        ),
        "decomposition": "independent_batch" if route == "independent_batch" else "none",
    }
    for field, value in expected.items():
        if recommendation[field] != value:
            errors.append(
                f"recommendation.{field} must be {value!r} for the validated assessment"
            )

    command = recommendation["execution"]
    command_pattern = {
        "direct": DIRECT_COMMAND,
        "single": SINGLE_COMMAND,
        "independent_batch": BATCH_COMMAND,
    }[route]
    if not command_pattern.fullmatch(command):
        errors.append(f"recommendation.execution does not match selected route {route}")

    advisory = recommendation["acceptance_advisory"]
    if route == "direct" and document["formal_acceptance_requested"]:
        required_phrases = (
            "plain pexec",
            "pexec --verify",
            "terminal",
            "pverify",
            "pexecplan",
            "--single",
            "durable",
        )
        lowered = advisory.lower() if isinstance(advisory, str) else ""
        if not all(phrase in lowered for phrase in required_phrases):
            errors.append(
                "direct execution with requested formal acceptance requires the explicit verified-direct/durable-workflow advisory"
            )
    elif advisory is not None:
        errors.append("recommendation.acceptance_advisory must be null when no direct-route advisory is required")
    return errors


def decide_route(
    document: dict[str, Any],
    *,
    force_single: bool = False,
) -> tuple[str, list[str]]:
    """Validate the complete assessment and return its already-retained route."""
    errors = validate_document(document)
    if errors:
        raise RoutingError("; ".join(errors))
    if force_single and document["explicit_override"] != "single":
        raise RoutingError("--single must be retained as explicit_override=single in the assessment")

    base_route, base_reason = context_selected_base_route(document)
    if document["base_route"] != base_route:
        errors.append(
            f"base_route must be {base_route!r} for the context-continuity assessment"
        )
    route, reasons = _route_after_batch_proof(document, base_route)
    if document["selected_route"] != route:
        errors.append(f"selected_route must be {route!r} after deterministic route composition")
    errors.extend(_recommendation_errors(document, route))
    if errors:
        raise RoutingError("; ".join(errors))
    return route, [base_reason] + reasons


def recommendation_projection(document: dict[str, Any], mode: str = "normal") -> dict[str, Any]:
    """Return the same validated recommendation for normal, dry-run, or exec."""
    if mode not in {"normal", "dry-run", "exec"}:
        raise RoutingError(f"unsupported projection mode: {mode}")
    decide_route(document)
    return dict(document["recommendation"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment")
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--mode", choices=("normal", "dry-run", "exec"), default="normal")
    parser.add_argument("--require-route", choices=("direct", "single", "independent_batch"))
    parser.add_argument("--observed", default="{}")
    parser.add_argument("--available-model", action="append")
    parser.add_argument("--available-effort", action="append")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        document = read_document(_repo_file(args.assessment))
        route, reasons = decide_route(document, force_single=args.single)
        recommendation = dict(document["recommendation"])
        policy = execution_policy(CONFIG, json.loads(args.observed), args.available_model,
                                  args.available_effort, route=route)
        if route == "direct" and document["formal_acceptance_requested"]:
            policy["blockers"].append("Select a verified route for formal acceptance")
        valid = True
    except (RoutingError, ValueError) as exc:
        policy = None
        route, reasons, recommendation, valid = None, [str(exc)], None, False
    result = {
        "mode": args.mode,
        "route": route,
        "reasons": reasons,
        "recommendation": recommendation,
        "valid": valid,
        "host_policy": policy,
        "host_eligible": valid and not policy["blockers"],
    }
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Route: {route if route is not None else 'INVALID'}")
        for reason in reasons + (policy["blockers"] if policy else []):
            print(f"- {reason}")
    if not valid:
        return 2
    if args.mode == "exec" and not result["host_eligible"]:
        return 1
    return 1 if args.require_route and route != args.require_route else 0


if __name__ == "__main__":
    raise SystemExit(main())
