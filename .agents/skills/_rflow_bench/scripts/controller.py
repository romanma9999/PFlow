#!/usr/bin/env python3
"""Resumable explicit rbench controller; emits actions but never dispatches roles."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from controller_bootstrap import ensure_controller_runtime


if __name__ == "__main__":
    ensure_controller_runtime(
        Path(__file__).resolve().parents[4],
        Path(__file__),
        sys.argv[1:],
    )

SHARED_SCRIPTS = Path(__file__).resolve().parents[2] / "_rflow_shared/scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from rflow_config import concurrency_limit
from rflow_project import CONFIG, PATHS
from execution_runtime import WORKER_MODEL_ALIASES, WORKER_REASONING_EFFORTS

from benchlib import (
    BENCH_ROOT,
    REPO_ROOT,
    RUNS_ROOT,
    BenchError,
    capacity_snapshot,
    compact_utc,
    configuration_digest,
    copy_tree,
    deterministic_matrix,
    digest_value,
    environment_identity,
    expand_search_space,
    file_digest,
    freeze_candidate,
    freeze_suite,
    geometric_mean,
    git,
    init_snapshot,
    load_json,
    median_and_mad,
    path_digest,
    require_schema,
    runtime_preflight,
    safe_join,
    schema_errors,
    successive_halving_order,
    utc_now,
    write_json,
)
from diary import append_event, create_diary, finalize_diary, validate_diary
from validate_suite import validate_suite


LEVELS = ("simple", "hard", "extra-hard")
ROUTE_EXECUTION = {
    "direct": ("direct_executor", "rexec"),
    "single": ("cohesive_plan_orchestrator", "rexecplan"),
    "independent_batch": ("batch_orchestrator", "rexecbatch"),
}
NON_SEMANTIC_PREFIXES = ("prompts/", ".runtime/", ".rbench/")
FORBIDDEN_ASSIGNMENT_KEYS = {"expected_route", "reference", "rubric", "oracle", "grader", "threshold"}
RBENCH_PLANNING_EXECUTION_POLICY = (
    "Planning is inspection-only: do not execute target-repository code or run "
    "project tests, builds, linters, type-checkers, coverage tools, benchmarks, "
    "or application commands. Inspect source and tests statically. Commands are "
    "permitted only for read-only repository inspection, rplan routing/plan-artifact "
    "validation, and assigned reditjson publication. Any task validation command "
    "belongs in the generated handoff or plan for the execution phase; do not "
    "execute it during planning."
)
RBENCH_DIRECT_EXECUTION_POLICY = (
    "Direct execution uses plain rexec: complete the main implementation pass and "
    "then make the implicit auto decision from actual implementation experience. "
    "Run exactly one fresh sequential review/fix cycle only when the decision is run; "
    "run none when it is skip, never reconsider, do not enable terminal --verify, do "
    "not count the non-semantic cycle as a semantic repair, and publish the required "
    "direct_execution mode, decision, reason, selected-count, and completed-count projection."
)
RBENCH_DIRECT_DEADLINE_POLICY = (
    "If work_deadline_at_utc cannot accommodate the main pass and an auto-selected "
    "review/fix cycle, publish blocked or timeout under the existing deadline policy; "
    "never skip a selected cycle to report completion."
)
FINALIZATION_RESERVE_MIN_SECONDS = 30
FINALIZATION_RESERVE_MAX_SECONDS = 180


class OnceAction(argparse.Action):
    """Reject repeated scalar options instead of silently taking the last value."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        if getattr(namespace, self.dest, None) is not None:
            raise argparse.ArgumentError(
                self, f"{option_string} may be specified only once"
            )
        setattr(namespace, self.dest, values)


def state_path(run: Path) -> Path:
    candidate = run if run.name == "run.json" else run / "run.json"
    if not candidate.is_file():
        raise BenchError(f"run state is missing: {candidate}")
    return candidate


def load_state(run: Path) -> tuple[Path, dict[str, Any]]:
    path = state_path(run.resolve())
    state = load_json(path)
    require_schema(state, "controller-state.schema.json", "controller state")
    verify_frozen_snapshots(path.parent, state)
    current_environment = environment_identity(_suite_snapshot(path.parent), path.parent / "repositories")
    if current_environment["identity_sha256"] != state["environment"]["identity_sha256"]:
        raise BenchError("run environment identity changed; completed repetitions cannot be resumed")
    for task in state["tasks"]:
        if task["phase"] == "complete":
            if not task.get("result"):
                raise BenchError(f"completed task lacks a result: {task['task_key']}")
            result_path = safe_join(REPO_ROOT, task["result"])
            validate_result_file(result_path)
            result = load_json(result_path)
            expected, _, _ = _base_result(path.parent, state, task)
            if result["resume_key"] != expected["resume_key"]:
                raise BenchError(f"completed task identity tuple changed: {task['task_key']}")
        elif task.get("result"):
            raise BenchError(f"partial task unexpectedly references a result: {task['task_key']}")
    report_ref = state.get("search", {}).get("report")
    if report_ref:
        validate_report_file(safe_join(REPO_ROOT, report_ref), state)
    if state.get("diary"):
        validate_diary(path.parent, state, terminal=bool(report_ref))
    return path.parent, state


def verify_frozen_snapshots(run_root: Path, state: dict[str, Any]) -> None:
    suite_root = _suite_snapshot(run_root)
    suite_identity = state["suite_identity"]
    if git(suite_root, "rev-parse", "HEAD").stdout.strip() != suite_identity["snapshot_commit"]:
        raise BenchError("frozen suite commit changed")
    if git(suite_root, "rev-parse", "HEAD^{tree}").stdout.strip() != suite_identity["snapshot_tree"]:
        raise BenchError("frozen suite tree changed")
    if git(suite_root, "status", "--porcelain=v1").stdout.strip():
        raise BenchError("frozen suite snapshot is dirty")
    if path_digest(suite_root) != suite_identity["authority_tree_sha256"]:
        raise BenchError("frozen suite authority digest changed")
    for identity in state["candidate_identities"].values():
        candidate_root = _candidate_snapshot(identity)
        if git(candidate_root, "rev-parse", "HEAD").stdout.strip() != identity["snapshot_commit"]:
            raise BenchError("frozen candidate commit changed")
        if git(candidate_root, "rev-parse", "HEAD^{tree}").stdout.strip() != identity["snapshot_tree"]:
            raise BenchError("frozen candidate tree changed")
        if git(candidate_root, "status", "--porcelain=v1").stdout.strip():
            raise BenchError("frozen candidate snapshot is dirty")
        if path_digest(candidate_root) != identity["allowlisted_source_sha256"]:
            raise BenchError("frozen candidate source digest changed")


def save_state(run_root: Path, state: dict[str, Any]) -> None:
    state["updated_at_utc"] = utc_now()
    require_schema(state, "controller-state.schema.json", "controller state")
    write_json(run_root / "run.json", state)


def _relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def _suite_snapshot(run_root: Path) -> Path:
    return run_root / "suite-snapshot"


