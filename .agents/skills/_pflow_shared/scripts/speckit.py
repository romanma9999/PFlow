"""Read Spec Kit features, derive FlowSpec indexes and guard SpecExec staging."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.dont_write_bytecode = True

import yaml

from pflow_yaml import safe_load
from pflow_config import ROOT, contained, read_mapping, resolve, specification_settings

sys.path.insert(0, str(ROOT / ".agents/skills/pplan/scripts"))
import validate_plan_shape as shape
from validate_flowspec_workflow import CheckFailure, validate_wave_architecture


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(document):
    return sha(json.dumps(document, sort_keys=True, separators=(",", ":")).encode())


def dump(document):
    return yaml.safe_dump(document, sort_keys=False, width=120).encode()


def slug(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name):
        raise ValueError(f"Expected a feature, chunk or stage ID, got {name!r}")
    return name


def unique_names(values, label):
    if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values) or len(set(values)) != len(values):
        raise ValueError(f"{label} must be a list of unique IDs")
    return values


def markdown(text):
    """Ignore comments and fenced examples without changing source line numbers."""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    fence = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = None
            continue
        block = re.match(r"(`{3,}|~{3,})", line)
        if block:
            fence = block[1]
            continue
        yield number, line
    if fence:
        raise ValueError("Unclosed Markdown fence")


def trace_items(spec, tasks):
    items = {}
    story = None
    scenario = 0

    def record(key, path, number, line, **fields):
        if key in items:
            raise ValueError(f"Duplicate {key} at {path}:{number}")
        items[key] = {"file": path, "line": number, "sha256": sha(line.encode()), **fields}

    for number, line in markdown(spec):
        if re.match(r"^#{1,3}\s", line):
            story = None
        heading = re.match(r"^#{2,4}\s+User Story\s+(\d+)\b", line, re.I)
        requirement = re.match(r"^(?:[-*+]\s+)?(?:\*\*)?((?:FR|SC|NFR)-\d+)(?:\*\*)?:\s*(.+)", line)
        if heading:
            story = "US" + heading[1]
            scenario = 0
            record(story, "spec.md", number, line)
        elif requirement:
            record(requirement[1], "spec.md", number, line)
        elif re.match(r"^(?:[-*+]\s+)?(?:\*\*)?(?:FR|NFR|SC)-\d+", line):
            raise ValueError(f"Malformed requirement or success criterion at spec.md:{number}")
        elif story and re.match(r"^(?:\d+[.)]|[-*])\s+(?:\*\*)?Given\b", line, re.I):
            scenario += 1
            record(f"{story}.S{scenario}", "spec.md", number, line, story=story)
    for prefix in ("FR-", "SC-"):
        if not any(key.startswith(prefix) for key in items):
            raise ValueError(f"spec.md needs numbered {prefix} entries")
    if tasks is not None:
        count = 0
        for number, line in markdown(tasks):
            if not re.match(r"^[-*+]\s+\[[ xX]\]", line):
                continue
            task = re.match(r"^[-*+]\s+\[([ xX])\]\s+(T\d+)\s+(.+)", line)
            if not task:
                raise ValueError(f"Expected a task ID at tasks.md:{number}")
            link = re.search(r"\[(US\d+)\]", task[3])
            if link and link[1] not in items:
                raise ValueError(f"{task[2]} references unknown {link[1]}")
            record(task[2], "tasks.md", number, line, story=link[1] if link else None,
                   parallel_hint="[P]" in task[3], checked=task[1].lower() == "x")
            count += 1
        if not count:
            raise ValueError("tasks.md has no numbered checklist tasks")
    return items


def chunk_map(mapping, feature, items):
    if mapping is None:
        mapping = {feature: {"covers": list(items)}}
    covered = set()
    for chunk, fields in mapping.items():
        slug(chunk)
        if not isinstance(fields, dict) or set(fields) - {"covers", "depends_on", "resources"}:
            raise ValueError(f"Invalid chunk {chunk}")
        covers = unique_names(fields.get("covers"), "covers")
        if not covers or covered.intersection(covers):
            raise ValueError(f"Empty or duplicate ownership in {chunk}")
        covered.update(covers)
        for name in unique_names(fields.get("depends_on", []), "depends_on"):
            if slug(name) == chunk:
                raise ValueError(f"{chunk} depends on itself")
        unique_names(fields.get("resources", []), "resources")
    if covered != set(items):
        raise ValueError(f"Missing or unknown coverage IDs: {sorted(covered ^ set(items))}")
    return mapping


def edit_tasks(index, data, tasks, reverse=False):
    lines = data.splitlines(keepends=True)
    before, after = (b"x", b" ") if reverse else (b" ", b"x")
    for task in unique_names(tasks, "updates"):
        if not re.fullmatch(r"T\d+", task) or task not in index["items"] or index["items"][task]["checked"]:
            raise ValueError("Invalid task progress ID")
        pos = index["items"][task]["line"] - 1
        match = re.match(rb"^(?:\xef\xbb\xbf)?[ \t]*[-*+]\s+\[([ x])\]\s+" + task.encode() + rb"\s",
                         lines[pos] if 0 <= pos < len(lines) else b"")
        if not match or match[1] != before:
            raise ValueError(f"Ambiguous or changed checkbox for {task}")
        lines[pos] = lines[pos][:match.start(1)] + after + lines[pos][match.end(1):]
    return b"".join(lines)


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        config = resolve(self.root)
        if not config["features"]["specifications"]:
            raise ValueError("Enable features.specifications in pflow.yml first")
        self.policy = specification_settings(config)
        self.specs = config["paths"]["specs"]
        self.prompts = config["paths"]["prompts"]
        self.runtime = config["paths"]["runtime"]
        self.limit = config["execution"]["max_concurrency"]

    def path(self, name):
        return contained(self.root, name)

    def folder(self, feature):
        return f"{self.prompts}/flowspecs/{slug(feature)}"

    def progress_path(self, index):
        return self.path(f"{self.folder(index['feature'])}/task-progress-{index['spec_sha256']}.json")

    def progress(self, feature, data):
        """Reverse only recorded checkbox edits and prove byte equality to the original."""
        index = self.read_index(feature)
        if not index or not self.progress_path(index).exists():
            return data, []
        events = json.loads(self.progress_path(index).read_bytes())
        if not isinstance(events, list) or not events:
            raise ValueError("Invalid task progress history")
        for event in events:
            if not isinstance(event, dict) or event.get("approval") != fingerprint(
                    {k: v for k, v in event.items() if k != "approval"}):
                raise ValueError("Changed task progress record")
        if sha(data) != events[-1]["after"]:
            if sha(data) == index["source_hashes"][f"{self.specs}/{feature}/tasks.md"]:
                raise ValueError("Task progress reverted. Review source and progress history.")
            return data, []  # External edit. Normal source invalidation applies.
        for event in reversed(events):
            if event["after"] != sha(data) or event["spec"] != index["spec_sha256"]:
                raise ValueError("Broken task progress chain")
            data = edit_tasks(index, data, event["tasks"], reverse=True)
            if sha(data) != event["before"]:
                raise ValueError("Invalid task progress digest")
        if sha(data) != index["source_hashes"][f"{self.specs}/{feature}/tasks.md"]:
            raise ValueError("Progress does not restore the original tasks.md")
        return data, events

    def task_preview(self, stage, expected, feature, chunk, run_path, tasks, batch=None):
        from execution_runtime import (validate_execution_run, validate_batch_run, read_json,
                                       ExecutionValidationError)
        mode = self.policy.get("task_sync", "disabled")
        if mode == "disabled":
            raise ValueError("Task updates disabled. Configure specifications.task_sync in pflow.yml")
        if not expected or not tasks:
            raise ValueError("Provide the original stage digest and explicit task IDs")
        checked = self.verify(stage, expected)
        wave = next((w for w in checked["waves"] if chunk in w["chunk_ids"]), None)
        index = self.read_index(feature)
        if not wave or not index or chunk not in index["chunks"] or index["task_source"] != "tasks.md":
            raise ValueError("Expected one staged chunk with numbered tasks")
        binding, plan = self.plan(index, chunk)
        metadata = wave["plan_copy_metadata_paths"][wave["chunk_ids"].index(chunk)]
        copy = read_mapping(self.path(metadata))
        if any(copy.get(key) != value for key, value in binding.items()):
            raise ValueError("Wrong staged feature or plan binding")
        for task in unique_names(tasks, "tasks"):
            if task not in binding["trace"] or not re.fullmatch(r"T\d+", task):
                raise ValueError(f"Task {task} is not owned by this chunk")
        try:
            run = read_json(self.path(run_path))
            validate_execution_run(run, repo_root=self.root)
            if run["outcome"] != "accepted" or run_path != run["run_folder"] + "/run.json":
                raise ValueError("Need canonical, accepted execution run")
            child = len(wave["chunk_ids"]) > 1
            if child != (run["execution_kind"] == "child_plan"):
                raise ValueError("Run kind does not match wave")
            if child:
                if not batch:
                    raise ValueError("Provide the accepted integrated batch run")
                parent = read_json(self.path(batch))
                validate_batch_run(parent, repo_root=self.root)
                if (parent["outcome"] != "accepted" or batch != parent["run_folder"] + "/run.json"
                        or parent["source_order"] != wave["chunk_ids"]
                        or not any(c["run_ref"] == run_path and c["child_id"] == chunk for c in parent["children"])):
                    raise ValueError("Missing matching accepted batch")
        except ExecutionValidationError as exc:
            raise ValueError(f"Invalid completion evidence: {exc}") from exc
        acceptance = run["acceptance"]
        def evidence(kind):
            raw = self.path(acceptance[f"judge_{kind}_ref"]).read_bytes()
            if sha(raw) != acceptance[f"judge_{kind}_digest"]:
                raise ValueError(f"Changed judge {kind}")
            return json.loads(raw)

        assignment = evidence("assignment")
        result = evidence("result")
        ledger, _ = shape.parse_criteria_ledger(plan.decode(), binding["path"])
        projection = shape.assignment_projection(ledger)
        marker = f"PFlow stage {expected} chunk {chunk} plan {binding['sha256']}"
        if ([i for i in assignment["instructions"] if i.startswith("PFlow stage ")] != [marker]
                or any(assignment[k] != projection[k] for k in
                       ("acceptance_criteria", "required_checks", "run_scoped_check_ids"))):
            raise ValueError("Judge assignment must bind the exact stage, plan and criteria")
        verdict = result["verdict_payload"]
        satisfied = {c["criterion_id"] for c in verdict["criterion_evidence"] if c["status"] == "satisfied"}
        passed = {c["check_id"] for c in verdict["check_results"] if c["status"] == "passed"}
        for task in tasks:
            for criterion, checks in binding["trace"][task].items():
                if criterion not in satisfied or not checks or not set(checks) <= passed:
                    raise ValueError(f"Incomplete candidate evidence for {task}")
        name = f"{self.specs}/{feature}/tasks.md"
        data = self.path(name).read_bytes()
        original, events = self.progress(feature, data)
        if sha(original) != index["source_hashes"][name]:
            raise ValueError("Concurrent tasks.md edit")
        done = {t for e in events for t in e["tasks"]}
        pending = sorted(t for t in tasks if t not in done and not index["items"][t]["checked"])
        updated = edit_tasks(index, data, pending)
        event = {"mode": mode, "stage": expected, "chunk": chunk, "plan": binding["sha256"],
                 "spec": index["spec_sha256"], "tasks": pending, "path": name,
                 "before": sha(data), "after": sha(updated), "run": run_path,
                 "candidate": run["candidate"]["candidate_commit"], "judge": acceptance["judge_result_digest"]}
        if child:
            event.update(batch=batch, integrated_judge=parent["acceptance"]["judge_result_digest"])
        return event, updated, self.progress_path(index), events

    def sync_tasks(self, *args, apply=False, authorize=None):
        from filelock import FileLock
        event, updated, journal, events = self.task_preview(*args)
        preview = {**event, "approval": fingerprint(event), "applied": False}
        if not apply or not event["tasks"]:
            return preview
        if (event["mode"] == "manual" or authorize is not None) and authorize != preview["approval"]:
            raise ValueError("Review the preview and provide --authorize with its approval digest")
        lock = self.path(f"{self.runtime}/task-sync.lock")
        lock.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(str(lock), timeout=5):
            fresh = Project(self.root)
            if fresh.task_preview(*args) != (event, updated, journal, events):
                raise ValueError("Synchronization inputs changed. Preview again")
            target = self.path(event["path"])
            previous = journal.read_bytes() if events else None
            record = json.dumps([*events, {**event, "approval": preview["approval"]}], indent=2).encode() + b"\n"
            write(journal, record, replace=bool(events))
            try:
                write(target, updated, replace=True, expected=event["before"])
            except (OSError, ValueError):
                if journal.read_bytes() == record:
                    if previous is None:
                        journal.unlink()
                    else:
                        write(journal, previous, replace=True)
                raise
        return {**preview, "applied": True}

    def snapshot(self, feature):
        folder = self.folder(feature)
        base = f"{self.specs}/{feature}"
        hashes = {}
        blockers = []

        def source(name, required=False):
            path = self.path(name)
            if not required and not path.exists():
                return None
            if not path.is_file():
                raise ValueError(f"Missing or invalid Spec Kit file: {name}")
            data = path.read_bytes()
            if name == f"{base}/tasks.md":
                data, _ = self.progress(feature, data)
            hashes[name] = sha(data)
            if path.suffix.lower() != ".md":
                return None
            text = data.decode("utf-8-sig")
            if not text.strip():
                raise ValueError(f"Empty Spec Kit document: {name}")
            for number, line in markdown(text):
                if re.search(r"\[NEEDS CLARIFICATION\b|\[CONSTITUTION CONFLICT\b|"
                             r"constitution check\W+(?:fail(?:ed)?|blocked)\b", line, re.I):
                    blockers.append(f"{name}:{number} unresolved clarification or constitution conflict")
            return text

        spec = source(f"{base}/spec.md", True)
        mode = self.policy["task_source"]
        tasks = None if mode == "derive" else source(f"{base}/tasks.md", mode == "required")
        for doc in ("plan.md", "research.md", "data-model.md", "quickstart.md"):
            source(f"{base}/{doc}")
        source(self.policy["constitution"])
        contracts = self.path(f"{base}/contracts")
        if contracts.exists():
            if not contracts.is_dir():
                raise ValueError("Expected a contracts directory")
            for path in sorted(contracts.rglob("*")):
                if path.is_symlink() or not path.is_dir():
                    source(path.relative_to(self.root).as_posix(), True)
        items = trace_items(spec, tasks)
        mapping = self.path(f"{folder}/chunks.yml")
        chunks = chunk_map(read_mapping(mapping) if mapping.exists() else None, feature, items)
        index = {"version": 1, "provider": "speckit", "feature": feature,
                 "policy_sha256": fingerprint({k: v for k, v in self.policy.items() if k != "task_sync"}),
                 "task_source": "tasks.md" if tasks is not None else "derive",
                 "source_hashes": hashes, "items": items, "chunks": chunks, "blockers": blockers}
        index["spec_sha256"] = fingerprint(index)
        return index

    def read_index(self, feature):
        name = f"{self.folder(feature)}/index.yml"
        path = self.path(name)
        if not path.exists():
            return None
        index = read_mapping(path)
        if (index.get("feature") != feature or index.get("provider") != "speckit"
                or index.get("version") != 1 or not isinstance(index.get("items"), dict)
                or not isinstance(index.get("source_hashes"), dict)
                or not isinstance(index.get("chunks"), dict)
                or index.get("spec_sha256") != fingerprint({k: v for k, v in index.items() if k != "spec_sha256"})):
            raise ValueError(f"Invalid derived index: {name}. Preserve and review before rebuilding.")
        return index

    def sync(self, feature, action, apply=False):
        current = self.snapshot(feature)
        old = self.read_index(feature)
        if action == "create" and old:
            raise ValueError("Already indexed. Use update.")
        if action == "update" and not old:
            raise ValueError("No prior index. Use create.")
        path = f"{self.folder(feature)}/index.yml"
        before = old["items"] if old else {}
        after = current["items"]
        changed = old != current
        previous_hashes = old["source_hashes"] if old else {}
        hashes = current["source_hashes"]
        impact = {"feature": feature, "index": path, "spec_sha256": current["spec_sha256"],
                  "state": "missing" if not old else "stale" if changed else "current",
                  "changed_paths": sorted(path for path in hashes.keys() | previous_hashes.keys()
                                          if hashes.get(path) != previous_hashes.get(path)),
                  "added": sorted(after.keys() - before.keys()), "removed": sorted(before.keys() - after.keys()),
                  "changed": sorted(key for key in before.keys() & after.keys()
                                    if before[key]["sha256"] != after[key]["sha256"]),
                  "affected_chunks": sorted(set((old or {}).get("chunks", {})) | set(current["chunks"])) if changed else [],
                  "blockers": current["blockers"]}
        if action == "status":
            if current["task_source"] == "tasks.md":
                raw = self.path(f"{self.specs}/{feature}/tasks.md").read_bytes()
                _, events = self.progress(feature, raw)
                impact.update(tasks_sha256=sha(raw), synchronized=[t for e in events for t in e["tasks"]])
            return {**impact, "coverage": self.coverage(current)}
        if changed and apply:
            if current["blockers"]:
                raise ValueError(str(current["blockers"]))
            write(self.path(path), dump(current), replace=bool(old))
            impact["state"] = "current"
        return impact

    def plan(self, index, chunk):
        feature = index["feature"]
        name = f"{self.folder(feature)}/plan-{chunk}.md"
        data = self.path(name).read_bytes()
        text = data.decode("utf-8")
        stamp = shape.extract_section(text, "Spec Kit Trace")
        if stamp != "- spec_sha256: " + index["spec_sha256"]:
            raise ValueError(f"{name}: missing or stale Spec Kit Trace")
        ledger, errors = shape.parse_criteria_ledger(text, name)
        errors.extend(shape.validate_context_profile(text, name))
        errors.extend(shape.validate_lifecycle(text, name))
        if not shape.CHECKBOX_RE.search(text):
            errors.append(f"{name}: no executable steps")
        if errors:
            raise ValueError("; ".join(errors))
        refs = {}
        for criterion in ledger["criteria"]:
            for item in re.findall(r"\[spec:([^\]]+)\]", criterion["source"]):
                refs.setdefault(item, {})[criterion["criterion_id"]] = criterion["check_ids"]
        missing = set(index["chunks"][chunk]["covers"]) ^ set(refs)
        if missing:
            raise ValueError(f"{name}: missing or unexpected trace IDs: {sorted(missing)}")
        return {"path": name, "sha256": sha(data), "spec_sha256": index["spec_sha256"], "trace": refs}, data

    def coverage(self, index):
        result = {}
        for chunk in index["chunks"]:
            try:
                binding, _ = self.plan(index, chunk)
                result[chunk] = {"state": "planned", **binding}
            except FileNotFoundError:
                result[chunk] = {"state": "unplanned"}
            except ValueError as exc:
                result[chunk] = {"state": "needs_review", "reason": str(exc)}
        return result

    def check_children(self, proof, plans):
        refs = set(proof["repository_evidence"])
        for item in [*proof["pairwise"], *proof["whole_set"].values(), *proof["children"]]:
            refs.update(item["evidence_refs"])
        for child in proof["children"]:
            binding, data = plans[child["plan_id"]]
            section = shape.extract_section(data.decode(), "Batch Child Metadata")
            fence = re.fullmatch(r"```yaml\s+(.+?)\s+```", section, re.S)
            expected = {key: child[key] for key in ("plan_id", "semantic_write_scopes", "artifact_outputs",
                                                    "mutable_resources", "verification_scope")}
            if not fence or safe_load(fence[1]) != {"plan_kind": "single", **expected}:
                raise ValueError(f"{child['plan_id']}: missing or mismatched Batch Child Metadata")
            criteria = {k for row in binding["trace"].values() for k in row}
            checks = {v for row in binding["trace"].values() for ids in row.values() for v in ids}
            if not criteria <= set(child["acceptance_refs"]) or not checks <= set(child["verification_refs"]):
                raise ValueError(f"{child['plan_id']}: independence proof omits traced criteria or checks")
        return {ref: sha(self.path(ref).read_bytes()) for ref in sorted(refs)}

    def build(self, features, stage_id, groups=None):
        base = f"{self.prompts}/specexec/{slug(stage_id)}"
        chunks, plans, files = {}, {}, {}
        for feature in unique_names(features, "features"):
            index = self.snapshot(feature)
            if index["blockers"] or index != self.read_index(feature):
                raise ValueError(f"Blocked or stale index for {feature}: {index['blockers']}")
            for chunk, fields in index["chunks"].items():
                if chunk in chunks:
                    raise ValueError(f"Duplicate chunk ID across features: {chunk}")
                chunks[chunk] = fields
                plans[chunk] = self.plan(index, chunk)
        if not chunks:
            raise ValueError("No chunks selected")
        if groups is None:
            groups = []
            remaining = set(chunks)
            while remaining:
                done = chunks.keys() - remaining
                ready = sorted(c for c in remaining if set(chunks[c].get("depends_on", [])) <= done)
                if not ready:
                    raise ValueError(f"Unresolved dependencies or cycle: {sorted(remaining)}")
                groups.extend([[c] for c in ready])
                remaining.difference_update(ready)
        if not isinstance(groups, list):
            raise ValueError("Expected an ordered list of waves")
        waves, completed = [], {}
        for order, group in enumerate(groups, 1):
            unique_names(group, "wave")
            wave_id = f"wave-{order:03d}"
            folder = f"{base}/waves/{wave_id}"
            required, resources, copies = set(), set(), []
            for pos, chunk in enumerate(group, 1):
                if chunk not in chunks or chunk in completed:
                    raise ValueError(f"Unknown or repeated chunk: {chunk}")
                fields = chunks[chunk]
                for dependency in fields.get("depends_on", []):
                    if dependency not in completed:
                        raise ValueError(f"{chunk} requires {dependency} in a previous wave")
                    required.add(completed[dependency])
                used = set(fields.get("resources", []))
                if resources & used:
                    raise ValueError(f"Shared resources in {wave_id}")
                resources.update(used)
                binding, data = plans[chunk]
                dest = f"{folder}/plans/{pos:02d}-{chunk}/plan-{chunk}.md"
                files[dest] = data
                copy = f"{folder}/copies/{chunk}/plan-copy.yml"
                files[copy] = dump({"chunk_id": chunk, "copied_plan_path": dest, **binding})
                copies.append(copy)
            wave = {"wave_id": wave_id, "order": order, "dependencies": sorted(required),
                    "chunk_ids": group, "plan_copy_metadata_paths": copies, "wave_safe_max_concurrency": 1}
            if len(group) > 1:
                for key, filename in (("batch_source_order", "batch-source-order.yml"),
                                      ("independence_assessment", "independence-assessment.yml")):
                    name = f"{folder}/{filename}"
                    wave[key + "_path"] = name
                    wave[key + "_sha256"] = sha(self.path(name).read_bytes())
                source = read_mapping(self.path(wave["batch_source_order_path"]))
                expected = [{"plan_id": c, "folder": f"plans/{i:02d}-{c}"} for i, c in enumerate(group, 1)]
                if source.get("children") != expected:
                    raise ValueError("Batch source order must match copied plans")
                proof = read_mapping(self.path(wave["independence_assessment_path"]))
                wave["wave_safe_max_concurrency"] = proof.get("safe_max_concurrency")
            waves.append(wave)
            completed.update(dict.fromkeys(group, wave_id))
        if completed.keys() != chunks.keys():
            raise ValueError("Wave schedule omits selected chunks")
        manifest = {"version": 1, "features": features, "waves": waves,
                    "files": {path: sha(data) for path, data in files.items()}}
        proofs = validate_wave_architecture(manifest, self.path(base), repo_root=self.root)
        for wave in waves:
            if wave["wave_id"] in proofs:
                wave["evidence"] = self.check_children(proofs[wave["wave_id"]], plans)
        if any(w["wave_safe_max_concurrency"] > self.limit for w in waves):
            raise ValueError("Wave exceeds configured concurrency. Stage sequentially.")
        files[f"{base}/spec-execution-plan.yml"] = dump(manifest)
        return files, manifest

    def stage(self, features, stage_id, groups=None, apply=False):
        files, manifest = self.build(features, stage_id, groups)
        for name in files:
            if self.path(name).exists():
                raise ValueError(f"Refusing to overwrite {name}. Choose a fresh stage ID.")
        if apply:
            for name, data in files.items():  # Publish the manifest last.
                write(self.path(name), data)
        return {"stage_sha256": fingerprint(manifest), "waves": manifest["waves"], "paths": list(files)}

    def verify(self, stage_id, expected=None):
        name = f"{self.prompts}/specexec/{slug(stage_id)}/spec-execution-plan.yml"
        saved = read_mapping(self.path(name))
        digest = fingerprint(saved)
        if expected and expected != digest:
            raise ValueError("Stage differs from recorded run. Do not resume.")
        groups = [wave["chunk_ids"] for wave in saved["waves"]]
        files, manifest = self.build(saved["features"], stage_id, groups)
        for path, data in files.items():
            if self.path(path).read_bytes() != data:
                raise ValueError(f"Stale or modified staging artifact: {path}")
        return {"stage_sha256": digest, "waves": manifest["waves"], "state": "validated"}


def write(path, data, replace=False, expected=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace:
        with path.open("xb") as stream:
            stream.write(data)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
    try:
        if expected is not None:
            if path.is_symlink() or sha(path.read_bytes()) != expected:
                raise ValueError("Concurrent source modification")
            os.chmod(temp.name, path.stat().st_mode)
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("create", "update", "status"):
        command = commands.add_parser(action)
        command.add_argument("feature")
        if action != "status":
            command.add_argument("--apply", action="store_true")
    stage = commands.add_parser("stage")
    stage.add_argument("stage_id")
    stage.add_argument("features", nargs="+")
    stage.add_argument("--waves", type=json.loads)
    stage.add_argument("--apply", action="store_true")
    for action in ("verify", "resume"):
        check = commands.add_parser(action)
        check.add_argument("stage_id")
        check.add_argument("--expected-sha256", required=action == "resume", type=slug)
    sync = commands.add_parser("sync-tasks")
    for arg in ("stage_id", "feature", "chunk", "run"):
        sync.add_argument(arg)
    sync.add_argument("--task", required=True, action="append")
    sync.add_argument("--expected-sha256", required=True)
    sync.add_argument("--batch")
    sync.add_argument("--apply", action="store_true")
    sync.add_argument("--authorize")
    args = parser.parse_args()
    try:
        project = Project(args.root)
        if args.action == "sync-tasks":
            result = project.sync_tasks(args.stage_id, args.expected_sha256, args.feature, args.chunk,
                                        args.run, args.task, args.batch, apply=args.apply, authorize=args.authorize)
        elif args.action == "stage":
            result = project.stage(args.features, args.stage_id, args.waves, args.apply)
        elif args.action in ("verify", "resume"):
            result = project.verify(args.stage_id, args.expected_sha256)
        else:
            result = project.sync(args.feature, args.action, getattr(args, "apply", False))
        print(json.dumps(result, indent=2))
        return 1 if result.get("blockers") else 0
    except (CheckFailure, ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
