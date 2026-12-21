from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SHARED_SCRIPTS = Path(__file__).resolve().parents[2] / "_pflow_shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from pflow_config import concurrency_limit
from pflow_project import CONFIG
from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    candidate_key,
    read_json,
    validate_batch_run,
)
from pflow_yaml import YamlSubsetError, safe_load  # noqa: E402


class BatchError(RuntimeError):
    pass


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


def effective_concurrency(user_cap: int, independence_safe_cap: int, platform_capacity: int) -> int:
    values = (user_cap, independence_safe_cap, platform_capacity)
    if any(type(value) is not int or value < 1 for value in values):
        raise BatchError("Concurrency caps must be positive integers")
    return concurrency_limit(*values)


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


def validate_independence_evidence(evidence: dict[str, Any]) -> list[str]:
    children = evidence.get("children")
    source_order = evidence.get("source_order")
    if not isinstance(children, list) or not children:
        raise BatchError("Independence evidence requires non-empty children")
    if not isinstance(source_order, list) or not source_order:
        raise BatchError("Independence evidence requires source_order")
    ids: list[str] = []
    writes: dict[str, str] = {}
    for child in children:
        if not isinstance(child, dict):
            raise BatchError("Each child independence record must be an object")
        child_id = child.get("child_id")
        child_writes = child.get("writes")
        dependencies = child.get("depends_on")
        if not isinstance(child_id, str) or not child_id:
            raise BatchError("Each child requires child_id")
        if child_id in ids:
            raise BatchError(f"Duplicate child ID: {child_id}")
        if not isinstance(child_writes, list) or any(not isinstance(item, str) or not item for item in child_writes):
            raise BatchError(f"Child {child_id} requires explicit write paths")
        if dependencies not in ([], None):
            raise BatchError(f"Child {child_id} has dependencies and is not batch-independent")
        ids.append(child_id)
        for path in child_writes:
            normalized = path.replace("\\", "/").rstrip("/")
            for known_path, owner in writes.items():
                if normalized == known_path or normalized.startswith(f"{known_path}/") or known_path.startswith(f"{normalized}/"):
                    raise BatchError(f"Children {owner} and {child_id} have overlapping writes")
            writes[normalized] = child_id
    if ids != source_order:
        raise BatchError("Independence child order must exactly match declared source order")
    return ids


@dataclass(frozen=True)
class MergeStep:
    child_id: str
    candidate_commit: str


def deterministic_merge_steps(batch: dict[str, Any]) -> list[MergeStep]:
    validate_batch_run(batch)
    by_id = {child["child_id"]: child for child in batch["children"]}
    steps: list[MergeStep] = []
    for child_id in batch["source_order"]:
        child = by_id[child_id]
        if child["outcome"] != "accepted" or child["candidate_identity"] is None:
            raise BatchError(f"Child {child_id} is not accepted and cannot be integrated")
        steps.append(MergeStep(child_id, child["candidate_identity"]["candidate_commit"]))
    return steps


def independence_failure(conflict: bool, semantic_reconciliation_needed: bool) -> str | None:
    if conflict or semantic_reconciliation_needed:
        return "invalid_independence"
    return None


def integrated_candidate_matches_acceptance(batch: dict[str, Any]) -> bool:
    if batch.get("outcome") != "accepted":
        return False
    integration = batch.get("integration")
    acceptance = batch.get("acceptance")
    if not isinstance(integration, dict) or not isinstance(acceptance, dict):
        return False
    return (
        candidate_key(integration["candidate_identity"])
        == candidate_key(acceptance["candidate_identity"])
        and integration["judge_result_ref"] == acceptance["judge_result_ref"]
        and integration["judge_result_digest"] == acceptance["judge_result_digest"]
    )


def _repo_path(repo_root: Path, raw: str, *, label: str) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise BatchError(f"{label} must be a non-empty repository-relative path")
    candidate = (repo_root / raw).resolve()
    try:
        candidate.relative_to(repo_root)
    except ValueError as exc:
        raise BatchError(f"{label} escapes the repository: {raw}") from exc
    return candidate


def _read_batch_index(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise BatchError(f"Cannot read batch index: {exc}") from exc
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
    if type(max_concurrency) is not int or max_concurrency < 1:
        raise BatchError("--max-concurrency must be a positive integer")
    index = _read_batch_index(index_path)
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
    limit = concurrency_limit(safe_max, CONFIG["execution"]["max_concurrency"])
    if max_concurrency > limit:
        raise BatchError(f"Requested concurrency exceeds the safe project limit. Use --max-concurrency {limit}")

    child_ids: list[str] = []
    normalized_children: list[dict[str, Any]] = []
    plan_validator = root / ".agents/skills/pplan/scripts/validate_plan_shape.py"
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
        if not plan_path.is_file():
            raise BatchError(f"Child plan is missing: {child['plan_path']}")
        checked = subprocess.run(
            [sys.executable, str(plan_validator), str(plan_path)],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if checked.returncode != 0:
            raise BatchError(f"Child plan {plan_id} is invalid: {checked.stdout.strip()} {checked.stderr.strip()}")
        child_ids.append(plan_id)
        normalized_children.append(child)

    assessment_path = _repo_path(root, index["independence_assessment_path"], label="independence_assessment_path")
    if not assessment_path.is_file():
        raise BatchError("Independence assessment is missing")
    independence_gate = root / ".agents/skills/pplan/scripts/independence_gate.py"
    checked = subprocess.run(
        [sys.executable, str(independence_gate), str(assessment_path), "--require-batch", "--json"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if checked.returncode != 0:
        raise BatchError(f"Independence assessment is invalid: {checked.stdout.strip()} {checked.stderr.strip()}")
    try:
        assessment = safe_load(assessment_path.read_text(encoding="utf-8"))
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
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate current independent batch execution")
    parser.add_argument("target")
    parser.add_argument("document", nargs="?")
    parser.add_argument("--lint", action="store_true")
    parser.add_argument("--max-concurrency", type=int)
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args(argv)
    try:
        if args.lint:
            if args.document is not None:
                raise BatchError("Lint mode accepts exactly one batch-index path")
            result: Any = validate_batch_index_lint(
                Path(args.target).resolve(),
                repo_root=Path(args.repo_root),
                max_concurrency=args.max_concurrency,
            )
        else:
            if args.target not in {"run", "independence", "merge-steps"} or args.document is None:
                raise BatchError("Runtime mode requires {run,independence,merge-steps} <document>")
            if args.max_concurrency is not None:
                raise BatchError("--max-concurrency is valid only with --lint")
            document = read_json(Path(args.document))
            if args.target == "independence":
                result = validate_independence_evidence(document)
            else:
                validate_batch_run(document, repo_root=Path(args.repo_root).resolve())
                result = (
                    "valid"
                    if args.target == "run"
                    else [step.__dict__ for step in deterministic_merge_steps(document)]
                )
    except (ExecutionValidationError, BatchError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    print(json.dumps({"ok": True, "result": result}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
