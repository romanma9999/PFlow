#!/usr/bin/env python3
"""Validate context-first rplan routing and its retained recommendation."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
for directory in (SHARED_SCRIPTS, Path(__file__).resolve().parent):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from json_schema_registry import SchemaRegistryError, build_validator  # noqa: E402
from batch_rules import BatchError, recommended_concurrency, validate_concurrency
from rflow_project import CONFIG, project_config
from rflow_flags import resolve_flags
from rflow_yaml import YamlSubsetError, safe_load  # noqa: E402


ROUTING_SCHEMA = REPO_ROOT / ".agents/skills/_rflow_shared/schemas/rplan_routing_assessment.schema.json"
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
BATCH_COMMAND = re.compile(r"rexecbatch --max-concurrency ([1-9][0-9]*) (\S+)")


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


def read_document(path: Path | None) -> dict[str, Any]:
    try:
        return parse_document(sys.stdin.read() if path is None else path.read_text(encoding="utf-8"))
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


def validate_document(document: dict[str, Any], *, repo_root: Path = REPO_ROOT, draft: bool = False) -> list[str]:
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
        validator = validator.evolve(schema=dict(schema, required=[key for key in schema["required"] if key in fields], properties=fields))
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


def _batch_proof(document: dict[str, Any], repo_root: Path, proposed=None) -> tuple[dict[str, Any] | None, list[str]]:
    if document["explicit_override"] in ("single", "direct"):
        return None, [document["explicit_override"] + " mode was explicitly required; decomposition was not considered"]
    failed = [field for field in BATCH_FIELDS if not document["batch_plausibility"][field]]
    if failed:
        return None, ["batch plausibility was not established: " + ", ".join(failed)]
    path = document["independence_assessment_path"]
    if not path:
        return None, ["complete structured independence evidence is absent"]

    import independence_gate as gate
    try:
        if proposed is None:
            proof = gate.read_document(_repo_file(path, repo_root))
        else:
            if not (repo_root / path).resolve().is_relative_to(repo_root):
                raise RoutingError("Proposed proof path escapes repository")
            proof = proposed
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
    config: dict[str, Any], repo_root: Path, artifact_path: str | None, derive: bool, options: dict,
) -> list[str]:
    recommendation = document["recommendation"]
    context = document["context_continuity"]
    errors = []
    verify = (document.get("terminal_verification_requested", False)
              or config["verification"]["independent_review"] == "required")
    assurance = "judge-backed acceptance"
    direct_prefix = "rexec --verify" if verify else "rexec"
    extras = ""
    if route == "direct":
        if options.get("assurance") == "development" and verify:
            errors.append("Direct development preference conflicts with required verification")
        if options.get("fix_cycles") is not None:
            extras += f" --fix-cycles {options['fix_cycles']}"
        if options.get("model") or options.get("effort"):
            errors.append("Worker overrides require a planned route")
    else:
        if "fix_cycles" in options:
            errors.append("Fix cycles require a direct route")
        if options.get("assurance") == "strict":
            extras += " --assurance strict"
        for key in ("model", "effort"):
            if key in options:
                extras += f" --{key} {options[key]}"
    if route != "independent_batch" and "max_concurrency" in options:
        errors.append("Explicit concurrency requires a batch")
    if derive:
        prefix = direct_prefix if route == "direct" else "rexecplan"
        if proof:
            limit = recommended_concurrency(proof["safe_max_concurrency"], config)
            limit = min(limit, options.get("max_concurrency", limit))
            prefix = f"rexecbatch --max-concurrency {limit}"
        recommendation["execution"] = f"{prefix}{extras} {artifact_path}"
    command = recommendation["execution"]
    artifact = command.rsplit(" ", 1)[-1]
    if extras:
        if not command.endswith(f"{extras} {artifact}"):
            errors.append("Execution options disagree with the retained invocation")
        else:
            command = command.removesuffix(f"{extras} {artifact}") + " " + artifact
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
        prefix = direct_prefix
        if command != f"{prefix} {artifact}" or path.suffix != ".json":
            errors.append(f"direct recommendation requires {prefix} <handoff.json>")
    elif route == "single":
        if command != f"rexecplan {artifact}" or path.suffix != ".md":
            errors.append("single recommendation requires rexecplan <plan.md>")
    else:
        match = BATCH_COMMAND.fullmatch(command)
        if not match or path.name != "batch-index.md":
            errors.append("batch recommendation requires rexecbatch --max-concurrency N <batch-index.md>")
        else:
            try:
                validate_concurrency(int(match[1]), proof["safe_max_concurrency"], config)
                if "max_concurrency" in options and int(match[1]) > options["max_concurrency"]:
                    errors.append("Batch exceeds the requested concurrency")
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
    if derive:
        recommendation.update(expected)
        return errors
    for field, value in expected.items():
        if recommendation[field] != value:
            errors.append(f"recommendation.{field} must be {value!r} for the validated assessment")
    return errors


def _compose(
    document: dict[str, Any],
    force_single: bool,
    derive_path: str | None = None,
    *,
    repo_root: Path = REPO_ROOT,
    artifact_path: str | None = None,
    preview_proof: dict | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Build a new assessment or check a stored one without changing its fields."""
    repo_root = repo_root.resolve()
    derive = derive_path is not None
    errors = validate_document(document, repo_root=repo_root, draft=derive)
    if errors:
        raise RoutingError("; ".join(errors))
    if force_single and document["explicit_override"] != "single":
        raise RoutingError("--single must be retained as explicit_override=single in the assessment")

    # Apply new preferences only while deriving. Revalidate saved decisions in isolation.
    try:
        config = project_config(repo_root)
        request = resolve_flags(config, "rplan", document.get("workflow_options", []), resume=not derive)
    except (OSError, ValueError) as exc:
        raise RoutingError(str(exc)) from exc
    if request["arguments"]:
        raise RoutingError("workflow_options accepts option tokens only")
    values, sources = request["values"], request["sources"]
    options = {k: values[k] for k in ("model", "effort", "assurance", "fix_cycles", "max_concurrency")
               if sources[k] != "built-in"}
    override = document["explicit_override"]
    if sources["route"] != "built-in" and (sources["route"] == "explicit" or override == "none"):
        requested = "none" if values["route"] == "auto" else values["route"]
        if override != "none" and override != requested:
            raise RoutingError("Conflicting route selections")
        override = requested
    level = values["assurance"]
    if derive:
        document = dict(document, explicit_override=override)
        if level in ("accept", "strict"):
            document["formal_acceptance_requested"] = True
        if level == "verify":
            document["terminal_verification_requested"] = True
    elif (override != document["explicit_override"]
          or level in ("accept", "strict") and not document["formal_acceptance_requested"]
          or level == "verify" and not document.get("terminal_verification_requested")):
        raise RoutingError("Stored routing decision contradicts requested assurance or route")
    base_route, base_reason = context_selected_base_route(document)
    if not derive and document["base_route"] != base_route:
        errors.append(
            f"base_route must be {base_route!r} for the context-continuity assessment"
        )
    proof, reasons = _batch_proof(document, repo_root, preview_proof)
    route = base_route
    if proof:
        route = "independent_batch"
    elif document["explicit_override"] == "single" or document["formal_acceptance_requested"]:
        route = "single"
        if document["formal_acceptance_requested"]:
            reasons.append("durable acceptance requires a judge-backed plan")
    else:
        reasons.append(f"retained context-selected base route: {base_route}")
    if override == "batch" and not proof:
        raise RoutingError("Batch requires validated independence evidence")
    if override == "direct" and route != "direct":
        raise RoutingError("Direct route ineligible. Review context risk and assurance")
    if level == "development" and (route != "direct" or document.get("terminal_verification_requested")):
        raise RoutingError("Development-only assurance conflicts with required review")
    if derive:
        target = {"single": "rexecplan", "independent_batch": "rexecbatch", "direct": "rexec"}[route]
        for key, val in config.get("defaults", {}).get(target, {}).items():
            if key in ("model", "effort", "assurance", "fix_cycles", "max_concurrency"):
                options.setdefault(key, val)
        if options.get("assurance") == "verify":
            document["terminal_verification_requested"] = True
        if options.get("assurance") in ("accept", "strict"):
            document["formal_acceptance_requested"] = True
        for key, applicable in (("fix_cycles", route == "direct"), ("max_concurrency", bool(proof)),
                                ("model", route != "direct"), ("effort", route != "direct")):
            if not applicable and sources[key] != "explicit":
                options.pop(key, None)
        if options or "workflow_options" in document:
            document["workflow_options"] = [token for key, val in options.items()
                                            for token in ("--" + key.replace("_", "-"), str(val))]
        document = dict(document, base_route=base_route, selected_route=route,
                        recommendation=dict(document["recommendation"]))
        artifact_path = derive_path
    elif document["selected_route"] != route:
        errors.append(f"selected_route must be {route!r} after deterministic route composition")
    try:
        errors.extend(_recommendation_errors(document, route, proof, config, repo_root, artifact_path, derive, options))
    except (OSError, ValueError) as exc:
        raise RoutingError(str(exc)) from exc
    if errors:
        raise RoutingError("; ".join(errors))
    return document, [base_reason] + reasons


