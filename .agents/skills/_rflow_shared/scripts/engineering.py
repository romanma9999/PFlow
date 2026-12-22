"""Validate two-level engineering tables for managed libraries."""
import re
from collections import defaultdict

from library_text import fingerprint


def rows(path, lines):
    header = None
    for number, line in lines:
        if not line.startswith("|"):
            header = None
            continue
        cells = [cell.strip().strip("*") for cell in re.split(r"(?<!\\)\|", line.strip("|"))]
        if header is None:
            header = [key.lower() for key in cells]
            continue
        if header[0] not in ("id", "sys parent", "contract", "case", "model") or re.fullmatch(":?-+:?", cells[0]):
            continue
        if len(header) != len(cells) or len(set(header)) != len(header) or not all(cells):
            raise ValueError(f"{path}:{number} malformed engineering table row")
        yield number, cells[0].split()[0], dict(zip(header, cells))


def references(value):
    ids = [item.strip() for item in value.split(",")]
    if len(set(ids)) != len(ids) or not all(ids):
        raise ValueError(f"Expected unique comma-separated references: {value}")
    return sorted(ids)


def validate(tables):
    """Return located facts, keeping actual requirements in their source documents."""
    nodes, matrix = {}, {}
    reverse = defaultdict(list)
    for path, lines in tables.items():
        for number, key, row in rows(path, lines):
            location = f"{path}:{number}"
            if "sys parent" in row:
                if key in matrix or "detailed requirements" not in row:
                    raise ValueError(f"{location} duplicate or invalid matrix row {key}")
                matrix[key] = references(row["detailed requirements"])
                continue
            if not re.fullmatch(r"[A-Z][A-Z0-9]*-\d+", key) or key in nodes:
                raise ValueError(f"{location} invalid or duplicate identity {key}")
            node = {"path": path, "line": number, "content": fingerprint(list(row.values())[1:])}
            if "contract" in row:
                fields = ("owner", "consumers", "version")
                node["kind"] = "contract"
            elif "model" in row:
                fields = ("owner", "satisfies")
                node["kind"] = "model"
            elif "case" in row:
                fields = ("lead", "verifies")
                node["kind"] = "case"
            elif key.startswith("SYS-"):
                fields = ("owner",)
                node["kind"] = "system"
                if "sys parents" in row:
                    raise ValueError(f"{location} system requirement cannot have parents")
                if "accountable discipline" in row:
                    row["owner"] = row["accountable discipline"]
            elif "sys parents" in row:
                fields = ("sys parents",)
                node["kind"] = "detail"
                node["owner"] = row.get("owner", key.split("-")[0])
                parents = [p if p.startswith("SYS-") else "SYS-" + p for p in references(row["sys parents"])]
                node["parents"] = parents
                for parent in parents:
                    reverse[parent].append(key)
            elif key.startswith("A-"):
                fields = ()
                node["kind"] = "assumption"
            else:
                raise ValueError(f"{location} missing SYS parents for {key}")
            for field in fields:
                if not row.get(field):
                    raise ValueError(f"{location} {key} missing {field}")
                if field != "sys parents":
                    node[field] = row[field]
            if "test" in row:
                node["test"] = row["test"]
            for field in ("contracts", "verifies", "satisfies", "models"):
                if field in row:
                    node[field] = references(row[field])
            nodes[key] = node

    systems = {key for key, node in nodes.items() if node["kind"] == "system"}
    if not systems or systems != matrix.keys() or matrix != {k: sorted(v) for k, v in reverse.items()}:
        raise ValueError("SYS parents and reciprocal matrix disagree or are missing")
    covered = set()
    for key, node in nodes.items():
        for field, kind in (("contracts", "contract"), ("verifies", "detail"),
                            ("satisfies", "detail"), ("models", "model")):
            for target in node.get(field, []):
                if nodes.get(target, {}).get("kind") != kind:
                    raise ValueError(f"{key} unresolved {field} reference {target}")
        if node["kind"] == "case":
            covered.update(node.get("verifies", []))
    missing = {k for k, v in nodes.items() if v["kind"] == "detail"} - covered
    if missing:
        raise ValueError(f"Missing verification cases for {sorted(missing)}")
    return nodes
