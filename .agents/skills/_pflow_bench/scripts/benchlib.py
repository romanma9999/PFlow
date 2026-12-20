from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from referencing import Registry, Resource
from jsonschema.validators import validator_for


REPO_ROOT = Path(__file__).resolve().parents[4]
BENCH_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROOT = BENCH_ROOT / "schemas"
SHARED_SCHEMA_ROOT = REPO_ROOT / ".agents/skills/_pflow_shared/schemas"
RUNS_ROOT = REPO_ROOT / ".runtime/pflow-bench/runs"
AUTHORITY_EXCLUDES = {"__pycache__", ".git"}
CANDIDATE_EXCLUDES = {"tests", "__pycache__"}


class BenchError(RuntimeError):
    """Raised when benchmark state or authority is invalid."""


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")


def digest_value(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def path_digest(path: Path) -> str:
    if path.is_file():
        return file_digest(path)
    if not path.is_dir():
        raise BenchError(f"authority path is missing: {path}")
    payload = hashlib.sha256()
    for child in sorted(item for item in path.rglob("*") if item.is_file()):
        if any(part in AUTHORITY_EXCLUDES for part in child.relative_to(path).parts):
            continue
        if child.is_symlink():
            raise BenchError(f"authority trees may not contain symlinks: {child}")
        relative = child.relative_to(path).as_posix().encode("utf-8")
        content = child.read_bytes()
        payload.update(len(relative).to_bytes(8, "big"))
        payload.update(relative)
        payload.update(len(content).to_bytes(8, "big"))
        payload.update(content)
    return payload.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def compact_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")[:18] + "Z"


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchError(f"cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise BenchError(f"JSON document must be an object: {path}")
    return value


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
    temporary.replace(path)


def schema_registry() -> Registry:
    registry = Registry()
    schema_paths = list(SCHEMA_ROOT.glob("*.schema.json"))
    schema_paths.extend(
        SHARED_SCHEMA_ROOT / name
        for name in (
            "direct_route_assessment.schema.json",
            "pplan_routing_assessment.schema.json",
        )
    )
    for path in sorted(schema_paths):
        document = load_json(path)
        schema_id = document.get("$id")
        if not isinstance(schema_id, str) or not schema_id:
            raise BenchError(f"schema has no $id: {path}")
        resource = Resource.from_contents(document)
        registry = registry.with_resource(schema_id, resource)
        registry = registry.with_resource(path.resolve().as_uri(), resource)
    return registry


def schema_errors(document: dict[str, Any], schema_name: str) -> list[str]:
    path = SCHEMA_ROOT / schema_name
    if not path.is_file():
        return [f"schema is missing: {schema_name}"]
    schema = load_json(path)
    validator_class = validator_for(schema)
    validator_class.check_schema(schema)
    validator = validator_class(schema, registry=schema_registry())
    return [
        "$" + "".join(f"[{part!r}]" for part in error.path) + f": {error.message}"
        for error in sorted(validator.iter_errors(document), key=lambda item: list(item.path))
    ]


def require_schema(document: dict[str, Any], schema_name: str, label: str) -> None:
    errors = schema_errors(document, schema_name)
    if errors:
        raise BenchError(f"{label} schema failed: {'; '.join(errors)}")


def safe_join(root: Path, raw: str) -> Path:
    path = (root / raw).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as exc:
        raise BenchError(f"path escapes authority root: {raw}") from exc
    return path


def copy_tree(source: Path, target: Path) -> None:
    if not source.is_dir():
        raise BenchError(f"copy source is not a directory: {source}")
    target.mkdir(parents=True, exist_ok=True)
    for item in sorted(source.rglob("*")):
        relative = item.relative_to(source)
        if any(part in AUTHORITY_EXCLUDES for part in relative.parts):
            continue
        destination = target / relative
        if item.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
        elif item.is_file():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, destination)


def git(
    cwd: Path,
    *args: str,
    check: bool = True,
    text: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(["git", "-C", str(cwd), *args], check=check, capture_output=True, text=text, env=env)


def init_snapshot(path: Path, message: str) -> dict[str, str]:
    git(path, "init", "-q")
    git(path, "config", "core.longpaths", "true")
    git(path, "config", "core.autocrlf", "false")
    git(path, "add", "--all")
    commit_environment = dict(os.environ)
    commit_environment.update(
        {
            "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
            "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
        }
    )
    git(
        path,
        "-c",
        "user.name=pbench-controller",
        "-c",
        "user.email=pbench@invalid",
        "commit",
        "-q",
        "-m",
        message,
        env=commit_environment,
    )
    commit = git(path, "rev-parse", "HEAD").stdout.strip()
    tree = git(path, "rev-parse", "HEAD^{tree}").stdout.strip()
    return {"commit": commit, "tree": tree}


def freeze_suite(run_root: Path) -> dict[str, Any]:
    target = run_root / "suite-snapshot"
    copy_tree(BENCH_ROOT, target)
    entrypoint = target / "entrypoint/SKILL.md"
    entrypoint.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / ".agents/skills/pbench/SKILL.md", entrypoint)
    snapshot_git = init_snapshot(target, "Freeze pbench suite")
    source_commit = git(REPO_ROOT, "rev-parse", "HEAD").stdout.strip()
    source_status = git(REPO_ROOT, "status", "--porcelain=v1", "--", ".agents/skills/_pflow_bench", ".agents/skills/pbench").stdout.strip()
    identity = {
        "source_commit": source_commit,
        "source_tree": git(REPO_ROOT, "rev-parse", f"{source_commit}^{{tree}}").stdout.strip(),
        "source_clean": not bool(source_status),
        "snapshot_commit": snapshot_git["commit"],
        "snapshot_tree": snapshot_git["tree"],
        "suite_manifest_sha256": file_digest(target / "suite.json"),
        "authority_tree_sha256": path_digest(target),
        "controller_sha256": path_digest(target / "scripts"),
        "entrypoint_sha256": file_digest(entrypoint),
    }
    identity["identity_sha256"] = digest_value(identity)
    return identity


def _copy_candidate_worktree(prefixes: list[str], target: Path) -> None:
    for prefix in prefixes:
        source = safe_join(REPO_ROOT, prefix)
        if not source.exists():
            raise BenchError(f"allowlisted candidate path is missing: {prefix}")
        if source.is_dir():
            for item in sorted(path for path in source.rglob("*") if path.is_file()):
                relative = item.relative_to(source)
                if any(part in CANDIDATE_EXCLUDES for part in relative.parts) or item.suffix in {".pyc", ".pyo"}:
                    continue
                destination = target / prefix / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, destination)
        elif source.is_file():
            destination = target / prefix
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)


