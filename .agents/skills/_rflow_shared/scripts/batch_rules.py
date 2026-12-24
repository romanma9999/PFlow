"""Common batch limits and repository-relative write ownership."""

import json
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

from rflow_project import project_config
from rflow_yaml import YamlSubsetError, safe_load
from rflow_config import concurrency_limit


class BatchError(RuntimeError):
    pass


def effective_concurrency(user_cap: int, independence_safe_cap: int, platform_capacity: int) -> int:
    values = (user_cap, independence_safe_cap, platform_capacity)
    if any(type(value) is not int or value < 1 for value in values):
        raise BatchError("Concurrency caps must be positive integers")
    return concurrency_limit(*values)


def recommended_concurrency(safe_max: int, config: dict) -> int:
    """Static recommendation only. Dispatch rechecks available slots."""
    return concurrency_limit(safe_max, config["execution"]["max_concurrency"])


def validate_concurrency(requested: int, safe_max: int, config: dict) -> None:
    """Check the static limits. Live capacity is rechecked at dispatch."""
    limit = recommended_concurrency(safe_max, config)
    if type(requested) is not int or requested < 1:
        raise BatchError("Requested concurrency must be a positive integer")
    if requested > limit:
        raise BatchError(f"Requested concurrency exceeds the permitted maximum of {limit}")


def ownership_path(raw: str, root: Path) -> PurePosixPath:
    """Collapse redundant separators and dots without requiring future outputs to exist."""
    path = PurePosixPath(raw.replace("\\", "/"))
    if (path.is_absolute() or not path.parts or ".." in path.parts or ":" in raw
            or any(not part.isprintable() or part.endswith((" ", ".")) for part in path.parts)):
        raise BatchError(f"Expected an unambiguous repository-relative ownership path: {raw!r}")
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise BatchError(f"Ownership path crosses a symlink: {raw!r}")
    return path


def ownership_overlaps(left: PurePosixPath, right: PurePosixPath) -> bool:
    return left.is_relative_to(right) or right.is_relative_to(left)


def schedule_child_dispatches(
    source_order: list[str],
    *,
    terminal_child_ids: set[str],
    active_child_ids: set[str],
    effective_capacity: int,
) -> list[str]:
    if effective_capacity < 1:
        raise BatchError("Effective capacity must be positive")
    known = set(source_order)
    if len(known) != len(source_order):
        raise BatchError("Source order contains duplicate child IDs")
    if not terminal_child_ids.issubset(known) or not active_child_ids.issubset(known):
        raise BatchError("Scheduler state references an unknown child")
    if terminal_child_ids.intersection(active_child_ids):
        raise BatchError("A child cannot be terminal and active")
    available = max(0, effective_capacity - len(active_child_ids))
    return [
        child_id
        for child_id in source_order
        if child_id not in terminal_child_ids and child_id not in active_child_ids
    ][:available]


BATCH_KEYS = {
    "batch_id",
    "title",
    "created_at",
    "independence_assessment_path",
    "batch_safe_max_concurrency",
    "children",
}
CHILD_KEYS = {
    "plan_id",
    "title",
    "plan_kind",
    "plan_path",
    "semantic_write_scopes",
    "artifact_outputs",
    "mutable_resources",
    "verification_scope",
}
FORBIDDEN_BATCH_KEYS = {"depends_on", "consumes", "produces", "forced_sequential", "stop_policy", "scheduler_graph"}


def _repo_path(repo_root: Path, raw: str, *, label: str) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise BatchError(f"{label} must be a non-empty repository-relative path")
    candidate = (repo_root / raw).resolve()
    try:
        candidate.relative_to(repo_root)
    except ValueError as exc:
        raise BatchError(f"{label} escapes the repository: {raw}") from exc
    return candidate


