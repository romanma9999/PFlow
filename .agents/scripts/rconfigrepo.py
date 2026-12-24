"""Read, explain and update RFlow preferences without reinitializing a project."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import yaml
import rinitrepo as setup
import configuration as active
from copilot_profiles import check_ignored
from rflow_config import contained, execution_settings, read_settings, resolve
from rflow_flags import FLAGS, PERSONAL, SKILLS, resolve_flags

PROJECT = "rflow.yml"
SHARED = {"paths", "verification", "capabilities", "rules", "features", "execution"}
EDITABLE = SHARED | {"lessons", "defaults"}
# Host selection and provider IDs use the existing catalog/profile transaction.


def describe(config, category=None):
    flags = {skill: resolve_flags(config, skill)["values"] for skill in SKILLS}
    categories = {
        "flags": flags, "paths": config["paths"], "models": config["roles"],
        "lessons": config.get("lessons", {"recording": config["features"]["lessons_learned"],
                                           "retrieval": False}),
        "execution": config["execution"], "features": config["features"],
        "verification": {k: v for k, v in config["verification"].items() if k != "commands"},
        "environment": config["environment"]["platform"],
        "capabilities": config["capabilities"],
    }
    if category and category not in categories:
        raise ValueError(f"Choose from {', '.join(categories)}")
    return categories[category] if category else categories


def explain(config, tokens):
    if not tokens:
        raise ValueError("Supply a flag name or workflow invocation")
    name, *args = tokens
    if name in SKILLS:
        result = resolve_flags(config, name, args)
        # Do not echo prompts, task files or private check argv.
        result.pop("arguments")
        return result
    key = name.removeprefix("--").replace("-", "_")
    if key not in FLAGS or args:
        raise ValueError("Supply one flag name or a supported skill invocation")
    result = {}
    for skill, keys in SKILLS.items():
        if key in keys:
            entry = resolve_flags(config, skill)
            result[skill] = {"value": entry["values"][key], "source": entry["sources"][key]}
    return result


def modify(layer, key, raw):
    fields = key.split(".")
    if fields[0] not in EDITABLE or not all(fields) or fields[0] == "rules" and len(fields) > 1:
        raise ValueError("Use defaults, lessons, paths, execution, verification, features, rules or capabilities")
    if fields[0] == "verification" and (len(fields) != 2 or fields[1] == "commands"):
        raise ValueError("Manage trusted verification commands in shared project setup")
    if fields[0] == "features" and (len(fields) != 2 or fields[1] == "specifications"):
        raise ValueError("Use shared library setup to change specification management")
    parents = []
    for field in fields[:-1]:
        parents.append((layer, field))
        layer = layer.setdefault(field, {})
        if not isinstance(layer, dict):
            raise ValueError(f"{field} is not a settings group")
    if raw is None:
        layer.pop(fields[-1], None)
        for parent, field in reversed(parents):
            if not parent[field]:
                del parent[field]
    else:
        # JSON scalars and arrays, or literal strings such as model aliases and paths.
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            value = raw
        if isinstance(value, dict):
            raise ValueError("Set individual keys in one request")
        layer[fields[-1]] = value


def update(root, pairs, scope=None, dry_run=False):
    paths = {name: contained(root, name) for name in (PROJECT, active.LOCAL)}
    before = {name: p.read_bytes() if p.exists() else None for name, p in paths.items()}
    layers = {name: read_settings(p) for name, p in paths.items()}
    original = resolve(root)
    touched = set()
    for key, raw in pairs:
        shared = key.split(".")[0] in SHARED
        name = scope or (PROJECT if shared else active.LOCAL)
        if name == active.LOCAL and shared:
            raise ValueError(f"{key} requires --project")
        if name == PROJECT and key.split(".")[-1] in PERSONAL and raw == "true":
            raise ValueError("Automatic execution and refinement require --local")
        if (name, key) in touched:
            raise ValueError(f"Duplicate setting {key}")
        touched.add((name, key))
        modify(layers[name], key, raw)
        if layers[name]:
            layers[name].setdefault("version", 1)
    project, local = layers[PROJECT], layers[active.LOCAL]
    shared = resolve(root, project=project, local={})
    effective = resolve(root, project=project, local=local)
    describe(effective, "flags")
    changes = {}
    if shared["paths"] != original["paths"]:
        # Preserve all prior ignore roots without rewriting unrelated host instructions.
        planned = setup.setup(root, shared, project, setup.inspect(root), False, native=False)
        if ".gitignore" in planned:
            changes[".gitignore"] = planned[".gitignore"]
    for name, path in paths.items():
        if layers[name] == read_settings(path):
            continue
        if before[name] and b"#" in before[name]:
            raise ValueError(f"Preserve comments in {name}. Edit the requested keys in place and validate.")
        changes[name] = yaml.safe_dump(layers[name], sort_keys=False, allow_unicode=True)
    if active.LOCAL in changes:
        check_ignored(root, [])
    guards = set()
    if execution_settings(original) != execution_settings(effective):
        guards = {original["paths"]["prompts"], effective["paths"]["prompts"]}
        for folder in guards:
            active.check_runs(root, folder)
            for path in contained(root, folder).glob("specexec/*/runs/*/spec-run.yml"):
                record = yaml.safe_load(contained(root, path.relative_to(root).as_posix()).read_text())
                if not isinstance(record, dict) or record.get("status") not in ("completed", "blocked", "failed"):
                    raise ValueError(f"Finish or recover {path} before changing structural policy")
    report = {"dry_run": dry_run, "changes": list(changes),
              "settings": [{"file": name, "key": key} for name, key in sorted(touched)],
              "effective": describe(effective)}
    if dry_run or not changes:
        return report
    snapshot = dict(before)
    if ".gitignore" in changes:
        target = contained(root, ".gitignore")
        snapshot[".gitignore"] = target.read_bytes() if target.exists() else None

    def verify():
        if active.LOCAL in changes:
            check_ignored(root, [])
        if resolve(root) != effective:
            raise ValueError("Settings changed during publication")
        for name, content in changes.items():
            if contained(root, name).read_bytes() != content.encode():
                raise ValueError(f"Failed to verify {name}")

    active.apply(root, changes, None, effective, snapshot, guards, verify=verify)
    return report


def run(root, args):
    if args and args[0] == "explain":
        return explain(resolve(root), args[1:])
    parser = argparse.ArgumentParser(allow_abbrev=False, epilog="Use menu for interactive settings or menu --json to inspect choices.")
    parser.add_argument("action", nargs="?", default="show", choices=["show", "set", "reset", "validate"])
    parser.add_argument("items", nargs="*")
    parser.add_argument("--dry-run", action="store_true")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--local", dest="scope", action="store_const", const=active.LOCAL)
    scope.add_argument("--project", dest="scope", action="store_const", const=PROJECT)
    opts = parser.parse_intermixed_args(args)
    if opts.action == "show" and len(opts.items) <= 1:
        return describe(resolve(root), *opts.items)
    if opts.action == "validate" and not opts.items:
        describe(resolve(root))
        return {"valid": True}
    if opts.action == "set" and opts.items and len(opts.items) % 2 == 0:
        pairs = list(zip(opts.items[::2], opts.items[1::2]))
    elif opts.action == "reset" and len(opts.items) <= 1:
        # A bare reset is scoped to flag preferences, never installation or policy.
        pairs = [(opts.items[0] if opts.items else "defaults", None)]
    else:
        raise ValueError("Use show [category], validate, set KEY VALUE ... or reset [KEY]")
    return update(root, pairs, opts.scope, opts.dry_run)


if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["menu"] or (len(sys.argv) == 1 and sys.stdin.isatty() and sys.stdout.isatty()):
            from settings_menu import launch
            sys.exit(launch("rconfigrepo", sys.argv[1:]))
        print(json.dumps(run(Path.cwd().resolve(), sys.argv[1:]), indent=2))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        sys.exit(f"Configuration error: {exc}")
