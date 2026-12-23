"""Bind host analysis of the selected specifications and execution plans to staging."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from library_change import text_field
from library_text import fingerprint, sha
from native_spec import ASSETS, CONSTITUTION, trusted_assets
from rflow_config import parse_mapping


SKILL = ".agents/skills/speckit-analyze/SKILL.md"
CHECK = ".specify/scripts/python/check_prerequisites.py"
# Spec Kit v1.5.1 Codex/Python. Analysis is independent of native authoring.
ANALYZE = {SKILL: "21afee3e0bdb2b35dc85dbdbfeb9359f9b2cf017ff03d0cc127732453a2f0d45",
           CHECK: ASSETS[CHECK], ".specify/scripts/python/common.py": ASSETS[".specify/scripts/python/common.py"]}


def candidate(project, index):
    plan = f"{project.specs}/{index['feature']}/plan.md"
    return index["task_source"] == "tasks.md" and plan in index["source_hashes"]


def native_digest(index):
    return fingerprint([ANALYZE, index["spec_sha256"]])


def native_context(project, feature, kit):
    """Prepare a disposable read-only skill context and run the upstream prerequisite once."""
    index = project.snapshot(feature)
    if index["blockers"] or index != project.read_index(feature) or not candidate(project, index):
        raise ValueError("Native Analyze needs a current feature with plan.md and selected tasks.md")
    inputs = trusted_assets(project.root, kit, ANALYZE)
    folder = f"{project.specs}/{feature}"
    for name, digest in index["source_hashes"].items():
        if name == project.policy["constitution"]:
            target = CONSTITUTION
        elif name.startswith(folder + "/"):
            target = name
        else:
            continue
        data = project.path(name).read_bytes()
        if sha(data) != digest or target in inputs:
            raise ValueError(f"Changed or conflicting Analyze input: {name}")
        inputs[target] = data

    tmp = project.path(project.config["paths"]["runtime"] + "/tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="analyze-", dir=tmp))
    for name, data in inputs.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    env = dict(os.environ, SPECIFY_INIT_DIR=str(root), SPECIFY_FEATURE_DIRECTORY=folder,
               SPECIFY_FEATURE_NO_PERSIST="1", SPECIFY_FEATURE=feature)
    command = [sys.executable, "-I", "-B", CHECK, "--json", "--require-spec", "--require-tasks", "--include-tasks"]
    try:
        result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Analyze prerequisite timed out") from exc
    if result.returncode:
        raise ValueError(f"Analyze prerequisite failed: {result.stderr.strip()}")
    context = json.loads(result.stdout)
    if context["FEATURE_DIR"] != str(root / folder) or "tasks.md" not in context["AVAILABLE_DOCS"]:
        raise ValueError("Analyze prerequisite returned unexpected feature or tasks")
    return {"stage": root.relative_to(project.root).as_posix(), "skill": SKILL,
            "spec_sha256": index["spec_sha256"], "native_sha256": native_digest(index),
            "prerequisite": context, "state": "awaiting native analysis"}


class AnalysisRequired(ValueError):
    def __init__(self, request, blockers):
        self.request = request
        self.blockers = blockers
        super().__init__(f"Stale or missing semantic clearance at {request['path']}. "
                         f"Review with rplanspecs. {' '.join(blockers)}")


def fields(record, required, label):
    if not isinstance(record, dict) or set(record) != set(required):
        raise ValueError(f"Expected {label} fields: {sorted(required)}")


def validate(report, request, candidates, sources):
    fields(report, ("inputs_sha256", "reviewer", "plans", "tasks", "consistency", "findings"), "analysis")
    if report["inputs_sha256"] != request["inputs_sha256"]:
        raise ValueError("Stale analysis. Review the current inputs.")
    text_field(report, "reviewer")
    text_field(report, "consistency")
    fields(report["plans"], request["plans"], "reviewed plan")
    for plan in request["plans"]:
        text_field(report["plans"], plan)
    fields(report["tasks"], candidates, "task provenance")
    for feature, index in candidates.items():
        entry = report["tasks"][feature]
        if isinstance(entry, dict) and "non_native" in entry:
            fields(entry, ("non_native",), feature)
            text_field(entry, "non_native")
        else:
            fields(entry, ("native_sha256", "provenance", "result"), feature)
            if entry["native_sha256"] != native_digest(index):
                raise ValueError(f"Missing or stale native Analyze context for {feature}")
            text_field(entry, "provenance")
            text_field(entry, "result")

    blockers = []
    findings = report["findings"]
    if not isinstance(findings, dict):
        raise ValueError("Expected analysis findings keyed by ID")
    for key, finding in findings.items():
        if not key.strip() or not isinstance(finding, dict):
            raise ValueError("Expected a finding ID and mapping")
        level = text_field(finding, "severity")
        if level not in ("critical", "high", "medium", "low"):
            raise ValueError(f"Invalid severity for {key}")
        details = {k: v for k, v in finding.items() if k != "disposition"}
        fields(details, ("severity", "summary", "evidence", "recommendation"), key)
        summary = text_field(finding, "summary")
        text_field(finding, "recommendation")
        refs = finding["evidence"]
        if not isinstance(refs, dict) or not refs or refs.keys() - sources:
            raise ValueError(f"{key} needs evidence from reviewed files")
        for path in refs:
            text_field(refs, path)

        if level == "high":
            digest = fingerprint([request["inputs_sha256"], key, details])
            if "disposition" in finding:
                decision = finding["disposition"]
                fields(decision, ("authority", "reason", "reference", "digest"), "high disposition")
                for field in ("authority", "reason", "reference"):
                    text_field(decision, field)
                if decision["digest"] != digest:
                    raise ValueError(f"Stale disposition for {key}. Obtain a new owner decision.")
                continue
            request.setdefault("high", {})[key] = digest
        elif "disposition" in finding:
            raise ValueError("Only high severity findings permit a disposition")
        if level in ("critical", "high"):
            blockers.append(f"{key} ({level}): {summary}")
    return blockers


def review(project, identity, owners, plans, waves):
    indexes = {index["feature"]: index for index in owners.values()}
    candidates = {f: i for f, i in indexes.items() if candidate(project, i)}
    digest = fingerprint(["analysis-v1", identity, ANALYZE if candidates else None])
    path = f"{project.prompts}/flowspecs/.analysis/{digest}.yml"
    request = {"path": path, "inputs_sha256": digest, "task_provenance": sorted(candidates),
               "waves": [wave["chunk_ids"] for wave in waves],
               "features": {f: i["spec_sha256"] for f, i in indexes.items()},
               "plans": {binding["path"]: binding["sha256"] for binding, _ in plans.values()}}
    location = project.path(path)
    if not location.exists():
        raise AnalysisRequired(request, ["Semantic analysis required"])
    data = location.read_bytes()
    report = parse_mapping(data.decode("utf-8"), path)
    sources = {name for index in indexes.values() for name in index["source_hashes"]}
    blockers = validate(report, request, candidates, sources | request["plans"].keys())
    if blockers:
        raise AnalysisRequired(request, blockers)
    return {"path": path, "inputs_sha256": digest, "sha256": sha(data)}, data
