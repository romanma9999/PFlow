"""Bind child runs and ordered integration inputs to the approved plan index."""

import re
from pathlib import Path

from batch_rules import BatchError, read_batch_index, validate_batch_index_lint
from rflow_config import read_mapping

from .assignments import _validate_run_folder
from .criteria import load_source, parse_criteria_ledger
from .documents import ExecutionValidationError, file_digest, read_json, validate_schema
from .evidence import canonical_digest


def canonical_path(root, ref):
    path = (root / ref).resolve()
    if not path.is_relative_to(root) or path.relative_to(root).as_posix() != ref:
        raise ExecutionValidationError("Expected canonical repository-relative reference")
    return path


def integration_digest(batch):
    return canonical_digest([
        [c["child_id"], c["plan_sha256"], c["run_ref"], c["candidate_identity"]]
        for c in batch["children"]
    ])


def validate_children(batch):
    children = batch["children"]
    ids = [c["child_id"] for c in children]
    runs = {batch["batch_run_id"]}
    if len(set(ids)) != len(ids) or ids != batch["source_order"]:
        raise ExecutionValidationError("Batch child summaries and source order disagree")
    current = batch.get("state_version") == 3
    for child in children:
        ref = child["run_ref"]
        folder = Path(ref).parent
        _validate_run_folder(folder.as_posix(), folder.name)
        if ref != f"{folder.as_posix()}/run.json" or folder.name in runs:
            raise ExecutionValidationError("Duplicate or noncanonical child execution reference")
        runs.add(folder.name)
        if child["outcome"] != "accepted" and child["candidate_identity"] is not None:
            raise ExecutionValidationError("Only accepted children supply integration candidates")
        if current and not child.get("plan_sha256"):
            raise ExecutionValidationError("Missing child plan identity")
    if current:
        scheduled = batch["scheduled"]
        if len(ids) < 2 or scheduled != ids[:len(scheduled)]:
            raise ExecutionValidationError("Invalid child reservations")
        running = 0
        for child in children:
            if child["child_id"] in scheduled:
                running += child["outcome"] == "running"
            elif child["outcome"] != "running" or child["cleanup"] != "pending":
                raise ExecutionValidationError("Unscheduled child has an outcome")
        history = batch["role_history"]
        issued = [h["dispatch_id"] for h in history]
        if batch["active_dispatch"]:
            issued.append(batch["active_dispatch"]["dispatch_id"])
        if len(issued) != len(set(issued)):
            raise ExecutionValidationError("Duplicate integrated dispatch")
        if batch["outcome"] == "accepted" and (not history or history[-1].get("decision") != "ACCEPT"):
            raise ExecutionValidationError("Batch requires recorded integrated ACCEPT")
        if batch["active_dispatch"] and (not batch["integration"] or batch["phase"] != "judging"):
            raise ExecutionValidationError("Integrated dispatch without an integrated candidate")
        if running > min(batch["concurrency"]["user_cap"], batch["concurrency"]["independence_safe_cap"]):
            raise ExecutionValidationError("Child reservations exceed capacity")
    integration = batch["integration"]
    if integration is not None:
        if integration["source_order"] != ids or any(c["outcome"] != "accepted" for c in children):
            raise ExecutionValidationError("Integration requires all accepted children in source order")
        if current and (integration.get("inputs_sha256") != integration_digest(batch)
                        or batch.get("integrating") != integration["inputs_sha256"]
                        or integration["candidate_identity"]["base_commit"] != batch["base_commit"]):
            raise ExecutionValidationError("Integrated candidate inputs contradict accepted executions")


def validate_child(batch, child, run):
    if (run["execution_kind"] != "child_plan"
            or child["run_ref"] != run["run_folder"] + "/run.json"
            or run["repository_id"] != batch["repository_id"]):
        raise ExecutionValidationError("Wrong child execution kind, repository or run reference")
    if batch.get("state_version") == 3 or run.get("state_version") == 3:
        parent = {"run_ref": batch["run_folder"] + "/run.json", "child_id": child["child_id"]}
        if (batch.get("state_version") != 3 or run.get("state_version") != 3
                or run.get("parent_batch") != parent or child["child_id"] not in batch["scheduled"]
                or run["base_commit"] != batch["base_commit"]
                or run["source"]["sha256"] != child["plan_sha256"]
                or any(batch[k] != run[k] for k in ("settings", "worker_model", "worker_effort", "strict_judge"))):
            raise ExecutionValidationError("Child execution contradicts planned ownership")