def _copy_candidate_ref(candidate_ref: str, prefixes: list[str], target: Path) -> None:
    resolved = git(REPO_ROOT, "rev-parse", f"{candidate_ref}^{{commit}}").stdout.strip()
    listed = git(REPO_ROOT, "ls-tree", "-r", "--name-only", resolved, "--", *prefixes).stdout.splitlines()
    if not listed:
        raise BenchError(f"candidate ref has no allowlisted files: {candidate_ref}")
    for raw in listed:
        if any(part in CANDIDATE_EXCLUDES for part in Path(raw).parts) or Path(raw).suffix in {".pyc", ".pyo"}:
            continue
        destination = target / raw
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = git(REPO_ROOT, "show", f"{resolved}:{raw}", text=False).stdout
        destination.write_bytes(content)


def freeze_candidate(run_root: Path, candidate_ref: str, suite: dict[str, Any]) -> dict[str, Any]:
    prefixes = list(suite["candidate_allowlist"])
    forbidden = list(suite["candidate_forbidden"])
    for left in prefixes:
        for right in forbidden:
            if left == right or left.startswith(right + "/") or right.startswith(left + "/"):
                raise BenchError(f"suite/candidate authority overlap: {left} <-> {right}")
    resolved = git(REPO_ROOT, "rev-parse", f"{candidate_ref}^{{commit}}").stdout.strip()
    status = git(REPO_ROOT, "status", "--porcelain=v1", "--", *prefixes).stdout.strip()
    synthetic = candidate_ref == "HEAD" and bool(status)
    target = run_root / "candidate-snapshots" / hashlib.sha256((candidate_ref + resolved + status).encode()).hexdigest()[:12]
    target.mkdir(parents=True, exist_ok=False)
    if synthetic:
        _copy_candidate_worktree(prefixes, target)
    else:
        _copy_candidate_ref(resolved, prefixes, target)
    for forbidden_path in forbidden:
        if (target / forbidden_path).exists():
            raise BenchError(f"candidate snapshot contains forbidden authority: {forbidden_path}")
    snapshot_git = init_snapshot(target, "Freeze pflow candidate")
    remote = git(REPO_ROOT, "config", "--get", "remote.origin.url", check=False).stdout.strip()
    repository_identity = remote or REPO_ROOT.resolve().as_posix()
    identity = {
        "repository_identity": repository_identity,
        "candidate_ref": candidate_ref,
        "source_commit": resolved,
        "source_tree": git(REPO_ROOT, "rev-parse", f"{resolved}^{{tree}}").stdout.strip(),
        "source_clean": not bool(status),
        "synthetic": synthetic,
        "snapshot_commit": snapshot_git["commit"],
        "snapshot_tree": snapshot_git["tree"],
        "allowlisted_source_sha256": path_digest(target),
        "snapshot_path": target.relative_to(REPO_ROOT).as_posix(),
        "excluded_path_parts": sorted(CANDIDATE_EXCLUDES),
    }
    identity["identity_sha256"] = digest_value({key: value for key, value in identity.items() if key != "snapshot_path"})
    return identity


