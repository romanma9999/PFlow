#!/usr/bin/env python3
"""Validate context-first pplan routing and its retained recommendation."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
for directory in (SHARED_SCRIPTS, Path(__file__).resolve().parent):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from json_schema_registry import SchemaRegistryError, build_validator  # noqa: E402
from batch_rules import BatchError, validate_concurrency
from pflow_project import CONFIG, project_config
from pflow_yaml import YamlSubsetError, safe_load  # noqa: E402


ROUTING_SCHEMA = REPO_ROOT / ".agents/skills/_pflow_shared/schemas/pplan_routing_assessment.schema.json"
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
BATCH_COMMAND = re.compile(r"pexecbatch --max-concurrency ([1-9][0-9]*) (\S+)")


class RoutingError(RuntimeError):
    """Raised when routing evidence or its retained projection is invalid."""


def _repo_file(raw: str, repo_root: Path) -> Path:
    path = (repo_root / raw).resolve()
    try:
        path.relative_to(repo_root)
    except ValueError as exc:
        raise RoutingError(f"path escapes repository: {raw}") from exc
    if not path.is_file():
        raise RoutingError(f"repository evidence is missing: {raw}")
    return path


def read_document(path: Path) -> dict[str, Any]:
    try:
        return parse_document(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise RoutingError(f"unreadable routing assessment: {exc}") from exc


def parse_document(text: str) -> dict[str, Any]:
    try:
        value = safe_load(text)
    except YamlSubsetError as exc:
        raise RoutingError(f"unreadable routing assessment: {exc}") from exc
    if not isinstance(value, dict):
        raise RoutingError("routing assessment must be a mapping")
    return value


def validate_document(document: dict[str, Any], *, repo_root: Path = REPO_ROOT) -> list[str]:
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
            _repo_file(str(ref), repo_root)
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


def _batch_proof(document: dict[str, Any], repo_root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    if document["explicit_override"] == "single":
        return None, ["single mode was explicitly required; decomposition was not considered"]
    failed = [field for field in BATCH_FIELDS if not document["batch_plausibility"][field]]
    if failed:
        return None, ["batch plausibility was not established: " + ", ".join(failed)]
    path = document["independence_assessment_path"]
    if not path:
        return None, ["complete structured independence evidence is absent"]

    import independence_gate as gate
    try:
        proof = gate.read_document(_repo_file(path, repo_root))
        errors = gate.validate_assessment(proof, repo_root=repo_root)
    except (RoutingError, gate.IndependenceError) as exc:
        return None, [f"independence proof failed: {exc}"]
    if errors:
        return None, errors
    return proof, ["complete repository-backed independence proof passed"]


def planner_settings(complexity: str, config=CONFIG) -> dict[str, str]:
    return {"model": config["roles"]["planner"]["model"],
            "reasoning_effort": config["planner_effort_override"] or REASONING_BY_COMPLEXITY[complexity]}


def _recommendation_errors(
    document: dict[str, Any], route: str, proof: dict[str, Any] | None,
    config: dict[str, Any], repo_root: Path, artifact_path: str | None,
) -> list[str]:
    recommendation = document["recommendation"]
    context = document["context_continuity"]
    errors = []
    verify = (document.get("terminal_verification_requested", False)
              or config["verification"]["independent_review"] == "required")
    assurance = "judge-backed acceptance"
    command = recommendation["execution"]
    artifact = command.rsplit(" ", 1)[-1]
    if artifact_path is not None and artifact != artifact_path:
        errors.append("routing recommendation does not bind the intended artifact")
    path = Path(artifact)
    if (not re.fullmatch(r"[^\s\\:]+", artifact) or path.is_absolute() or ".." in path.parts
            or path.as_posix() != artifact or not (repo_root / path).resolve().is_relative_to(repo_root)):
        errors.append("execution artifact must be a repository-relative path")

    prompts = Path(config["paths"]["prompts"])
    if route != "direct" and not path.is_relative_to(prompts):
        errors.append(f"execution plan must be under {prompts}/")

    if route == "direct":
        assurance = "terminal verification" if verify else "direct development evidence"
        prefix = "pexec --verify" if verify else "pexec"
        if command != f"{prefix} {artifact}" or path.suffix != ".json":
            errors.append(f"direct recommendation requires {prefix} <handoff.json>")
    elif route == "single":
        if command != f"pexecplan {artifact}" or path.suffix != ".md":
            errors.append("single recommendation requires pexecplan <plan.md>")
    else:
        match = BATCH_COMMAND.fullmatch(command)
        if not match or path.name != "batch-index.md":
            errors.append("batch recommendation requires pexecbatch --max-concurrency N <batch-index.md>")
        else:
            try:
                validate_concurrency(int(match[1]), proof["safe_max_concurrency"], config)
            except BatchError as exc:
                errors.append(str(exc))
        source = (repo_root / document["independence_assessment_path"]).resolve().relative_to(repo_root)
        if source.is_relative_to(prompts) and path != source.with_name("batch-index.md"):
            errors.append("batch recommendation must bind the index beside the independence assessment")

    if route != "direct" or verify:
        caps = config["capabilities"]
        required = ["multi_agent", "independent_context"]
        if route != "direct":
            required.extend(["persistent_agents", "git_worktrees"])
        disabled = [name for name in required if caps[name] == "disabled"]
        if disabled:
            errors.append("Required capabilities disabled: " + ", ".join(disabled))
        if config["execution"]["level"] == "basic":
            errors.append("Independent review requires at least standard execution")
    expected = {
        **planner_settings(recommendation["task_complexity"], config),
        "context_continuity_risk": context["risk"],
        "assessment_confidence": context["confidence"],
        "assurance_level": assurance,
        "decomposition": "independent_batch" if proof else "none",
        "acceptance_advisory": None,
    }
    for field, value in expected.items():
        if recommendation[field] != value:
            errors.append(f"recommendation.{field} must be {value!r} for the validated assessment")
    return errors


def decide_route(
    document: dict[str, Any],
    *,
    force_single: bool = False,
    repo_root: Path = REPO_ROOT,
    artifact_path: str | None = None,
) -> tuple[str, list[str]]:
    """Validate the complete assessment and return its already-retained route."""
    repo_root = repo_root.resolve()
    errors = validate_document(document, repo_root=repo_root)
    if errors:
        raise RoutingError("; ".join(errors))
    if force_single and document["explicit_override"] != "single":
        raise RoutingError("--single must be retained as explicit_override=single in the assessment")

    base_route, base_reason = context_selected_base_route(document)
    if document["base_route"] != base_route:
        errors.append(
            f"base_route must be {base_route!r} for the context-continuity assessment"
        )
    proof, reasons = _batch_proof(document, repo_root)
    route = base_route
    if proof:
        route = "independent_batch"
    elif document["explicit_override"] == "single" or document["formal_acceptance_requested"]:
        route = "single"
        if document["formal_acceptance_requested"]:
            reasons.append("durable acceptance requires a judge-backed plan")
    else:
        reasons.append(f"retained context-selected base route: {base_route}")
    if document["selected_route"] != route:
        errors.append(f"selected_route must be {route!r} after deterministic route composition")
    try:
        config = project_config(repo_root)
        errors.extend(_recommendation_errors(document, route, proof, config, repo_root, artifact_path))
    except (OSError, ValueError) as exc:
        raise RoutingError(str(exc)) from exc
    if errors:
        raise RoutingError("; ".join(errors))
    return route, [base_reason] + reasons


def recommendation_projection(
    document: dict[str, Any], mode: str = "normal", *, repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Return the same validated recommendation for normal, dry-run, or exec."""
    if mode not in {"normal", "dry-run", "exec"}:
        raise RoutingError(f"unsupported projection mode: {mode}")
    decide_route(document, repo_root=repo_root)
    return dict(document["recommendation"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment")
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--mode", choices=("normal", "dry-run", "exec"), default="normal")
    parser.add_argument("--require-route", choices=("direct", "single", "independent_batch"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        document = read_document(_repo_file(args.assessment, REPO_ROOT))
        route, reasons = decide_route(document, force_single=args.single)
        recommendation = dict(document["recommendation"])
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
