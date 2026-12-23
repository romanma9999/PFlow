"""Prepare a reviewed Git candidate without changing the working tree, index or refs."""
import difflib
import json
import os
from copy import copy
from pathlib import Path
import subprocess
import tempfile

import yaml

from library import Library, changes
from library_text import fingerprint, sha
from project_definition import policy as project_policy, source_path
from rflow_config import contained, provider_for, read_settings, specification_settings, validate


def git(root, *args, data=None, env=None):
    result = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git operation failed")
    return result.stdout.strip()


def baseline(root, docs):
    if Path(git(root, "rev-parse", "--show-toplevel").decode()).resolve() != root:
        raise ValueError("Expected the repository root")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Preserve outstanding work first. A clean repository is required")
    tracked = set(git(root, "ls-files", "-z").decode().split("\0"))
    if (root / "rflow.yml").exists() and "rflow.yml" not in tracked:
        raise ValueError("Track the shared rflow.yml before preparing changes")
    if docs.keys() - tracked:
        raise ValueError("Library includes untracked or ignored sources")
    return git(root, "rev-parse", "HEAD").decode()


def text_field(request, key):
    value = request.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected nonempty {key}")
    return value


def migrate(library, request, head):
    target = {"mode": "managed", "provider": "speckit"}
    provider = provider_for({"library": target})
    settings, outputs = provider.conversion(library, text_field(request, "constitution"))
    root = library.root
    policy = read_settings(root / "rflow.yml")
    policy.setdefault("version", 1)
    policy.get("features", {}).pop("specifications", None)
    policy["library"] = target
    policy["specifications"] = settings
    validate(policy, "candidate")
    mapping = {name: {"source": name, "sha256": info["raw"]} for name, info in library.receipt["files"].items()}
    marker = {"base": head, "mapping": mapping, "owner": request["owner"], "reason": request["reason"]}
    outputs[".rflow-library.json"] = (json.dumps(marker, indent=2) + "\n").encode()
    for name in outputs:
        if contained(root, name).exists():
            raise ValueError(f"Migration collision at {name}. Reconcile before retrying")
    # Keep human notes when normalizing YAML. The actual normalized diff is reviewed.
    source = root / "rflow.yml"
    comments = []
    if source.exists():
        text = source.read_text(encoding="utf-8")
        spans = [(token.start_mark.index, token.end_mark.index) for token in yaml.scan(text)
                 if isinstance(token, yaml.ScalarToken)]
        start = 0
        for line in text.splitlines(keepends=True):
            for i, char in enumerate(line):
                if char == "#" and not any(a <= start + i < b for a, b in spans):
                    comments.append(line[i:].rstrip() + "\n")
                    break
            start += len(line)
    outputs["rflow.yml"] = ("".join(comments) + yaml.safe_dump(policy, sort_keys=False)).encode()
    return outputs


def edits(library, request):
    instructions = request.get("edits")
    if not isinstance(instructions, list) or not instructions:
        raise ValueError("Expected a nonempty edits list")
    outputs = {}
    for edit in instructions:
        if not isinstance(edit, dict) or edit.keys() - {"path", "old", "new"}:
            raise ValueError("Use path, old and new for each edit")
        name = text_field(edit, "path")
        path = contained(library.root, name)
        if not name.startswith(library.folder + "/") or path.suffix not in (".md", ".markdown"):
            raise ValueError("Only Markdown inside the configured library can be edited")
        replacement = text_field(edit, "new")
        if "old" in edit:
            old = text_field(edit, "old")
            current = outputs.get(name, library.docs.get(name, b"")).decode()
            if current.count(old) != 1:
                raise ValueError(f"{name} expected exactly one occurrence of old text")
            replacement = current.replace(old, replacement, 1)
        elif path.exists() or name in outputs:
            raise ValueError(f"Refuse to overwrite {name}. Supply the exact old text")
        outputs[name] = replacement.encode()
    return outputs


def materialize(library, head, outputs, message):
    root = library.root
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp) / "index"))
        git(root, "read-tree", head, env=env)
        for name, data in outputs.items():
            path = contained(root, name)
            if path.exists() and (not path.is_file() or path.stat().st_mode & 0o111):
                raise ValueError(f"Refuse non-regular or executable target {name}")
            blob = git(root, "hash-object", "-w", "--stdin", data=data)
            git(root, "update-index", "--add", "--cacheinfo", "100644", blob.decode(), name, env=env)
        tree = git(root, "write-tree", env=env)
        if baseline(root, library.docs) != head or Library(root).receipt != library.receipt:
            raise ValueError("Stale base. Repeat preview")
        return git(root, "commit-tree", tree.decode(), "-p", head, data=message.encode()).decode()


