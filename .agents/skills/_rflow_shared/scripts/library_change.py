"""Prepare a reviewed Git candidate without changing the working tree, index or refs."""
import difflib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import yaml

from library import Library, changes
from library_text import fingerprint
from rflow_config import contained, read_settings, specification_settings


def git(root, *args, data=None, env=None):
    result = subprocess.run(["git", *args], cwd=root, input=data, capture_output=True, env=env)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git operation failed")
    return result.stdout.strip()


def baseline(root, docs):
    if Path(git(root, "rev-parse", "--show-toplevel").decode()).resolve() != root:
        raise ValueError("Expected the repository root")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("Preserve outstanding work first. A clean repository is required")
    tracked = set(git(root, "ls-files", "-z").decode().split("\0"))
    if docs.keys() - tracked:
        raise ValueError("Library includes untracked or ignored sources")
    return git(root, "rev-parse", "HEAD").decode()


def text_field(request, key):
    value = request.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected nonempty {key}")
    return value


def migrate(library, request, head):
    from speckit_provider import conversion
    settings, outputs = conversion(library, text_field(request, "constitution"))
    root = library.root
    policy = read_settings(root / "rflow.yml")
    policy.setdefault("version", 1)
    policy.get("features", {}).pop("specifications", None)
    policy["library"] = {**library.config["library"], "mode": "managed", "provider": settings["provider"]}
    policy["specifications"] = settings
    mapping = {name: {"source": name, "sha256": info["raw"]} for name, info in library.receipt["files"].items()}
    marker = {"base": head, "mapping": mapping, "owner": request["owner"], "reason": request["reason"]}
    outputs[".rflow-library.json"] = (json.dumps(marker, indent=2) + "\n").encode()
    for name in outputs:
        if contained(root, name).exists():
            raise ValueError(f"Migration collision at {name}. Reconcile before retrying")
    outputs["rflow.yml"] = yaml.safe_dump(policy, sort_keys=False).encode()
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


def prepare(library, request, action, approval=None):
    migration = action == "migrate"
    if not migration and not library.provider:
        raise ValueError("Controlled authoring requires managed mode")
    if migration and library.provider:
        return {"state": "already managed", "revision": library.receipt["revision"]}
    fields = {"owner", "reason", "reviews", "constitution" if migration else "edits"}
    if not migration:
        fields.add("retire")
    if request.keys() - fields:
        raise ValueError(f"Unexpected change fields: {sorted(request.keys() - fields)}")
    owner, reason = text_field(request, "owner"), text_field(request, "reason")
    head = baseline(library.root, library.docs)
    outputs = migrate(library, request, head) if migration else edits(library, request)
    docs = {**library.docs, **{k: v for k, v in outputs.items() if k.endswith((".md", ".markdown"))}}
    if migration:
        config = yaml.safe_load(outputs["rflow.yml"])
        # Only the candidate selects the adapter. Never load it in pure operation.
        from copy import copy
        from library import provider_for
        candidate = copy(library)
        candidate.config = {**library.config, **config, "features": {"specifications": True},
                            "paths": library.config["paths"]}
        candidate.policy = {"library": config["library"], "root": library.folder,
                            "settings": specification_settings(candidate.config)}
        candidate.provider = provider_for(config)
        after = candidate.provider.preview(candidate, docs, outputs)
    else:
        after = library.provider.preview(library, docs, outputs)
    from library_identity import validate_transition
    decisions = request.get("retire", {})
    identities = validate_transition(library.receipt, after, decisions)
    if decisions:
        retired = {**library.receipt["retired"], **decisions}
        outputs[".rflow-retired.json"] = (json.dumps(retired, indent=2, sort_keys=True) + "\n").encode()
    impact = changes(library.receipt, after)
    diff = []
    for name, new in sorted(outputs.items()):
        path = contained(library.root, name)
        old = path.read_bytes() if path.exists() else b""
        diff.extend(difflib.unified_diff(old.decode().splitlines(True), new.decode().splitlines(True),
                                        fromfile=name, tofile=name))
    reviews = request.get("reviews", {})
    if not isinstance(reviews, dict) or not all(isinstance(v, str) and v.strip() for v in reviews.values()):
        raise ValueError("Expected reviews keyed by affected path with rationale and rechecks")
    required = set(impact["review"]) - outputs.keys()
    missing = sorted(required - reviews.keys())
    digest = fingerprint([head, library.receipt["revision"], request, after["revision"],
                          {k: v.decode() for k, v in outputs.items()}])
    result = {"base": head, "digest": digest, "identities": identities, "impact": impact, "missing_reviews": missing,
              "diff": "".join(diff), "blockers": after["blockers"]}
    if approval is not None:
        if approval != digest or missing or after["blockers"] or not diff:
            raise ValueError("Stale or incomplete approval. Resolve blockers and review the exact preview")
        message = f"Library {action} approved by {owner}\n\n{reason}\n\n{digest}\n{json.dumps(reviews)}\n"
        result["candidate"] = materialize(library, head, outputs, message)
    return result