def detect_reference_isolation(reference_root: Path, execution_root: Path) -> dict[str, Any]:
    attestation_raw = os.environ.get("PBENCH_ISOLATION_ATTESTATION")
    if not attestation_raw:
        return {
            "enforced": False,
            "capability": "unavailable",
            "evidence": "No platform isolation attestation was supplied; the disposable repositories and controller snapshot share a readable workspace.",
        }
    attestation_path = Path(attestation_raw).resolve()
    try:
        attestation = load_json(attestation_path)
        declared_reference = Path(attestation["reference_root"]).resolve()
        declared_execution = Path(attestation["execution_root"]).resolve()
        capability = attestation["capability"]
        if attestation.get("enforced") is not True:
            raise BenchError("isolation attestation is not enforced")
        if capability not in {"filesystem_boundary", "workspace_boundary"}:
            raise BenchError("isolation attestation has an unsupported capability")
        if declared_reference != reference_root.resolve() or declared_execution != execution_root.resolve():
            raise BenchError("isolation attestation roots do not match this run")
        if declared_reference == declared_execution or declared_reference in declared_execution.parents or declared_execution in declared_reference.parents:
            raise BenchError("isolation attestation roots overlap")
        proof = str(attestation.get("proof", "")).strip()
        if not proof:
            raise BenchError("isolation attestation lacks proof")
        return {"enforced": True, "capability": capability, "evidence": proof}
    except (BenchError, KeyError, OSError) as exc:
        return {"enforced": False, "capability": "unavailable", "evidence": f"Isolation attestation rejected: {exc}"}


