#!/usr/bin/env python3
"""Validate one cohesive rflow plan."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_rflow_shared/scripts"
SCHEMA_ROOT = REPO_ROOT / ".agents/skills/_rflow_shared/schemas"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from rflow_runtime.tasks import plan_task, ExecutionValidationError
from rflow_runtime.criteria import (
    PLACEHOLDER_VALUE_RE, LEVEL_2_HEADING_RE, CRITERIA_LEDGER_SECTION,
    extract_section, parse_criteria_ledger, assignment_projection, validate_criteria_ledger_semantics,
)


CHECKBOX_RE = re.compile(r"(?m)^\s*-\s+\[\s\]")
LIFECYCLE_ACTION_RE = re.compile(
    r"\b(?:replac(?:e|es|ed|ing|ement)|remov(?:e|es|ed|ing|al)|"
    r"cut[\s-]?over|deprecat(?:e|es|ed|ing|ion)|no longer)\b",
    re.IGNORECASE,
)
LIFECYCLE_SCOPE_RE = re.compile(
    r"\b(?:lifecycle|path|route|entrypoint|caller|alias|fallback|configuration|"
    r"compatibility|behavior|implementation|executor|function|api|cli|command|"
    r"job|ui|dispatch|schema|field|artifact|source of truth|supported)\b",
    re.IGNORECASE,
)
EXCLUSIVE_LIFECYCLE_RE = re.compile(
    r"\b(?:single source of truth|single supported path)\b|"
    r"\bonly\b[^.\n]*(?:path|route|entrypoint|source of truth|supported behavior)|"
    r"\bmust not\b[^.\n]*(?:reach|route|dispatch|invoke|use|fall back|retain|remain)",
    re.IGNORECASE,
)
POSITIVE_SCOPE_RE = re.compile(
    r"\b(?:public|supported|entrypoint|api|cli|command|job|ui|route|dispatch)\b",
    re.IGNORECASE,
)
POSITIVE_OBSERVATION_RE = re.compile(
    r"\b(?:reach|route|dispatch|arriv|terminal|trace|calls?|invokes?)\w*\b",
    re.IGNORECASE,
)
NEGATIVE_SCOPE_RE = re.compile(
    r"\b(?:entrypoint|caller|alias|fallback|configuration|compatibility|"
    r"equivalent|behavior|route|dispatch|supported scope)\w*\b",
    re.IGNORECASE,
)
SYMBOL_ONLY_RE = re.compile(
    r"\b(?:rg|grep|symbol|filename|function call|field search|text search)\b",
    re.IGNORECASE,
)
BACKTICK_VALUE_RE = re.compile(r"`([^`]+)`")
AUTHORITATIVE_SECTIONS = (
    "Task Prompt",
    "Global Objective",
    "Definition of Done",
    "Task Context",
)
LIFECYCLE_SECTION = "Lifecycle Proof Obligations"
CONTEXT_PROFILE_SECTION = "Context Profile"
REQUIRED_LIFECYCLE_FIELDS = (
    "criterion/source",
    "public entrypoint",
    "current terminal path or behavior",
    "intended replacement path or behavior",
    "supported callers, aliases, fallbacks, compatibility routes, and configurations",
    "positive reachability check",
    "negative removal check",
    "forbidden residual behavior",
    "evidence classification",
)


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text()


def authoritative_text(text: str) -> str:
    sections = [extract_section(text, heading) for heading in AUTHORITATIVE_SECTIONS]
    selected = [section for section in sections if section]
    return "\n".join(selected) if selected else text


def lifecycle_triggered(text: str, task: str = "") -> bool:
    for line in (task + "\n" + authoritative_text(text)).splitlines():
        normalized = line.strip()
        if not normalized:
            continue
        if EXCLUSIVE_LIFECYCLE_RE.search(normalized):
            return True
        if LIFECYCLE_ACTION_RE.search(normalized) and LIFECYCLE_SCOPE_RE.search(normalized):
            return True
    return False


def normalize_field_label(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip().lower())


def extract_bullet_fields(section: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    patterns = (
        re.compile(r"^\s*[-*]\s+\*\*(.+?):\*\*\s*(.+?)\s*$"),
        re.compile(r"^\s*[-*]\s+\*\*(.+?)\*\*\s*:\s*(.+?)\s*$"),
        re.compile(r"^\s*[-*]\s+(.+?)\s*:\s*(.+?)\s*$"),
    )
    for line in section.splitlines():
        for pattern in patterns:
            match = pattern.match(line)
            if match:
                fields[normalize_field_label(match.group(1))] = match.group(2).strip()
                break
    return fields


def normalized_value(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def references_named_value(
    observation: str,
    expected_value: str,
    *,
    generic_refs: tuple[str, ...],
) -> bool:
    observation_normalized = normalized_value(observation)
    named = BACKTICK_VALUE_RE.findall(expected_value)
    if named:
        return normalized_value(named[-1]) in observation_normalized
    expected_tokens = {
        token
        for token in normalized_value(expected_value).split()
        if len(token) >= 4
        and token
        not in {
            "behavior",
            "current",
            "intended",
            "path",
            "replacement",
            "supported",
            "terminal",
        }
    }
    return bool(expected_tokens & set(observation_normalized.split())) or any(
        ref in observation_normalized for ref in generic_refs
    )


def validate_lifecycle(text: str, label: str) -> list[str]:
    errors: list[str] = []
    section = extract_section(text, LIFECYCLE_SECTION)
    if not section:
        return [f"{label}: missing '## {LIFECYCLE_SECTION}'"]
    fields = extract_bullet_fields(section)
    for field in REQUIRED_LIFECYCLE_FIELDS:
        value = fields.get(field, "")
        if not value:
            errors.append(f"{label}: lifecycle obligations missing field '{field}'")
        elif PLACEHOLDER_VALUE_RE.fullmatch(value):
            errors.append(f"{label}: lifecycle obligations field '{field}' is unresolved")

    positive = fields.get("positive reachability check", "")
    entrypoint = fields.get("public entrypoint", "")
    intended = fields.get("intended replacement path or behavior", "")
    entrypoint_named = entrypoint and normalized_value(entrypoint) in normalized_value(positive)
    if positive and (
        not POSITIVE_OBSERVATION_RE.search(positive)
        or not (POSITIVE_SCOPE_RE.search(positive) or entrypoint_named)
    ):
        errors.append(
            f"{label}: positive reachability check must start from the named "
            "supported public entrypoint and observe the replacement path"
        )
    if positive and intended and not references_named_value(
        positive,
        intended,
        generic_refs=("intended target", "replacement path", "replacement behavior"),
    ):
        errors.append(
            f"{label}: positive reachability check must identify the intended replacement target"
        )
    if positive and re.search(
        r"\b(?:direct(?:ly)?\s+(?:invoke|call|test)|unit test|in isolation)\b",
        positive,
        re.IGNORECASE,
    ) and not (POSITIVE_SCOPE_RE.search(positive) or entrypoint_named):
        errors.append(
            f"{label}: direct replacement invocation is isolated existence evidence, "
            "not public-lifecycle reachability proof"
        )

    negative = fields.get("negative removal check", "")
    current = fields.get("current terminal path or behavior", "")
    forbidden = fields.get("forbidden residual behavior", "")
    if negative and not NEGATIVE_SCOPE_RE.search(negative):
        errors.append(
            f"{label}: negative removal check must cover behavioral reachability "
            "through supported callers, aliases, fallbacks, routes, or configurations"
        )
    if negative and SYMBOL_ONLY_RE.search(negative) and not NEGATIVE_SCOPE_RE.search(negative):
        errors.append(f"{label}: a symbol or text search cannot be the sole negative proof")
    if negative and current and forbidden and not (
        references_named_value(
            negative,
            current,
            generic_refs=("former behavior", "previous behavior", "legacy behavior"),
        )
        or references_named_value(
            negative,
            forbidden,
            generic_refs=("forbidden behavior", "forbidden residual"),
        )
    ):
        errors.append(
            f"{label}: negative removal check must identify the former or forbidden residual"
        )
    evidence = fields.get("evidence classification", "")
    if evidence and not (
        re.search(r"\bdirect\b", evidence, re.IGNORECASE)
        and re.search(r"\bsupporting\b", evidence, re.IGNORECASE)
    ):
        errors.append(
            f"{label}: evidence classification must distinguish direct and supporting observations"
        )
    return errors


def validate_context_profile(text: str, label: str) -> list[str]:
    section = extract_section(text, CONTEXT_PROFILE_SECTION)
    if not section:
        return [f"{label}: missing '## {CONTEXT_PROFILE_SECTION}'"]
    fields = extract_bullet_fields(section)
    profile = fields.get("context_profile", "")
    errors: list[str] = []
    if profile not in {"lean", "auto", "full"}:
        errors.append(f"{label}: context_profile must be lean, auto, or full")
    unexpected_fields = set(fields) - {"context_profile"}
    if unexpected_fields:
        errors.append(
            f"{label}: Context Profile may contain only context_profile; "
            f"unexpected fields: {sorted(unexpected_fields)}"
        )
    return errors


def validate_plan(text: str, label: str, root: Path, check_lifecycle: bool):
    """Use the same resolved task for plan, preview and managed lifecycle checks."""
    ledger, errors = parse_criteria_ledger(text, label)
    task = ""
    if not errors:
        try:
            task = plan_task(text, root, assignment_projection(ledger)["acceptance_criteria"])
        except ExecutionValidationError as exc:
            errors.append(str(exc))
    if not CHECKBOX_RE.search(text):
        errors.append(f"{label}: cohesive plan has zero executable checkbox steps")
    errors.extend(validate_context_profile(text, label))
    status = "not checked"
    if check_lifecycle:
        status = "not triggered"
        if lifecycle_triggered(text, task):
            errors.extend(validate_lifecycle(text, label))
            status = "validated"
    return ledger, errors, status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan_path")
    parser.add_argument("--check-lifecycle-proof", action="store_true")
    parser.add_argument(
        "--emit-assignment-projection",
        action="store_true",
        help="Print canonical criterion/check IDs for executor and judge assignments.",
    )
    args = parser.parse_args(argv)
    path = Path(args.plan_path)
    if args.plan_path != "-" and not path.is_file():
        print(f"ERROR: plan file does not exist: {path}", file=sys.stderr)
        return 2
    text = sys.stdin.read() if args.plan_path == "-" else read_text(path)
    ledger, errors, lifecycle_status = validate_plan(text, str(path), REPO_ROOT, args.check_lifecycle_proof)
    if errors:
        for error in dict.fromkeys(errors):
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.emit_assignment_projection:
        assert ledger is not None
        print(json.dumps(assignment_projection(ledger), sort_keys=True))
        return 0
    print(f"OK: cohesive single plan valid; lifecycle proof={lifecycle_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
