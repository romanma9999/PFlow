#!/usr/bin/env python3
"""Validate whether pflow independence evidence proves an independent batch."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))
from pflow_yaml import YamlSubsetError, safe_load  # noqa: E402
from json_schema_registry import SchemaRegistryError, build_validator  # noqa: E402

SCHEMA_PATH = (
    REPO_ROOT
    / ".agents/skills/_pflow_shared/schemas/independence_assessment.schema.json"
)


class IndependenceError(RuntimeError):
    """Raised when structured independence evidence is malformed."""


def read_document(path: Path) -> dict[str, Any]:
    try:
        value = safe_load(path.read_text(encoding="utf-8"))
    except (OSError, YamlSubsetError) as exc:
        raise IndependenceError(f"unreadable assessment: {exc}") from exc
    if not isinstance(value, dict):
        raise IndependenceError("assessment must be a mapping")
    return value


def schema_errors(document: dict[str, Any]) -> list[str]:
    try:
        validator = build_validator(SCHEMA_PATH)
    except SchemaRegistryError as exc:
        return [str(exc)]
    errors = sorted(validator.iter_errors(document), key=lambda item: list(item.path))
    return [
        "$"
        + "".join(f"[{part!r}]" for part in error.path)
        + f": {error.message}"
        for error in errors
    ]


def ownership_overlaps(left: str, right: str) -> bool:
    left_clean = left.replace("\\", "/").strip("/")
    right_clean = right.replace("\\", "/").strip("/")
    return (
        left_clean == right_clean
        or left_clean.startswith(right_clean + "/")
        or right_clean.startswith(left_clean + "/")
    )


def repository_relative_path_error(raw: str) -> str | None:
    normalized = raw.replace("\\", "/").strip()
    path = Path(normalized)
    if not normalized:
        return "path is empty"
    if path.is_absolute():
        return "path must be repository-relative"
    if ".." in path.parts:
        return "path must not traverse outside its ownership scope"
    return None


def semantic_errors(document: dict[str, Any], *, repo_root=REPO_ROOT) -> list[str]:
    errors: list[str] = []
    children = document.get("children")
    pairs = document.get("pairwise")
    if not isinstance(children, list) or not isinstance(pairs, list):
        return errors

    child_ids = [str(child.get("plan_id", "")) for child in children if isinstance(child, dict)]
    if len(child_ids) != len(set(child_ids)):
        errors.append("children must have unique plan_id values")

    expected_pairs = {
        tuple(sorted(pair))
        for pair in itertools.combinations(child_ids, 2)
    }
    observed_pairs: list[tuple[str, str]] = []
    for pair in pairs:
        if not isinstance(pair, dict):
            continue
        left = str(pair.get("left", ""))
        right = str(pair.get("right", ""))
        if left == right:
            errors.append(f"pairwise entry cannot compare a child to itself: {left}")
        if left not in child_ids or right not in child_ids:
            errors.append(f"pairwise entry references unknown child: {left}, {right}")
        observed_pairs.append(tuple(sorted((left, right))))
    if len(observed_pairs) != len(set(observed_pairs)):
        errors.append("pairwise entries must be unique")
    missing_pairs = sorted(expected_pairs - set(observed_pairs))
    extra_pairs = sorted(set(observed_pairs) - expected_pairs)
    if missing_pairs:
        errors.append(f"missing pairwise assessments: {missing_pairs}")
    if extra_pairs:
        errors.append(f"unexpected pairwise assessments: {extra_pairs}")

    safe_max = document.get("safe_max_concurrency")
    if isinstance(safe_max, int) and safe_max > len(child_ids):
        errors.append("safe_max_concurrency cannot exceed child count")

    evidence_refs: list[str] = [
        str(value) for value in document.get("repository_evidence", [])
    ]
    for child in children:
        if isinstance(child, dict):
            evidence_refs.extend(str(value) for value in child.get("evidence_refs", []))
            for field in ("semantic_write_scopes", "artifact_outputs"):
                for value in child.get(field, []):
                    problem = repository_relative_path_error(str(value))
                    if problem:
                        errors.append(
                            f"{child.get('plan_id', '<unknown>')} {field} "
                            f"{value!r}: {problem}"
                        )
    for pair in pairs:
        if isinstance(pair, dict):
            evidence_refs.extend(str(value) for value in pair.get("evidence_refs", []))
    whole_set = document.get("whole_set")
    if isinstance(whole_set, dict):
        for proof in whole_set.values():
            if isinstance(proof, dict):
                evidence_refs.extend(
                    str(value) for value in proof.get("evidence_refs", [])
                )
    for evidence_ref in sorted(set(evidence_refs)):
        try:
            resolve_inside_repo(evidence_ref, repo_root=repo_root)
        except IndependenceError as exc:
            errors.append(f"direct repository evidence is invalid: {exc}")

    for left_index, left in enumerate(children):
        if not isinstance(left, dict):
            continue
        for right in children[left_index + 1 :]:
            if not isinstance(right, dict):
                continue
            left_id = str(left.get("plan_id", ""))
            right_id = str(right.get("plan_id", ""))
            left_values = [
                str(value)
                for field in ("semantic_write_scopes", "artifact_outputs")
                for value in left.get(field, [])
            ]
            right_values = [
                str(value)
                for field in ("semantic_write_scopes", "artifact_outputs")
                for value in right.get(field, [])
            ]
            for left_value in left_values:
                for right_value in right_values:
                    if ownership_overlaps(left_value, right_value):
                        errors.append(
                            f"{left_id}/{right_id} semantic ownership overlap: "
                            f"{left_value} <-> {right_value}"
                        )
            shared_resources = sorted(
                set(str(value) for value in left.get("mutable_resources", []))
                & set(str(value) for value in right.get("mutable_resources", []))
            )
            if shared_resources:
                errors.append(
                    f"{left_id}/{right_id} share mutable_resources: {shared_resources}"
                )
    return errors


def validate_assessment(document: dict[str, Any], *, repo_root=REPO_ROOT) -> list[str]:
    errors = schema_errors(document)
    if not errors:
        errors.extend(semantic_errors(document, repo_root=repo_root))
    return errors


def decide_mode(
    assessment: dict[str, Any] | None,
    *,
    force_single: bool = False,
    complexity: str | None = None,
    file_count: int | None = None,
    compaction_risk: str | None = None,
) -> tuple[str, list[str]]:
    del complexity, file_count, compaction_risk
    if force_single:
        return "single", ["single mode was explicitly required"]
    if assessment is None:
        return "not_independent", ["complete structured independence evidence is absent"]
    errors = validate_assessment(assessment)
    if errors:
        return "not_independent", errors
    return "independent_batch", []


def resolve_inside_repo(raw: str, *, repo_root=REPO_ROOT) -> Path:
    path = Path(raw)
    resolved = path.resolve() if path.is_absolute() else (repo_root / path).resolve()
    try:
        resolved.relative_to(repo_root)
    except ValueError as exc:
        raise IndependenceError(f"path escapes repository: {raw}") from exc
    if not resolved.is_file():
        raise IndependenceError(f"assessment file is missing: {raw}")
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment", nargs="?")
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--require-batch", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        document = read_document(resolve_inside_repo(args.assessment)) if args.assessment else None
        mode, reasons = decide_mode(document, force_single=args.single)
    except IndependenceError as exc:
        mode, reasons = "not_independent", [str(exc)]

    result = {
        "mode": mode,
        "valid_independent_batch": mode == "independent_batch",
        "reasons": reasons,
    }
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Mode: {mode}")
        for reason in reasons:
            print(f"- {reason}")
    return 1 if args.require_batch and mode != "independent_batch" else 0


if __name__ == "__main__":
    raise SystemExit(main())
