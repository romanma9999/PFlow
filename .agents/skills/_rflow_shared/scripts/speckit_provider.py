"""Native Spec Kit representation. Imported only for managed operations."""
import json
import re
import subprocess
import sys

from library_text import closure, markdown, sha
from rflow_config import contained


SPEC_DEFAULTS = {"provider": "speckit", "constitution": ".specify/memory/constitution.md",
                 "task_source": "auto", "persistence": "living"}


def settings(config):
    return {**SPEC_DEFAULTS, "root": config["paths"]["specs"], **config.get("specifications", {})}


def template(root):
    """Explicit trusted operation using Spec Kit's installed resolver."""
    script = contained(root, ".specify/scripts/python/resolve_template.py")
    if not script.is_file():
        raise ValueError("Spec Kit Python template resolver unavailable. Restore the pinned installation.")
    # Pinned upstream v1.5.1. Refuse an unreviewed resolver upgrade.
    from native_spec import ASSETS
    for filename in ("resolve_template.py", "common.py"):
        name = ".specify/scripts/python/" + filename
        allowed = {ASSETS[name]}
        if filename == "common.py":
            # The unrendered source spells the invocation prefix differently.
            allowed.add("8ba3c90ac3afacb43a603fc48e493de0636f518b19058790e151c45c632659d1")
        if sha(contained(root, name).read_bytes().replace(b"\r\n", b"\n")) not in allowed:
            raise ValueError("Unsupported template resolver. Restore Spec Kit v1.5.1")
    result = subprocess.run([sys.executable, "-I", "-B", str(script), "spec-template", "--json"],
                            cwd=root, capture_output=True, text=True, timeout=30, check=True)
    content = json.loads(result.stdout)["TEMPLATE_CONTENT"]
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Empty Spec Kit template")
    return content


def progress(name, data, lines):
    if not name.endswith("/tasks.md"):
        return data
    actual = {number for number, line in lines if re.match(r"[-*+] \[[xX]\] T\d+ ", line)}
    if not actual:
        return data
    raw = data.splitlines(keepends=True)
    for number in actual:
        raw[number - 1] = re.sub(rb"\[[xX]\]", b"[ ]", raw[number - 1], count=1)
    return b"".join(raw)


def trace_items(spec, tasks, require_numbered=True):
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
            stable = re.search(r"\[scenario:([A-Za-z][A-Za-z0-9_-]*)\]", line)
            record(stable[1] if stable else f"{story}.S{scenario}", "spec.md", number, line, story=story)
    for prefix in ("FR-", "SC-"):
        if require_numbered and not any(key.startswith(prefix) for key in items):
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


def read(root, settings, docs):
    name = settings["constitution"]
    source = contained(root, name)
    if source.exists():
        docs[name] = source.read_bytes()
    elif (root / ".rflow-library.json").exists():
        raise ValueError(f"Missing managed constitution: {name}")


def inspect(name, lines, refs, blockers):
    for number, line in lines:
        if line.startswith("Source: "):
            refs.add(line[8:].strip())
        # The checked upstream quality item quotes the marker it looks for.
        if name.endswith("/checklists/requirements.md") and re.fullmatch(
                r"[-*+] \[[xX]\] No \[NEEDS CLARIFICATION\] markers remain", line):
            continue
        if "/checklists/" in name and re.match(r"[-*+]\s+\[ \]", line):
            blockers.append(f"{name}:{number} outstanding checklist item")
        if re.search(r"\[NEEDS CLARIFICATION\b|\[CONSTITUTION CONFLICT\b|"
                     r"constitution check\W+(?:fail(?:ed)?|blocked)\b", line, re.I):
            blockers.append(f"{name}:{number} unresolved clarification or constitution conflict")


