"""Isolate pinned upstream skills and collect finished documents for review."""
import json
from pathlib import Path
import re
import tempfile

from library_change import baseline, git
from library_identity import next_id
from library_text import fingerprint, markdown, sha
from rflow_config import contained


# github/spec-kit v1.5.1, 76b80b5f439b7413978c2b28c752a09f92918b3e, Codex skills, Python.
CONSTITUTION = ".specify/memory/constitution.md"
APPROVAL = ".rflow-constitution.json"
GUIDANCE = ("Use rinitproject to create or explicitly amend the project definition, "
            "then rclarify and rfinalize --spec for review")
CHECKLIST_SKILL = ".agents/skills/speckit-checklist/SKILL.md"
ASSETS = {
    CHECKLIST_SKILL: "ebf0e17b4092c3a8f967ab1492974506cd1c8e862179a8fb20fde31be679bab0",
    ".agents/skills/speckit-constitution/SKILL.md": "fda9039b316273443552b2970771a8c63dc4c741c7db44cdc074393da05f67ba",
    ".specify/templates/constitution-template.md": "ce7549540fa45543cca797a150201d868e64495fdff39dc38246fb17bd4024b3",
    ".agents/skills/speckit-specify/SKILL.md": "a4e6d6369540cbb7ffe37b3205b04c919b7067178adc401f957e6b8267545684",
    ".agents/skills/speckit-clarify/SKILL.md": "e24db8b08370f83257f16f4616fce63a6a0c335af75b3a4c79fc7f93352aef00",
    ".specify/scripts/python/check_prerequisites.py": "367e0e7cf8d384167aa60d2a99ba8d40ef9ca1e49b8a35f3ec44c9c759416600",
    ".specify/scripts/python/markdown_sections.py": "b41b20010768e571ac007ecf6674be1df03f859a01e115ef8860dcf6932a4703",
    ".specify/scripts/python/resolve_template.py": "10b8ca3ca5ce2f668454e0ad19b1fe38e7f3303f3b9192f3b7345292de56fe0a",
    ".specify/scripts/python/common.py": "4fc4fbf3cc68f5fcb819c2d77dd5e3839a7d32cecd116b51165d18ffdc4113a6",
    ".specify/templates/spec-template.md": "3945437fc35cd30a5b2bf7beea680337c3516826d3efa5a6b92c4a7eca1ba28e",
    ".specify/templates/checklist-template.md": "70bbc48e884fab372ffb09e83e78ff983e28b69caebf8cd9964a02b6836683ac",
}


def assets(root, expected):
    result = {}
    for name, digest in expected.items():
        source = contained(root, name)
        if not source.is_file() or sha(data := source.read_bytes()) != digest:
            raise ValueError(f"Expected pinned Spec Kit v1.5.1 Codex/Python asset: {name}")
        result[name] = data
    return result


def trusted_assets(root, kit, expected):
    kit = kit.resolve(strict=True) if kit else root
    for source in {kit, root}:
        for name in ("extensions.yml", "presets", "templates/overrides", "extensions"):
            if contained(source, ".specify/" + name).exists():
                raise ValueError(f"Review custom Spec Kit layer before staging: {name}")
    return assets(kit, expected)


