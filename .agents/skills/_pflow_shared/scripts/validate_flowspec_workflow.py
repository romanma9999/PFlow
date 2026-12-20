#!/usr/bin/env python3
"""Validate OpenSpec-to-pflow role compatibility and smoke fixtures.

The validator is intentionally side-effect free. It checks repository role
files, fixture OpenSpec inputs, fixture FlowSpec/SpecExec metadata, and owner
handoff boundaries while leaving pplan and pexecbatch shape authority with
their existing validators.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))
from pflow_yaml import YamlSubsetError, safe_load  # noqa: E402
PPLAN_SCRIPTS = REPO_ROOT / ".agents/skills/pplan/scripts"
if str(PPLAN_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PPLAN_SCRIPTS))
from independence_gate import validate_assessment  # noqa: E402

DEFAULT_FIXTURE_ROOT = (
    REPO_ROOT / ".agents/skills/_pflow_shared/tests/fixtures/openspec-to-pflow"
)

REQUIRED_ROLE_FILES = [
    ".agents/skills/_pflow_shared/prompt_definition_core.md",
    ".agents/skills/_pflow_shared/auto_application_contract.md",
    ".agents/skills/_pflow_shared/role_ownership_contract.md",
    ".agents/skills/_pflow_shared/flowspec_role_prelude.md",
    ".agents/skills/_pflow_shared/flowspec_contract.md",
    ".agents/skills/_pflow_shared/flowspec_bootstrap_context_contract.md",
    ".agents/skills/_pflow_shared/specexec_contract.md",
    ".agents/skills/pinitrepo/SKILL.md",
    ".agents/skills/pcreatespecs/SKILL.md",
    ".agents/skills/pupdatespecs/SKILL.md",
    ".agents/skills/pcreateplan/SKILL.md",
    ".agents/skills/pplanspecs/SKILL.md",
    ".agents/skills/pexecspecs/SKILL.md",
]

PFLOW_SKILL_NAMES = {
    "pcreate",
    "pclarify",
    "pfinalize",
    "pplan",
    "pcreatebatch",
    "pexec",
    "pexecbatch",
    "pexecplan",
    "pverify",
    "pstate",
    "pinitrepo",
    "pcreatespecs",
    "pupdatespecs",
    "pcreateplan",
    "pplanspecs",
    "pexecspecs",
}

FORBIDDEN_SHIM_SUFFIXES = {".py", ".ps1", ".bat", ".cmd", ".sh", ".exe"}
SKIP_DIRS = {
    ".git",
    ".runtime",
    ".venv",
    "__pycache__",
    "node_modules",
    "datasets",
    "external",
}

ALLOWED_LIFECYCLE_STATES = {
    "draft",
    "ready_for_plan",
    "planned",
    "stale",
    "needs_review",
    "blocked",
    "staged",
    "executing",
    "passed",
    "failed",
    "superseded",
    "pending",
    "dry_run",
    "would_run",
    "pass",
    "completed",
    "handoff_written",
    "skipped",
    "valid",
    "added",
    "changed",
    "removed",
    "combined",
    "apply",
    "normal",
    "resume",
    "wave",
    "chunk",
}


class CheckFailure(Exception):
    """Raised when a validation check fails."""


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text()


def rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def fail(message: str) -> None:
    raise CheckFailure(message)


def require_file(path: Path, *, label: str | None = None, min_bytes: int = 1) -> str:
    if not path.is_file():
        fail(f"missing file: {rel(path)}")
    size = path.stat().st_size
    if size < min_bytes:
        fail(f"file is empty or too small: {rel(path)} ({size} bytes)")
    return read_text(path)


def require_contains(text: str, required: list[str], label: str) -> None:
    missing = [item for item in required if item not in text]
    if missing:
        fail(f"{label} missing required text: {', '.join(missing)}")


def require_absent(text: str, forbidden: list[str], label: str) -> None:
    present = [item for item in forbidden if item in text]
    if present:
        fail(f"{label} contains forbidden stale text: {', '.join(present)}")


def require_regex(text: str, patterns: list[str], label: str) -> None:
    missing = [pattern for pattern in patterns if not re.search(pattern, text, re.MULTILINE)]
    if missing:
        fail(f"{label} missing required pattern(s): {', '.join(missing)}")


def has_yaml_field(text: str, field: str) -> bool:
    return re.search(rf"(?m)^\s*{re.escape(field)}\s*:", text) is not None


def require_yaml_fields(path: Path, fields: list[str]) -> str:
    text = require_file(path)
    missing = [field for field in fields if not has_yaml_field(text, field)]
    if missing:
        fail(f"{rel(path)} missing YAML field(s): {', '.join(missing)}")
    return text


def checkbox_count(path: Path) -> int:
    return len(re.findall(r"(?m)^\s*-\s+\[\s\]", require_file(path)))


def assert_no_forbidden_shims(repo_root: Path) -> int:
    matches: list[str] = []
    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        root_path = Path(root)
        for file_name in files:
            path = root_path / file_name
            if path.suffix.lower() not in FORBIDDEN_SHIM_SUFFIXES:
                continue
            if path.stem.lower() in PFLOW_SKILL_NAMES:
                matches.append(rel(path))
    if matches:
        fail("forbidden local pflow CLI shim file(s): " + ", ".join(sorted(matches)))
    return 0


def validate_role_artifacts() -> list[str]:
    evidence: list[str] = []
    for raw_path in REQUIRED_ROLE_FILES:
        path = REPO_ROOT / raw_path
        require_file(path, min_bytes=100)
        evidence.append(raw_path)

    pplan_validator = REPO_ROOT / ".agents/skills/pplan/scripts/validate_plan_shape.py"
    pexecbatch_validator = REPO_ROOT / ".agents/skills/pexecbatch/scripts/validate_batch_shape.py"
    require_file(pplan_validator, min_bytes=100)
    require_file(pexecbatch_validator, min_bytes=100)

    prompt_router = read_text(
        REPO_ROOT / ".agents/skills/_pflow_shared/prompt_workflow_conventions.md"
    )
    require_contains(
        prompt_router,
        [
            "prompt_definition_core.md",
            "auto_application_contract.md",
            "role_ownership_contract.md",
        ],
        "prompt_workflow_conventions.md",
    )

    prompt_core = read_text(
        REPO_ROOT / ".agents/skills/_pflow_shared/prompt_definition_core.md"
    )
    require_contains(
        prompt_core,
        [
            "Command Token Invocation",
            "Workflow Handoff State",
            "Pflow invocations are prompt/skill routing, not shell commands",
        ],
        "prompt_definition_core.md",
    )

    auto_application = read_text(
        REPO_ROOT / ".agents/skills/_pflow_shared/auto_application_contract.md"
    )
    require_contains(
        auto_application,
        [
            "only through `pclarify` semantics",
            "otherwise ineligible choice",
            "Branch files own only their sequencing",
        ],
        "auto_application_contract.md",
    )

    role_ownership = read_text(
        REPO_ROOT / ".agents/skills/_pflow_shared/role_ownership_contract.md"
    )
    require_contains(
        role_ownership,
        [
            "auto_application_contract.md",
            "flowspec_role_prelude.md",
            "flowspec_contract.md",
            "flowspec_bootstrap_context_contract.md",
            "specexec_contract.md",
        ],
        "role_ownership_contract.md",
    )

    flowspec_contract = read_text(REPO_ROOT / ".agents/skills/_pflow_shared/flowspec_contract.md")
    require_contains(
        flowspec_contract,
        [
            "`pplan` owns plan content",
            "`pcreatebatch` owns batch-index composition",
            "`pexecbatch` owns independent-wave scheduling",
            "Pflow invocations are prompt/skill routing, not shell commands",
            "_pflow_shared/flowspec_role_prelude.md",
            "_pflow_shared/flowspec_bootstrap_context_contract.md",
            "_pflow_shared/specexec_contract.md",
            "Validation Expectations",
        ],
        "flowspec_contract.md",
    )

    bootstrap_context = read_text(
        REPO_ROOT / ".agents/skills/_pflow_shared/flowspec_bootstrap_context_contract.md"
    )
    require_contains(
        bootstrap_context,
        [
            "pflow-specs.yml",
            "pflow-openspec.yml",
            "scale_profile",
            "app_type",
            "context-index.yml",
        ],
        "flowspec_bootstrap_context_contract.md",
    )

    specexec_contract = read_text(REPO_ROOT / ".agents/skills/_pflow_shared/specexec_contract.md")
    require_contains(
        specexec_contract,
        [
            "spec-execution-plan.yml",
            "Staging Blockers",
            "SpecExec Execution Run Contract",
            "archive-readiness.md",
            "Dependencies occur only between waves",
        ],
        "specexec_contract.md",
    )

    role_prelude = read_text(REPO_ROOT / ".agents/skills/_pflow_shared/flowspec_role_prelude.md")
    require_contains(
        role_prelude,
        [
            "prompt-prefix guard",
            "prompt_definition_core.md",
            "Command Token Invocation",
            "git status --short",
            "Git status alone",
            "skill routing, not shell",
            "local pflow CLI shims",
            "folder traversal",
        ],
        "flowspec_role_prelude.md",
    )

    for role_path in REQUIRED_ROLE_FILES:
        if role_path.startswith(".agents/skills/_pflow_shared/"):
            continue
        role_text = read_text(REPO_ROOT / role_path)
        require_contains(
            role_text,
            ["Command Token Invocation"],
            role_path,
        )
        require_absent(
            role_text,
            [
                "the user starts the message with",
                "create saved pflow plans through the pplan path contract",
                "direct required-absent check for local pflow CLI shims",
            ],
            role_path,
        )

    pinitrepo = read_text(REPO_ROOT / ".agents/skills/pinitrepo/SKILL.md")
    require_contains(
        pinitrepo,
        [
            "pflow-specs.yml",
            "BEGIN PFLOW-OPENSPEC MANAGED SECTION",
            "END PFLOW-OPENSPEC MANAGED SECTION",
            "dry-run",
        ],
        "pinitrepo/SKILL.md",
    )

    pcreatespecs = read_text(REPO_ROOT / ".agents/skills/pcreatespecs/SKILL.md")
    require_contains(
        pcreatespecs,
        ["--mode current|change|combined", "source_hashes", "scale_profile", "app_type"],
        "pcreatespecs/SKILL.md",
    )

    pupdatespecs = read_text(REPO_ROOT / ".agents/skills/pupdatespecs/SKILL.md")
    require_contains(
        pupdatespecs,
        [
            "changed_requirement_ids",
            "affected_chunk_ids",
            "stale_plan_ids",
            "needs_review",
            "--force-all",
        ],
        "pupdatespecs/SKILL.md",
    )

    pcreateplan = read_text(REPO_ROOT / ".agents/skills/pcreateplan/SKILL.md")
    require_contains(
        pcreateplan,
        [
            "pcreate",
            "pfinalize",
            "pplan --single",
            "nonexistent local CLI",
            "Do not execute implementation work",
        ],
        "pcreateplan/SKILL.md",
    )

    pplanspecs = read_text(REPO_ROOT / ".agents/skills/pplanspecs/SKILL.md")
    require_contains(
        pplanspecs,
        [
            "validate_plan_shape.py",
            "`pcreatebatch` or `pexecbatch`",
            "batch-source-order.yml",
            "independence-assessment.yml",
        ],
        "pplanspecs/SKILL.md",
    )

    pexecspecs = read_text(REPO_ROOT / ".agents/skills/pexecspecs/SKILL.md")
    require_contains(
        pexecspecs,
        [
            "!! pcreatebatch <wave-folder>",
            "!! pexecbatch --max-concurrency <wave-safe-max> <wave-folder>/batch-index.md",
            "`pexecplan <copied-plan-path>`",
            "Never execute child plans directly",
            "--dry-run",
        ],
        "pexecspecs/SKILL.md",
    )

    assert_no_forbidden_shims(REPO_ROOT)
    evidence.append(".agents/skills/pplan/scripts/validate_plan_shape.py")
    evidence.append(".agents/skills/pexecbatch/scripts/validate_batch_shape.py")
    return evidence


def managed_section_apply(source: str, managed_block: str) -> str:
    begin = "BEGIN PFLOW-OPENSPEC MANAGED SECTION"
    end = "END PFLOW-OPENSPEC MANAGED SECTION"
    if begin in source or end in source:
        if source.count(begin) != 1 or source.count(end) != 1:
            fail("managed-section fixture has duplicate or unbalanced markers")
        start = source.find(begin)
        line_start = source.rfind("\n", 0, start) + 1
        end_index = source.find(end, start) + len(end)
        line_end = source.find("\n", end_index)
        if line_end == -1:
            line_end = len(source)
        prefix = source[:line_start]
        suffix = source[line_end:].lstrip("\n")
        return (prefix + managed_block.rstrip() + "\n" + suffix).rstrip() + "\n"
    return source.rstrip() + "\n\n" + managed_block.rstrip() + "\n"


def validate_pinitrepo_fixture(fixture_root: Path) -> None:
    fixture_dir = fixture_root / "pinitrepo"
    before = require_file(fixture_dir / "agents.before.md")
    managed = require_file(fixture_dir / "managed-section.md")
    after = require_file(fixture_dir / "agents.after.md")
    require_contains(
        managed,
        [
            "BEGIN PFLOW-OPENSPEC MANAGED SECTION",
            "END PFLOW-OPENSPEC MANAGED SECTION",
            "pflow-specs.yml",
        ],
        "pinitrepo managed-section fixture",
    )
    if managed_section_apply(before, managed) != after:
        fail("pinitrepo managed-section fixture is not reproducible from before -> after")
    if managed_section_apply(after, managed) != after:
        fail("pinitrepo managed-section fixture is not idempotent")


def validate_openspec_fixture(fixture_root: Path) -> None:
    current_spec = fixture_root / "openspec/current/specs/accounts/spec.md"
    change_spec = fixture_root / "openspec/changes/add-account-login/specs/accounts/spec.md"
    proposal = fixture_root / "openspec/changes/add-account-login/proposal.md"
    design = fixture_root / "openspec/changes/add-account-login/design.md"
    tasks = fixture_root / "openspec/changes/add-account-login/tasks.md"

    current_text = require_file(current_spec)
    change_text = require_file(change_spec)
    require_contains(current_text, ["## Requirements", "REQ-ACCT-001", "#### Scenario:"], rel(current_spec))
    require_contains(
        change_text,
        [
            "## ADDED Requirements",
            "## MODIFIED Requirements",
            "## REMOVED Requirements",
            "REQ-ACCT-002",
            "REQ-ACCT-001",
            "REQ-ACCT-000",
            "#### Scenario:",
        ],
        rel(change_spec),
    )
    require_contains(require_file(proposal), ["## Summary", "## Impact"], rel(proposal))
    require_contains(require_file(design), ["## Design", "## Risks"], rel(design))
    require_contains(require_file(tasks), ["- [ ]", "validate"], rel(tasks))


def validate_lifecycle_values(path: Path, text: str) -> None:
    for field in ("lifecycle_state", "status", "mode"):
        for value in re.findall(rf"(?m)^\s*{field}\s*:\s*([A-Za-z0-9_-]+)", text):
            if value.lower() not in ALLOWED_LIFECYCLE_STATES:
                fail(f"{rel(path)} has unsupported {field}: {value}")


def validate_flowspec_fixture(fixture_root: Path) -> list[str]:
    files_and_fields = {
        "pflow-specs.yml": [
            "repo_id",
            "scale_profile",
            "app_type",
            "openspec_root",
            "flowspec_root",
            "specexec_root",
            "context_index_policy",
            "tracking_profile",
        ],
        "specs/openspec/pflow-openspec.yml": [
            "openspec_docs",
            "openspec_cli",
            "parser_strategy",
            "source_modes",
            "pflow_compatibility",
        ],
        "specs/flowspecs/account-login/flowspec-index.yml": [
            "flowspec_id",
            "source_mode",
            "scale_profile",
            "app_type",
            "domains",
            "chunks",
            "coverage_summary",
        ],
        "specs/flowspecs/account-login/context-index.yml": [
            "flowspec_id",
            "load_tiers",
            "chunk_metadata",
            "dependency_edges",
            "exclusive_resources",
        ],
        "specs/flowspecs/account-login/source-map.yml": [
            "flowspec_id",
            "openspec_root",
            "sources",
            "requirement_map",
            "scenario_map",
            "requirement_events",
        ],
        "specs/flowspecs/account-login/plan-registry.yml": [
            "flowspec_id",
            "plans",
            "updated_at",
        ],
        "specs/flowspecs/account-login/chunks/accounts-login/pflow-handoff.yml": [
            "chunk_id",
            "source_openspec_paths",
            "source_hashes",
            "requirement_ids",
            "scenario_ids",
            "acceptance_criteria",
            "verification_hooks",
            "prompt_budget_profile",
        ],
        "specs/flowspecs/account-login/chunks/accounts-login/plan-status.yml": [
            "flowspec_id",
            "chunk_id",
            "plan_path",
            "pflow_owner_status",
            "shape_validation",
            "blockers",
        ],
        "specs/flowspecs/account-login/updates/20260607T170000/impact.yml": [
            "flowspec_id",
            "mode",
            "source_impact",
            "chunk_impact",
            "plan_impact",
            "proposed_writes",
            "lifecycle_transitions",
        ],
        "prompts/specexec/account-login/spec-execution-plan.yml": [
            "specexec_id",
            "waves",
            "validation_summary",
            "status",
            "blockers",
        ],
        "prompts/specexec/account-login/waves/wave-001/plans/accounts-login/plan-copy.yml": [
            "specexec_id",
            "wave_id",
            "chunk_id",
            "plan_kind",
            "source_plan_path",
            "copied_plan_path",
            "shape_validation",
            "blockers",
        ],
        "prompts/specexec/account-login/runs/dry-run/run-manifest.yml": [
            "specexec_id",
            "run_id",
            "mode",
            "selected_wave_ids",
            "waves",
            "status",
            "blockers",
        ],
    }

    checked: list[str] = []
    for raw_path, fields in files_and_fields.items():
        path = fixture_root / raw_path
        text = require_yaml_fields(path, fields)
        validate_lifecycle_values(path, text)
        checked.append(raw_path)

    source_map = read_text(fixture_root / "specs/flowspecs/account-login/source-map.yml")
    require_contains(
        source_map,
        ["event_type: added", "event_type: changed", "event_type: removed"],
        "source-map.yml",
    )

    impact = read_text(fixture_root / "specs/flowspecs/account-login/updates/20260607T170000/impact.yml")
    require_contains(
        impact,
        [
            "added_requirement_ids",
            "changed_requirement_ids",
            "removed_requirement_ids",
            "affected_chunk_ids",
            "stale_plan_ids",
            "needs_review_chunk_ids",
        ],
        "impact.yml",
    )

    spec_exec = read_text(fixture_root / "prompts/specexec/account-login/spec-execution-plan.yml")
    require_contains(
        spec_exec,
        [
            "batch_source_order_path",
            "independence_assessment_path",
            "plan_copy_metadata_paths",
            "batch_index_path",
        ],
        "spec-execution-plan.yml",
    )
    try:
        spec_exec_data = safe_load(spec_exec)
    except YamlSubsetError as exc:
        fail(f"invalid spec-execution-plan.yml: {exc}")
    if not isinstance(spec_exec_data, dict):
        fail("spec-execution-plan.yml must be a mapping")
    validate_wave_architecture(
        spec_exec_data,
        fixture_root / "prompts/specexec/account-login",
    )

    dry_run = read_text(fixture_root / "prompts/specexec/account-login/runs/dry-run/run-manifest.yml")
    require_contains(
        dry_run,
        [
            "would_run: \"!! pexecplan <copied-plan-path>\"",
        ],
        "dry-run run-manifest.yml",
    )

    for plan_path in [
        fixture_root / "prompts/plans/account-login/plan-account-login.md",
        fixture_root
        / "prompts/specexec/account-login/waves/wave-001/plans/accounts-login/plan-account-login.md",
    ]:
        if checkbox_count(plan_path) == 0:
            fail(f"fixture plan has zero checkbox steps: {rel(plan_path)}")
        checked.append(rel(plan_path))

    return checked


def validate_wave_architecture(document: dict[str, object], specexec_root: Path) -> None:
    """Require sequential cross-wave dependencies and dependency-free batches."""

    def resolve_reference(raw: object) -> Path:
        path = Path(str(raw))
        if path.is_absolute():
            resolved = path.resolve()
        else:
            fixture_candidate = specexec_root.parent.parent.parent / path
            resolved = (
                fixture_candidate.resolve()
                if fixture_candidate.is_file()
                else (specexec_root / path).resolve()
            )
        try:
            resolved.relative_to(REPO_ROOT)
        except ValueError:
            fail(f"SpecExec reference escapes repository: {raw}")
        return resolved

    waves = document.get("waves")
    if not isinstance(waves, list) or not waves:
        fail("SpecExec waves must be a non-empty list")
    seen: set[str] = set()
    seen_chunks: set[str] = set()
    for position, raw_wave in enumerate(waves, start=1):
        if not isinstance(raw_wave, dict):
            fail(f"SpecExec wave {position} must be a mapping")
        wave_id = str(raw_wave.get("wave_id", "")).strip()
        if not wave_id or wave_id in seen:
            fail(f"SpecExec wave {position} has a missing or duplicate wave_id")
        if raw_wave.get("order") != position:
            fail(f"{wave_id}: order must match sequential wave position")
        dependencies = raw_wave.get("dependencies", [])
        if (
            not isinstance(dependencies, list)
            or len(dependencies) != len(set(dependencies))
            or any(dep not in seen for dep in dependencies)
        ):
            fail(f"{wave_id}: dependencies must name earlier sequential waves")
        seen.add(wave_id)

        chunk_ids = raw_wave.get("chunk_ids")
        if (
            not isinstance(chunk_ids, list)
            or not chunk_ids
            or any(not isinstance(chunk_id, str) or not chunk_id for chunk_id in chunk_ids)
            or len(chunk_ids) != len(set(chunk_ids))
        ):
            fail(f"{wave_id}: chunk_ids must be a non-empty unique list")
        duplicate_chunks = seen_chunks & set(chunk_ids)
        if duplicate_chunks:
            fail(f"{wave_id}: chunks occur in more than one wave: {sorted(duplicate_chunks)}")
        seen_chunks.update(chunk_ids)

        copy_paths = raw_wave.get("plan_copy_metadata_paths")
        if not isinstance(copy_paths, list) or len(copy_paths) != len(chunk_ids):
            fail(f"{wave_id}: plan-copy metadata count must equal child count")
        if raw_wave.get("batch_index_path") is not None:
            fail(f"{wave_id}: staged wave must not materialize batch_index_path")

        source_order_raw = raw_wave.get("batch_source_order_path")
        assessment_raw = raw_wave.get("independence_assessment_path")
        safe_max = raw_wave.get("wave_safe_max_concurrency")
        if len(chunk_ids) == 1:
            if source_order_raw is not None or assessment_raw is not None:
                fail(f"{wave_id}: single-child wave must not carry batch metadata")
            if safe_max != 1:
                fail(f"{wave_id}: single-child wave safe concurrency must be 1")
            continue

        if not source_order_raw or not assessment_raw:
            fail(f"{wave_id}: multi-child wave requires source-order and independence evidence")
        if not isinstance(safe_max, int) or safe_max < 2 or safe_max > len(chunk_ids):
            fail(f"{wave_id}: multi-child safe concurrency is outside child bounds")

        source_path = resolve_reference(source_order_raw)
        try:
            source_order = safe_load(require_file(source_path))
        except YamlSubsetError as exc:
            fail(f"{rel(source_path)} is invalid YAML: {exc}")
        if not isinstance(source_order, dict) or set(source_order) != {
            "created_at",
            "children",
        }:
            fail(f"{rel(source_path)} has unsupported source-order shape")
        source_children = source_order.get("children")
        if not isinstance(source_children, list) or any(
            not isinstance(child, dict) or set(child) != {"plan_id", "folder"}
            for child in source_children
        ):
            fail(f"{rel(source_path)} contains unsupported child scheduling fields")
        source_ids = [child["plan_id"] for child in source_children]
        if source_ids != chunk_ids:
            fail(f"{wave_id}: source order must exactly match chunk_ids")

        assessment_path = resolve_reference(assessment_raw)
        try:
            assessment = safe_load(require_file(assessment_path))
        except YamlSubsetError as exc:
            fail(f"{rel(assessment_path)} is invalid YAML: {exc}")
        if not isinstance(assessment, dict):
            fail(f"{rel(assessment_path)} must contain an independence mapping")
        assessment_errors = validate_assessment(assessment)
        if assessment_errors:
            fail(
                f"{wave_id}: independence assessment failed: "
                + "; ".join(assessment_errors)
            )
        assessment_ids = [
            child.get("plan_id")
            for child in assessment.get("children", [])
            if isinstance(child, dict)
        ]
        if assessment_ids != chunk_ids:
            fail(f"{wave_id}: independence assessment must exactly match chunk_ids")
        if assessment.get("safe_max_concurrency") != safe_max:
            fail(f"{wave_id}: wave safe maximum differs from independence assessment")


def validate_fixture(fixture_root: Path) -> list[str]:
    if not fixture_root.is_dir():
        fail(f"fixture root is missing: {rel(fixture_root)}")
    validate_openspec_fixture(fixture_root)
    validate_pinitrepo_fixture(fixture_root)
    return validate_flowspec_fixture(fixture_root)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture-root",
        default=str(DEFAULT_FIXTURE_ROOT),
        help="Fixture root to validate. Defaults to the owner-local OpenSpec-to-pflow fixture.",
    )
    args = parser.parse_args()

    fixture_root = Path(args.fixture_root)
    if not fixture_root.is_absolute():
        fixture_root = (REPO_ROOT / fixture_root).resolve()

    try:
        role_evidence = validate_role_artifacts()
        fixture_evidence = validate_fixture(fixture_root)
    except CheckFailure as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print("OK: OpenSpec-to-pflow workflow validation passed")
    print(f"- role artifacts checked: {len(role_evidence)}")
    print(f"- fixture files checked: {len(fixture_evidence)}")
    print("- forbidden pflow CLI shims: absent")
    print("- pplan validator authority: .agents/skills/pplan/scripts/validate_plan_shape.py")
    print("- pexecbatch validator authority: .agents/skills/pexecbatch/scripts/validate_batch_shape.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