def environment_identity(reference_root: Path, execution_root: Path) -> dict[str, Any]:
    try:
        git_version = subprocess.run(["git", "--version"], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        git_version = "unavailable"
    capacity_raw = os.environ.get("CODEX_AGENT_CAPACITY")
    capacity = int(capacity_raw) if capacity_raw and capacity_raw.isdigit() else None
    environment = {
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "machine": platform.machine() or "unavailable",
        "processor": platform.processor() or "unavailable",
        "cpu_count": os.cpu_count(),
        "git": git_version,
        "agent_capacity": capacity,
        "model_availability": "validated_at_skill_dispatch",
        "reference_isolation": detect_reference_isolation(reference_root, execution_root),
    }
    environment["identity_sha256"] = digest_value(environment)
    return environment


def runtime_preflight() -> dict[str, Any]:
    minimum_python = (3, 9)
    configured = os.environ.get("CODEX_WORKSPACE_PYTHON")
    source = "CODEX_WORKSPACE_PYTHON"
    config_path = REPO_ROOT / ".codex/python-runtime.json"
    if not configured and config_path.is_file():
        try:
            configured = str(load_json(config_path).get("python_executable", ""))
            source = ".codex/python-runtime.json"
        except BenchError as exc:
            return {
                "ok": False,
                "source": ".codex/python-runtime.json",
                "executable": None,
                "version": None,
                "minimum_version": ".".join(map(str, minimum_python)),
                "version_supported": False,
                "required_modules": ["jsonschema", "referencing", "filelock"],
                "missing_modules": [],
                "reason": str(exc),
                "identity_sha256": digest_value({"source": ".codex/python-runtime.json", "reason": str(exc)}),
            }
    if not configured:
        configured = sys.executable
        source = "controller_invocation"
    executable = Path(configured).absolute()
    required = ["jsonschema", "referencing", "filelock"]
    if not executable.is_file():
        payload = {
            "ok": False,
            "source": source,
            "executable": str(executable),
            "version": None,
            "minimum_version": ".".join(map(str, minimum_python)),
            "version_supported": False,
            "required_modules": required,
            "missing_modules": required,
            "reason": "configured Python executable does not exist",
        }
        payload["identity_sha256"] = digest_value(payload)
        return payload
    probe = (
        "import importlib.util,json,sys;"
        f"mods={required!r};"
        "print(json.dumps({'executable':sys.executable,'version':sys.version.split()[0],"
        "'version_info':list(sys.version_info[:3]),"
        "'missing_modules':[m for m in mods if importlib.util.find_spec(m) is None]},sort_keys=True))"
    )
    completed = subprocess.run(
        [str(executable), "-c", probe],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        observed = json.loads(completed.stdout) if completed.returncode == 0 else {}
    except json.JSONDecodeError:
        observed = {}
    missing = observed.get("missing_modules") if isinstance(observed.get("missing_modules"), list) else required
    version_info = observed.get("version_info")
    version_supported = (
        isinstance(version_info, list)
        and len(version_info) >= 2
        and tuple(version_info[:2]) >= minimum_python
    )
    ok = completed.returncode == 0 and not missing and version_supported
    payload = {
        "ok": ok,
        "source": source,
        "executable": str(executable),
        "version": observed.get("version"),
        "minimum_version": ".".join(map(str, minimum_python)),
        "version_supported": version_supported,
        "required_modules": required,
        "missing_modules": missing,
        "reason": "ok" if ok else (
            completed.stderr.strip()
            or ("configured Python version is unsupported" if not version_supported else "configured Python runtime lacks required modules")
        ),
    }
    payload["identity_sha256"] = digest_value(payload)
    return payload


def capacity_snapshot(requested: int) -> dict[str, Any]:
    if requested < 1:
        raise BenchError("requested concurrency must be positive")

    def optional_nonnegative(name: str) -> int | None:
        raw = os.environ.get(name)
        if raw is None or raw == "":
            return None
        if not raw.isdigit():
            raise BenchError(f"{name} must be a non-negative integer")
        return int(raw)

    total = optional_nonnegative("CODEX_AGENT_CAPACITY")
    available = optional_nonnegative("CODEX_AGENT_AVAILABLE_SLOTS")
    active = optional_nonnegative("CODEX_AGENT_ACTIVE")
    retained = optional_nonnegative("CODEX_AGENT_RETAINED")
    if available is None and total is not None and active is not None:
        available = max(0, total - active - (retained or 0))
    schedulable = available if available is not None else total
    planned = requested if schedulable is None else min(requested, schedulable)
    degraded = schedulable is not None and planned < requested
    return {
        "requested": requested,
        "planned": planned,
        "available_slots": available,
        "total_capacity": total,
        "active_slots": active,
        "retained_completed_slots": retained,
        "reap_supported": os.environ.get("CODEX_AGENT_REAP_SUPPORTED", "").lower() in {"1", "true", "yes"},
        "degraded": degraded,
        "reason": (
            "capacity_unobservable"
            if schedulable is None
            else (
                "spawn_capacity_blocked"
                if schedulable == 0
                else ("capacity_degraded" if degraded else "capacity_available")
            )
        ),
    }


def validate_configuration(configuration: dict[str, Any], suite: dict[str, Any]) -> list[str]:
    errors = schema_errors(configuration, "configuration.schema.json")
    if errors:
        return errors
    for role, setting in configuration["roles"].items():
        if role not in suite["role_envelopes"]:
            errors.append(f"unsupported role envelope: {role}")
        if setting["model"] not in suite["supported_models"]:
            errors.append(f"unsupported model for {role}: {setting['model']}")
        if setting["effort"] not in suite["supported_efforts"]:
            errors.append(f"unsupported effort for {role}: {setting['effort']}")
    return errors


def configuration_digest(configuration: dict[str, Any], candidate_digest: str) -> str:
    return digest_value({"configuration": configuration, "candidate": candidate_digest})


def deterministic_matrix(configurations: list[dict[str, Any]], seed: int) -> list[dict[str, Any]]:
    decorated = [(digest_value(item), item) for item in configurations]
    decorated.sort(key=lambda pair: pair[0])
    random.Random(seed).shuffle(decorated)
    return [item for _, item in decorated]


def expand_search_space(base: dict[str, Any], search: dict[str, Any]) -> list[dict[str, Any]]:
    require_schema(search, "search-space.schema.json", "search space")
    keys = sorted(search["parameters"])
    configurations: list[dict[str, Any]] = []
    for index, values in enumerate(itertools.product(*(search["parameters"][key] for key in keys)), start=1):
        candidate = json.loads(json.dumps(base))
        candidate["configuration_id"] = f"tune-{index:03d}"
        candidate["repetitions"] = search["quick_repetitions"]
        for key, value in zip(keys, values):
            parts = key.split(".")
            cursor = candidate
            for part in parts[:-1]:
                cursor = cursor[part]
            cursor[parts[-1]] = value
        configurations.append(candidate)
    ordered = deterministic_matrix(configurations, search["seed"])
    return ordered[: search["max_configurations"]]


def median_and_mad(values: Iterable[float]) -> dict[str, float] | None:
    data = list(values)
    if not data:
        return None
    median = statistics.median(data)
    return {
        "minimum_ms": min(data),
        "maximum_ms": max(data),
        "median_ms": median,
        "mad_ms": statistics.median(abs(value - median) for value in data),
    }


def geometric_mean(values: Iterable[float]) -> float | None:
    data = [value for value in values if value > 0]
    if not data:
        return None
    return math.exp(sum(math.log(value) for value in data) / len(data))


def successive_halving_order(scores: dict[str, tuple[int, float, float]], keep: int | None = None) -> list[str]:
    """Order eligible configs by levels, speed, then context efficiency."""
    ordered = sorted(scores, key=lambda key: (-scores[key][0], -scores[key][1], -scores[key][2], key))
    if keep is None:
        keep = max(1, math.ceil(len(ordered) / 2))
    return ordered[:keep]