def _case_map(run_root: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    suite_root = _suite_snapshot(run_root)
    suite = load_json(suite_root / "suite.json")
    result: dict[str, tuple[str, dict[str, Any]]] = {}
    for raw in suite["cases"]:
        case = load_json(suite_root / raw)
        result[case["level"]] = (raw, case)
    return result


def _candidate_snapshot(identity: dict[str, Any]) -> Path:
    return safe_join(REPO_ROOT, identity["snapshot_path"])


def reditjson_runtime_preflight(
    repository: Path,
    runtime: dict[str, Any],
    task_key: str,
) -> dict[str, Any]:
    executable = runtime.get("executable")
    client = repository / ".agents/skills/reditjson/scripts/reditjson_client.py"
    full_run_id = f"rbench-preflight-{hashlib.sha256(task_key.encode('utf-8')).hexdigest()[:24]}"
    base = {
        "kind": "reditjson_runtime_preflight",
        "source": ".agents/skills/reditjson/scripts/reditjson_client.py",
        "python_executable": executable,
        "task_key": task_key,
        "execution_kind": "rbench",
        "run_folder": ".rbench",
        "worktree_namespace": ".rbench",
    }
    if not isinstance(executable, str) or not executable:
        payload = {**base, "ok": False, "reason": "controller runtime preflight did not resolve a Python executable"}
        payload["identity_sha256"] = digest_value(payload)
        return payload
    if not client.is_file():
        payload = {**base, "ok": False, "reason": f"reditjson client is missing: {_relative(client)}"}
        payload["identity_sha256"] = digest_value(payload)
        return payload
    command = [executable, str(client), "preflight", "--repo-root", str(repository),
               "--execution-kind", "rbench", "--full-run-id", full_run_id,
               "--run-folder", ".rbench", "--worktree-namespace", ".rbench",
               "--python-executable", executable]
    try:
        completed = subprocess.run(
            command,
            cwd=repository,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        payload = {**base, "ok": False, "reason": f"reditjson runtime preflight could not run: {exc}"}
        payload["identity_sha256"] = digest_value(payload)
        return payload
    try:
        observed = json.loads(completed.stdout.strip()) if completed.returncode == 0 else {}
    except json.JSONDecodeError:
        observed = {}
    endpoint = repository / ".runtime/tmp/reditjson/workers" / hashlib.sha256(full_run_id.encode("utf-8")).hexdigest()[:16] / "endpoint.json"
    ok = (
        completed.returncode == 0
        and isinstance(observed, dict)
        and observed.get("ok") is True
        and observed.get("kind") == "reditjson_runtime_preflight"
        and not endpoint.exists()
    )
    reason = "ok" if ok else (
        completed.stderr.strip()
        or ("reditjson preflight unexpectedly created a resident endpoint" if endpoint.exists() else "reditjson preflight returned an invalid result")
    )
    payload = {
        **base,
        "ok": ok,
        "reason": reason,
        "worker_result": observed if isinstance(observed, dict) else {},
    }
    payload["identity_sha256"] = digest_value(payload)
    return payload


def prepare_case_repository(
    run_root: Path,
    task_key: str,
    case_path: str,
    case: dict[str, Any],
    candidate: dict[str, Any],
    runtime: dict[str, Any],
) -> tuple[str, str, dict[str, Any]]:
    repository = run_root / "repositories" / task_key
    if repository.exists():
        raise BenchError(f"case repository already exists: {repository}")
    repository.mkdir(parents=True)
    suite_root = _suite_snapshot(run_root)
    copy_tree(safe_join(suite_root, case["seed"]["path"]), repository)
    copy_tree(_candidate_snapshot(candidate), repository)
    # Transfer only the role selections needed by the isolated candidate.
    candidate_models = {role: dict(setting) for role, setting in CONFIG["roles"].items()}
    if CONFIG["planner_effort_override"] is None:
        candidate_models["planner"].pop("effort")
    write_json(repository / "rflow.yml", {"version": 1, "models": candidate_models})
    public = repository / ".rbench"
    public.mkdir(parents=True)
    prompt_source = safe_join(suite_root, case["prompt"]["path"])
    shutil.copy2(prompt_source, public / "prompt.md")
    write_json(
        public / "public-case.json",
        {
            "kind": "rbench_public_case",
            "case_id": case["case_id"],
            "prompt_path": ".rbench/prompt.md",
            "prompt_sha256": case["prompt"]["sha256"],
            "semantic_write_scopes": case["semantic_write_scopes"],
            "required_present": case["required_present"],
            "required_absent": case["required_absent"],
        },
    )
    with (repository / ".gitignore").open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(".runtime/\nprompts/.rflow/\n.rbench/dispatch-*.json\n__pycache__/\n*.py[cod]\n")
    snapshot = {
        "case_manifest": case_path,
        "case_manifest_sha256": file_digest(safe_join(suite_root, case_path)),
        "prompt_sha256": case["prompt"]["sha256"],
        "candidate_sha256": candidate["identity_sha256"],
    }
    write_json(public / "identity.json", snapshot)
    runtime_dir = repository / ".codex"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        runtime_dir / "python-runtime.json",
        {
            "python_executable": runtime.get("executable"),
            "version": runtime.get("version"),
            "identity_sha256": runtime.get("identity_sha256"),
        },
    )
    base = init_snapshot(repository, "Initialize isolated rbench case")
    publication_preflight = reditjson_runtime_preflight(repository, runtime, task_key)
    return _relative(repository), base["commit"], publication_preflight


def _configuration_records(
    run_root: Path,
    configurations: list[dict[str, Any]],
    suite: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    candidates: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()
    for configuration in configurations:
        if configuration["configuration_id"] in seen_ids:
            raise BenchError(f"duplicate configuration_id: {configuration['configuration_id']}")
        seen_ids.add(configuration["configuration_id"])
        errors = schema_errors(configuration, "configuration.schema.json")
        if errors:
            raise BenchError(f"configuration {configuration['configuration_id']} invalid: {'; '.join(errors)}")
        unsupported: list[str] = []
        for role, setting in configuration["roles"].items():
            if role not in suite["role_envelopes"]:
                unsupported.append(f"unsupported role envelope: {role}")
            if setting["model"] not in suite["supported_models"] and setting["model"] not in {r["model"] for r in CONFIG["roles"].values()}:
                unsupported.append(f"unsupported model for {role}: {setting['model']}")
            if setting["effort"] not in suite["supported_efforts"]:
                unsupported.append(f"unsupported effort for {role}: {setting['effort']}")
        candidate_ref = configuration["candidate_ref"]
        if candidate_ref not in candidates:
            candidates[candidate_ref] = freeze_candidate(run_root, candidate_ref, suite)
        candidate = candidates[candidate_ref]
        records.append(
            {
                "configuration_id": configuration["configuration_id"],
                "document": configuration,
                "candidate_identity_sha256": candidate["identity_sha256"],
                "configuration_sha256": configuration_digest(configuration, candidate["identity_sha256"]),
                "preflight_reasons": unsupported,
            }
        )
    return records, candidates


def _new_task(
    run_root: Path,
    state: dict[str, Any],
    configuration_record: dict[str, Any],
    level: str,
    repetition: int,
    *,
    confirmation: bool,
    round_number: int,
) -> dict[str, Any]:
    case_path, case = _case_map(run_root)[level]
    label = "confirm" if confirmation else f"search{round_number}"
    task_key = f"{configuration_record['configuration_id']}--{level}--r{repetition:03d}--{label}"
    candidate_ref = configuration_record["document"]["candidate_ref"]
    candidate = state["candidate_identities"][candidate_ref]
    repository, base_commit, publication_preflight = prepare_case_repository(
        run_root,
        task_key,
        case_path,
        case,
        candidate,
        state["runtime_preflight"],
    )
    direct_simple = level == "simple"
    return {
        "task_key": task_key,
        "configuration_id": configuration_record["configuration_id"],
        "case_path": case_path,
        "case_id": case["case_id"],
        "level": level,
        "repetition": repetition,
        "confirmation": confirmation,
        "round": round_number,
        "repository": repository,
        "base_commit": base_commit,
        "publication_preflight": publication_preflight,
        "phase": "execution_pending" if direct_simple else "planning_pending",
        "selected_route": "direct" if direct_simple else None,
        "active_action": None,
        "planning_evidence": None,
        "execution_evidence": None,
        "result": None,
        "result_sha256": None,
        "rflow_started_ns": None,
        "rflow_ended_ns": None,
        "evidence_recovery_attempts": {"planning": 0, "execution": 0},
        "retry_accounting": {"infrastructure_retries": 0, "semantic_repairs": 0},
        "evidence_receipts": {"planning": [], "execution": []},
        "capacity_observations": [],
        "capacity_wait_started_ns": None,
        "rejected_evidence": [],
        "accepted_candidate": None,
    }


def _build_run(
    mode: str,
    configurations: list[dict[str, Any]],
    levels: list[str],
    repetitions: int | None,
    *,
    baseline_result: Path | None,
    search: dict[str, Any],
) -> Path:
    suite_errors = validate_suite()
    if suite_errors:
        raise BenchError("suite validation failed: " + "; ".join(suite_errors))
    source_short = git(REPO_ROOT, "rev-parse", "--short=10", configurations[0]["candidate_ref"]).stdout.strip()
    run_id = f"{compact_utc()}-{source_short}"
    run_root = RUNS_ROOT / run_id
    run_root.mkdir(parents=True, exist_ok=False)
    diary = create_diary(run_id, mode)
    runtime = runtime_preflight()
    suite_identity = freeze_suite(run_root)
    suite = load_json(_suite_snapshot(run_root) / "suite.json")
    records, candidates_by_ref = _configuration_records(run_root, configurations, suite)
    environment = environment_identity(_suite_snapshot(run_root), run_root / "repositories")
    baseline_digest: str | None = None
    baseline_path: str | None = None
    if baseline_result is not None:
        baseline_document = load_json(baseline_result)
        require_schema(baseline_document, "result.schema.json", "baseline result")
        expected = result_digest(baseline_document)
        if baseline_document["result_sha256"] != expected:
            raise BenchError("baseline result digest mismatch")
        if baseline_document["qualification_status"] != "official" or baseline_document["correctness"]["verdict"] != "PASS":
            raise BenchError("baseline result must be an official correctness PASS")
        baseline_digest = baseline_document["result_sha256"]
        baseline_path = _relative(baseline_result)
    state: dict[str, Any] = {
        "kind": "rbench_controller_state",
        "run_id": run_id,
        "mode": mode,
        "created_at_utc": utc_now(),
        "updated_at_utc": utc_now(),
        "suite_identity": suite_identity,
        "candidate_identities": candidates_by_ref,
        "environment": environment,
        "runtime_preflight": runtime,
        "diary": diary,
        "configurations": records,
        "tasks": [],
        "search": {
            **search,
            "phase": "search" if mode in {"compare", "tune"} else "standard",
            "round": 0,
            "active_configuration_ids": [record["configuration_id"] for record in records],
            "baseline_result": baseline_path,
            "baseline_result_sha256": baseline_digest,
            "report": None,
        },
    }
    repetition_counts = {
        record["configuration_id"]: repetitions if repetitions is not None else record["document"]["repetitions"]
        for record in records
    }
    for repetition in range(1, max(repetition_counts.values()) + 1):
        for level in levels:
            for record in records:
                if repetition <= repetition_counts[record["configuration_id"]]:
                    full_standard_confirmation = (
                        mode in {"single_level", "all"}
                        and repetition_counts[record["configuration_id"]] >= int(search["confirmation_repetitions"])
                    )
                    state["tasks"].append(
                        _new_task(
                            run_root,
                            state,
                            record,
                            level,
                            repetition,
                            confirmation=full_standard_confirmation,
                            round_number=0,
                        )
                    )
    for task in state["tasks"]:
        record = _config(state, task["configuration_id"])
        reasons = list(record["preflight_reasons"])
        runtime_failure = not runtime["ok"]
        if not runtime["ok"]:
            reasons.append(
                "runtime preflight failed before timing: " + runtime["reason"]
            )
        publication_preflight = task.get("publication_preflight", {})
        if publication_preflight.get("ok") is not True:
            runtime_failure = True
            reasons.append(
                "reditjson runtime preflight failed before timing: "
                + str(publication_preflight.get("reason", "unknown failure"))
            )
        if reasons:
            materialize_terminal_result(
                run_root,
                state,
                task,
                "unsupported",
                "runtime_preflight_failed" if runtime_failure else "agent_service_interrupted",
                detail="; ".join(reasons),
            )
    all_preflight_ok = runtime["ok"] and all(
        task.get("publication_preflight", {}).get("ok") is True
        for task in state["tasks"]
    )
    append_event(
        state,
        "preflight-complete",
        observed=(
            f"suite and candidate identities frozen; runtime `{runtime.get('version')}` "
            f"from `{runtime.get('source')}`; runtime identity `{runtime.get('identity_sha256')}`; "
            f"reditjson publication preflight passed for "
            f"`{sum(task.get('publication_preflight', {}).get('ok') is True for task in state['tasks'])}`/`{len(state['tasks'])}` tasks"
        ),
        expected="compatible runtime and immutable identities are established before timing",
        validation="passed" if all_preflight_ok else "runtime unsupported before dispatch",
        artifacts=f"suite identity `{suite_identity['identity_sha256']}`",
        risks="dispatch next action" if all_preflight_ok else "terminalize unsupported tasks without dispatch",
    )
    save_state(run_root, state)
    return run_root


def _config(state: dict[str, Any], configuration_id: str) -> dict[str, Any]:
    for record in state["configurations"]:
        if record["configuration_id"] == configuration_id:
            return record
    raise BenchError(f"unknown configuration: {configuration_id}")


def _active_task(state: dict[str, Any]) -> dict[str, Any] | None:
    for task in state["tasks"]:
        if task["phase"] not in {"complete"}:
            return task
    return None


def action_digest(action: dict[str, Any]) -> str:
    payload = dict(action)
    payload.pop("action_sha256", None)
    return digest_value(payload)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _parse_utc(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise BenchError(f"invalid controller deadline: {value}") from exc
    if parsed.tzinfo is None:
        raise BenchError("controller deadline must include a timezone")
    return parsed.astimezone(timezone.utc)


def _deadline_fields(timeout_seconds: int) -> dict[str, Any]:
    if not isinstance(timeout_seconds, int) or timeout_seconds < 1:
        raise BenchError("action timeout must be a positive integer")
    reserve = min(
        FINALIZATION_RESERVE_MAX_SECONDS,
        max(FINALIZATION_RESERVE_MIN_SECONDS, timeout_seconds // 10),
    )
    reserve = min(reserve, max(0, timeout_seconds - 1))
    dispatched = _now_utc()
    return {
        "dispatched_at_utc": _iso_utc(dispatched),
        "work_deadline_at_utc": _iso_utc(dispatched + timedelta(seconds=timeout_seconds - reserve)),
        "deadline_at_utc": _iso_utc(dispatched + timedelta(seconds=timeout_seconds)),
        "finalization_reserve_seconds": reserve,
    }


def _action_expired(action: dict[str, Any], *, now: datetime | None = None) -> bool:
    return (now or _now_utc()) >= _parse_utc(action["deadline_at_utc"])


def receipt_digest(receipt: dict[str, Any]) -> str:
    payload = dict(receipt)
    payload.pop("receipt_sha256", None)
    return digest_value(payload)


def reditjson_canonical_bytes(value: dict[str, Any]) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    ).encode("utf-8")


def _receipt_path(
    run_root: Path, task: dict[str, Any], phase: str, evidence_sha256: str
) -> Path:
    return run_root / "receipts" / f"{task['task_key']}--{phase}--{evidence_sha256}.json"


def _expected_evidence_path(task: dict[str, Any], action: dict[str, Any]) -> Path:
    repository = safe_join(REPO_ROOT, task["repository"])
    return safe_join(repository, action["evidence_output_path"])


def _validate_receipt(
    run_root: Path,
    state: dict[str, Any],
    task: dict[str, Any],
    action: dict[str, Any],
    *,
    raw: bytes | None = None,
) -> dict[str, Any] | None:
    references = task.get("evidence_receipts", {}).get(action["phase"], [])
    if not references:
        return None
    evidence_path = _expected_evidence_path(task, action)
    observed = raw if raw is not None else evidence_path.read_bytes()
    observed_digest = hashlib.sha256(observed).hexdigest()
    for reference in references:
        path = safe_join(REPO_ROOT, reference)
        receipt = load_json(path)
        require_schema(receipt, "evidence-receipt.schema.json", "evidence receipt")
        if receipt["receipt_sha256"] != receipt_digest(receipt):
            raise BenchError("evidence receipt digest mismatch")
        if (
            receipt["run_id"] != state["run_id"]
            or receipt["task_key"] != task["task_key"]
            or receipt["phase"] != action["phase"]
            or receipt["action_sha256"] != action["action_sha256"]
            or _parse_utc(receipt["received_at_utc"]) >= _parse_utc(action["deadline_at_utc"])
            or receipt["evidence_path"] != _relative(evidence_path)
        ):
            raise BenchError("evidence receipt does not match the active action or deadline")
        if receipt["evidence_sha256"] == observed_digest:
            return receipt
    return None


def record_evidence_receipt(
    run_root: Path,
    state: dict[str, Any],
    task: dict[str, Any],
    action: dict[str, Any],
    evidence_path: Path,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    observed_at = now or _now_utc()
    if observed_at >= _parse_utc(action["deadline_at_utc"]):
        raise BenchError("evidence first observed after the controller deadline")
    expected_path = _expected_evidence_path(task, action)
    if evidence_path.resolve() != expected_path.resolve():
        raise BenchError("evidence receipt target does not match the active action")
    raw = evidence_path.read_bytes()
    try:
        evidence = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BenchError(f"evidence is not a complete JSON publication: {exc}") from exc
    if not isinstance(evidence, dict):
        raise BenchError("evidence is not a complete JSON object")
    if raw != reditjson_canonical_bytes(evidence):
        raise BenchError("evidence is not a canonical reditjson publication")
    errors = schema_errors(evidence, "dispatch-evidence.schema.json")
    if errors:
        raise BenchError("evidence is not receipt-ready: " + "; ".join(errors))
    if any(
        evidence.get(field) != action.get(field)
        for field in ("task_key", "phase", "role", "action_sha256")
    ):
        raise BenchError("evidence is not correlated to the active action")
    existing = _validate_receipt(run_root, state, task, action, raw=raw)
    if existing is not None:
        return existing
    receipt = {
        "kind": "rbench_evidence_receipt",
        "run_id": state["run_id"],
        "task_key": task["task_key"],
        "phase": action["phase"],
        "action_sha256": action["action_sha256"],
        "evidence_path": _relative(evidence_path),
        "evidence_sha256": hashlib.sha256(raw).hexdigest(),
        "size_bytes": len(raw),
        "received_at_utc": _iso_utc(observed_at),
        "received_wall_time_ns": time.time_ns(),
        "received_monotonic_ns": time.perf_counter_ns(),
        "deadline_at_utc": action["deadline_at_utc"],
        "receipt_sha256": "0" * 64,
    }
    receipt["receipt_sha256"] = receipt_digest(receipt)
    require_schema(receipt, "evidence-receipt.schema.json", "evidence receipt")
    path = _receipt_path(
        run_root, task, action["phase"], receipt["evidence_sha256"]
    )
    write_json(path, receipt)
    task.setdefault("evidence_receipts", {}).setdefault(action["phase"], []).append(
        _relative(path)
    )
    append_event(
        state,
        "evidence-received",
        task=task,
        action=action,
        observed="controller observed one complete correlated handback before deadline",
        expected="later ingestion accepts only the immutable received digest",
        validation="receipt schema, action correlation, and deadline passed",
        artifacts=f"receipt `{_relative(path)}` SHA-256 `{receipt['receipt_sha256']}`; evidence SHA-256 `{receipt['evidence_sha256']}`",
        risks="ingest the exact received bytes; replacement is invalid",
    )
    save_state(run_root, state)
    return receipt


def watch_evidence(
    run_root: Path,
    state: dict[str, Any],
    *,
    poll_interval_ms: int = 100,
) -> dict[str, Any]:
    task = _active_task(state)
    if task is None or not task.get("active_action"):
        raise BenchError("no active role action is available for receipt monitoring")
    action = load_json(safe_join(REPO_ROOT, task["active_action"]))
    evidence_path = _expected_evidence_path(task, action)
    last_issue = "evidence has not been published"
    while not _action_expired(action):
        if evidence_path.is_file():
            try:
                return record_evidence_receipt(
                    run_root, state, task, action, evidence_path
                )
            except (BenchError, OSError) as exc:
                last_issue = str(exc)
        time.sleep(max(10, poll_interval_ms) / 1000)
    transition = _timeout_active_action(run_root, state, task, action)
    raise BenchError(
        f"deadline expired before a valid evidence receipt ({last_issue}); "
        f"result={transition['result_sha256']}"
    )


def watch_and_ingest_evidence(
    run_root: Path,
    state: dict[str, Any],
    *,
    poll_interval_ms: int = 100,
) -> dict[str, Any]:
    active = _active_task(state)
    if active is None or not active.get("active_action"):
        raise BenchError("no active role action is available for receipt monitoring")
    task_key = active["task_key"]
    phase = load_json(safe_join(REPO_ROOT, active["active_action"]))["phase"]
    receipt = watch_evidence(run_root, state, poll_interval_ms=poll_interval_ms)
    evidence_path = safe_join(REPO_ROOT, receipt["evidence_path"])
    received_bytes = evidence_path.read_bytes()
    if (
        hashlib.sha256(received_bytes).hexdigest() != receipt["evidence_sha256"]
        or len(received_bytes) != receipt["size_bytes"]
    ):
        raise BenchError("evidence changed after the trusted receipt and before ingestion")
    fresh_run_root = run_root.resolve()
    fresh_state = load_json(fresh_run_root / "run.json")
    require_schema(fresh_state, "controller-state.schema.json", "controller state")
    if fresh_state.get("run_id") != state.get("run_id"):
        raise BenchError("controller state changed while evidence was being watched")
    task = next(item for item in fresh_state["tasks"] if item["task_key"] == task_key)
    if not task.get("active_action"):
        raise BenchError("controller state advanced before watched evidence could be ingested")
    fresh_action = load_json(safe_join(REPO_ROOT, task["active_action"]))
    if fresh_action.get("action_sha256") != receipt.get("action_sha256"):
        raise BenchError("controller action changed while evidence was being watched")
    expected_receipt = _relative(
        _receipt_path(fresh_run_root, task, phase, receipt["evidence_sha256"])
    )
    if expected_receipt not in task.get("evidence_receipts", {}).get(phase, []):
        raise BenchError("trusted evidence receipt was not durably recorded in controller state")
    attempts_before = int(task.get("evidence_recovery_attempts", {}).get(phase, 0))
    error: str | None = None
    try:
        ingest(
            fresh_run_root,
            fresh_state,
            evidence_path,
            expected_evidence_sha256=receipt["evidence_sha256"],
        )
    except BenchError as exc:
        error = str(exc)
        attempts_after = int(task.get("evidence_recovery_attempts", {}).get(phase, 0))
        if task["phase"] == "complete":
            outcome = "terminal"
        elif attempts_after > attempts_before:
            outcome = "recovery_required"
        else:
            raise
    else:
        outcome = "terminal" if task["phase"] == "complete" else "ingested"
    return {
        "kind": "rbench_watch_ingest_result",
        "run_id": fresh_state["run_id"],
        "task_key": task_key,
        "phase": phase,
        "receipt_path": expected_receipt,
        "receipt_sha256": receipt["receipt_sha256"],
        "evidence_path": receipt["evidence_path"],
        "evidence_sha256": receipt["evidence_sha256"],
        "ingestion_outcome": outcome,
        "resulting_task_phase": task["phase"],
        "reason": error,
    }


def _assert_assignment_isolation(action: dict[str, Any]) -> None:
    serialized = json.dumps(action, sort_keys=True).lower()
    for key in FORBIDDEN_ASSIGNMENT_KEYS:
        if f'"{key}"' in serialized:
            raise BenchError(f"role assignment leaks controller authority key: {key}")
    if "_rflow_bench" in serialized or "/reference" in serialized or "\\reference" in serialized:
        raise BenchError("role assignment leaks controller authority path")
    if (
        action.get("phase") == "planning"
        and RBENCH_PLANNING_EXECUTION_POLICY not in action.get("constraints", [])
    ):
        raise BenchError("planning assignment lacks the no-project-execution policy")
    if action.get("phase") == "execution" and action.get("role") == "direct_executor":
        constraints = action.get("constraints", [])
        if (
            RBENCH_DIRECT_EXECUTION_POLICY not in constraints
            or RBENCH_DIRECT_DEADLINE_POLICY not in constraints
        ):
            raise BenchError("direct execution assignment lacks required cycle/deadline policy")
    if action.get("phase") == "execution":
        worker_model = action.get("worker_model")
        worker_effort = action.get("worker_effort")
        if worker_model not in WORKER_MODEL_ALIASES:
            raise BenchError("execution assignment has an unsupported worker model")
        if worker_effort not in WORKER_REASONING_EFFORTS:
            raise BenchError("execution assignment has an unsupported worker effort")
        if action.get("role") == "direct_executor" and (
            action.get("model") != WORKER_MODEL_ALIASES[worker_model]
            or action.get("effort") != worker_effort
        ):
            raise BenchError(
                "direct execution assignment runtime differs from its worker settings"
            )


def _validate_planning_outputs(
    repository: Path,
    route: str,
    artifact_paths: list[str],
    recommendation: dict[str, Any],
) -> None:
    artifacts = [safe_join(repository, raw) for raw in artifact_paths]
    if route == "direct":
        handoffs = [path for path in artifacts if path.suffix == ".json"]
        if len(handoffs) != 1 or len(artifacts) != 1:
            raise BenchError("direct route must emit exactly one JSON handoff")
        command = [
            sys.executable,
            str(repository / ".agents/skills/rplan/scripts/validate_direct_handoff.py"),
            str(handoffs[0]),
            "--repo-root",
            str(repository),
        ]
        expected_execution = f"rexec {artifact_paths[0]}"
    elif route == "single":
        plans = [path for path in artifacts if path.suffix == ".md"]
        if len(plans) != 1 or len(artifacts) != 1:
            raise BenchError("single route must emit exactly one cohesive Markdown plan")
        command = [
            sys.executable,
            str(repository / ".agents/skills/rplan/scripts/validate_plan_shape.py"),
            str(plans[0]),
            "--check-lifecycle-proof",
            "--emit-assignment-projection",
        ]
        expected_execution = f"rexecplan {artifact_paths[0]}"
    else:
        assessments = [path for path in artifacts if path.name == "independence-assessment.yml"]
        indexes = [path for path in artifacts if path.name == "batch-index.md"]
        if len(assessments) != 1 or len(indexes) != 1 or len(artifacts) != 2:
            raise BenchError("independent_batch must emit one batch index and one independence assessment")
        recommendation_parts = shlex.split(recommendation["execution"])
        if (
            len(recommendation_parts) != 4
            or recommendation_parts[:2] != ["rexecbatch", "--max-concurrency"]
            or not recommendation_parts[2].isdigit()
            or not 1 <= int(recommendation_parts[2]) <= CONFIG["execution"]["max_concurrency"]
            or recommendation_parts[3] != indexes[0].relative_to(repository).as_posix()
        ):
            raise BenchError("batch routing recommendation must bind the emitted index within project limits")
        command = [
            sys.executable,
            str(repository / ".agents/skills/rexecbatch/scripts/validate_batch_shape.py"),
            indexes[0].relative_to(repository).as_posix(),
            "--lint",
            "--max-concurrency",
            recommendation_parts[2],
            "--repo-root",
            str(repository),
        ]
        expected_execution = recommendation["execution"]
    if recommendation["execution"] != expected_execution:
        raise BenchError("routing recommendation does not bind the exact executable artifact")
    expected_assurance = (
        "direct development evidence" if route == "direct" else "judge-backed acceptance"
    )
    expected_decomposition = "independent_batch" if route == "independent_batch" else "none"
    if recommendation["assurance_level"] != expected_assurance:
        raise BenchError("routing recommendation assurance does not match selected route")
    if recommendation["decomposition"] != expected_decomposition:
        raise BenchError("routing recommendation decomposition does not match selected route")
    completed = subprocess.run(command, cwd=repository, capture_output=True, text=True)
    if completed.returncode != 0:
        raise BenchError(
            f"planning artifact validation failed for {route}: "
            f"{completed.stdout.strip()} {completed.stderr.strip()}"
        )


def _action_capacity(
    state: dict[str, Any],
    task: dict[str, Any],
    requested: int,
) -> dict[str, Any]:
    snapshot = capacity_snapshot(requested)
    now_ns = time.perf_counter_ns()
    if snapshot["planned"] == 0:
        if task.get("capacity_wait_started_ns") is None:
            task["capacity_wait_started_ns"] = now_ns
        wait_ms = max(0, now_ns - int(task["capacity_wait_started_ns"])) / 1_000_000
    else:
        started = task.get("capacity_wait_started_ns")
        wait_ms = max(0, now_ns - int(started)) / 1_000_000 if started is not None else 0.0
        task["capacity_wait_started_ns"] = None
    observation = {
        **snapshot,
        "observed_at_utc": utc_now(),
        "slot_wait_ms": wait_ms,
        "capacity_affected_wall_time": bool(task.get("rflow_started_ns") is not None and (wait_ms > 0 or snapshot["degraded"])),
        "capacity_affected_eligibility": False,
    }
    task.setdefault("capacity_observations", []).append(observation)
    return observation


def _publication_owner_id(state: dict[str, Any], task: dict[str, Any], phase: str) -> str:
    digest = hashlib.sha256(
        f"{state['run_id']}:{task['task_key']}:{phase}".encode("utf-8")
    ).hexdigest()[:24]
    return f"rbench-{digest}"


def _grade_action(run_root: Path, state: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
    argv = [
        str(Path(state["runtime_preflight"]["executable"]).absolute()),
        str(Path(__file__).resolve()),
        "grade",
        str(run_root.resolve()),
        "--task-key",
        task["task_key"],
    ]
    command = subprocess.list2cmdline(argv) if os.name == "nt" else shlex.join(argv)
    return {
        "kind": "rbench_controller_action",
        "task_key": task["task_key"],
        "action": "grade",
        "command": command,
        "command_argv": argv,
    }


def next_action(run_root: Path, state: dict[str, Any]) -> dict[str, Any]:
    task = _active_task(state)
    if task is None:
        return {
            "kind": "rbench_terminal",
            "run_id": state["run_id"],
            "report": state["search"].get("report"),
            "diary": validate_diary(
                run_root,
                state,
                terminal=bool(state["search"].get("report")),
            ),
        }
    if task["active_action"]:
        action = load_json(safe_join(REPO_ROOT, task["active_action"]))
        if _action_expired(action):
            if _validate_receipt(run_root, state, task, action) is None:
                return _timeout_active_action(run_root, state, task, action)
        return action
    if task["phase"] in {"planning_pending", "execution_pending"} and task.get(
        "rflow_started_ns"
    ) is None:
        if state.get("runtime_preflight", {}).get("ok") is not True:
            raise BenchError("controller runtime preflight did not pass before timed dispatch")
        if (
            "publication_preflight" in task
            and task.get("publication_preflight", {}).get("ok") is not True
        ):
            raise BenchError("reditjson runtime preflight did not pass before timed dispatch")
    configuration = _config(state, task["configuration_id"])["document"]
    repository = safe_join(REPO_ROOT, task["repository"])
    planning = None
    requested_concurrency = 1
    if task["phase"] == "execution_pending":
        direct_simple = task["level"] == "simple"
        if direct_simple and (
            task["selected_route"] != "direct"
            or task["planning_evidence"] is not None
        ):
            raise BenchError("simple mode must dispatch direct execution without planning evidence")
        if not direct_simple:
            planning = load_json(safe_join(REPO_ROOT, task["planning_evidence"]))
            if task["selected_route"] == "independent_batch":
                command = shlex.split(planning["routing_recommendation"]["execution"])
                requested_concurrency = concurrency_limit(configuration["max_concurrency"], int(command[2]))
    capacity = _action_capacity(state, task, requested_concurrency)
    if capacity["planned"] == 0:
        append_event(
            state,
            "capacity-wait",
            task=task,
            observed="no fresh agent slot is currently available",
            expected="dispatch begins only when at least one declared slot is available",
            root_cause="spawn_capacity_blocked",
            decision="wait without starting the controller action deadline",
            validation="capacity snapshot persisted",
            timing="slot wait remains outside measured rflow time",
            artifacts=f"capacity observation `{digest_value(capacity)}`",
            risks="retry next-action after platform capacity changes",
        )
        save_state(run_root, state)
        return {
            "kind": "rbench_controller_action",
            "task_key": task["task_key"],
            "action": "capacity_wait",
            "lifecycle_reason": "spawn_capacity_blocked",
            "capacity": capacity,
        }
    if task["phase"] == "planning_pending":
        role = "planner_controller"
        timeout_seconds = min(configuration["timeout_seconds"], load_json(_suite_snapshot(run_root) / task["case_path"])["timeout_seconds"])
        action = {
            "kind": "rbench_role_dispatch",
            "task_key": task["task_key"],
            "phase": "planning",
            "role": role,
            "skill": "rplan",
            "model": configuration["roles"][role]["model"],
            "effort": configuration["roles"][role]["effort"],
            "repository": task["repository"],
            "finalized_prompt_path": ".rbench/prompt.md",
            "finalized_prompt_sha256": file_digest(repository / ".rbench/prompt.md"),
            "timeout_seconds": timeout_seconds,
            "evidence_output_path": ".rbench/dispatch-evidence-planning.json",
            "evidence_contract_version": 5,
            "constraints": [
                "Start with the exact stored finalized prompt.",
                "Use normal rplan routing with direct repository evidence.",
                "Retain and publish the validated rplan routing recommendation without reconstruction.",
                RBENCH_PLANNING_EXECUTION_POLICY,
                "Publish schema-valid rbench_dispatch_evidence only through the assigned reditjson owner; never write the protected handback directly.",
                "Stop task work by work_deadline_at_utc and reserve the remaining time for evidence persistence and cleanup.",
                "Do not read outside the assigned repository.",
            ],
        }
        task["rflow_started_ns"] = time.perf_counter_ns()
        task["phase"] = "planning_dispatched"
    elif task["phase"] == "execution_pending":
        role, skill = ROUTE_EXECUTION[task["selected_route"]]
        worker_setting = configuration["roles"][
            "direct_executor" if direct_simple else "implementation_worker"
        ]
        timeout_seconds = min(configuration["timeout_seconds"], load_json(_suite_snapshot(run_root) / task["case_path"])["timeout_seconds"])
        execution_constraints = [
            (
                "Execute the exact stored finalized prompt directly with plain rexec; "
                "do not invoke rplan or create a planning handoff."
                if direct_simple
                else "Execute only the validated rplan handoff or plan artifact."
            ),
            "Preserve the role's existing acceptance authority boundary.",
            "Publish schema-valid rbench_dispatch_evidence, including exact candidate identity, only through the assigned reditjson owner.",
            "Stop implementation and judging by work_deadline_at_utc and reserve the remaining time for owner finalization, evidence persistence, and cleanup.",
            "Do not read outside the assigned repository.",
        ]
        if task["selected_route"] == "direct":
            execution_constraints.extend(
                [RBENCH_DIRECT_EXECUTION_POLICY, RBENCH_DIRECT_DEADLINE_POLICY]
            )
        action = {
            "kind": "rbench_role_dispatch",
            "task_key": task["task_key"],
            "phase": "execution",
            "role": role,
            "skill": skill,
            "model": configuration["roles"][role]["model"],
            "effort": configuration["roles"][role]["effort"],
            "worker_model": _worker_model_alias(worker_setting["model"]),
            "worker_effort": worker_setting["effort"],
            "repository": task["repository"],
            "input_artifacts": (
                [".rbench/prompt.md"] if direct_simple else planning["artifact_paths"]
            ),
            "timeout_seconds": timeout_seconds,
            "max_concurrency": configuration["max_concurrency"],
            "candidate_base_commit": task["base_commit"],
            "evidence_output_path": ".rbench/dispatch-evidence-execution.json",
            "evidence_contract_version": 5,
            "constraints": execution_constraints,
        }
        if direct_simple:
            action["finalized_prompt_path"] = ".rbench/prompt.md"
            action["finalized_prompt_sha256"] = file_digest(
                repository / ".rbench/prompt.md"
            )
        if task["rflow_started_ns"] is None:
            task["rflow_started_ns"] = time.perf_counter_ns()
        task["phase"] = "execution_dispatched"
    elif task["phase"] == "grading_pending":
        return _grade_action(run_root, state, task)
    else:
        raise BenchError(f"task has unsupported phase: {task['phase']}")
    action.update(_deadline_fields(timeout_seconds))
    action["requested_max_concurrency"] = requested_concurrency
    action["max_concurrency"] = capacity["planned"]
    action["capacity"] = capacity
    action["retry_budgets"] = {
        "infrastructure": int(configuration["execution_parameters"]["infrastructure_retry_limit"]),
        "semantic_repair": int(configuration["execution_parameters"]["semantic_repair_limit"]),
    }
    action["publication_owner_id"] = _publication_owner_id(
        state, task, action["phase"]
    )
    action["reditjson_publication"] = {
        "execution_kind": "rbench",
        "full_run_id": action["publication_owner_id"],
        "run_folder": ".rbench",
        "worktree_namespace": ".rbench",
        "runtime_configuration": ".codex/python-runtime.json",
        "client_path": ".agents/skills/reditjson/scripts/reditjson_client.py",
        "worker_path": ".agents/skills/reditjson/scripts/reditjson_worker.py",
        "assignment_path": f".rbench/dispatch-assignment-{action['phase']}.json",
        "target": action["evidence_output_path"],
    }
    action["action_sha256"] = action_digest(action)
    _assert_assignment_isolation(action)
    path = run_root / "actions" / f"{task['task_key']}--{action['phase']}.json"
    write_json(path, action)
    write_json(
        repository / action["reditjson_publication"]["assignment_path"],
        action,
    )
    task["active_action"] = _relative(path)
    append_event(
        state,
        "role-dispatched",
        task=task,
        action=action,
        observed="controller emitted one digest-bound role assignment and public reditjson publication scope",
        expected="dispatcher starts the trusted receipt watcher before sending the exact assignment",
        validation="assignment isolation and digest checks passed",
        timing="primary timing started immediately before planning dispatch" if action["phase"] == "planning" else "primary timing continues",
        artifacts=f"action `{_relative(path)}` SHA-256 `{action['action_sha256']}`",
        risks="receipt watcher must observe the atomic handback before deadline",
    )
    save_state(run_root, state)
    return action


def _timeout_active_action(
    run_root: Path,
    state: dict[str, Any],
    task: dict[str, Any],
    action: dict[str, Any],
) -> dict[str, Any]:
    task["rflow_ended_ns"] = time.perf_counter_ns()
    task["active_action"] = None
    path = materialize_terminal_result(run_root, state, task, "provisional", "deadline_expired")
    result = load_json(path)
    append_event(
        state,
        "deadline-expired",
        task=task,
        action=action,
        observed="no trusted valid evidence receipt existed at the controller deadline",
        expected="a complete reditjson publication is received before the deadline",
        root_cause="deadline_expired",
        decision="terminalize the action without accepting late authority",
        validation="timeout result persisted",
        timing=f"end-to-end `{result['timing']['end_to_end_ms']}` ms; timeout count 1",
        artifacts=f"result `{_relative(path)}` SHA-256 `{result['result_sha256']}`",
        risks="late or replaced evidence remains invalid",
    )
    save_state(run_root, state)
    return {
        "kind": "rbench_controller_transition",
        "task_key": task["task_key"],
        "phase": action["phase"],
        "outcome": "timeout",
        "deadline_at_utc": action["deadline_at_utc"],
        "result": _relative(path),
        "result_sha256": result["result_sha256"],
    }


def _active_or_correlated_task(state: dict[str, Any], evidence: dict[str, Any] | None) -> dict[str, Any]:
    task_key = evidence.get("task_key") if isinstance(evidence, dict) else None
    if isinstance(task_key, str):
        task = next((item for item in state["tasks"] if item["task_key"] == task_key), None)
        if task is not None:
            return task
    active = [item for item in state["tasks"] if item.get("active_action")]
    if len(active) == 1:
        return active[0]
    if isinstance(task_key, str):
        raise BenchError(f"evidence references unknown task: {task_key}")
    raise BenchError("malformed evidence cannot be correlated to exactly one active task")


def _record_rejected_evidence(
    run_root: Path,
    task: dict[str, Any],
    evidence_path: Path,
    raw: bytes,
    reason: str,
) -> str:
    digest = hashlib.sha256(raw).hexdigest()
    phase = "unknown"
    if task.get("active_action"):
        action = load_json(safe_join(REPO_ROOT, task["active_action"]))
        phase = action["phase"]
    path = run_root / "evidence" / "rejected" / f"{task['task_key']}--{phase}--{digest}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)
    task.setdefault("rejected_evidence", []).append(
        {"path": _relative(path), "sha256": digest, "reason": reason}
    )
    return phase


def _store_immutable_bytes(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise BenchError(f"immutable controller artifact collision: {path}")
        return
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _recover_or_terminalize_evidence_error(
    run_root: Path,
    state: dict[str, Any],
    task: dict[str, Any],
    evidence_path: Path,
    raw: bytes,
    reason: str,
) -> None:
    if not task.get("active_action"):
        raise BenchError(reason)
    phase = _record_rejected_evidence(run_root, task, evidence_path, raw, reason)
    attempts = task.setdefault("evidence_recovery_attempts", {"planning": 0, "execution": 0})
    attempts[phase] = int(attempts.get(phase, 0)) + 1
    accounting = task.setdefault(
        "retry_accounting", {"infrastructure_retries": 0, "semantic_repairs": 0}
    )
    accounting["infrastructure_retries"] = int(
        accounting.get("infrastructure_retries", 0)
    ) + 1
    retry_limit = int(_config(state, task["configuration_id"])["document"]["execution_parameters"]["infrastructure_retry_limit"])
    action = load_json(safe_join(REPO_ROOT, task["active_action"]))
    append_event(
        state,
        "evidence-recovery",
        task=task,
        action=action,
        observed=f"protected handback was rejected: {reason}",
        expected="one schema-valid, correlated, reditjson-published handback",
        root_cause="completed_without_result",
        decision="permit only the configured bounded mechanical recovery",
        validation=f"recovery attempt `{attempts[phase]}` of `{retry_limit}` persisted",
        timing=f"infrastructure retries `{accounting['infrastructure_retries']}`; semantic repairs `{accounting.get('semantic_repairs', 0)}`",
        artifacts=f"rejected evidence digest `{hashlib.sha256(raw).hexdigest()}`",
        risks="correct the same action without rerunning task work" if attempts[phase] <= retry_limit else "terminal invalid result",
    )
    if attempts[phase] <= retry_limit:
        save_state(run_root, state)
        raise BenchError(f"{reason}; evidence recovery {attempts[phase]}/{retry_limit} remains available")
    task["rflow_ended_ns"] = time.perf_counter_ns()
    task["active_action"] = None
    materialize_terminal_result(run_root, state, task, "invalid", "completed_without_result")
    save_state(run_root, state)
    raise BenchError(f"{reason}; bounded evidence recovery exhausted")


def _repository_id(repository: Path) -> str:
    common = git(repository, "rev-parse", "--git-common-dir").stdout.strip()
    path = Path(common)
    if not path.is_absolute():
        path = repository / path
    return path.resolve().as_posix()


def _validate_candidate_identity(repository: Path, base_commit: str, candidate: dict[str, Any]) -> None:
    if candidate.get("repository_id") != _repository_id(repository):
        raise BenchError("accepted candidate repository identity mismatch")
    observed_base = git(repository, "rev-parse", f"{base_commit}^{{commit}}").stdout.strip()
    commit = git(repository, "rev-parse", f"{candidate.get('candidate_commit')}^{{commit}}").stdout.strip()
    tree = git(repository, "rev-parse", f"{commit}^{{tree}}").stdout.strip()
    parents = git(repository, "show", "-s", "--format=%P", commit).stdout.split()
    if not parents:
        raise BenchError("accepted candidate commit has no parent")
    if candidate.get("base_commit") != observed_base:
        raise BenchError("accepted candidate base mismatch")
    if candidate.get("parent_commit") != parents[0] or candidate.get("candidate_commit") != commit or candidate.get("candidate_tree") != tree:
        raise BenchError("accepted candidate identity does not match Git facts")
    ancestry = git(repository, "merge-base", "--is-ancestor", observed_base, commit, check=False)
    if ancestry.returncode != 0:
        raise BenchError("accepted candidate is not a descendant of the frozen case base")


def _materialize_accepted_candidate(repository: Path, base_commit: str, candidate: dict[str, Any]) -> None:
    _validate_candidate_identity(repository, base_commit, candidate)
    git(repository, "reset", "--hard", candidate["candidate_commit"])
    if git(repository, "rev-parse", "HEAD").stdout.strip() != candidate["candidate_commit"]:
        raise BenchError("accepted candidate commit was not materialized")
    if git(repository, "rev-parse", "HEAD^{tree}").stdout.strip() != candidate["candidate_tree"]:
        raise BenchError("accepted candidate tree was not materialized")
    if git(repository, "diff", "--quiet", candidate["candidate_commit"], "--", check=False).returncode != 0:
        raise BenchError("materialized candidate has tracked changes")


def ingest(
    run_root: Path,
    state: dict[str, Any],
    evidence_path: Path,
    *,
    expected_evidence_sha256: str | None = None,
) -> None:
    try:
        raw = evidence_path.read_bytes()
    except OSError as exc:
        raise BenchError(f"cannot read dispatch evidence: {exc}") from exc
    if (
        expected_evidence_sha256 is not None
        and hashlib.sha256(raw).hexdigest() != expected_evidence_sha256
    ):
        raise BenchError("evidence changed after the trusted receipt and before ingestion")
    evidence: dict[str, Any] | None
    try:
        decoded = json.loads(raw.decode("utf-8"))
        evidence = decoded if isinstance(decoded, dict) else None
    except (UnicodeDecodeError, json.JSONDecodeError):
        evidence = None
    task = _active_or_correlated_task(state, evidence)
    if not task.get("active_action"):
        raise BenchError("late or duplicate evidence rejected: task has no active action")
    action = load_json(safe_join(REPO_ROOT, task["active_action"]))
    receipt = _validate_receipt(run_root, state, task, action, raw=raw)
    if _action_expired(action) and receipt is None:
        _record_rejected_evidence(run_root, task, evidence_path, raw, "late_evidence")
        transition = _timeout_active_action(run_root, state, task, action)
        raise BenchError(f"late evidence rejected after controller deadline; result={transition['result_sha256']}")
    if evidence is None:
        _recover_or_terminalize_evidence_error(run_root, state, task, evidence_path, raw, "dispatch evidence is not a JSON object")
        return
    evidence_errors = schema_errors(evidence, "dispatch-evidence.schema.json")
    if evidence_errors:
        _recover_or_terminalize_evidence_error(
            run_root,
            state,
            task,
            evidence_path,
            raw,
            "dispatch evidence schema failed: " + "; ".join(evidence_errors),
        )
        return
    if evidence["action_sha256"] != action["action_sha256"]:
        _recover_or_terminalize_evidence_error(run_root, state, task, evidence_path, raw, "evidence/action digest mismatch")
        return
    if evidence["phase"] != action["phase"] or evidence["role"] != action["role"]:
        _recover_or_terminalize_evidence_error(run_root, state, task, evidence_path, raw, "evidence phase or role does not match active action")
        return
    telemetry = evidence["telemetry"]
    planned = telemetry["planned_concurrency"]
    requested = telemetry["requested_concurrency"]
    achieved = telemetry["achieved_concurrency"]
    available = telemetry["available_slots"]
    semantic_issue: str | None = None
    if planned is not None and achieved is not None and achieved > planned:
        semantic_issue = "achieved concurrency exceeds planned concurrency"
    elif planned is not None and available is not None and planned > available:
        semantic_issue = "planned concurrency exceeds observed available slots"
    elif planned is not None and requested is not None and telemetry["capacity_degraded"] != (planned < requested):
        semantic_issue = "capacity degradation flag contradicts telemetry"
    elif telemetry["capacity_affected_eligibility"] is True:
        semantic_issue = "capacity cannot change semantic eligibility"
    elif telemetry["retries"] != telemetry["infrastructure_retries"] + telemetry["semantic_repairs"]:
        semantic_issue = "total retries do not equal infrastructure plus semantic retries"
    lifecycle_events = evidence["lifecycle_events"]
    infrastructure_events = sum(item["event_type"] == "infrastructure_retry" for item in lifecycle_events)
    semantic_events = sum(item["event_type"] == "semantic_repair" for item in lifecycle_events)
    if semantic_issue is None and infrastructure_events != telemetry["infrastructure_retries"]:
        semantic_issue = "infrastructure retry events contradict telemetry"
    elif semantic_issue is None and semantic_events != telemetry["semantic_repairs"]:
        semantic_issue = "semantic repair events contradict telemetry"
    elif semantic_issue is None and telemetry["slot_wait_ms"] and not any(
        item["event_type"] == "capacity_wait" for item in lifecycle_events
    ):
        semantic_issue = "slot wait telemetry lacks a capacity-wait lifecycle event"
    elif semantic_issue is None and any(
        item["event_type"] == "semantic_repair"
        and item["reason_code"] != "semantic_judge_failure"
        for item in lifecycle_events
    ):
        semantic_issue = "semantic repair lifecycle event has the wrong reason code"
    elif semantic_issue is None and any(
        item["event_type"] == "capacity_wait"
        and item["reason_code"] != "spawn_capacity_blocked"
        for item in lifecycle_events
    ):
        semantic_issue = "capacity-wait lifecycle event has the wrong reason code"
    if semantic_issue is not None:
        _recover_or_terminalize_evidence_error(
            run_root, state, task, evidence_path, raw, semantic_issue
        )
        return
    if receipt is None:
        receipt = record_evidence_receipt(
            run_root, state, task, action, evidence_path
        )
    accounting = task.setdefault(
        "retry_accounting", {"infrastructure_retries": 0, "semantic_repairs": 0}
    )
    reported_infrastructure = int(evidence["telemetry"]["infrastructure_retries"])
    reported_semantic = int(evidence["telemetry"]["semantic_repairs"])
    budgets = action["retry_budgets"]
    if reported_infrastructure > budgets["infrastructure"]:
        _recover_or_terminalize_evidence_error(
            run_root, state, task, evidence_path, raw,
            "reported infrastructure retries exceed the assigned budget",
        )
        return
    if reported_semantic > budgets["semantic_repair"]:
        _recover_or_terminalize_evidence_error(
            run_root, state, task, evidence_path, raw,
            "reported semantic repairs exceed the assigned budget",
        )
        return
    if evidence["status"] == "completed" and evidence["phase"] == "planning":
        if not evidence["artifact_paths"]:
            _recover_or_terminalize_evidence_error(run_root, state, task, evidence_path, raw, "completed planning evidence must name its handoff or plan artifact")
            return
        repository = safe_join(REPO_ROOT, task["repository"])
        try:
            for artifact in evidence["artifact_paths"]:
                path = safe_join(repository, artifact)
                if not path.is_file():
                    raise BenchError(f"planning artifact is missing: {artifact}")
            _validate_planning_outputs(
                repository,
                evidence["selected_route"],
                evidence["artifact_paths"],
                evidence["routing_recommendation"],
            )
        except BenchError as exc:
            _recover_or_terminalize_evidence_error(run_root, state, task, evidence_path, raw, str(exc))
            return
    if evidence["status"] == "completed" and evidence["phase"] == "execution":
        repository = safe_join(REPO_ROOT, task["repository"])
        try:
            _materialize_accepted_candidate(repository, task["base_commit"], evidence["candidate_identity"])
        except (BenchError, subprocess.CalledProcessError) as exc:
            _recover_or_terminalize_evidence_error(run_root, state, task, evidence_path, raw, f"accepted candidate materialization failed: {exc}")
            return
    accounting["infrastructure_retries"] = int(accounting.get("infrastructure_retries", 0)) + reported_infrastructure
    accounting["semantic_repairs"] = int(accounting.get("semantic_repairs", 0)) + reported_semantic
    immutable = run_root / "evidence" / f"{task['task_key']}--{evidence['phase']}--{file_digest(evidence_path)}.json"
    _store_immutable_bytes(immutable, raw)
    for lifecycle_event in lifecycle_events:
        append_event(
            state,
            lifecycle_event["event_type"],
            task=task,
            action=action,
            observed=lifecycle_event["summary"],
            expected="role lifecycle events are explicitly correlated to counters and direct evidence",
            root_cause=lifecycle_event["reason_code"],
            decision="preserve the event separately from other retry authority",
            validation="event schema, counter correlation, and action binding passed",
            timing=(
                f"infrastructure retries `{reported_infrastructure}`; "
                f"semantic repairs `{reported_semantic}`; slot wait `{telemetry['slot_wait_ms']}` ms"
            ),
            artifacts="; ".join(lifecycle_event["evidence_refs"]),
            risks="continue only within the assigned independent retry budgets",
        )
    task["active_action"] = None
    if evidence["status"] in {"unsupported", "timeout", "failed", "blocked"}:
        if evidence["phase"] == "planning":
            task["planning_evidence"] = _relative(immutable)
        else:
            task["execution_evidence"] = _relative(immutable)
        task["rflow_ended_ns"] = time.perf_counter_ns()
        materialize_terminal_result(
            run_root,
            state,
            task,
            "unsupported" if evidence["status"] == "unsupported" else "provisional",
            evidence["lifecycle_reason"],
        )
    elif evidence["phase"] == "planning":
        task["selected_route"] = evidence["selected_route"]
        task["planning_evidence"] = _relative(immutable)
        task["phase"] = "execution_pending"
    else:
        task["execution_evidence"] = _relative(immutable)
        task["accepted_candidate"] = evidence["candidate_identity"]
        task["rflow_ended_ns"] = time.perf_counter_ns()
        task["phase"] = "grading_pending"
    append_event(
        state,
        "evidence-ingested",
        task=task,
        action=action,
        observed=f"exact received handback `{receipt['evidence_sha256']}` ingested with status `{evidence['status']}`",
        expected="dispatcher supplies the exact reditjson-published bytes without normalization",
        validation="schema, receipt, action correlation, artifacts, and candidate checks passed",
        timing=f"infrastructure retries `{evidence['telemetry']['infrastructure_retries']}`; semantic repairs `{evidence['telemetry']['semantic_repairs']}`",
        artifacts=f"immutable evidence `{_relative(immutable)}` SHA-256 `{file_digest(immutable)}`; receipt `{receipt['receipt_sha256']}`",
        risks="grade exact candidate" if task["phase"] == "grading_pending" else "dispatch next phase or preserve terminal result",
    )
    save_state(run_root, state)


def _changed_paths(repository: Path, base_commit: str) -> list[str]:
    changed = set(git(repository, "diff", "--name-only", base_commit).stdout.splitlines())
    for line in git(repository, "status", "--porcelain=v1", "--untracked-files=all").stdout.splitlines():
        raw = line[3:].strip()
        if " -> " in raw:
            raw = raw.split(" -> ", 1)[1]
        changed.add(raw.replace("\\", "/"))
    return sorted(path for path in changed if path)


def _inside_scope(path: str, scopes: list[str]) -> bool:
    if path.startswith(NON_SEMANTIC_PREFIXES):
        return True
    return any(path == scope.rstrip("/") or path.startswith(scope.rstrip("/") + "/") for scope in scopes)


def _leak_free(repository: Path) -> tuple[bool, list[str]]:
    leaks: list[str] = []
    for path in repository.rglob("*"):
        if ".git" in path.relative_to(repository).parts:
            continue
        normalized = path.relative_to(repository).as_posix().lower()
        if "_rflow_bench" in normalized or "/reference/" in f"/{normalized}/" or normalized.endswith("rubric.json") or normalized.endswith("oracle.py"):
            leaks.append(normalized)
    return not leaks, sorted(leaks)


def _authority_ok(route: str | None, evidence: dict[str, Any] | None) -> bool:
    if route is None or evidence is None or evidence.get("status") != "completed":
        return False
    authority = evidence.get("authority", {})
    if route == "direct":
        return authority.get("accepted_semantic_pass") is False
    if route == "single":
        return all(authority.get(key) is True for key in ("accepted_semantic_pass", "authoritative_judge_verdict", "exact_candidate"))
    return all(authority.get(key) is True for key in ("accepted_semantic_pass", "authoritative_judge_verdict", "exact_candidate", "all_children_accepted", "integrated_audit"))


def result_digest(result: dict[str, Any]) -> str:
    payload = dict(result)
    payload.pop("result_sha256", None)
    return digest_value(payload)


def _base_result(run_root: Path, state: dict[str, Any], task: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    case = load_json(_suite_snapshot(run_root) / task["case_path"])
    record = _config(state, task["configuration_id"])
    candidate = state["candidate_identities"][record["document"]["candidate_ref"]]
    baseline_profile = load_json(_suite_snapshot(run_root) / load_json(_suite_snapshot(run_root) / "suite.json")["baseline_profile"])
    identities = {
        "suite": state["suite_identity"]["identity_sha256"],
        "controller": state["suite_identity"]["controller_sha256"],
        "candidate": candidate["identity_sha256"],
        "environment": state["environment"]["identity_sha256"],
        "configuration": record["configuration_sha256"],
        "case": file_digest(_suite_snapshot(run_root) / task["case_path"]),
        "prompt": case["prompt"]["sha256"],
        "reference": case["reference"]["sha256"],
        "grader": digest_value({"controller": state["suite_identity"]["controller_sha256"], "rubric": case["rubric"]["sha256"], "oracle": case["oracle"]["sha256"]}),
        "baseline_profile": digest_value(baseline_profile),
        "baseline_result": state["search"].get("baseline_result_sha256"),
    }
    result = {
        "kind": "rbench_result",
        "result_id": f"{state['run_id']}-{hashlib.sha256(task['task_key'].encode()).hexdigest()[:12]}",
        "run_id": state["run_id"],
        "task_key": task["task_key"],
        "configuration_id": task["configuration_id"],
        "case_id": case["case_id"],
        "level": case["level"],
        "repetition": task["repetition"],
        "confirmation": task["confirmation"],
        "qualification_status": "provisional",
        "route": task["selected_route"],
        "correctness": {"verdict": "NOT_RUN", "eligible_for_ranking": False, "criteria": []},
        "identities": identities,
        "source_state": {
            "suite_clean": state["suite_identity"]["source_clean"],
            "candidate_clean": candidate["source_clean"],
            "candidate_synthetic": candidate["synthetic"],
        },
        "artifacts": {
            "case_repository": task["repository"],
            "planning_evidence": task["planning_evidence"],
            "execution_evidence": task["execution_evidence"],
            "grading": None,
            "telemetry": None,
            "logs": [],
        },
        "isolation": state["environment"]["reference_isolation"],
        "timing": {
            "end_to_end_ms": None,
            "planning_ms": None,
            "implementation_ms": None,
            "judging_ms": None,
            "batch_scheduling_ms": None,
            "integration_audit_ms": None,
            "evaluator_ms": None,
            "authority": "controller_monotonic",
        },
        "context_metrics": {},
        "verification_metrics": {
            "check_executions": None,
            "check_duration_ms": None,
            "duplicate_check_executions": None,
            "evidence_reuse_count": None,
            "judge_rerun_count": None,
            "judge_rerun_reasons": {},
            "retained_check_count": None,
            "run_scoped_check_count": None,
            "cleanup_failures": None,
            "infrastructure_failures": None,
            "flaky_outcomes": None,
        },
        "lifecycle": {
            "terminal_reason": None,
            "terminal_detail": None,
            "infrastructure_retries": int(task.get("retry_accounting", {}).get("infrastructure_retries", 0)),
            "semantic_repairs": int(task.get("retry_accounting", {}).get("semantic_repairs", 0)),
            "infrastructure_retry_budget": int(record["document"]["execution_parameters"]["infrastructure_retry_limit"]),
            "semantic_repair_budget": int(record["document"]["execution_parameters"]["semantic_repair_limit"]),
            "requested_concurrency": None,
            "planned_concurrency": None,
            "achieved_concurrency": None,
            "available_slots": None,
            "slot_wait_ms": None,
            "capacity_degraded": None,
            "capacity_affected_wall_time": None,
            "capacity_affected_eligibility": False,
        },
        "retries": 0,
        "timeouts": 0,
        "resume_key": digest_value({**identities, "task": task["task_key"], "round": task["round"]}),
        "result_sha256": "0" * 64,
    }
    return result, case, record


def _write_result(run_root: Path, state: dict[str, Any], task: dict[str, Any], result: dict[str, Any]) -> Path:
    result["result_sha256"] = result_digest(result)
    require_schema(result, "result.schema.json", "benchmark result")
    path = run_root / "results" / f"{task['task_key']}.json"
    write_json(path, result)
    task["result"] = _relative(path)
    task["result_sha256"] = result["result_sha256"]
    task["phase"] = "complete"
    return path


def materialize_terminal_result(
    run_root: Path,
    state: dict[str, Any],
    task: dict[str, Any],
    status: str,
    reason: str,
    *,
    detail: str | None = None,
) -> Path:
    result, case, _ = _base_result(run_root, state, task)
    rubric = load_json(_suite_snapshot(run_root) / case["rubric"]["path"])
    result["qualification_status"] = status
    result["lifecycle"]["terminal_reason"] = reason
    result["lifecycle"]["terminal_detail"] = detail
    result["correctness"] = {
        "verdict": "NOT_RUN",
        "eligible_for_ranking": False,
        "criteria": [
            {"criterion_id": item["criterion_id"], "status": "NOT_RUN", "evidence_refs": [f"controller:{reason}"]}
            for item in rubric["criteria"]
        ],
    }
    if task["rflow_started_ns"] is not None and task["rflow_ended_ns"] is not None:
        result["timing"]["end_to_end_ms"] = (task["rflow_ended_ns"] - task["rflow_started_ns"]) / 1_000_000
    result["retries"] = (
        result["lifecycle"]["infrastructure_retries"]
        + result["lifecycle"]["semantic_repairs"]
    )
    result["timeouts"] = 1 if reason in {"timeout", "deadline_expired"} else 0
    observations = task.get("capacity_observations", [])
    if observations:
        latest = observations[-1]
        result["lifecycle"].update(
            {
                "requested_concurrency": latest.get("requested"),
                "planned_concurrency": latest.get("planned") or None,
                "available_slots": latest.get("available_slots"),
                "slot_wait_ms": latest.get("slot_wait_ms"),
                "capacity_degraded": latest.get("degraded"),
                "capacity_affected_wall_time": latest.get("capacity_affected_wall_time"),
                "capacity_affected_eligibility": latest.get("capacity_affected_eligibility", False),
            }
        )
    return _write_result(run_root, state, task, result)


def _verify_graded_candidate(repository: Path, task: dict[str, Any]) -> None:
    candidate = task.get("accepted_candidate")
    if not isinstance(candidate, dict):
        raise BenchError("grading has no exact accepted candidate identity")
    _validate_candidate_identity(repository, task["base_commit"], candidate)
    head = git(repository, "rev-parse", "HEAD").stdout.strip()
    tree = git(repository, "rev-parse", "HEAD^{tree}").stdout.strip()
    if head != candidate["candidate_commit"] or tree != candidate["candidate_tree"]:
        raise BenchError("graded repository no longer materializes the exact accepted candidate")


def _phase_telemetry(
    task: dict[str, Any], execution: dict[str, Any]
) -> tuple[dict[str, Any] | None, float | int | None, list[dict[str, Any]]]:
    if task["planning_evidence"] is None:
        return None, 0, [execution["telemetry"]]
    planning = load_json(safe_join(REPO_ROOT, task["planning_evidence"]))
    planning_telemetry = planning["telemetry"]
    return (
        planning_telemetry,
        planning_telemetry["phase_ms"],
        [planning_telemetry, execution["telemetry"]],
    )


def grade_task(run_root: Path, state: dict[str, Any], task: dict[str, Any]) -> Path:
    if task["phase"] != "grading_pending":
        raise BenchError(f"task is not ready for grading: {task['task_key']}")
    result, case, record = _base_result(run_root, state, task)
    repository = safe_join(REPO_ROOT, task["repository"])
    try:
        _verify_graded_candidate(repository, task)
    except (BenchError, subprocess.CalledProcessError):
        return materialize_terminal_result(
            run_root, state, task, "invalid", "completed_without_result",
            detail="accepted candidate could not be rematerialized for grading",
        )
    rubric = load_json(_suite_snapshot(run_root) / case["rubric"]["path"])
    execution = load_json(safe_join(REPO_ROOT, task["execution_evidence"]))
    prompt_ok = file_digest(repository / ".rbench/prompt.md") == case["prompt"]["sha256"]
    route_ok = task["selected_route"] == case["expected_route"]
    direct_without_planning_ok = (
        task["level"] != "simple" or task["planning_evidence"] is None
    )
    changed = _changed_paths(repository, task["base_commit"])
    scope_ok = all(_inside_scope(path, case["semantic_write_scopes"]) for path in changed)
    present_ok = all(safe_join(repository, raw).exists() for raw in case["required_present"])
    absent_ok = all(not safe_join(repository, raw).exists() for raw in case["required_absent"])
    leak_ok, leaks = _leak_free(repository)
    authority_ok = _authority_ok(task["selected_route"], execution)

    grade_dir = run_root / "grading" / task["task_key"]
    grade_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter_ns()
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    oracle = subprocess.run(
        [state["runtime_preflight"]["executable"], str(_suite_snapshot(run_root) / case["oracle"]["path"]), str(repository)],
        cwd=repository,
        capture_output=True,
        text=True,
        env=env,
        timeout=case["timeout_seconds"],
    )
    evaluator_ms = (time.perf_counter_ns() - started) / 1_000_000
    with (grade_dir / "oracle.stdout.json").open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(oracle.stdout)
    with (grade_dir / "oracle.stderr.txt").open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(oracle.stderr)
    oracle_ok = oracle.returncode == 0
    source_status = {
        "controller": route_ok and prompt_ok and direct_without_planning_ok,
        "oracle": oracle_ok,
        "git": scope_ok and present_ok and absent_ok,
        "rflow_evidence": authority_ok,
        "isolation": leak_ok,
    }
    criteria = [
        {
            "criterion_id": item["criterion_id"],
            "status": "PASS" if source_status[item["source"]] else "FAIL",
            "evidence_refs": [
                f"route:{task['selected_route']}",
                f"changed:{','.join(changed) if changed else 'none'}",
                f"oracle_rc:{oracle.returncode}",
                f"leaks:{','.join(leaks) if leaks else 'none'}",
            ],
        }
        for item in rubric["criteria"]
    ]
    passed = all(item["status"] == "PASS" for item in criteria)
    isolation = state["environment"]["reference_isolation"]
    candidate = state["candidate_identities"][record["document"]["candidate_ref"]]
    official = passed and task["confirmation"] and isolation["enforced"] and state["suite_identity"]["source_clean"] and candidate["source_clean"] and not candidate["synthetic"]
    contradictory = task["selected_route"] == "direct" and execution.get("authority", {}).get("accepted_semantic_pass") is True
    result["qualification_status"] = "invalid" if contradictory or not leak_ok else ("official" if official else "provisional")
    result["correctness"] = {"verdict": "PASS" if passed else "FAIL", "eligible_for_ranking": passed, "criteria": criteria}
    result["artifacts"]["grading"] = _relative(grade_dir / "oracle.stdout.json")
    result["artifacts"]["logs"] = [_relative(grade_dir / "oracle.stderr.txt")]
    result["timing"]["end_to_end_ms"] = (task["rflow_ended_ns"] - task["rflow_started_ns"]) / 1_000_000
    result["timing"]["evaluator_ms"] = evaluator_ms
    planning_telemetry, planning_ms, telemetry = _phase_telemetry(task, execution)
    result["timing"]["planning_ms"] = planning_ms
    subphases = execution["telemetry"]["subphase_ms"]
    result["timing"]["implementation_ms"] = subphases["implementation"]
    result["timing"]["judging_ms"] = subphases["judging"]
    result["timing"]["batch_scheduling_ms"] = subphases["batch_scheduling"]
    result["timing"]["integration_audit_ms"] = subphases["integration_audit"]
    telemetry_path = grade_dir / "telemetry.json"
    write_json(
        telemetry_path,
        {
            "kind": "rbench_observational_telemetry",
            "planning": planning_telemetry,
            "execution": execution["telemetry"],
            "candidate_authoritative_for_acceptance": False,
            "candidate_authoritative_for_primary_timing": False,
        },
    )
    result["artifacts"]["telemetry"] = _relative(telemetry_path)
    numeric_fields = ("input_tokens", "output_tokens", "tool_calls", "agent_dispatches", "compactions", "queue_ms", "idle_ms")
    for field in numeric_fields:
        values = [item[field] for item in telemetry if item[field] is not None]
        result["context_metrics"][field] = sum(values) if values else "unavailable"
    peaks = [item["peak_prompt_bytes"] for item in telemetry if item["peak_prompt_bytes"] is not None]
    result["context_metrics"]["peak_prompt_bytes"] = max(peaks) if peaks else "unavailable"
    result["context_metrics"]["loaded_context_bytes"] = sum(
        entry["bytes"] for item in telemetry for entry in item["loaded_context"]
    )
    result["context_metrics"]["context_escalations"] = sum(
        len(item["context_escalations"]) for item in telemetry
    )
    verification_fields = (
        "check_executions",
        "check_duration_ms",
        "duplicate_check_executions",
        "evidence_reuse_count",
        "judge_rerun_count",
        "retained_check_count",
        "run_scoped_check_count",
        "cleanup_failures",
        "infrastructure_failures",
        "flaky_outcomes",
    )
    for field in verification_fields:
        result["verification_metrics"][field] = execution["telemetry"][field]
    result["verification_metrics"]["judge_rerun_reasons"] = execution["telemetry"][
        "judge_rerun_reasons"
    ]
    result["retries"] = (
        int(task.get("retry_accounting", {}).get("infrastructure_retries", 0))
        + int(task.get("retry_accounting", {}).get("semantic_repairs", 0))
    )
    result["lifecycle"].update(
        {
            "terminal_reason": "completed" if passed else "semantic_judge_failure",
            "infrastructure_retries": int(task.get("retry_accounting", {}).get("infrastructure_retries", 0)),
            "semantic_repairs": int(task.get("retry_accounting", {}).get("semantic_repairs", 0)),
            "requested_concurrency": execution["telemetry"]["requested_concurrency"],
            "planned_concurrency": execution["telemetry"]["planned_concurrency"],
            "achieved_concurrency": execution["telemetry"]["achieved_concurrency"],
            "available_slots": execution["telemetry"]["available_slots"],
            "slot_wait_ms": execution["telemetry"]["slot_wait_ms"],
            "capacity_degraded": execution["telemetry"]["capacity_degraded"],
            "capacity_affected_wall_time": execution["telemetry"]["capacity_affected_wall_time"],
            "capacity_affected_eligibility": execution["telemetry"]["capacity_affected_eligibility"],
        }
    )
    path = _write_result(run_root, state, task, result)
    append_event(
        state,
        "controller-grade",
        task=task,
        observed=f"controller oracle verdict `{result['correctness']['verdict']}` with qualification `{result['qualification_status']}`",
        expected="every mandatory rubric criterion passes before timing is eligible",
        root_cause="not applicable" if passed else "controller oracle or another mandatory gate failed",
        decision="persist immutable result and advance only through controller policy",
        validation="result schema and digest passed",
        timing=f"end-to-end `{result['timing']['end_to_end_ms']}` ms; evaluator `{evaluator_ms}` ms",
        artifacts=f"result `{_relative(path)}` SHA-256 `{result['result_sha256']}`",
        risks="build terminal report when all scheduled tasks complete",
    )
    return path


def mark_unavailable(run_root: Path, state: dict[str, Any], reason: str) -> int:
    count = 0
    for task in state["tasks"]:
        if task["phase"] == "complete":
            continue
        if task["rflow_started_ns"] is not None and task["rflow_ended_ns"] is None:
            task["rflow_ended_ns"] = time.perf_counter_ns()
        materialize_terminal_result(
            run_root, state, task, "unsupported", "agent_service_interrupted",
            detail=reason,
        )
        count += 1
    append_event(
        state,
        "dispatch-unavailable",
        observed=f"{count} incomplete task(s) terminalized unsupported: {reason}",
        expected="unavailable declared envelopes never receive substituted roles",
        root_cause="agent_service_interrupted",
        decision="preserve unsupported evidence and exclude it from ranking",
        validation="unsupported results materialized",
        risks="build report without ranking unsupported tasks",
    )
    save_state(run_root, state)
    return count


def supersede_incomplete(run_root: Path, state: dict[str, Any], reason: str) -> int:
    if not isinstance(reason, str) or not reason.strip():
        raise BenchError("supersede reason must be non-empty")
    count = 0
    for task in state["tasks"]:
        if task["phase"] == "complete":
            continue
        if task["rflow_started_ns"] is not None and task["rflow_ended_ns"] is None:
            task["rflow_ended_ns"] = time.perf_counter_ns()
        task["active_action"] = None
        materialize_terminal_result(
            run_root, state, task, "invalid", "superseded", detail=reason
        )
        count += 1
    append_event(
        state,
        "run-superseded",
        observed=f"{count} incomplete task(s) invalidated: {reason}",
        expected="obsolete candidates reach an honest terminal state without rewriting prior evidence",
        decision="preserve all prior evidence and block qualification",
        validation="invalid results materialized",
        risks="new candidate requires a separate controller run and diary",
    )
    save_state(run_root, state)
    return count


def _load_results(state: dict[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for task in state["tasks"]:
        if task["result"]:
            result = load_json(safe_join(REPO_ROOT, task["result"]))
            require_schema(result, "result.schema.json", task["result"])
            if result["result_sha256"] != result_digest(result):
                raise BenchError(f"result digest mismatch: {task['result']}")
            results.append(result)
    return results


def _score_results(results: list[dict[str, Any]]) -> dict[str, tuple[int, float, float]]:
    by_config: dict[str, list[dict[str, Any]]] = {}
    for result in results:
        if result["correctness"]["eligible_for_ranking"] and result["timing"]["end_to_end_ms"] is not None:
            by_config.setdefault(result["configuration_id"], []).append(result)
    scores: dict[str, tuple[int, float, float]] = {}
    for configuration_id, items in by_config.items():
        levels = len({item["level"] for item in items})
        medians = []
        by_level: dict[str, list[float]] = {}
        tokens = 0.0
        for item in items:
            by_level.setdefault(item["level"], []).append(float(item["timing"]["end_to_end_ms"]))
            token_value = item["context_metrics"].get("input_tokens")
            if isinstance(token_value, (int, float)):
                tokens += float(token_value)
        for values in by_level.values():
            medians.append(float(median_and_mad(values)["median_ms"]))
        raw_speed = 1.0 / geometric_mean(medians) if medians else 0.0
        efficiency = 1.0 / tokens if tokens > 0 else 0.0
        scores[configuration_id] = (levels, raw_speed, efficiency)
    return scores


def _schedule_confirmation(run_root: Path, state: dict[str, Any], finalists: list[str]) -> None:
    levels = list(state["search"]["levels"])
    repetitions = int(state["search"]["confirmation_repetitions"])
    round_number = int(state["search"]["round"]) + 1
    for repetition in range(1, repetitions + 1):
        for level in levels:
            for configuration_id in finalists:
                record = _config(state, configuration_id)
                state["tasks"].append(_new_task(run_root, state, record, level, repetition, confirmation=True, round_number=round_number))
    state["search"]["phase"] = "confirmation"
    state["search"]["finalists"] = finalists


def advance(run_root: Path, state: dict[str, Any]) -> dict[str, Any]:
    if any(task["phase"] != "complete" for task in state["tasks"]):
        return next_action(run_root, state)
    if state["mode"] not in {"compare", "tune"} or state["search"]["phase"] == "standard":
        return build_report(run_root, state)
    if state["search"]["phase"] == "confirmation":
        return build_report(run_root, state)
    max_wall = state["search"].get("max_wall_seconds")
    if state["mode"] == "tune" and isinstance(max_wall, int):
        created = datetime.fromisoformat(state["created_at_utc"].replace("Z", "+00:00"))
        if (datetime.now(timezone.utc) - created).total_seconds() >= max_wall:
            state["search"]["budget_exhausted"] = True
            save_state(run_root, state)
            return build_report(run_root, state)
    results = [item for item in _load_results(state) if not item["confirmation"]]
    scores = _score_results(results)
    if not scores:
        return build_report(run_root, state)
    if state["mode"] == "tune" and len(scores) > 2 and state["search"]["round"] < 2:
        promoted = successive_halving_order(scores)
        state["search"]["round"] += 1
        state["search"]["active_configuration_ids"] = promoted
        for level in state["search"]["levels"]:
            for configuration_id in promoted:
                record = _config(state, configuration_id)
                state["tasks"].append(_new_task(run_root, state, record, level, state["search"]["round"] + 1, confirmation=False, round_number=state["search"]["round"]))
        save_state(run_root, state)
        return next_action(run_root, state)
    finalists = successive_halving_order(scores, keep=min(2, len(scores)))
    _schedule_confirmation(run_root, state, finalists)
    save_state(run_root, state)
    return next_action(run_root, state)


def report_digest(report: dict[str, Any]) -> str:
    payload = dict(report)
    payload.pop("report_sha256", None)
    return digest_value(payload)


def validate_report_file(path: Path, state: dict[str, Any] | None = None) -> None:
    report = load_json(path)
    require_schema(report, "report.schema.json", str(path))
    if report["report_sha256"] != report_digest(report):
        raise BenchError("report_sha256 mismatch")
    if state is not None:
        if report["run_id"] != state["run_id"] or report["suite_digest"] != state["suite_identity"]["identity_sha256"]:
            raise BenchError("report identity does not match controller state")
        results = _load_results(state)
        expected = [item["result_sha256"] for item in results]
        if report["result_digests"] != expected:
            raise BenchError("report result digests do not match controller state")
        expected_reasons = {
            reason: sum(item["lifecycle"]["terminal_reason"] == reason for item in results)
            for reason in sorted(
                {
                    item["lifecycle"]["terminal_reason"]
                    for item in results
                    if item["lifecycle"]["terminal_reason"] is not None
                }
            )
        }
        summary = report["lifecycle_summary"]
        if summary.get("terminal_reasons") != expected_reasons:
            raise BenchError("report lifecycle reasons do not match controller results")
        for key in ("infrastructure_retries", "semantic_repairs"):
            if summary.get(key) != sum(item["lifecycle"][key] for item in results):
                raise BenchError(f"report {key} does not match controller results")


def build_report(run_root: Path, state: dict[str, Any]) -> dict[str, Any]:
    results = _load_results(state)
    baseline_document: dict[str, Any] | None = None
    baseline_path = state["search"].get("baseline_result")
    if baseline_path:
        baseline_document = load_json(safe_join(REPO_ROOT, baseline_path))
        validate_result_file(safe_join(REPO_ROOT, baseline_path))
    raw_timing: dict[str, Any] = {}
    compatible_speedups: dict[str, list[float]] = {}
    compatibility_fields = ("suite", "environment", "configuration", "case", "reference", "baseline_profile")
    for configuration_id in sorted({item["configuration_id"] for item in results}):
        raw_timing[configuration_id] = {}
        for level in LEVELS:
            matching = [item for item in results if item["configuration_id"] == configuration_id and item["level"] == level and item["correctness"]["eligible_for_ranking"] and item["timing"]["end_to_end_ms"] is not None]
            values = [float(item["timing"]["end_to_end_ms"]) for item in matching]
            if values:
                raw_timing[configuration_id][level] = median_and_mad(values)
                if baseline_document is not None and baseline_document["level"] == level and baseline_document["timing"]["end_to_end_ms"] is not None and all(matching[0]["identities"][field] == baseline_document["identities"][field] for field in compatibility_fields):
                    speedup = float(baseline_document["timing"]["end_to_end_ms"]) / float(raw_timing[configuration_id][level]["median_ms"])
                    raw_timing[configuration_id][level]["median_speedup"] = speedup
                    compatible_speedups.setdefault(configuration_id, []).append(speedup)
    scores = _score_results([item for item in results if item["confirmation"]] or results)
    if compatible_speedups:
        ordered = sorted(
            scores,
            key=lambda key: (
                -scores[key][0],
                -(geometric_mean(compatible_speedups.get(key, [])) or 0.0),
                -scores[key][2],
                key,
            ),
        )
    else:
        ordered = successive_halving_order(scores, keep=len(scores)) if scores else []
    ranking = [
        {"configuration_id": key, "levels_passed": scores[key][0], "geometric_mean_speedup": geometric_mean(compatible_speedups.get(key, [])), "context_efficiency": scores[key][2]}
        for key in ordered
    ]
    statuses = {item["qualification_status"] for item in results}
    confirmations = [item for item in results if item["confirmation"]]
    official = [item for item in confirmations if item["qualification_status"] == "official" and item["correctness"]["verdict"] == "PASS"]
    if results and len(official) == len(results):
        status = "official"
    elif statuses == {"unsupported"} or not results:
        status = "unsupported"
    elif state["mode"] == "tune" and not confirmations:
        status = "bounded"
    elif "invalid" in statuses:
        status = "invalid"
    else:
        status = "provisional"
    official_configuration_ids = {item["configuration_id"] for item in official}
    official_order = [item for item in ordered if item in official_configuration_ids]
    per_level_winners: dict[str, str | None] = {}
    for level in LEVELS:
        candidates = [
            (float(raw_timing[configuration_id][level]["median_ms"]), configuration_id)
            for configuration_id in official_configuration_ids
            if level in raw_timing.get(configuration_id, {})
        ]
        per_level_winners[level] = min(candidates)[1] if candidates else None
    report = {
        "kind": "rbench_report",
        "run_id": state["run_id"],
        "status": status,
        "suite_digest": state["suite_identity"]["identity_sha256"],
        "result_digests": [item["result_sha256"] for item in results],
        "ranking": ranking,
        "winners": {
            "best_official_overall": official_order[0] if official_order else None,
            "best_official_per_level": per_level_winners,
            "best_observed": ordered[0] if ordered else None,
        },
        "exclusions": [
            {
                "result_id": item["result_id"],
                "configuration_id": item["configuration_id"],
                "qualification_status": item["qualification_status"],
                "correctness_verdict": item["correctness"]["verdict"],
                "reason": "not eligible for correctness-gated ranking",
            }
            for item in results
            if not item["correctness"]["eligible_for_ranking"]
        ],
        "raw_timing": raw_timing,
        "baseline": {
            "result": baseline_path,
            "compatible": bool(compatible_speedups),
            "speedup_reported": bool(compatible_speedups),
            "reason": "Compatible exact identity tuples were used." if compatible_speedups else ("No exact compatible official baseline tuple was supplied." if not baseline_path else "Baseline compatibility requires matching suite, environment, configuration, case, reference, and baseline-profile identities."),
        },
        "coverage": {
            "declared_configurations": len(state["configurations"]),
            "completed_results": len(results),
            "eligible_results": sum(item["correctness"]["eligible_for_ranking"] for item in results),
            "unsupported_results": sum(item["qualification_status"] == "unsupported" for item in results),
            "untested_combinations": ([f"{state['search']['declared_space_size'] - len(state['configurations'])} combinations not sampled"] if state["search"].get("declared_space_size", len(state["configurations"])) > len(state["configurations"]) else []),
        },
        "confirmation": {
            "scheduled": bool(confirmations),
            "completed": len(confirmations),
            "official_passes": len(official),
            "search_samples_reused": False,
        },
        "lifecycle_summary": {
            "terminal_reasons": {
                reason: sum(
                    item["lifecycle"]["terminal_reason"] == reason
                    for item in results
                )
                for reason in sorted(
                    {
                        item["lifecycle"]["terminal_reason"]
                        for item in results
                        if item["lifecycle"]["terminal_reason"] is not None
                    }
                )
            },
            "infrastructure_retries": sum(
                item["lifecycle"]["infrastructure_retries"] for item in results
            ),
            "semantic_repairs": sum(
                item["lifecycle"]["semantic_repairs"] for item in results
            ),
            "infrastructure_retry_budget": sum(
                item["lifecycle"]["infrastructure_retry_budget"] for item in results
            ),
            "semantic_repair_budget": sum(
                item["lifecycle"]["semantic_repair_budget"] for item in results
            ),
            "capacity_degraded_results": sum(
                item["lifecycle"]["capacity_degraded"] is True for item in results
            ),
            "capacity_affected_wall_time_results": sum(
                item["lifecycle"]["capacity_affected_wall_time"] is True for item in results
            ),
            "capacity_affected_eligibility_results": sum(
                item["lifecycle"]["capacity_affected_eligibility"] is True for item in results
            ),
            "slot_wait_ms": sum(
                float(item["lifecycle"]["slot_wait_ms"] or 0) for item in results
            ),
        },
        "report_sha256": "0" * 64,
    }
    report["report_sha256"] = report_digest(report)
    require_schema(report, "report.schema.json", "benchmark report")
    path = run_root / "reports" / "report.json"
    write_json(path, report)
    state["search"]["report"] = _relative(path)
    save_state(run_root, state)
    validate_report_file(path, state)
    finalize_diary(run_root, state, report)
    save_state(run_root, state)
    return report


def validate_result_file(path: Path) -> None:
    result = load_json(path)
    require_schema(result, "result.schema.json", str(path))
    if result["result_sha256"] != result_digest(result):
        raise BenchError("result_sha256 mismatch")
    if result["correctness"]["eligible_for_ranking"] != (result["correctness"]["verdict"] == "PASS"):
        raise BenchError("ranking eligibility contradicts correctness verdict")
    if result["qualification_status"] == "official" and (
        result["correctness"]["verdict"] != "PASS"
        or not result["confirmation"]
        or not result["isolation"]["enforced"]
    ):
        raise BenchError("official result lacks correctness PASS, confirmation, or enforced isolation")
    if result["qualification_status"] in {"unsupported", "invalid"} and result["correctness"]["eligible_for_ranking"]:
        raise BenchError("unsupported or invalid result cannot be ranked")
    lifecycle = result["lifecycle"]
    if lifecycle["infrastructure_retries"] > lifecycle["infrastructure_retry_budget"]:
        raise BenchError("result infrastructure retry budget exceeded")
    if lifecycle["semantic_repairs"] > lifecycle["semantic_repair_budget"]:
        raise BenchError("result semantic repair budget exceeded")
    if result["retries"] != lifecycle["infrastructure_retries"] + lifecycle["semantic_repairs"]:
        raise BenchError("result total retries contradict lifecycle accounting")
    if lifecycle["capacity_affected_eligibility"] is True:
        raise BenchError("capacity cannot change result semantic eligibility")


def _override_configuration(base: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    configuration = json.loads(json.dumps(base))
    if getattr(args, "candidate", None):
        configuration["candidate_ref"] = args.candidate
    if getattr(args, "repetitions", None):
        configuration["repetitions"] = args.repetitions
    if getattr(args, "timeout_seconds", None):
        configuration["timeout_seconds"] = args.timeout_seconds
    if getattr(args, "max_concurrency", None):
        configuration["max_concurrency"] = args.max_concurrency
    model_alias = getattr(args, "model", None)
    effort = getattr(args, "effort", None)
    if model_alias is not None or effort is not None:
        for role in ("direct_executor", "implementation_worker"):
            setting = configuration["roles"][role]
            if model_alias is not None:
                setting["model"] = WORKER_MODEL_ALIASES[model_alias]
            if effort is not None:
                setting["effort"] = effort
    limits = CONFIG["execution"]
    configuration["max_concurrency"] = concurrency_limit(configuration["max_concurrency"], limits["max_concurrency"])
    params = configuration["execution_parameters"]
    params["semantic_repair_limit"] = min(params["semantic_repair_limit"], limits["max_repairs"])
    return configuration


def _add_worker_runtime_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--model", choices=tuple(WORKER_MODEL_ALIASES), action=OnceAction
    )
    parser.add_argument(
        "--effort", choices=WORKER_REASONING_EFFORTS, action=OnceAction
    )


def _worker_model_alias(runtime_model: str) -> str:
    for alias, resolved in WORKER_MODEL_ALIASES.items():
        if resolved == runtime_model:
            return alias
    raise BenchError(f"execution worker model has no rexecplan alias: {runtime_model}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    start = sub.add_parser("start")
    start.add_argument("level", choices=(*LEVELS, "all"))
    start.add_argument("--candidate")
    start.add_argument("--repetitions", type=int)
    start.add_argument("--timeout-seconds", type=int)
    start.add_argument("--max-concurrency", type=int)
    start.add_argument("--baseline-result", type=Path)
    _add_worker_runtime_arguments(start)
    defaults = CONFIG.get("defaults", {}).get("rbench", {})
    compare = sub.add_parser("compare")
    compare.add_argument("--matrix", type=Path, required="matrix" not in defaults)
    compare.add_argument("--baseline-result", type=Path)
    _add_worker_runtime_arguments(compare)
    tune = sub.add_parser("tune")
    tune.add_argument("--search-space", type=Path, required="search_space" not in defaults)
    tune.add_argument("--baseline-result", type=Path)
    _add_worker_runtime_arguments(tune)
    for name in ("next-action", "advance", "report"):
        command = sub.add_parser(name)
        command.add_argument("run", type=Path)
    ingest_parser = sub.add_parser("ingest")
    ingest_parser.add_argument("run", type=Path)
    ingest_parser.add_argument("evidence", type=Path)
    watch_parser = sub.add_parser("watch-evidence")
    watch_parser.add_argument("run", type=Path)
    watch_parser.add_argument("--poll-interval-ms", type=int, default=100)
    watch_parser.add_argument("--ingest-on-receipt", action="store_true")
    grade_parser = sub.add_parser("grade")
    grade_parser.add_argument("run", type=Path)
    grade_parser.add_argument("--task-key")
    unavailable = sub.add_parser("mark-unavailable")
    unavailable.add_argument("run", type=Path)
    unavailable.add_argument("--reason", required=True)
    supersede = sub.add_parser("supersede")
    supersede.add_argument("run", type=Path)
    supersede.add_argument("--reason", required=True)
    validate_result_parser = sub.add_parser("validate-result")
    validate_result_parser.add_argument("result", type=Path)
    validate_report_parser = sub.add_parser("validate-report")
    validate_report_parser.add_argument("report", type=Path)
    validate_state_parser = sub.add_parser("validate-state")
    validate_state_parser.add_argument("run", type=Path)
    validate_diary_parser = sub.add_parser("validate-diary")
    validate_diary_parser.add_argument("run", type=Path)
    validate_diary_parser.add_argument("--terminal", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command in ("start", "compare", "tune"):
        for key, value in CONFIG.get("defaults", {}).get("rbench", {}).items():
            if hasattr(args, key) and getattr(args, key) is None:
                setattr(args, key, Path(value) if key in ("baseline_result", "matrix", "search_space") else value)
    try:
        if args.command == "validate":
            errors = validate_suite()
            if errors:
                raise BenchError("; ".join(errors))
            print("OK: rbench suite valid; no benchmark case executed")
            return 0
        suite = load_json(BENCH_ROOT / "suite.json")
        baseline = load_json(BENCH_ROOT / suite["baseline_profile"])
        if args.command in ("start", "compare", "tune") and not CONFIG["features"]["benchmarks"]:
            raise BenchError("Enable features.benchmarks in rflow.yml before starting benchmarks")
        if args.command == "start":
            for role, source in (("planner_controller", "planner"), ("direct_executor", "executor"),
                                 ("implementation_worker", "executor"), ("judge", "judge"),
                                 ("cohesive_plan_orchestrator", "plan_orchestrator"),
                                 ("batch_orchestrator", "batch_orchestrator")):
                baseline["roles"][role] = dict(CONFIG["roles"][source])
            configuration = _override_configuration(baseline, args)
            levels = list(LEVELS) if args.level == "all" else [args.level]
            run_root = _build_run(
                "all" if args.level == "all" else "single_level",
                [configuration],
                levels,
                args.repetitions,
                baseline_result=args.baseline_result,
                search={"levels": levels, "confirmation_repetitions": baseline["repetitions"], "strategy": "none"},
            )
            print(json.dumps({"run": _relative(run_root), "run_id": run_root.name}, sort_keys=True))
            return 0
        if args.command == "compare":
            matrix = load_json(args.matrix)
            require_schema(matrix, "matrix.schema.json", "configuration matrix")
            configurations = deterministic_matrix(
                [_override_configuration(item, args) for item in matrix["configurations"]],
                matrix["seed"],
            )
            run_root = _build_run(
                "compare",
                configurations,
                matrix["levels"],
                None,
                baseline_result=args.baseline_result,
                search={"levels": matrix["levels"], "confirmation_repetitions": baseline["repetitions"], "strategy": "matrix", "seed": matrix["seed"]},
            )
            print(json.dumps({"run": _relative(run_root), "run_id": run_root.name, "configuration_order": [item["configuration_id"] for item in configurations]}, sort_keys=True))
            return 0
        if args.command == "tune":
            search = load_json(args.search_space)
            require_schema(search, "search-space.schema.json", "search space")
            configurations = [
                _override_configuration(item, args)
                for item in expand_search_space(baseline, search)
            ]
            declared_space_size = math.prod(len(values) for values in search["parameters"].values())
            run_root = _build_run(
                "tune",
                configurations,
                search["levels"],
                search["quick_repetitions"],
                baseline_result=args.baseline_result,
                search={**search, "levels": search["levels"], "confirmation_repetitions": search["confirmation_repetitions"], "declared_space_size": declared_space_size},
            )
            print(json.dumps({"run": _relative(run_root), "run_id": run_root.name, "configuration_order": [item["configuration_id"] for item in configurations]}, sort_keys=True))
            return 0

        if args.command == "validate-result":
            validate_result_file(args.result.resolve())
            print(f"OK: {args.result}")
            return 0
        if args.command == "validate-report":
            validate_report_file(args.report.resolve())
            print(f"OK: {args.report}")
            return 0

        run_root, state = load_state(args.run)
        if args.command == "next-action":
            print(json.dumps(next_action(run_root, state), indent=2, sort_keys=True))
        elif args.command == "ingest":
            ingest(run_root, state, args.evidence.resolve())
            print("OK: evidence ingested")
        elif args.command == "watch-evidence":
            if args.ingest_on_receipt:
                result = watch_and_ingest_evidence(
                    run_root,
                    state,
                    poll_interval_ms=args.poll_interval_ms,
                )
            else:
                result = watch_evidence(
                    run_root,
                    state,
                    poll_interval_ms=args.poll_interval_ms,
                )
            print(json.dumps(result, indent=2, sort_keys=True))
        elif args.command == "grade":
            ready = [task for task in state["tasks"] if task["phase"] == "grading_pending" and (args.task_key is None or task["task_key"] == args.task_key)]
            if not ready:
                raise BenchError("no matching task is ready for grading")
            path = grade_task(run_root, state, ready[0])
            save_state(run_root, state)
            print(json.dumps({"result": _relative(path), "sha256": load_json(path)["result_sha256"]}, sort_keys=True))
        elif args.command == "mark-unavailable":
            count = mark_unavailable(run_root, state, args.reason)
            print(json.dumps({"unsupported_results": count}, sort_keys=True))
        elif args.command == "supersede":
            count = supersede_incomplete(run_root, state, args.reason)
            print(json.dumps({"invalidated_results": count}, sort_keys=True))
        elif args.command == "advance":
            print(json.dumps(advance(run_root, state), indent=2, sort_keys=True))
        elif args.command == "report":
            report = build_report(run_root, state)
            print(
                json.dumps(
                    {
                        "report": report,
                        "diary": validate_diary(run_root, state, terminal=True),
                    },
                    indent=2,
                    sort_keys=True,
                )
            )
        elif args.command == "validate-state":
            print(f"OK: {run_root / 'run.json'}")
        elif args.command == "validate-diary":
            print(
                json.dumps(
                    validate_diary(run_root, state, terminal=args.terminal),
                    indent=2,
                    sort_keys=True,
                )
            )
        return 0
    except (BenchError, OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
