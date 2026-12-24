from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


SHARED_SCRIPTS = Path(__file__).resolve().parents[2] / "_rflow_shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from batch_rules import (BatchError, effective_concurrency, ownership_overlaps, ownership_path,
                         preview_batch, schedule_child_dispatches, validate_batch_index_lint)
from rflow_project import ROOT
from execution_runtime import (  # noqa: E402
    ExecutionValidationError,
    candidate_key,
    read_json,
    validate_batch_run,
)


def validate_independence_evidence(
    evidence: dict[str, Any], *, repo_root: Path = ROOT
) -> list[str]:
    children = evidence.get("children")
    source_order = evidence.get("source_order")
    if not isinstance(children, list) or not children:
        raise BatchError("Independence evidence requires non-empty children")
    if not isinstance(source_order, list) or not source_order:
        raise BatchError("Independence evidence requires source_order")
    ids: list[str] = []
    writes: dict[PurePosixPath, str] = {}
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
            normalized = ownership_path(path, repo_root)
            for known_path, owner in writes.items():
                if ownership_overlaps(normalized, known_path):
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
            if args.target == "-":
                result = preview_batch(sys.stdin.read(), Path(args.repo_root), args.max_concurrency)
            else:
                result = validate_batch_index_lint(Path(args.target).resolve(), repo_root=Path(args.repo_root),
                                                   max_concurrency=args.max_concurrency)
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
