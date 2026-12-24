"""Read Spec Kit features, derive FlowSpec indexes and guard SpecExec staging."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.dont_write_bytecode = True

import yaml

import spec_analysis
from library import Library
from library_text import fingerprint, sha
from rflow_yaml import safe_load
from rflow_config import ROOT, concurrency_limit, contained, provider_for, read_mapping, resolve, specification_settings

sys.path.insert(0, str(ROOT / ".agents/skills/rplan/scripts"))
import validate_plan_shape as shape
from validate_flowspec_workflow import CheckFailure, validate_wave_architecture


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


def trace_items(spec, tasks):
    # Preserve the original parser API for existing clients.
    from speckit_provider import trace_items as parse
    return parse(spec, tasks)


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


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        config = resolve(self.root)
        if not config["features"]["specifications"]:
            raise ValueError("Enable a managed library in shared rflow.yml first")
        self.config = config
        self.provider = provider_for(config)
        self.policy = specification_settings(config)
        self.specs = config["paths"]["specs"]
        self.prompts = config["paths"]["prompts"]
        self.limit = config["execution"]["max_concurrency"]

    def path(self, name):
        return contained(self.root, name)

    def folder(self, feature):
        return f"{self.prompts}/flowspecs/{slug(feature)}"

    def dependencies(self, chunks, library):
        external = {dep for fields in chunks.values() for dep in fields.get("depends_on", [])} - chunks.keys()
        if not external:
            return {}
        pins = {}
        if library.chunk_sources is None:
            library.chunk_sources = {}
            for path in sorted(self.path(f"{self.prompts}/flowspecs").glob("*/index.yml")):
                index = self.read_index(path.parent.name)
                for chunk in index["chunks"]:
                    library.chunk_sources.setdefault(chunk, []).append(index["spec_sha256"])
        for dep in external:
            revisions = library.chunk_sources.get(dep, [])
            if len(revisions) > 1:
                raise ValueError(f"Ambiguous dependency {dep}")
            if revisions:
                pins[dep] = revisions[0]
        return pins

    def snapshot(self, feature, library=None):
        folder = self.folder(feature)
        library = library or Library(self.root, self.config)
        facts = self.provider.feature(library, feature)
        items = facts["items"]
        mapping = self.path(f"{folder}/chunks.yml")
        chunks = chunk_map(read_mapping(mapping) if mapping.exists() else None, feature, items)
        index = {"version": 1, "provider": self.policy["provider"], "feature": feature,
                 "policy_sha256": fingerprint(self.policy), "chunks": chunks, **facts}
        pins = self.dependencies(chunks, library)
        if pins:
            index["reviewed_dependencies"] = pins
        index["spec_sha256"] = fingerprint(index)
        return index

    def read_index(self, feature):
        name = f"{self.folder(feature)}/index.yml"
        path = self.path(name)
        if not path.exists():
            return None
        index = read_mapping(path)
        if (index.get("feature") != feature or index.get("provider") != self.policy["provider"]
                or index.get("version") != 1 or not isinstance(index.get("items"), dict)
                or not isinstance(index.get("source_hashes"), dict)
                or not isinstance(index.get("chunks"), dict)
                or index.get("spec_sha256") != fingerprint({k: v for k, v in index.items() if k != "spec_sha256"})):
            raise ValueError(f"Invalid derived index: {name}. Preserve and review before rebuilding.")
        return index

    def sync(self, feature, action, apply=False, *, expected_digest=None):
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
            return {**impact, "coverage": self.coverage(current)}
        if action == "sync":
            # Bind review to both the old mapping and the proposed source snapshot.
            impact["sync_sha256"] = fingerprint([old["spec_sha256"] if old else None, current["spec_sha256"]])
            if apply and expected_digest != impact["sync_sha256"]:
                raise ValueError("FlowSpec preview changed or missing. Repeat sync before applying.")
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
        stamp = shape.extract_section(text, "Library Trace") or shape.extract_section(text, "Spec Kit Trace")
        if stamp != "- spec_sha256: " + index["spec_sha256"]:
            raise ValueError(f"{name}: missing or stale Spec Kit Trace")
        ledger, errors = shape.parse_criteria_ledger(text, name)
        if not errors:
            try:
                shape.plan_task(text, self.root, shape.assignment_projection(ledger)["acceptance_criteria"])
            except shape.ExecutionValidationError as exc:
                raise ValueError(f"{name}: {exc}") from exc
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

    def build(self, features, stage_id, groups=None, *, proofs_root=None, automatic=False):
        # Rebuild older named snapshots in their original format on verification.
        automatic = automatic or stage_id is None
        if automatic:
            features = sorted(slug(f) for f in unique_names(features, "features"))
        base = f"{self.prompts}/specexec/{slug(stage_id)}" if stage_id else None
        if proofs_root:
            if not self.path(proofs_root).is_relative_to(self.path(f"{self.prompts}/flowspecs")):
                raise ValueError("Reviewed wave inputs must be under the FlowSpec root")
        elif base:
            proofs_root = f"{base}/waves"
        chunks, plans, files = {}, {}, {}
        library = Library(self.root, self.config)
        owners = {}
        stale = []
        for feature in unique_names(features, "features"):
            index = self.snapshot(feature, library)
            if index["blockers"] or index != self.read_index(feature):
                stale.append((feature, index["blockers"]))
            for chunk, fields in index["chunks"].items():
                if chunk in chunks:
                    raise ValueError(f"Duplicate chunk ID across features: {chunk}")
                owners[chunk] = index
                chunks[chunk] = fields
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
        if stale:
            raise ValueError(f"Blocked or stale index for {stale}")
        for chunk, fields in chunks.items():
            plans[chunk] = self.plan(owners[chunk], chunk)
            for dep in fields.get("depends_on", []):
                if dep in owners and owners[chunk] is not owners[dep]:
                    if owners[chunk].get("reviewed_dependencies", {}).get(dep) != owners[dep]["spec_sha256"]:
                        raise ValueError(f"Review {chunk} against {dep} and reconcile the consumer")
        if not isinstance(groups, list):
            raise ValueError("Expected an ordered list of waves")
        waves, completed, inputs = [], {}, {}
        for order, group in enumerate(groups, 1):
            unique_names(group, "wave")
            wave_id = f"wave-{order:03d}"
            required, resources, copies = set(), set(), []
            for chunk in group:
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
                copies.append(f"copies/{chunk}/plan-copy.yml")
            wave = {"wave_id": wave_id, "order": order, "dependencies": sorted(required),
                    "chunk_ids": group, "plan_copy_metadata_paths": copies, "wave_safe_max_concurrency": 1}
            if len(group) > 1:
                if not proofs_root:
                    raise ValueError("Parallel waves require reviewed inputs under --proofs")
                folder = f"{proofs_root}/{wave_id}"
                for key, filename in (("batch_source_order", "batch-source-order.yml"),
                                      ("independence_assessment", "independence-assessment.yml")):
                    name = f"{folder}/{filename}"
                    wave[key + "_path"] = name
                    inputs[name] = self.path(name).read_bytes()
                    wave[key + "_sha256"] = sha(inputs[name])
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
        proofs = validate_wave_architecture({"waves": waves}, self.path(base or self.prompts), repo_root=self.root)
        for wave in waves:
            if wave["wave_id"] in proofs:
                wave["evidence"] = self.check_children(proofs[wave["wave_id"]], plans)
        for name, data in inputs.items():
            if self.path(name).read_bytes() != data:
                raise ValueError(f"Wave input changed during validation: {name}")

        manifest = {"version": 2 if automatic else 1, "features": features, "waves": waves}
        # Scope analysis to the exact sources, plans, proofs and wave order.
        inputs_digest = fingerprint({
            "features": features, "plans": {chunk: binding for chunk, (binding, _) in plans.items()},
            "waves": [{k: v for k, v in wave.items() if not k.endswith("_path")} for wave in waves],
            "policy": self.policy, "prompts": self.prompts,
        })
        review, report = spec_analysis.review(self, inputs_digest, owners, plans, waves)
        manifest["analysis"] = review
        if automatic:
            identity = fingerprint([inputs_digest, review])
            generated = f"{features[0][:48]}-{identity[:12]}"
            if stage_id and stage_id != generated:
                raise ValueError("Stale or modified stage identity")
            base = f"{self.prompts}/specexec/{generated}"
            manifest.update(inputs_sha256=identity, stage=base)

        files[f"{base}/analysis.yml"] = report
        for wave in waves:
            folder = f"{base}/waves/{wave['wave_id']}"
            for key in ("batch_source_order_path", "independence_assessment_path"):
                if key in wave and automatic:
                    source = wave[key]
                    wave[key] = f"{folder}/{Path(source).name}"
                    files[wave[key]] = inputs[source]
            copies = wave["plan_copy_metadata_paths"]
            for pos, chunk in enumerate(wave["chunk_ids"], 1):
                binding, data = plans[chunk]
                dest = f"{folder}/plans/{pos:02d}-{chunk}/plan-{chunk}.md"
                files[dest] = data
                copies[pos - 1] = f"{folder}/{copies[pos - 1]}"
                files[copies[pos - 1]] = dump({"chunk_id": chunk, "copied_plan_path": dest, **binding})
        manifest["files"] = {path: sha(data) for path, data in files.items()}
        files[f"{base}/spec-execution-plan.yml"] = dump(manifest)
        return files, manifest

    def execution_waves(self, manifest):
        # Keep proof limits in the manifest independent of dispatch capacity.
        return [dict(wave, max_concurrency=concurrency_limit(wave["wave_safe_max_concurrency"], self.limit))
                for wave in manifest["waves"]]

    def stage(self, features, stage_id=None, groups=None, apply=False, *, proofs_root=None, expected=None):
        try:
            files, manifest = self.build(features, stage_id, groups, proofs_root=proofs_root)
        except spec_analysis.AnalysisRequired as exc:
            if apply or expected is not None:
                raise
            return {"state": "analysis_required", "analysis": exc.request, "blockers": exc.blockers}
        digest = fingerprint(manifest)
        if expected is not None and expected != digest:
            raise ValueError("Staging inputs changed. Review the new preview.")
        if stage_id is None:
            base = manifest["stage"]
            result = {"stage": base, "stage_sha256": digest, "waves": self.execution_waves(manifest),
                      "analysis": manifest["analysis"]}
            destination = self.path(base)
            if destination.exists():
                self.verify(destination.name, digest)
                return {**result, "state": "reused"}
            if not apply:
                return {**result, "state": "preview"}
            # Publish the complete directory together. Never overwrite an earlier snapshot.
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".preparing-") as temp:
                for name, data in files.items():
                    write(Path(temp) / Path(name).relative_to(base), data)
                if destination.exists():
                    raise ValueError("Stage appeared during publication. Retry after verification.")
                Path(temp).rename(destination)
            self.verify(destination.name, digest)
            return {**result, "state": "prepared"}
        for name in files:
            if self.path(name).exists():
                raise ValueError(f"Refusing to overwrite {name}. Choose a fresh stage ID.")
        if apply:
            for name, data in files.items():  # Publish the manifest last.
                write(self.path(name), data)
        return {"stage_sha256": fingerprint(manifest), "waves": self.execution_waves(manifest), "paths": list(files)}

    def verify(self, stage_id, expected=None):
        name = f"{self.prompts}/specexec/{slug(stage_id)}/spec-execution-plan.yml"
        saved = read_mapping(self.path(name))
        if saved.get("version") not in (1, 2) or not isinstance(saved.get("waves"), list):
            raise ValueError(f"Missing or invalid stage manifest: {name}")
        if "analysis" not in saved:
            raise ValueError("Stage predates semantic analysis. Preserve it and restage with rplanspecs.")
        digest = fingerprint(saved)
        if expected and expected != digest:
            raise ValueError("Stage differs from recorded run. Do not resume.")
        groups = [wave["chunk_ids"] for wave in saved["waves"]]
        files, manifest = self.build(saved["features"], stage_id, groups, automatic=saved["version"] == 2)
        for path, data in files.items():
            if self.path(path).read_bytes() != data:
                raise ValueError(f"Stale or modified staging artifact: {path}")
        return {"stage_sha256": digest, "waves": self.execution_waves(manifest), "state": "validated"}


def write(path, data, replace=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not replace:
        with path.open("xb") as stream:
            stream.write(data)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
    try:
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="action", required=True)
    sync = commands.add_parser("sync", help="Preview a feature index or apply its reviewed changes")
    sync.add_argument("feature")
    sync.add_argument("--apply", dest="expected_digest", metavar="DIGEST", help="sync_sha256 from preview")
    for action in ("create", "update", "status"):
        command = commands.add_parser(action)
        command.add_argument("feature")
        if action != "status":
            command.add_argument("--apply", action="store_true")
    for action in ("plan", "resolve"):
        request = commands.add_parser(action, allow_abbrev=False)
        request.add_argument("tokens", nargs=argparse.REMAINDER)
    begin = commands.add_parser("begin", allow_abbrev=False)
    begin.add_argument("--repeat", action="store_true")
    begin.add_argument("digest")
    begin.add_argument("tokens", nargs=argparse.REMAINDER)
    native = commands.add_parser("native-analysis", allow_abbrev=False)
    native.add_argument("feature")
    native.add_argument("--kit", type=Path)
    stage = commands.add_parser("stage", allow_abbrev=False)
    stage.add_argument("--proofs")
    stage.add_argument("--exec", action="store_true", help="Return a verified executor handoff after applying")
    stage.add_argument("features", nargs="+")
    stage.add_argument("--waves", type=json.loads)
    stage.add_argument("--apply", metavar="DIGEST")
    for action in ("verify", "resume"):
        check = commands.add_parser(action)
        check.add_argument("stage_id")
        check.add_argument("--expected-sha256", required=action == "resume", type=slug)
    args = parser.parse_args()
    try:
        project = Project(args.root)
        if args.action in ("plan", "resolve", "begin"):
            import spec_execution
            if args.action == "plan":
                result = spec_execution.planning_request(project, args.tokens)
            elif args.action == "resolve":
                result = spec_execution.resolve_execution(project, args.tokens)
            else:
                result = spec_execution.begin(project, args.tokens, args.digest, args.repeat)
        elif args.action == "sync":
            result = project.sync(args.feature, "sync", apply=args.expected_digest is not None,
                                  expected_digest=args.expected_digest)
        elif args.action == "native-analysis":
            result = spec_analysis.native_context(project, args.feature, args.kit)
        elif args.action == "stage":
            if args.exec and args.apply is None:
                raise ValueError("Execution handoff requires a reviewed stage digest")
            result = project.stage(args.features, groups=args.waves, proofs_root=args.proofs,
                                   apply=args.apply is not None, expected=args.apply)
            if args.exec:
                result["handoff"] = {"skill": "rexecspecs", "target": result["stage"],
                                     "stage_sha256": result["stage_sha256"]}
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
