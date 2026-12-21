"""Select one catalog entry and reconcile only private checkout agents."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import tomllib

import yaml

from copilot_profiles import check_ignored, profile_paths, render
from pflow_catalog import catalog, select
from pflow_config import ROOT, contained, resolve, validate

LOCAL = "pflow.local.yml"
CODEX = "/.codex/agents/pflow-local-*.toml"


def choose(label, options):
    for index, option in enumerate(options, 1):
        print(f"{index}. {option}")
    answer = input(f"{label} [1]: ").strip() or "1"
    if not answer.isdecimal() or not 1 <= int(answer) <= len(options):
        raise ValueError("Choose a listed number")
    return list(options)[int(answer) - 1]


def selection(root, previous, args):
    local = {**previous, "version": 2}
    saved = dict(previous.get("model_ids", {}))
    if "models" in previous:
        if previous.get("configuration"):
            saved[previous["configuration"]] = local.pop("models")
        elif "configuration" not in previous:
            local["legacy_models"] = local.pop("models")
    if args.command == "reset":
        if saved:
            local["model_ids"] = saved
        local.pop("model_profile", None)
        return {**local, "configuration": None}
    configs, _ = catalog(root)
    key = args.name or previous.get("configuration")
    if args.command == "wizard":
        print("Current configuration:", previous.get("configuration") or "none")
        menu = {f"{item['name']} ({key})": key for key, item in configs.items()}
        key = menu[choose("Configuration", menu)]
    if key not in configs:
        raise ValueError("Choose a configuration with pinitrepo use NAME. See pinitrepo list.")
    item = configs[key]
    profile = args.profile
    if args.command == "wizard":
        profile = choose("Model profile", item["model_profiles"])
    elif args.command == "models" and not profile:
        profile = previous.get("model_profile")
    local.update(configuration=key, model_profile=profile or item["defaults"]["model_profile"])
    validate(local, LOCAL)
    _, _, roles = select(root, local)
    ids = dict(saved.pop(key, {}))
    required = set(roles.values()) - {"inherit"}
    supplied = set()
    for pair in args.model:
        alias, sep, value = pair.partition("=")
        if not sep or alias in supplied or alias not in required:
            raise ValueError(f"Expected one --model ALIAS=ID per assigned alias: {sorted(required)}")
        ids[alias] = value
        supplied.add(alias)
    if args.command == "wizard":
        for alias in sorted(required):
            default = ids.get(alias, item.get("models", {}).get(alias, ""))
            answer = input(f"Provider ID for {alias} [{default}]: ").strip()
            if answer:
                ids[alias] = answer
    if ids:
        local["models"] = ids
    if saved:
        local["model_ids"] = saved
    else:
        local.pop("model_ids", None)
    return local


def marked(name, body):
    digest = sha256(body.encode()).hexdigest()
    footer = "# PFlow generated {}" if name.endswith(".toml") else "<!-- PFlow generated {} -->"
    return body + footer.format(digest) + "\n"


def private_agents(config):
    if not config.get("configuration"):
        return {}
    platform = config["environment"]["platform"]
    roles = config["roles"]
    if platform == "copilot":
        return {path: marked(path, render(role, roles[role]["model"], True))
                for role, path in profile_paths(True).items()}
    result = {}
    if platform == "codex":
        for role, setting in roles.items():
            if role == "planner":
                continue
            filename = role.replace("_", "-") + ".toml"
            template = contained(ROOT, ".codex/agents/pflow-" + filename)
            if not template.is_file():
                raise ValueError("Install the reference .codex/agents templates for Codex support")
            text = template.read_text(encoding="utf-8")
            header, sep, body = text.partition("developer_instructions")
            header = re.sub(r"(?m)^(name|model|model_reasoning_effort)\s*=.*\n", "", header)
            header = f'name = "pflow_local_{role}"\n' + header
            if role != "executor":
                for field, key in (("model", "model"), ("model_reasoning_effort", "effort")):
                    if setting[key] != "inherit":
                        header += f"{field} = {json.dumps(setting[key])}\n"
            text = header + sep + body
            if not tomllib.loads(text).get("developer_instructions"):
                raise ValueError(f"Invalid Codex template {filename}")
            name = ".codex/agents/pflow-local-" + filename
            result[name] = marked(name, text)
    return result


def check_runs(root, config):
    prompts = contained(root, config["paths"]["prompts"])
    for path in prompts.glob("*/runs/*/*run.json"):
        name = path.relative_to(root).as_posix()
        state = json.loads(contained(root, name).read_text(encoding="utf-8"))
        if not isinstance(state, dict) or state.get("phase") != "terminal":
            raise ValueError(f"Unfinished or invalid run {name}. Finish or recover it before switching.")


def plan(root, project, previous, local, config, changes):
    agents = private_agents(config)
    old = {}
    if "configuration" not in previous and previous and previous.get("environment", {}).get("platform") == "copilot":
        legacy = resolve(root, project=project, local=previous)
        old = {name: render(role, legacy["roles"][role]["model"], True)
               for role, name in profile_paths(True).items()}
    names = set(agents)
    candidates = set(profile_paths(True).values())
    candidates.update(".codex/agents/pflow-local-" + role.replace("_", "-") + ".toml"
                      for role in config["roles"] if role != "planner")
    for name in sorted(candidates):
        path = contained(root, name)
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == agents.get(name):
            continue
        if current is not None and current != old.get(name):
            body = "".join(current.splitlines(keepends=True)[:-1])
            if marked(name, body) != current:
                if name not in agents and not previous.get("configuration"):
                    continue
                raise ValueError(f"Preserve custom edits before updating {name}")
        names.add(name)
        changes[name] = agents.get(name)
    if previous != local or names.intersection(changes):
        check_runs(root, config)
    if previous != local:
        path = contained(root, LOCAL)
        if path.exists() and "#" in path.read_text(encoding="utf-8"):
            raise ValueError("Preserve comments in pflow.local.yml. Edit the selection directly and run update.")
        changes[LOCAL] = yaml.safe_dump(local, sort_keys=False, allow_unicode=True)
    return names


def replace(root, name, content):
    dest = contained(root, name)
    if content is None:
        dest.unlink()
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
        temp.write(content)
    try:
        if dest.exists():
            shutil.copymode(dest, temp.name)
        os.replace(temp.name, dest)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def apply(root, changes, private, config, snapshot):
    originals = {}
    if private is not None and (LOCAL in changes or private.intersection(changes)):
        check_runs(root, config)
    try:
        for name, content in changes.items():
            if private is not None and (name in private or name == LOCAL):
                check_ignored(root, private)
            path = contained(root, name)
            before = path.read_bytes() if path.exists() else None
            if before != snapshot[name]:
                raise ValueError(f"{name} changed after preview. Review the new contents.")
            replace(root, name, content.encode() if content is not None else None)
            originals[name] = before
        if private is not None:
            check_ignored(root, private)
            if resolve(root) != config:
                raise ValueError("Active configuration changed during setup. Run a fresh preview.")
            for name, expected in private_agents(config).items():
                if contained(root, name).read_text(encoding="utf-8") != expected:
                    raise ValueError(f"Failed to verify {name} after setup.")
    except (OSError, ValueError):
        for name, content in reversed(originals.items()):
            replace(root, name, content)
        raise
