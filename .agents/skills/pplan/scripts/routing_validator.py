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
from pflow_config import concurrency_limit
from pflow_project import CONFIG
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
    r"^pexecbatch --max-concurrency ([1-9][0-9]*) [^\s]*batch-index\.md$"
)


ADVISORY = (
    "Plain pexec gives direct evidence. Select pexec --verify for one terminal "
    "pverify verdict or pplan --single followed by pexecplan for durable acceptance."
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


def read_document(path: Path | None) -> dict[str, Any]:
    try:
        data = sys.stdin.buffer.read() if path is None else path.read_bytes()
    except OSError as exc:
        raise RoutingError(f"unreadable routing assessment: {exc}") from exc
    return parse_document(data)


def parse_document(data: bytes) -> dict[str, Any]:
    try:
        value = safe_load(data.decode("utf-8"))
    except (UnicodeError, YamlSubsetError) as exc:
        raise RoutingError(f"unreadable routing assessment: {exc}") from exc
    if not isinstance(value, dict):
        raise RoutingError("routing assessment must be a mapping")
    return value


def validate_document(document: dict[str, Any], *, draft: bool = False) -> list[str]:
    """Return structural and repository-evidence errors without choosing a route."""
    try:
        validator = build_validator(ROUTING_SCHEMA)
    except SchemaRegistryError as exc:
        return [str(exc)]
    if draft:
        # Only the planning judgments and evidence belong in the draft.
        schema = validator.schema
        fields = dict(schema["properties"])
        del fields["base_route"], fields["selected_route"]
        inputs = fields["recommendation"]["properties"]
        keys = ["task_complexity", "reason"]
        fields["recommendation"] = dict(fields["recommendation"], required=keys,
                                        properties={k: inputs[k] for k in keys})
        validator = validator.evolve(schema=dict(schema, required=list(fields), properties=fields))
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


def _select_route(document: dict[str, Any], base: str) -> tuple[str, int | None, list[str]]:
    if document["explicit_override"] == "single":
        return "single", None, ["single mode was explicitly required; decomposition was not considered"]

    failed = [key for key in BATCH_FIELDS if not document["batch_plausibility"][key]]
    path = document["independence_assessment_path"]
    if failed:
        reasons = ["batch plausibility was not established: " + ", ".join(failed)]
    elif not path:
        reasons = ["complete structured independence evidence is absent"]
    else:
        gate = _load_independence_gate()
        try:
            proof = gate.read_document(_repo_file(path))
            mode, reasons = gate.decide_mode(proof)
        except (RoutingError, gate.IndependenceError) as exc:
            reasons = [f"independence proof failed: {exc}"]
        else:
            if mode == "independent_batch":
                limit = concurrency_limit(proof["safe_max_concurrency"], CONFIG["execution"]["max_concurrency"])
                return mode, limit, ["complete repository-backed independence proof passed"]
    return base, None, [*reasons, f"retained context-selected base route: {base}"]


def planner_settings(complexity: str) -> dict[str, str]:
    return {"model": CONFIG["roles"]["planner"]["model"],
            "reasoning_effort": CONFIG["planner_effort_override"] or REASONING_BY_COMPLEXITY[complexity]}


def _compose(
    document: dict[str, Any], force_single: bool, artifact: str | None = None
) -> tuple[dict[str, Any], list[str]]:
    """Derive a draft or verify a persisted assessment without rewriting it."""
    errors = validate_document(document, draft=artifact is not None)
    if errors:
        raise RoutingError("; ".join(errors))
    if force_single and document["explicit_override"] != "single":
        raise RoutingError("--single must be retained as explicit_override=single in the assessment")

    base, base_reason = context_selected_base_route(document)
    route, limit, reasons = _select_route(document, base)
    context = document["context_continuity"]
    given = document["recommendation"]
    recommendation = {
        **given,
        **planner_settings(given["task_complexity"]),
        "context_continuity_risk": context["risk"],
        "assessment_confidence": context["confidence"],
        "assurance_level": "direct development evidence" if route == "direct" else "judge-backed acceptance",
        "decomposition": "independent_batch" if limit else "none",
        "acceptance_advisory": ADVISORY if route == "direct" and document["formal_acceptance_requested"] else None,
    }
    if artifact is not None:
        prefix = {"direct": "pexec", "single": "pexecplan",
                  "independent_batch": f"pexecbatch --max-concurrency {limit}"}[route]
        recommendation["execution"] = f"{prefix} {artifact}"
    else:
        for field, value in (("base_route", base), ("selected_route", route)):
            if document[field] != value:
                errors.append(f"{field} must be {value!r} for the validated assessment")
        for field, value in recommendation.items():
            if field == "acceptance_advisory" and value:
                # Accept equivalent wording in previously retained recommendations.
                terms = ("plain pexec", "pexec --verify", "terminal", "pverify", "pexecplan", "--single", "durable")
                if all(term in (given[field] or "").lower() for term in terms):
                    continue
            if given[field] != value:
                errors.append(f"recommendation.{field} must be {value!r} for the validated assessment")

    pattern = {"direct": DIRECT_COMMAND, "single": SINGLE_COMMAND, "independent_batch": BATCH_COMMAND}[route]
    match = pattern.fullmatch(recommendation["execution"])
    if not match:
        errors.append(f"recommendation.execution does not match selected route {route}")
    elif limit and int(match[1]) > limit:
        errors.append(f"recommendation.execution exceeds safe concurrency. Use --max-concurrency {limit}")
    if errors:
        raise RoutingError("; ".join(errors))
    if artifact is not None:
        document = dict(document, base_route=base, selected_route=route, recommendation=recommendation)
    return document, [base_reason, *reasons]


def decide_route(document: dict[str, Any], *, force_single: bool = False) -> tuple[str, list[str]]:
    assessment, reasons = _compose(document, force_single)
    return assessment["selected_route"], reasons


def recommendation_projection(document: dict[str, Any], mode: str = "normal") -> dict[str, Any]:
    """Return the same validated recommendation for normal, dry-run, or exec."""
    if mode not in {"normal", "dry-run", "exec"}:
        raise RoutingError(f"unsupported projection mode: {mode}")
    decide_route(document)
    return dict(document["recommendation"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment", help="Repository path or - for standard input")
    parser.add_argument("--derive", metavar="ARTIFACT", help="Print a complete assessment from a draft and target path")
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--mode", choices=("normal", "dry-run", "exec"), default="normal")
    parser.add_argument("--require-route", choices=("direct", "single", "independent_batch"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        document = read_document(None if args.assessment == "-" else _repo_file(args.assessment))
        if args.derive is not None:
            assessment, _ = _compose(document, args.single, args.derive)
            print(json.dumps(assessment, indent=2, sort_keys=True))
            return int(bool(args.require_route and assessment["selected_route"] != args.require_route))
        route, reasons = decide_route(document, force_single=args.single)
        recommendation = document["recommendation"]
        valid = True
    except RoutingError as exc:
        route, reasons, recommendation, valid = None, [str(exc)], None, False
    result = {
        "mode": args.mode,
        "route": route,
        "reasons": reasons,
        "recommendation": recommendation,
        "valid": valid,
    }
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Route: {route if route is not None else 'INVALID'}")
        for reason in reasons:
            print(f"- {reason}")
    if not valid:
        return 2
    return 1 if args.require_route and route != args.require_route else 0


if __name__ == "__main__":
    raise SystemExit(main())
