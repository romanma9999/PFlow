#!/usr/bin/env python3
"""Validate one cohesive pflow plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
SCHEMA_ROOT = REPO_ROOT / ".agents/skills/_pflow_shared/schemas"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

import jsonschema

from json_schema_registry import SchemaRegistryError, build_validator


CHECKBOX_RE = re.compile(r"(?m)^\s*-\s+\[\s\]")
LEVEL_2_HEADING_RE = re.compile(r"(?m)^##\s+")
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
PLACEHOLDER_VALUE_RE = re.compile(
    r"^(?:tbd|todo|unknown|n/?a|none|not yet|<[^>]+>)$",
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
CRITERIA_LEDGER_SECTION = "Criteria Ledger"
JSON_FENCE_RE = re.compile(
    r"\A\s*```json\s*\r?\n(?P<body>.*?)\r?\n```\s*\Z",
    re.DOTALL,
)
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


def extract_section(text: str, heading: str) -> str:
    match = re.search(rf"(?mi)^##\s+{re.escape(heading)}\s*$", text)
    if not match:
        return ""
    next_match = LEVEL_2_HEADING_RE.search(text, match.end())
    return text[match.end() : next_match.start() if next_match else len(text)].strip()


def authoritative_text(text: str) -> str:
    sections = [extract_section(text, heading) for heading in AUTHORITATIVE_SECTIONS]
    selected = [section for section in sections if section]
    return "\n".join(selected) if selected else text


def lifecycle_triggered(text: str) -> bool:
    for line in authoritative_text(text).splitlines():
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
    if not lifecycle_triggered(text):
        return []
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


def parse_criteria_ledger(
    text: str,
    label: str,
) -> tuple[dict[str, Any] | None, list[str]]:
    section = extract_section(text, CRITERIA_LEDGER_SECTION)
    if not section:
        return None, [f"{label}: missing '## {CRITERIA_LEDGER_SECTION}'"]
    match = JSON_FENCE_RE.fullmatch(section)
    if not match:
        return None, [
            f"{label}: '{CRITERIA_LEDGER_SECTION}' must contain exactly one "
            "fenced JSON object"
        ]
    try:
        ledger = json.loads(match.group("body"))
    except json.JSONDecodeError as exc:
        return None, [f"{label}: invalid criteria ledger JSON: {exc}"]
    if not isinstance(ledger, dict):
        return None, [f"{label}: criteria ledger must be a JSON object"]
    try:
        validator = build_validator(
            SCHEMA_ROOT / "criteria_ledger.schema.json",
            format_checker=jsonschema.FormatChecker(),
        )
    except SchemaRegistryError as exc:
        return None, [f"{label}: {exc}"]
    schema_errors = sorted(
        validator.iter_errors(ledger),
        key=lambda item: list(item.path),
    )
    if schema_errors:
        error = schema_errors[0]
        location = "$" + "".join(f"[{part!r}]" for part in error.path)
        return None, [
            f"{label}: criteria ledger schema failed at {location}: {error.message}"
        ]
    return ledger, validate_criteria_ledger_semantics(ledger, label)


def validate_criteria_ledger_semantics(
    ledger: dict[str, Any],
    label: str,
) -> list[str]:
    errors: list[str] = []
    criteria = ledger["criteria"]
    checks = ledger["checks"]
    criterion_ids = [item["criterion_id"] for item in criteria]
    check_ids = [item["check_id"] for item in checks]
    if len(criterion_ids) != len(set(criterion_ids)):
        errors.append(f"{label}: criteria ledger contains duplicate criterion_id values")
    if len(check_ids) != len(set(check_ids)):
        errors.append(f"{label}: criteria ledger contains duplicate check_id values")

    check_by_id = {item["check_id"]: item for item in checks}
    referenced: set[str] = set()
    for criterion in criteria:
        criterion_id = criterion["criterion_id"]
        missing = [
            check_id
            for check_id in criterion["check_ids"]
            if check_id not in check_by_id
        ]
        if missing:
            errors.append(
                f"{label}: criterion {criterion_id!r} references unknown checks: "
                + ", ".join(missing)
            )
            continue
        referenced.update(criterion["check_ids"])
        if not any(
            check_by_id[check_id]["evidence_class"] == "direct"
            for check_id in criterion["check_ids"]
        ):
            errors.append(
                f"{label}: criterion {criterion_id!r} requires at least one direct check"
            )
        direct_checks = [
            check_by_id[check_id]
            for check_id in criterion["check_ids"]
            if check_by_id[check_id]["evidence_class"] == "direct"
        ]
        if (
            criterion["verification_horizon"] == "regression"
            and direct_checks
            and all(item["lifecycle"] == "run_scoped" for item in direct_checks)
        ):
            errors.append(
                f"{label}: regression criterion {criterion_id!r} requires direct "
                "protection that survives run-scoped cleanup"
            )
        if direct_checks and all(item["stage"] == "ci" for item in direct_checks):
            errors.append(
                f"{label}: criterion {criterion_id!r} requires direct evidence before "
                "the deferred CI gate"
            )

    orphaned = sorted(set(check_ids) - referenced)
    if orphaned:
        errors.append(
            f"{label}: criteria ledger contains checks not referenced by any criterion: "
            + ", ".join(orphaned)
        )

    for check in checks:
        if check["kind"] == "inspection" and check["lifecycle"] != "none":
            errors.append(
                f"{label}: inspection check {check['check_id']!r} must use lifecycle 'none'"
            )
        if check["stage"] == "ci" and check["lifecycle"] != "retained":
            errors.append(
                f"{label}: CI check {check['check_id']!r} must use lifecycle 'retained'"
            )

    for item_kind, items, fields in (
        (
            "criterion",
            criteria,
            ("source", "condition", "failure_action"),
        ),
        (
            "check",
            checks,
            ("procedure", "expected_observation", "failure_action"),
        ),
    ):
        id_field = "criterion_id" if item_kind == "criterion" else "check_id"
        for item in items:
            for field in fields:
                if PLACEHOLDER_VALUE_RE.fullmatch(str(item[field]).strip()):
                    errors.append(
                        f"{label}: {item_kind} {item[id_field]!r} field "
                        f"{field!r} is unresolved"
                    )
    return errors


def assignment_projection(ledger: dict[str, Any]) -> dict[str, Any]:
    canonical = json.dumps(
        ledger,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return {
        "criteria_ledger_sha256": hashlib.sha256(canonical).hexdigest(),
        "acceptance_criteria": [
            {
                "id": item["criterion_id"],
                "source": item["source"],
                "text": item["condition"],
                "verification_horizon": item["verification_horizon"],
                "check_ids": item["check_ids"],
                "failure_action": item["failure_action"],
            }
            for item in ledger["criteria"]
        ],
        "required_checks": [
            {
                "id": item["check_id"],
                "kind": item["kind"],
                "procedure": item["procedure"],
                "expected_observation": item["expected_observation"],
                "evidence_class": item["evidence_class"],
                "stage": item["stage"],
                "lifecycle": item["lifecycle"],
                "failure_action": item["failure_action"],
            }
            for item in ledger["checks"]
        ],
        "run_scoped_check_ids": [
            item["check_id"]
            for item in ledger["checks"]
            if item["lifecycle"] == "run_scoped"
        ],
    }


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
    if not path.is_file():
        print(f"ERROR: plan file does not exist: {path}", file=sys.stderr)
        return 2
    text = read_text(path)
    errors: list[str] = []
    if not CHECKBOX_RE.search(text):
        errors.append(f"{path}: cohesive plan has zero executable checkbox steps")
    errors.extend(validate_context_profile(text, str(path)))
    ledger, ledger_errors = parse_criteria_ledger(text, str(path))
    errors.extend(ledger_errors)
    lifecycle_status = "not checked"
    if args.check_lifecycle_proof:
        lifecycle_errors = validate_lifecycle(text, str(path))
        errors.extend(lifecycle_errors)
        lifecycle_status = "validated" if lifecycle_triggered(text) else "not triggered"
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