def validate_parent(run, root, *, live=True):
    parent = run.get("parent_batch")
    if (run["execution_kind"] == "child_plan") != bool(parent):
        raise ExecutionValidationError("Child execution requires exact parent ownership")
    if parent and root:
        batch = read_json(canonical_path(root, parent["run_ref"]))
        validate_schema(batch, "batch_run")
        _validate_run_folder(batch["run_folder"], batch["batch_run_id"])
        if run["parent_batch"]["run_ref"] != batch["run_folder"] + "/run.json":
            raise ExecutionValidationError("Misplaced parent state")
        validate_children(batch)
        if live and run["outcome"] == "running":
            if batch["outcome"] != "running" or batch["integration"]:
                raise ExecutionValidationError("Parent batch is no longer executing children")
            verify_plan(batch, root)
        for child in batch["children"]:
            if child["child_id"] == parent["child_id"]:
                validate_child(batch, child, run)
                return
        raise ExecutionValidationError("Child not present in parent batch")


def verify_plan(run, root, *, initial=False, correlate=False):
    source = run["source"]
    plan = canonical_path(root, source["path"])
    if not plan.is_file() or (not (initial or correlate) and file_digest(plan) != source["sha256"]):
        raise ExecutionValidationError("Frozen plan changed or missing. Restore the authorized file.")
    if initial or correlate:
        frozen, ledger = load_source(plan, root)
        if any(source.get(k) != frozen.get(k) for k in ("sha256", "task_sha256", "ledger_sha256", "stage_sha256")):
            raise ExecutionValidationError("Task or criteria do not match planning source")
    if run["kind"] != "batch_run":
        return
    try:
        index = read_batch_index(plan)
        assessment = canonical_path(root, index["independence_assessment_path"])
        if (file_digest(assessment) != run["assessment_sha256"]
                or index["batch_safe_max_concurrency"] != run["concurrency"]["independence_safe_cap"]
                or [c["plan_id"] for c in index["children"]] != run["source_order"]):
            raise ExecutionValidationError("Frozen batch order, assessment or safe cap changed")
        if initial:
            validate_batch_index_lint(plan, repo_root=root, max_concurrency=run["concurrency"]["user_cap"])
        if initial or correlate:
            original = {c["criterion_id"]: c for c in ledger["criteria"]}
            seen = set()
            proofs = {c["plan_id"]: c for c in read_mapping(assessment)["children"]}
        paths = set()
        for spec, child in zip(index["children"], run["children"]):
            path = canonical_path(root, spec["plan_path"])
            if path in paths:
                raise ExecutionValidationError("Batch plan path is shared by multiple children")
            paths.add(path)
            if file_digest(path) != child["plan_sha256"]:
                raise ExecutionValidationError("Child plan identity changed")
            if initial or correlate:
                local, errors = parse_criteria_ledger(path.read_text(encoding="utf-8"), str(path))
                if errors:
                    raise ExecutionValidationError(errors[0])
                proof = proofs[child["child_id"]]
                if (not {c["criterion_id"] for c in local["criteria"]} <= set(proof["acceptance_refs"])
                        or not {c["check_id"] for c in local["checks"]} <= set(proof["verification_refs"])):
                    raise ExecutionValidationError("Child projection missing from independence evidence")
                for item in local["criteria"]:
                    key = item["criterion_id"]
                    if key in original:
                        if any(item[k] != original[key][k] for k in item if k != "check_ids"):
                            raise ExecutionValidationError("Child changed original criterion")
                        seen.add(key)
                    else:
                        refs = set(re.findall(r"\[criterion:([^\]]+)\]", item["source"]))
                        if not refs or not refs <= original.keys():
                            raise ExecutionValidationError("Untraceable child criterion")
                        seen.update(refs)
        if (initial or correlate) and seen != original.keys():
            raise ExecutionValidationError("Child plans omit original criteria")
    except (KeyError, TypeError, OSError, ValueError, BatchError) as exc:
        raise ExecutionValidationError(f"Invalid frozen batch: {exc}") from exc