def feature(library, feature):
    base = f"{library.folder}/{feature}/"
    settings = library.policy["settings"]
    spec, tasks = base + "spec.md", base + "tasks.md"
    docs = library.docs
    if spec not in docs:
        raise ValueError(f"Missing Spec Kit file: {spec}")
    if settings["task_source"] == "required" and tasks not in docs:
        raise ValueError("Missing required tasks.md")
    selected = {name for name in docs if name.startswith(base) or name == settings["constitution"]}
    if settings["task_source"] == "derive":
        selected.discard(tasks)
    receipt = library.receipt
    selected = set(closure(receipt["uses"], selected))
    hashes = {}
    for name in sorted(selected):
        if name not in docs or not docs[name].strip():
            raise ValueError(f"Missing or empty document: {name}")
        hashes[name] = sha(docs[name])
    contracts = contained(library.root, base + "contracts")
    if contracts.exists():
        if not contracts.is_dir():
            raise ValueError("Expected a contracts directory")
        for path in sorted(contracts.rglob("*")):
            name = path.relative_to(library.root).as_posix()
            if not path.is_dir() and name not in hashes:
                hashes[name] = sha(contained(library.root, name).read_bytes())
    text = docs[spec].decode("utf-8-sig")
    task_text = docs[tasks].decode("utf-8-sig") if tasks in selected else None
    items = {key: {"file": node["path"], "line": node["line"], "sha256": node["content"]}
             for key, node in receipt["nodes"].items()
             if node["path"].startswith(base) and "/" not in key and node["kind"] != "test"}
    # Preserve linked prose as an explicit review obligation during gradual enrichment.
    for number, line in markdown(text):
        if line.startswith("Source: "):
            name = line[8:].strip()
            items["source-" + sha(name.encode())[:16]] = {"file": name, "line": 1, "sha256": hashes[name]}
    if items:
        native = trace_items(text, task_text, require_numbered=False)
        if items.keys() & native.keys():
            raise ValueError("Duplicate native and linked trace IDs")
        items.update(native)
    else:
        items = trace_items(text, task_text)
    blockers = [b for b in receipt["blockers"] if b.partition(":")[0] in selected]
    return {"source_hashes": hashes, "items": items, "blockers": blockers,
            "task_source": "tasks.md" if task_text is not None else "derive"}


def conversion(library, constitution):
    """Adopt existing files in place, preserving every relative link and original byte."""
    settings = {"provider": "speckit", "constitution": ".specify/memory/constitution.md"}
    outputs = {settings["constitution"]: constitution.encode()}
    from project_definition import policy, source_path
    previous = source_path(library.config)
    adopted = policy(library.docs.get(previous, b""))
    proposed = policy(outputs[settings["constitution"]])
    if adopted and proposed != adopted:
        raise ValueError("Carry the approved rflow-project policy unchanged through migration")
    sources = [name for name in library.docs if not adopted or name != previous]
    if sources:
        index = library.folder + "/000-adoption/spec.md"
        lines = ["# Adopted requirements", "", "The linked documents remain authoritative.", ""]
        if adopted:
            lines.append(f"Historical project definition: {previous}. The managed constitution now governs.")
        lines.extend(f"Source: {name}" for name in sources)
        outputs[index] = ("\n".join(lines) + "\n").encode()
    return settings, outputs


def preview(library, docs, touched):
    """Read back changed native features without running project hooks."""
    from copy import copy
    candidate = copy(library)
    candidate.docs = docs
    candidate.receipt = candidate.describe(docs)
    roots = {name.split("/")[-2] for name in docs if name.endswith("/spec.md")
             and name.count("/") == library.folder.count("/") + 2}
    for slug in sorted(roots):
        prefix = f"{library.folder}/{slug}/"
        if any(path.startswith(prefix) for path in touched):
            feature(candidate, slug)
    return candidate.receipt


def identities(folder, name, lines):
    """Give conventional native IDs a repository-wide namespace."""
    path = name.removeprefix(folder + "/").split("/")
    if len(path) != 2 or path[1] != "spec.md":
        return
    for number, line in lines:
        if line.startswith("Source: "):
            source = line[8:].strip()
            key = path[0] + "/source-" + sha(source.encode())[:16]
            yield key, {"kind": "linked", "path": name, "line": number, "content": sha(source.encode())}
        match = re.match(r"^(?:[-*+]\s+)?(?:\*\*)?((?:FR|SC|NFR)-\d+)(?:\*\*)?:\s*(.+)", line)
        if match:
            key = path[0] + "/" + match[1]
            yield key, {"kind": match[1].split("-")[0], "path": name, "line": number,
                        "content": sha(match[2].encode())}
