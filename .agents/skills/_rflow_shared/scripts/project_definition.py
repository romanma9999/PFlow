"""Read project policy and inspect evidence references without granting approval."""
import argparse
import hashlib
import json
import re
import sys

from library_text import fingerprint, markdown, sha
from rflow_config import ROOT, contained, parse_mapping, read_mapping, resolve, specification_settings


def source_path(config):
    if config["library"]["mode"] == "pure":
        return config["paths"]["specs"] + "/project.md"
    return specification_settings(config)["constitution"]


def fields(value, names, label):
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError(f"{label} requires exactly {', '.join(names)}")


def text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected nonempty text for {label}")


def level(value, label):
    if type(value) is not int or not 1 <= value <= 9:
        raise ValueError(f"{label} requires an integer TRL from 1 to 9")


def policy(data):
    """Return None for ordinary Markdown without a project block."""
    if b"rflow-project" not in data:
        return None
    document = data.decode("utf-8-sig")
    starts = [(number, line) for number, line in markdown(document, include_openers=True)
              if re.match(r"(?:`{3,}|~{3,})\s*rflow-project", line)]
    if not starts:
        return None
    if len(starts) != 1 or starts[0][1] != "```rflow-project":
        raise ValueError("Expected one rflow-project block")
    start = starts[0][0]
    lines = document.splitlines()
    end = next((i for i in range(start, len(lines)) if lines[i].strip() == "```"), None)
    if end is None:
        raise ValueError("Expected a closing triple backtick for rflow-project")
    result = parse_mapping("\n".join(lines[start:end]), "rflow-project")
    prose = ("scope", "success", "verification", "governance", "constraints")
    fields(result, (*prose, "disciplines", "target_trl", "ultimate_target_trl",
                    "environments", "deliverables"), "rflow-project")
    for name in prose:
        text(result[name], name)
    disciplines = result["disciplines"]
    if not isinstance(disciplines, list) or not disciplines:
        raise ValueError("Expected at least one discipline")
    for value in disciplines:
        text(value, "discipline")
    if len({d.strip().casefold() for d in disciplines}) != len(disciplines):
        raise ValueError("Duplicate discipline")
    for name in ("target_trl", "ultimate_target_trl"):
        level(result[name], name)
    if result["target_trl"] > result["ultimate_target_trl"]:
        raise ValueError("target_trl exceeds ultimate_target_trl")
    fields(result["environments"], ("laboratory", "relevant", "operational"), "environments")
    for name in ("environments", "deliverables"):
        if not isinstance(result[name], dict) or not result[name]:
            raise ValueError(f"Expected a nonempty {name} mapping")
        for key, value in result[name].items():
            text(key, name)
            text(value, key)
    return result


def inspect(root, config):
    name = source_path(config)
    path = contained(root, name)
    data = path.read_bytes() if path.exists() else None
    source = {"mode": config["library"]["mode"], "path": name,
              "sha256": sha(data) if data is not None else None}
    return {**source, "binding": fingerprint(source), "default_action": "review" if data is not None else "create",
            "policy": policy(data) if data is not None else None}


def preview(source, binding, data):
    if binding != source["binding"]:
        raise ValueError("Project definition changed. Review the current source again")
    proposed = policy(data)
    if proposed is None:
        raise ValueError("Missing rflow-project block")
    digest = sha(data)
    if source["sha256"] == digest:
        raise ValueError("No project change to review")
    return {"binding": binding, "proposed_sha256": digest, "policy": proposed}


def check_refs(root, refs, label, definition_sha):
    if not isinstance(refs, dict):
        raise ValueError(f"Expected path and digest mapping for {label}")
    for name, digest in refs.items():
        text(name, label)
        path = contained(root, name)
        if digest == definition_sha:
            raise ValueError(f"Use independent {label} for readiness: {name}")
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Expected SHA-256 for {name}")
        if not path.is_file():
            raise ValueError(f"Missing {label} reference: {name}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Missing or stale {label} reference: {name}")


def status(root, config, source):
    path = contained(root, config["paths"]["reports"] + "/project-readiness.yml")
    if not path.exists():
        return {**source, "readiness": "unknown"}
    record = read_mapping(path)
    fields(record, ("definition_sha256", "scopes"), "readiness record")
    if not source["sha256"] or record["definition_sha256"] != source["sha256"]:
        raise ValueError("Stale project readiness record. Review the definition and evidence")
    scopes = record["scopes"]
    if not isinstance(scopes, dict) or "system" not in scopes:
        raise ValueError("Record system readiness independently, using null for unknown levels")
    for name, item in scopes.items():
        text(name, "scope")
        fields(item, ("assessed", "approved", "evidence", "approval", "gaps"), name)
        if not isinstance(item["gaps"], list):
            raise ValueError(f"{name} requires a list of gaps")
        for gap in item["gaps"]:
            text(gap, "gap")
        for key in ("evidence", "approval"):
            check_refs(root, item[key], key, source["sha256"])
        if item["assessed"] is not None:
            level(item["assessed"], "assessed")
            if not item["evidence"]:
                raise ValueError(f"{name} assessment requires evidence")
        if item["approved"] is not None:
            level(item["approved"], "approved")
            if item["assessed"] is None or item["approved"] > item["assessed"]:
                raise ValueError(f"{name} approval exceeds demonstrated readiness")
            if not item["approval"] or set(item["approval"].values()).intersection(item["evidence"].values()):
                raise ValueError(f"{name} requires separate approval evidence")
    return {**source, "reported_scopes": scopes, "readiness": "references checked only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect")
    commands.add_parser("status")
    commands.add_parser("preview").add_argument("binding")
    args = parser.parse_args()
    try:
        config = resolve(ROOT)
        result = inspect(ROOT, config)
        if args.action == "preview":
            result = preview(result, args.binding, sys.stdin.buffer.read())
        elif args.action == "status":
            result = status(ROOT, config, result)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