def binding(library, feature, head):
    if not isinstance(feature, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", feature):
        raise ValueError("Use one feature folder name")
    folder = f"{library.folder}/{feature}"
    contained(library.root, folder)
    return {"base": head, "revision": library.receipt["revision"], "feature": feature,
            "feature_directory": folder, "assets": ASSETS}


def constitution_source(library):
    return library.docs.get(library.policy["settings"]["constitution"], b"")


def validate_constitution(data):
    if not data.strip() or re.search(rb"\[(?:PROJECT_NAME|PRINCIPLE_\d+_NAME|CONSTITUTION_VERSION)\]", data):
        raise ValueError(GUIDANCE)
    return data


def reviewed_source(library, legacy_digest=None):
    data = validate_constitution(constitution_source(library))
    receipt = contained(library.root, APPROVAL)
    if receipt.exists():
        git(library.root, "ls-files", "--error-unmatch", APPROVAL)
        approved = json.loads(receipt.read_bytes())
        valid = (approved["sha256"] == sha(data)
                 and approved["path"] == library.policy["settings"]["constitution"])
    else:
        valid = legacy_digest == sha(data)
    if not valid:
        raise ValueError("Missing approval for current constitution bytes. " + GUIDANCE)
    return data


def constitution_binding(library, head):
    source = constitution_source(library)
    return {"task_type": "constitution", "base": head, "revision": library.receipt["revision"],
            "constitution": library.policy["settings"]["constitution"],
            "previous_sha256": sha(source) if source else None,
            "assets": {k: v for k, v in ASSETS.items() if k != CHECKLIST_SKILL}}


def stage(library, feature, kit, legacy_digest=None):
    root = library.root
    head = baseline(root, library.docs)
    if feature is None:
        info = constitution_binding(library, head)
    else:
        info = binding(library, feature, head)
        if legacy_digest is not None:
            info["legacy_approval"] = legacy_digest
    inputs = {**library.docs, **trusted_assets(root, kit, info["assets"])}
    constitution = library.policy["settings"]["constitution"]
    if feature is None:
        if constitution in library.docs:
            inputs[CONSTITUTION] = library.docs[constitution]
    else:
        inputs[CONSTITUTION] = reviewed_source(library, legacy_digest)
    tmp = contained(root, library.config["paths"]["runtime"] + "/tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="native-", dir=tmp))
    for name, data in inputs.items():
        destination = path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    (path / "stage.json").write_text(json.dumps(info), encoding="utf-8")
    return {**info, "stage": path.relative_to(root).as_posix(), "state": "awaiting native skills"}


def collect(library, stage_name, head, request):
    """Read only reviewed Markdown. Never publish a whole scratch directory."""
    companions = request.get("companions", [])
    path = contained(library.root, stage_name)
    if path.parent != library.root / library.config["paths"]["runtime"] / "tmp" or not path.name.startswith("native-"):
        raise ValueError("Expected the repository-relative native stage path")
    info = json.loads(contained(path, "stage.json").read_bytes())
    if not isinstance(info, dict):
        raise ValueError("Invalid native stage")
    if info.get("task_type") == "constitution":
        if info != constitution_binding(library, head):
            raise ValueError("Stale native stage. Reconcile at the current base")
        assets(path, info["assets"])
        if companions:
            raise ValueError("Constitution review cannot publish feature companions")
        data = validate_constitution(contained(path, CONSTITUTION).read_bytes())
        if b"Sync Impact Report" in data or re.search(rb"\[[A-Z][A-Z_0-9]+\]", data):
            raise ValueError("Resolve template placeholders and remove the temporary Sync Impact Report before review")
        if data == constitution_source(library):
            raise ValueError("No native constitution change to publish")
        return info, {info["constitution"]: data}
    legacy_digest = info.get("legacy_approval")
    expected = binding(library, info.get("feature"), head)
    if legacy_digest is not None:
        expected["legacy_approval"] = legacy_digest
    if info != expected:
        raise ValueError("Stale native stage. Reconcile at the current base")
    assets(path, info["assets"])
    if contained(path, CONSTITUTION).read_bytes() != reviewed_source(library, legacy_digest):
        raise ValueError("Staged constitution differs from the reviewed source")
    folder = info["feature_directory"]
    pointer = json.loads(contained(path, ".specify/feature.json").read_bytes())
    if not isinstance(pointer, dict) or pointer.get("feature_directory") != folder:
        raise ValueError("Native feature selection differs from the staged feature")
    if not isinstance(companions, list) or not all(isinstance(name, str) for name in companions):
        raise ValueError("Expected a list of companion Markdown paths")
    if any("checklists" in name.lower().split("/") for name in companions):
        raise ValueError("Use checklists rather than companions for checklist review")
    spec = folder + "/spec.md"
    checklist = folder + "/checklists/requirements.md"
    outputs = {}
    for name in [spec, checklist, *companions]:
        source = contained(path, name)
        contained(library.root, name)
        if (not name.startswith(library.folder + "/") or source.suffix not in (".md", ".markdown")
                or (name in companions and source.name in ("spec.md", "plan.md", "tasks.md"))
                or not source.is_file()):
            raise ValueError(f"Invalid native output: {name}")
        data = source.read_bytes()
        if not data.strip():
            raise ValueError(f"Empty native output: {name}")
        if name == checklist and not re.search(rb"(?m)^[-*+] \[[xX]\] ", data):
            raise ValueError("Missing native checklist validation")
        if data != library.docs.get(name):
            outputs[name] = data
    if spec not in outputs:
        raise ValueError("No native specification change to publish")
    review = review_checklists(library, path, info, outputs, request)
    return {**info, "checklist_review": review}, outputs


def reviewed_copy(name, original, data):
    """Validate native append-only CHK rows and prepare a reviewer-approved copy."""
    if not data.startswith(original) or (original and not original.endswith(b"\n")
                                         and not data[len(original):].startswith((b"\n", b"\r\n"))):
        raise ValueError(f"{name}: preserve existing checklist bytes and append new items")
    lines = data.splitlines(keepends=True)
    previous = len(original.splitlines())
    added = []
    expected = 1
    for number, line in markdown(data.decode("utf-8-sig")):
        if not re.match(r"[-*+]\s+\[.\]", line):
            continue
        item = re.fullmatch(r"[-*+] \[([ xX])\] (CHK[0-9]+) \S.*", line)
        if not item or item[2] != f"CHK{expected:03d}":
            raise ValueError(f"{name}:{number} expected CHK{expected:03d} and a review question")
        expected += 1
        if number <= previous:
            if item[1] == " ":
                raise ValueError(f"{name}:{number} unresolved prior checklist item")
            continue
        if item[1] != " ":
            raise ValueError(f"{name}:{number} generated items must be unchecked")
        added.append(item[2])
        lines[number - 1] = lines[number - 1].replace(b"[ ]", b"[x]", 1)
    if not added:
        raise ValueError(f"{name}: expected new unchecked CHK items")
    return added, b"".join(lines)


def review_checklists(library, stage, info, outputs, request):
    """Bind reviewer sign-off to this feature and all staged publication inputs."""
    from library import inventory

    folder = info["feature_directory"]
    prefix = folder + "/checklists/"
    staged = inventory(stage, prefix.rstrip("/"))
    staged.pop(prefix + "requirements.md", None)
    prior = {name: data for name, data in library.docs.items()
             if name.startswith(prefix) and name != prefix + "requirements.md"}
    if prior.keys() - staged.keys():
        raise ValueError("Preserve existing domain checklists")
    changed = {name: data for name, data in staged.items() if data != prior.get(name)}
    if "checklist_skip" in request:
        reason = request["checklist_skip"]
        if (folder + "/spec.md" not in library.docs or changed
                or request.keys() & {"checklists", "checklist_review"}
                or not isinstance(reason, str) or not reason.strip()):
            raise ValueError("A checklist skip requires an amendment, unchanged checklists and a reason")
        return {"skip": reason}

    domains = request.get("checklists")
    if (not isinstance(domains, list) or not domains or
            not all(isinstance(d, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", d)
                    and d != "requirements" for d in domains) or len(domains) != len(set(domains))):
        raise ValueError("List distinct custom domains in checklists, e.g. [timing, reliability]")
    if set(changed) != {prefix + d + ".md" for d in domains}:
        raise ValueError(f"Expected exactly the selected changed checklists. Found {sorted(changed)}")

    items, checked = {}, {}
    for name, data in changed.items():
        items[name], checked[name] = reviewed_copy(name, prior.get(name, b""), data)
    digest = fingerprint([info, {k: sha(v) for k, v in {**outputs, **changed}.items()}])
    review = {"items": items, "digest": digest}
    if "checklist_review" in request:
        decision = request["checklist_review"]
        if (not isinstance(decision, dict) or set(decision) != {"reviewer", "digest"}
                or not isinstance(decision["reviewer"], str) or not decision["reviewer"].strip()
                or decision["digest"] != digest):
            raise ValueError("Stale or incomplete checklist review. Review the current unchecked preview")
        review["reviewer"] = decision["reviewer"]
        outputs.update(checked)
    else:
        # Keep outstanding items visible to the normal provider publication gate.
        outputs.update(changed)
    return review


def check_ids(before, after, identities, amendments):
    """Require explicit identity decisions and consecutive new native numbers."""
    if not isinstance(amendments, list) or not all(isinstance(key, str) for key in amendments):
        raise ValueError("Expected a list of amended requirement IDs")
    changed = {key for key in identities["changed"] if after["nodes"][key]["kind"] != "test"}
    if changed != set(amendments) or len(changed) != len(amendments):
        raise ValueError(f"Review the exact amended IDs: {sorted(changed)}")
    allocated = dict(before["nodes"])
    new = [key for key in identities["added"] if after["nodes"][key]["kind"] in ("FR", "NFR", "SC")]
    for key in sorted(new, key=lambda value: int(value.rsplit("-", 1)[1])):
        expected = next_id({**before, "nodes": allocated}, key.rsplit("-", 1)[0])
        if key != expected:
            raise ValueError(f"Expected next native ID {expected}, got {key}")
        allocated[key] = after["nodes"][key]