def decide_route(
    document: dict[str, Any], *, force_single: bool = False,
    repo_root: Path = REPO_ROOT, artifact_path: str | None = None,
) -> tuple[str, list[str]]:
    checked, reasons = _compose(document, force_single, repo_root=repo_root, artifact_path=artifact_path)
    return checked["selected_route"], reasons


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
    parser.add_argument("assessment", help="Repository path or - for standard input")
    parser.add_argument("--derive", metavar="ARTIFACT", help="Print a complete assessment from a draft and target path")
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--mode", choices=("normal", "dry-run", "exec"), default="normal")
    parser.add_argument("--require-route", choices=("direct", "single", "independent_batch"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        document = read_document(None if args.assessment == "-" else _repo_file(args.assessment, REPO_ROOT))
        preview_proof = None
        if args.mode == "dry-run" and args.assessment == "-" and "assessment" in document:
            if (set(document) != {"assessment", "proof"} or not isinstance(document["assessment"], dict)
                    or not isinstance(document["proof"], dict)):
                raise RoutingError("Batch preview requires assessment and proof objects")
            document, preview_proof = document["assessment"], document["proof"]
        if args.derive is not None:
            assessment, _ = _compose(document, args.single, args.derive, preview_proof=preview_proof)
            print(json.dumps(assessment, indent=2, sort_keys=True))
            return int(bool(args.require_route and assessment["selected_route"] != args.require_route))
        checked, reasons = _compose(document, args.single, preview_proof=preview_proof)
        route = checked["selected_route"]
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