def prepare(library, request, action, approval=None, *, pure=False, stage_name=None):
    migration = action == "migrate"
    if pure and (library.provider or action != "propose"):
        raise ValueError("--pure requires a pure Markdown proposal")
    if not migration and not library.provider and not pure:
        raise ValueError("Controlled authoring requires managed mode")
    if migration and library.provider:
        return {"state": "already managed", "revision": library.receipt["revision"]}
    native = action == "native-review"
    fields = {"owner", "reason", "reviews"}
    if native:
        fields.update(("amend", "companions", "checklists", "checklist_skip", "checklist_review"))
    else:
        fields.add("constitution" if migration else "edits")
    if not migration and not pure:
        fields.add("retire")
    if request.keys() - fields:
        raise ValueError(f"Unexpected change fields: {sorted(request.keys() - fields)}")
    owner, reason = text_field(request, "owner"), text_field(request, "reason")
    head = baseline(library.root, library.docs)
    if not pure and (library.root / ".rflow-retired.json").exists():
        git(library.root, "ls-files", "--error-unmatch", ".rflow-retired.json")
    if native:
        from native_spec import collect, check_ids
        info, outputs = collect(library, stage_name, head, request)
        if info.get("task_type") == "constitution":
            from native_spec import APPROVAL
            if request.keys() - {"owner", "reason", "reviews"}:
                raise ValueError("Constitution review only accepts owner, reason and reviews")
            name = info["constitution"]
            record = {"path": name, "sha256": sha(outputs[name]), "owner": owner, "base": head}
            outputs[APPROVAL] = (json.dumps(record, indent=2) + "\n").encode()
    else:
        outputs = migrate(library, request, head) if migration else edits(library, request)
    project = source_path(library.config)
    if not migration and project in outputs:
        if library.provider and (not native or info.get("task_type") != "constitution"):
            raise ValueError("Use rinitproject and native constitution review for project changes")
        if project_policy(outputs[project]) is None and project_policy(library.docs.get(project, b"")):
            raise ValueError("Preserve the existing rflow-project block")
    docs = {**library.docs, **{k: v for k, v in outputs.items() if k.endswith((".md", ".markdown"))}}
    if len({name.casefold() for name in docs}) != len(docs):
        raise ValueError("Library paths differ only by case")
    if migration:
        config = yaml.safe_load(outputs["rflow.yml"])
        # Only the candidate selects the adapter. Never load it in pure operation.
        candidate = copy(library)
        candidate.config = {**library.config, **config, "features": {"specifications": True},
                            "paths": library.config["paths"]}
        candidate.policy = {"library": config["library"], "root": library.folder,
                            "settings": specification_settings(candidate.config)}
        candidate.provider = provider_for(config)
        after = candidate.provider.preview(candidate, docs, outputs)
    elif pure:
        after = library.describe(docs)
    else:
        after = library.provider.preview(library, docs, outputs)
    from library_identity import validate_transition
    decisions = request.get("retire", {})
    identities = validate_transition(library.receipt, after, decisions)
    if native:
        from library_identity import verify_links
        check_ids(library.receipt, after, identities, request.get("amend", []))
        review = info.get("checklist_review", {})
        if "skip" in review and any(identities.values()):
            raise ValueError("Changed requirement or test identities require domain checklist review")
        links = verify_links(library.root, after, docs)
    if decisions:
        retired = {**library.receipt["retired"], **decisions}
        outputs[".rflow-retired.json"] = (json.dumps(retired, indent=2, sort_keys=True) + "\n").encode()
    impact = changes(library.receipt, after)
    diff = []
    for name, new in sorted(outputs.items()):
        path = contained(library.root, name)
        old = path.read_bytes() if path.exists() else b""
        for line in difflib.unified_diff(old.decode().splitlines(True), new.decode().splitlines(True),
                                         fromfile=name if path.exists() else "/dev/null", tofile=name):
            diff.append(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n")
    reviews = request.get("reviews", {})
    if not isinstance(reviews, dict) or not all(isinstance(v, str) and v.strip() for v in reviews.values()):
        raise ValueError("Expected reviews keyed by affected path with rationale and rechecks")
    required = set(impact["review"]) - outputs.keys()
    missing = sorted(required - reviews.keys())
    work = {}
    if migration:
        prompts = contained(library.root, library.config["paths"]["prompts"])
        for item in sorted(prompts.rglob("*")):
            if item.is_symlink():
                raise ValueError(f"Unsafe evidence path {item}")
            if item.is_file() and (item.name in ("run.json", "index.yml", "spec-execution-plan.yml")
                                   or item.suffix.lower() == ".md"):
                work[item.relative_to(library.root).as_posix()] = sha(item.read_bytes())
    if native:
        work = {"stage": info, "tests": links["tests"]}
    digest = fingerprint([head, library.receipt["revision"], request, after["revision"],
                          {k: sha(v) for k, v in outputs.items()}, work])
    result = {"base": head, "digest": digest, "identities": identities, "impact": impact, "missing_reviews": missing,
              "diff": "".join(diff), "blockers": after["blockers"]}
    if native:
        result.update(native=work, blockers=links["blockers"])
    if migration:
        result["historical_inputs"] = work
    if approval is not None:
        if approval != digest or missing or result["blockers"] or not diff:
            raise ValueError("Stale or incomplete approval. Resolve blockers and review the exact preview")
        message = f"Library {action} approved by {owner}\n\n{reason}\n\n{digest}\n{json.dumps(reviews)}\n"
        if native and "checklist_review" in info:
            message += "Checklist review: " + json.dumps(info["checklist_review"], sort_keys=True) + "\n"
        result["candidate"] = materialize(library, head, outputs, message)
    return result
