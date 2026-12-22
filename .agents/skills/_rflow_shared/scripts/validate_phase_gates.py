#!/usr/bin/env python3
"""Validate rflow phase-gate manifests.

The validator is intentionally side-effect free. With explicit paths, it
validates those manifests. With no paths, it scans the default in-scope
role-local JSON manifest names and exits successfully when none exist yet.
Selection mode validates one explicit manifest and emits only gates matching
an exact phase and lifecycle boundary as deterministic JSON.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = REPO_ROOT / ".agents/skills/_rflow_shared/schemas/phase_gates.schema.json"
DEFAULT_PATTERNS = (
    ".agents/skills/*/phase_gates.json",
    ".agents/skills/*/phase-gates.json",
    ".agents/skills/_rflow_shared/phase_gates.json",
    ".agents/skills/_rflow_shared/phase-gates.json",
)

SEMANTICS_FIELDS = (
    "lifecycle",
    "staged_loading",
    "minimum_blocking_checklist",
    "evidence_reuse",
    "outcome_recording",
    "failure_behavior",
    "rverify_audit",
)

CHECK_FIELDS = ("id", "source", "check", "evidence", "on_fail")

PLACEHOLDER_RE = re.compile(
    r"\b(TBD|TODO|FIXME|placeholder|later|to be defined|as needed|n/a)\b",
    re.IGNORECASE,
)


class ValidationError(Exception):
    """Raised when a phase-gate manifest is invalid."""


def rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def fail(message: str) -> None:
    raise ValidationError(message)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return json.loads(path.read_text())


def load_manifest(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        document = load_json(path)
    elif suffix in {".yml", ".yaml"}:
        try:
            import yaml  # type: ignore[import-not-found]
        except ModuleNotFoundError as exc:
            raise ValidationError(
                f"{rel(path)} is YAML but PyYAML is not installed; use JSON or install PyYAML"
            ) from exc
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    else:
        fail(f"{rel(path)} has unsupported extension; expected .json, .yml, or .yaml")

    if not isinstance(document, dict):
        fail(f"{rel(path)} must contain a JSON object")
    return document


def require_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        fail(f"{label} must be a non-empty string")
    check_placeholder(value, label)
    return value.strip()


def require_string_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        fail(f"{label} must be a non-empty array")
    result: list[str] = []
    for index, item in enumerate(value):
        result.append(require_string(item, f"{label}[{index}]"))
    return result


def check_placeholder(value: str, label: str) -> None:
    if PLACEHOLDER_RE.search(value):
        fail(f"{label} contains vague placeholder wording: {value!r}")


def source_path_from_ref(ref: str) -> Path:
    raw = ref.split("#", 1)[0].strip()
    if not raw:
        fail(f"empty path in ref: {ref!r}")
    path = Path(raw)
    if path.is_absolute():
        fail(f"absolute paths are not allowed in refs: {ref!r}")
    if any(part == ".." for part in path.parts):
        fail(f"refs must not traverse outside the repository: {ref!r}")
    return REPO_ROOT / path


def require_existing_ref(ref: str, label: str) -> None:
    path = source_path_from_ref(ref)
    if not path.exists():
        fail(f"{label} ref does not exist: {ref}")


def require_schema_available(schema_path: Path) -> None:
    if not schema_path.is_file():
        fail(f"schema file is missing: {rel(schema_path)}")
    schema = load_json(schema_path)
    if not isinstance(schema, dict) or schema.get("$id") != "phase_gates.schema.json":
        fail(f"schema file is not the expected phase-gate schema: {rel(schema_path)}")


def validate_manifest_document(path: Path, document: dict[str, Any]) -> tuple[int, int]:
    require_string(document.get("skill"), f"{rel(path)} skill")

    semantics = document.get("semantics")
    if not isinstance(semantics, dict):
        fail(f"{rel(path)} semantics must be an object")
    for field in SEMANTICS_FIELDS:
        require_string(semantics.get(field), f"{rel(path)} semantics.{field}")

    phase_gates = document.get("phase_gates")
    if not isinstance(phase_gates, list) or not phase_gates:
        fail(f"{rel(path)} phase_gates must be a non-empty array")

    gate_ids: set[str] = set()
    check_ids: set[str] = set()
    check_count = 0

    for gate_index, gate in enumerate(phase_gates):
        if not isinstance(gate, dict):
            fail(f"{rel(path)} phase_gates[{gate_index}] must be an object")
        gate_id = require_string(gate.get("id"), f"{rel(path)} phase_gates[{gate_index}].id")
        if gate_id in gate_ids:
            fail(f"{rel(path)} duplicate phase gate id: {gate_id}")
        gate_ids.add(gate_id)

        require_string(gate.get("phase"), f"{rel(path)} phase_gates[{gate_index}].phase")
        if "lifecycle" in gate:
            lifecycle = require_string(
                gate.get("lifecycle"), f"{rel(path)} phase_gates[{gate_index}].lifecycle"
            )
            if lifecycle not in {"entry", "during", "exit"}:
                fail(f"{rel(path)} phase gate {gate_id} has invalid lifecycle: {lifecycle}")
        if "applies_when" in gate:
            require_string(
                gate.get("applies_when"), f"{rel(path)} phase_gates[{gate_index}].applies_when"
            )

        checks = gate.get("checks")
        if not isinstance(checks, list) or not checks:
            fail(f"{rel(path)} phase gate {gate_id} checks must be a non-empty array")

        for check_index, check in enumerate(checks):
            if not isinstance(check, dict):
                fail(f"{rel(path)} phase gate {gate_id} checks[{check_index}] must be an object")
            for field in CHECK_FIELDS:
                if field == "evidence":
                    continue
                require_string(
                    check.get(field),
                    f"{rel(path)} phase gate {gate_id} checks[{check_index}].{field}",
                )
            evidence = require_string_list(
                check.get("evidence"),
                f"{rel(path)} phase gate {gate_id} checks[{check_index}].evidence",
            )
            check_id = str(check["id"]).strip()
            if check_id in check_ids:
                fail(f"{rel(path)} duplicate check id: {check_id}")
            check_ids.add(check_id)
            check_count += 1

            require_existing_ref(str(check["source"]), f"{rel(path)} check {check_id} source")
            if "rule_ref" in check:
                require_existing_ref(
                    require_string(check.get("rule_ref"), f"{rel(path)} check {check_id}.rule_ref"),
                    f"{rel(path)} check {check_id} rule_ref",
                )
            if "applies_when" in check:
                require_string(
                    check.get("applies_when"),
                    f"{rel(path)} check {check_id}.applies_when",
                )
            if "record_outcome" in check and isinstance(check["record_outcome"], str):
                require_string(
                    check.get("record_outcome"),
                    f"{rel(path)} check {check_id}.record_outcome",
                )
            for evidence_ref in evidence:
                from rflow_project import PATHS
                if evidence_ref.startswith((".", "agents.md", PATHS["specs"] + "/", PATHS["prompts"] + "/")):
                    require_existing_ref(evidence_ref, f"{rel(path)} check {check_id} evidence")

    return len(gate_ids), check_count


def validate_manifest(path: Path) -> str:
    gate_count, check_count = validate_manifest_document(path, load_manifest(path))
    return f"OK: {rel(path)} ({gate_count} gates, {check_count} checks)"


def select_phase_gates(path: Path, phase: str, lifecycle: str) -> dict[str, Any]:
    document = load_manifest(path)
    validate_manifest_document(path, document)

    selected_gates = [
        gate
        for gate in document["phase_gates"]
        if gate.get("phase") == phase and gate.get("lifecycle") == lifecycle
    ]
    if not selected_gates:
        fail(
            f"{rel(path)} selection matched no gates for "
            f"phase={phase!r}, lifecycle={lifecycle!r}"
        )

    return {
        "kind": "phase_gate_selection",
        "manifest": rel(path),
        "manifest_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "skill": document["skill"],
        "selection": {
            "phase": phase,
            "lifecycle": lifecycle,
        },
        "selected_gate_count": len(selected_gates),
        "selected_check_count": sum(
            len(gate["checks"]) for gate in selected_gates
        ),
        "selected_gates": selected_gates,
    }


def default_manifest_paths() -> list[Path]:
    paths: set[Path] = set()
    for pattern in DEFAULT_PATTERNS:
        paths.update(REPO_ROOT.glob(pattern))
    return sorted(path for path in paths if path.is_file())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "paths",
        nargs="*",
        help=(
            "Phase-gate manifest paths to validate. With no paths, validates "
            "default role-local phase_gates.json / phase-gates.json manifests."
        ),
    )
    parser.add_argument(
        "--schema",
        default=str(SCHEMA_PATH.relative_to(REPO_ROOT)),
        help="Schema path to require before semantic validation.",
    )
    parser.add_argument(
        "--select",
        action="store_true",
        help=(
            "Validate one explicit manifest and emit only gates matching "
            "--phase and --lifecycle as deterministic JSON."
        ),
    )
    parser.add_argument(
        "--phase",
        help="Exact phase value to select; valid only with --select.",
    )
    parser.add_argument(
        "--lifecycle",
        choices=("entry", "during", "exit"),
        help="Lifecycle boundary to select; valid only with --select.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.select:
        if len(args.paths) != 1:
            parser.error("--select requires exactly one explicit manifest path")
        if args.phase is None or not args.phase.strip():
            parser.error("--select requires a non-empty --phase")
        if args.lifecycle is None:
            parser.error("--select requires --lifecycle")
    elif args.phase is not None or args.lifecycle is not None:
        parser.error("--phase and --lifecycle are valid only with --select")

    schema_path = Path(args.schema)
    if not schema_path.is_absolute():
        schema_path = REPO_ROOT / schema_path

    try:
        require_schema_available(schema_path)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    explicit = bool(args.paths)
    raw_paths = args.paths or [str(path.relative_to(REPO_ROOT)) for path in default_manifest_paths()]
    if not raw_paths:
        print("OK: no default phase-gate manifests found")
        print("- default patterns: " + ", ".join(DEFAULT_PATTERNS))
        print(f"- schema: {rel(schema_path)}")
        return 0

    if args.select:
        raw_path = raw_paths[0]
        path = Path(raw_path)
        if not path.is_absolute():
            path = REPO_ROOT / path
        try:
            if not path.is_file():
                raise ValidationError(f"missing manifest: {rel(path)}")
            projection = select_phase_gates(
                path,
                args.phase.strip(),
                args.lifecycle,
            )
            print(
                json.dumps(
                    projection,
                    indent=2,
                    ensure_ascii=False,
                    sort_keys=True,
                )
            )
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            print(f"FAIL: {raw_path}: {exc}", file=sys.stderr)
            return 1
        return 0

    failures: list[str] = []
    for raw_path in raw_paths:
        path = Path(raw_path)
        if not path.is_absolute():
            path = REPO_ROOT / path
        try:
            if not path.is_file():
                raise ValidationError(f"missing manifest: {rel(path)}")
            print(validate_manifest(path))
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            label = raw_path if explicit else rel(path)
            failures.append(f"{label}: {exc}")

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
