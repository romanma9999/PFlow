"""Stable identity checks shared by candidate generation and independent baseline review."""
from collections import defaultdict
import re

from library_text import closure, fingerprint, sha
from rflow_config import contained


def validate_transition(before, after, retirements):
    previous, current = before["nodes"], after["nodes"]
    removed = previous.keys() - current.keys()
    if not isinstance(retirements, dict) or removed != retirements.keys():
        raise ValueError(f"Explicit retirements required for exactly {sorted(removed)}")
    for key, decision in retirements.items():
        if (not isinstance(decision, dict) or decision.keys() - {"reason", "replacement"}
                or not isinstance(decision.get("reason"), str) or not decision["reason"].strip()):
            raise ValueError(f"{key} needs a retirement reason")
        if "replacement" in decision and decision["replacement"] not in current:
            raise ValueError(f"{key} missing replacement")
    if before["retired"].keys() & current.keys():
        raise ValueError("Retired ID reuse")
    signatures = defaultdict(set)
    for key, node in previous.items():
        signatures[(node["kind"], node["content"])].add(key)
    for key, node in current.items():
        if key in previous and node["content"] == previous[key]["content"] and node["kind"] == previous[key]["kind"]:
            continue
        if key in previous and previous[key]["kind"] != node["kind"]:
            raise ValueError(f"Cannot change identity kind for {key}")
        prior = signatures.get((node["kind"], node["content"]), set())
        if key not in prior and any(current.get(old, {}).get("content") != node["content"] for old in prior):
            raise ValueError(f"Possible ID swap or renumber from {sorted(prior)} to {key}. Preserve IDs")
    return {"added": sorted(current.keys() - previous.keys()), "retired": sorted(removed),
            "changed": sorted(k for k in current.keys() & previous.keys()
                              if current[k]["content"] != previous[k]["content"])}


def trace(nodes, key):
    if key not in nodes:
        raise ValueError(f"Unknown trace ID {key}")
    upstream, downstream = defaultdict(set), defaultdict(set)
    for source, node in nodes.items():
        for field in ("parents", "contracts", "verifies", "satisfies", "models"):
            for target in node.get(field, ()):
                upstream[source].add(target)
                downstream[target].add(source)
    sources = closure(upstream, [key])
    dependants = closure(downstream, [key])
    return {"id": key, "sources": sources, "dependants": dependants,
            "locations": {k: nodes[k] for k in sources + dependants}}


def test_link(path, number, line):
    fields = [s.strip() for s in line[6:].split("|")]
    if len(fields) != 3 or not all(fields) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", fields[0]):
        raise ValueError(f"{path}:{number} expected Test: ID | file[::selector] | requirement IDs")
    links = [key.strip() for key in fields[2].split(",")]
    if len(set(links)) != len(links) or not all(links):
        raise ValueError(f"{path}:{number} expected unique test targets")
    return fields[0], {"path": path, "line": number, "kind": "test", "test": fields[1],
                       "verifies": sorted(links), "content": fingerprint(fields[1:])}


def verify_links(root, receipt, documents=None):
    """Check test locations without executing commands supplied in documents."""
    nodes = receipt["nodes"]
    blockers = list(receipt["blockers"])
    files, linked = {}, set()
    for key, node in nodes.items():
        if node["kind"] == "case":
            linked.update(node["verifies"])
        if "test" not in node:
            continue
        path, _, selector = node["test"].partition("::")
        source = contained(root, path)
        if documents is not None and path in documents:
            files[path] = documents[path]
        elif not source.is_file():
            blockers.append(f"{key} missing test file {path}")
            continue
        if path not in files:
            files[path] = source.read_bytes()
        body = files[path]
        if selector and source.suffix.lower() in (".md", ".markdown"):
            # A trace declaration cannot serve as its own test case.
            body = b"\n".join(line for line in body.splitlines() if not line.lstrip().startswith(b"Test:"))
        if selector and selector.encode() not in body:
            blockers.append(f"{key} missing test selector {selector}")
        linked.update(node["verifies"])
    for key, node in nodes.items():
        if node["kind"] in ("FR", "NFR", "SC", "detail", "linked") and key not in linked:
            blockers.append(f"{key} missing verification link")
    return {"revision": receipt["revision"], "tests": {k: sha(v) for k, v in files.items()},
            "blockers": blockers}


def next_id(receipt, prefix):
    """Allocate monotonically within one namespace. Publication checks the base again."""
    if not re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9_-]*/)?[A-Z][A-Z0-9]*", prefix):
        raise ValueError("Expected an ID prefix such as SYS or feature/FR")
    numbers = []
    width = 3
    for key in receipt["nodes"].keys() | receipt["retired"].keys():
        namespace, _, suffix = key.rpartition("-")
        if namespace == prefix and suffix.isdigit():
            numbers.append(int(suffix))
            width = max(width, len(suffix))
    return f"{prefix}-{max(numbers, default=0) + 1:0{width}d}"
