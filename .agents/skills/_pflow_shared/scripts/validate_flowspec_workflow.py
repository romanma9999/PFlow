#!/usr/bin/env python3
"""Validate Spec Kit-to-pflow role compatibility and smoke fixtures.

The validator is intentionally side-effect free. It checks repository role
files, fixture Spec Kit inputs, fixture FlowSpec/SpecExec metadata, and owner
handoff boundaries while leaving pplan and pexecbatch shape authority with
their existing validators.
"""

from __future__ import annotations

import argparse
import os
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
    REPO_ROOT / ".agents/skills/_pflow_shared/tests/fixtures/speckit-to-pflow"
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


def assert_no_forbidden_shims(repo_root: Path) -> int:
    matches: list[str] = []
    for root, dirs, files in os.walk(repo_root):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        root_path = Path(root)
        for file_name in files:
            path = root_path / file_name
            if path.suffix.lower() not in FORBIDDEN_SHIM_SUFFIXES:
                continue
            if path == repo_root / ".agents/scripts/pinitrepo.py":
                continue  # The repository setup helper cannot dispatch skills.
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
            "spec.md", "spec_sha256", "tasks.md", "constitution", "chunks.yml"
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
            "Spec Kit",
            "dry-run",
        ],
        "pinitrepo/SKILL.md",
    )

    pcreatespecs = read_text(REPO_ROOT / ".agents/skills/pcreatespecs/SKILL.md")
    require_contains(
        pcreatespecs,
        ["speckit.py", "spec.md", "--dry-run"],
        "pcreatespecs/SKILL.md",
    )

    pupdatespecs = read_text(REPO_ROOT / ".agents/skills/pupdatespecs/SKILL.md")
    require_contains(
        pupdatespecs,
        [
            "speckit.py", "--apply", "stale", "needs_review"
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


def validate_wave_architecture(document, specexec_root, *, repo_root=REPO_ROOT):
    """Require sequential cross-wave dependencies and dependency-free batches."""
    from pflow_config import contained

    def resolve_reference(raw):
        try:
            path = contained(repo_root, str(raw))
            if path.is_file():
                return path
            return contained(repo_root, (specexec_root.relative_to(repo_root) / str(raw)).as_posix())
        except ValueError as exc:
            fail(f"Invalid SpecExec reference {raw}: {exc}")

    waves = document.get("waves")
    if not isinstance(waves, list) or not waves:
        fail("SpecExec waves must be a non-empty list")
    seen: set[str] = set()
    seen_chunks: set[str] = set()
    proofs = {}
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
        assessment_errors = validate_assessment(assessment, repo_root=repo_root)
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
        proofs[wave_id] = assessment
    return proofs


def validate_fixture(fixture_root):
    # The full import-to-resume path is exercised in test_speckit.py.
    from speckit import Project
    project = Project(fixture_root)
    snapshot = project.snapshot("001-login")
    require_contains(" ".join(snapshot["items"]), ["US1", "US1.S1", "FR-001", "SC-001", "T001"], "login")
    if snapshot["blockers"]:
        fail(str(snapshot["blockers"]))
    return list(snapshot["source_hashes"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture-root",
        default=str(DEFAULT_FIXTURE_ROOT),
        help="Fixture root to validate. Defaults to the owner-local Spec Kit-to-pflow fixture.",
    )
    args = parser.parse_args()

    fixture_root = Path(args.fixture_root)
    if not fixture_root.is_absolute():
        fixture_root = (REPO_ROOT / fixture_root).resolve()

    try:
        role_evidence = validate_role_artifacts()
        fixture_evidence = validate_fixture(fixture_root)
    except (CheckFailure, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print("OK: Spec Kit-to-pflow workflow validation passed")
    print(f"- role artifacts checked: {len(role_evidence)}")
    print(f"- fixture files checked: {len(fixture_evidence)}")
    print("- forbidden pflow CLI shims: absent")
    print("- pplan validator authority: .agents/skills/pplan/scripts/validate_plan_shape.py")
    print("- pexecbatch validator authority: .agents/skills/pexecbatch/scripts/validate_batch_shape.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