def read_batch_index(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise BatchError(f"Cannot read batch index: {exc}") from exc
    return parse_batch_index(text)


def parse_batch_index(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise BatchError("Batch index must begin with YAML front matter")
    try:
        end = next(index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration as exc:
        raise BatchError("Batch index front matter is not terminated") from exc
    try:
        document = safe_load("\n".join(lines[1:end]))
    except YamlSubsetError as exc:
        raise BatchError(f"Batch index front matter is invalid: {exc}") from exc
    if not isinstance(document, dict):
        raise BatchError("Batch index front matter must be a mapping")
    return document


def _string_list(value: Any, *, label: str, allow_empty: bool = True) -> list[str]:
    if not isinstance(value, list) or (not allow_empty and not value):
        raise BatchError(f"{label} must be {'a non-empty' if not allow_empty else 'a'} list")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise BatchError(f"{label} entries must be non-empty strings")
    if len(value) != len(set(value)):
        raise BatchError(f"{label} entries must be unique")
    return value


def validate_batch_index_lint(index_path: Path, *, repo_root: Path, max_concurrency: int) -> dict[str, Any]:
    root = repo_root.resolve()
    try:
        index_path.resolve().relative_to(root)
    except ValueError as exc:
        raise BatchError("Batch index is outside the repository") from exc
    return validate_batch_documents(read_batch_index(index_path), root, max_concurrency)


def preview_batch(text: str, root: Path, max_concurrency: int | None):
    """Preview a proposed index and optionally its unpublished plans and proof."""
    try:
        draft = json.loads(text)
    except ValueError as exc:
        raise BatchError(f"Invalid preview JSON: {exc}") from exc
    if (not isinstance(draft, dict) or set(draft) - {"index", "plans", "proof"}
            or not isinstance(draft.get("index"), str)
            or not isinstance(draft.get("plans", {}), dict)
            or not isinstance(draft.get("proof", {}), dict)
            or not all(isinstance(t, str) for t in draft.get("plans", {}).values())):
        raise BatchError("Expected index Markdown, optional plan path to Markdown mapping and proof object")
    return validate_batch_documents(parse_batch_index(draft["index"]), root.resolve(), max_concurrency,
                                    plans=draft.get("plans"), proof=draft.get("proof"))


def validate_batch_documents(index, root, max_concurrency, *, plans=None, proof=None):
    unknown = set(index) - BATCH_KEYS
    if unknown:
        raise BatchError(f"Batch index contains unsupported or unsafe keys: {sorted(unknown)}")
    missing = BATCH_KEYS - set(index)
    if missing:
        raise BatchError(f"Batch index is missing required keys: {sorted(missing)}")
    if set(index).intersection(FORBIDDEN_BATCH_KEYS):
        raise BatchError("Batch index contains dependency or scheduler semantics")
    batch_id = index["batch_id"]
    if not isinstance(batch_id, str) or not batch_id.strip():
        raise BatchError("batch_id must be a non-empty string")
    safe_max = index["batch_safe_max_concurrency"]
    children = index["children"]
    if not isinstance(children, list) or len(children) < 2:
        raise BatchError("Batch index requires at least two children")
    if not isinstance(safe_max, int) or isinstance(safe_max, bool) or safe_max < 2 or safe_max > len(children):
        raise BatchError("batch_safe_max_concurrency must be between 2 and the child count")
    try:
        config = project_config(root)
        if max_concurrency is None:
            requested = config.get("defaults", {}).get("rexecbatch", {}).get("max_concurrency")
            max_concurrency = concurrency_limit(recommended_concurrency(safe_max, config), requested)
        validate_concurrency(max_concurrency, safe_max, config)
    except (ValueError, OSError) as exc:
        raise BatchError(str(exc)) from exc

    child_ids: list[str] = []
    plan_paths = set()
    normalized_children: list[dict[str, Any]] = []
    plan_validator = root / ".agents/skills/rplan/scripts/validate_plan_shape.py"
    if not plan_validator.is_file():
        raise BatchError("Cohesive plan validator is missing")
    for position, child in enumerate(children, start=1):
        if not isinstance(child, dict):
            raise BatchError(f"Child {position} must be a mapping")
        unknown_child = set(child) - CHILD_KEYS
        if unknown_child:
            raise BatchError(f"Child {position} contains unsupported or unsafe keys: {sorted(unknown_child)}")
        missing_child = CHILD_KEYS - set(child)
        if missing_child:
            raise BatchError(f"Child {position} is missing required keys: {sorted(missing_child)}")
        plan_id = child["plan_id"]
        if not isinstance(plan_id, str) or not plan_id.strip() or plan_id in child_ids:
            raise BatchError("Child plan_id values must be non-empty and unique")
        if child["plan_kind"] != "single":
            raise BatchError(f"Child {plan_id} must have plan_kind: single")
        for key in ("semantic_write_scopes", "artifact_outputs", "mutable_resources"):
            _string_list(child[key], label=f"Child {plan_id} {key}")
        if not isinstance(child["verification_scope"], str) or not child["verification_scope"].strip():
            raise BatchError(f"Child {plan_id} requires verification_scope")
        plan_path = _repo_path(root, child["plan_path"], label=f"Child {plan_id} plan_path")
        if plan_path in plan_paths:
            raise BatchError("Children must own distinct plan paths")
        plan_paths.add(plan_path)
        proposed = plans.get(child["plan_path"]) if plans is not None else None
        if plans is not None and proposed is None:
            raise BatchError(f"Missing preview for child {plan_id}")
        if proposed is None and not plan_path.is_file():
            raise BatchError(f"Child plan is missing: {child['plan_path']}")
        checked = subprocess.run(
            [sys.executable, "-B", str(plan_validator), "-" if proposed is not None else str(plan_path)],
            input=proposed,
            cwd=root,
            capture_output=True,
            text=True,
        )
        if checked.returncode != 0:
            raise BatchError(f"Child plan {plan_id} is invalid: {checked.stdout.strip()} {checked.stderr.strip()}")
        child_ids.append(plan_id)
        normalized_children.append(child)

    if plans is not None and set(plans) != {child["plan_path"] for child in children}:
        raise BatchError("Unexpected plan in batch preview")
    assessment_path = _repo_path(root, index["independence_assessment_path"], label="independence_assessment_path")
    if proof is None and not assessment_path.is_file():
        raise BatchError("Independence assessment is missing")
    independence_gate = root / ".agents/skills/rplan/scripts/independence_gate.py"
    checked = subprocess.run(
        [sys.executable, "-B", str(independence_gate), "-" if proof is not None else str(assessment_path),
         "--require-batch", "--json"],
        input=json.dumps(proof) if proof is not None else None,
        cwd=root,
        capture_output=True,
        text=True,
    )
    if checked.returncode != 0:
        raise BatchError(f"Independence assessment is invalid: {checked.stdout.strip()} {checked.stderr.strip()}")
    try:
        assessment = proof if proof is not None else safe_load(assessment_path.read_text(encoding="utf-8"))
    except (OSError, YamlSubsetError) as exc:
        raise BatchError(f"Cannot correlate independence assessment: {exc}") from exc
    if not isinstance(assessment, dict):
        raise BatchError("Independence assessment must be a mapping")
    if assessment.get("batch_id") != batch_id or assessment.get("safe_max_concurrency") != safe_max:
        raise BatchError("Batch index identity or safe concurrency does not match the assessment")
    assessment_children = assessment.get("children")
    if not isinstance(assessment_children, list):
        raise BatchError("Independence assessment children are missing")
    by_id = {child.get("plan_id"): child for child in assessment_children if isinstance(child, dict)}
    if list(by_id) != child_ids:
        raise BatchError("Batch child order must exactly match the independence assessment")
    for child in normalized_children:
        assessed = by_id[child["plan_id"]]
        for key in ("semantic_write_scopes", "artifact_outputs", "mutable_resources", "verification_scope"):
            if assessed.get(key) != child[key]:
                raise BatchError(f"Child {child['plan_id']} {key} does not match the independence assessment")
    return {
        "batch_id": batch_id,
        "child_ids": child_ids,
        "batch_safe_max_concurrency": safe_max,
        "requested_max_concurrency": max_concurrency,
        "recommended_max_concurrency": max_concurrency,
    }
