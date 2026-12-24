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
from rflow_catalog import RENAMED, catalog, definition, preferences, select, selected_layer
from rflow_config import ROOT, contained, resolve, validate

LOCAL = "rflow.local.yml"
CODEX = "/.codex/agents/rflow-local-*.toml"


def choose(label, options, default=None):
    keys = list(options)
    index = keys.index(default) + 1 if default in keys else 1
    for number, key in enumerate(keys, 1):
        print(f"{number}. {options[key]}")
    answer = input(f"{label} [{index}]: ").strip() or str(index)
    if not answer.isdecimal() or not 1 <= int(answer) <= len(keys):
        raise ValueError("Choose a listed number")
    return keys[int(answer) - 1]


def wizard(root, previous):
    local = preferences(previous)
    key = local["active"]
    action = "environment"
    if key:
        current = local["preferences"].get(key, {}).get("profile", "default")
        print(f"Current environment  {key}\nModel profile        {current}")
        action = choose("Action", {"keep": "Keep current settings", "environment": "Change environment",
                                   "models": "Change models", "doctor": "Check configuration",
                                   "advanced": "Advanced settings"})
        if action in ("keep", "doctor", "advanced"):
            return action, None, None
    configs, profiles = catalog(root)
    if action == "environment":
        key = choose("Where do you run RFlow?", {k: v["name"] for k, v in configs.items()}, key)
    item = configs[key]
    current = local["preferences"].get(key, {}).get("profile", item["defaults"]["model_profile"])
    labels = {"inherit": "Use the current model", "openai": "OpenAI", "anthropic": "Anthropic",
              "anthropic-openai": "Anthropic + OpenAI", "custom": "Custom assignments"}
    options = {p: labels.get(p, p.replace("-", " + ").title()) for p in item["model_profiles"]}
    compact = {p: options[p] for p in options if profiles[p].get("compact")}
    if compact:
        options = {p: title for p, title in options.items() if p not in compact and p != "custom"}
        options["*"] = "Open-weight models"
        if "custom" in item["model_profiles"]:
            options["custom"] = labels["custom"]
    profile = choose("Which models?", options, "*" if current in compact else current)
    if profile == "*":
        profile = choose("Open-weight profile", compact, current)
    return "wizard", key, profile


def selection(root, previous, args):
    local = preferences(previous)
    if args.command == "reset":
        local["active"] = None
        return local
    requested = args.name or local["active"]
    if not requested:
        raise ValueError("Choose a configuration with rinitrepo use NAME. See rinitrepo list.")
    key = local["active"] = RENAMED.get(requested, requested)
    pref = dict(local["preferences"].get(key, {}))
    validate({"configuration": key, "version": 2}, LOCAL)
    item = definition(root, "configuration", key)
    profile = args.profile or pref.get("profile") or item["defaults"]["model_profile"]
    if requested == "vscode-copilot-openweight" and not args.profile:
        if not pref.get("profile") or not definition(root, "profile", profile).get("compact"):
            profile = "laguna-gemma"
    if args.available_effort:
        pref.pop("inherit_effort", None)
    pref["profile"] = profile
    local["preferences"][key] = pref
    validate(local, LOCAL)
    _, _, roles = select(root, selected_layer(local))
    ids = dict(pref.get("models", {}))
    custom = profile == "custom"
    required = {"default", *roles} if custom else set(roles.values()) - {"inherit"}
    supplied = set()
    for pair in args.model:
        alias, sep, value = pair.partition("=")
        if not sep or alias in supplied or alias not in required:
            raise ValueError(f"Expected one --model ALIAS=ID per assigned alias: {sorted(required)}")
        ids[alias] = value
        supplied.add(alias)
    if args.command == "wizard":
        for alias in (["default", *roles] if custom else sorted(required)):
            default = ids.get(alias, item.get("models", {}).get(alias, ""))
            if not custom and default and (args.available_model is None or default in args.available_model):
                continue
            hint = default or ("use default" if custom and alias != "default" else "required")
            answer = input(f"Provider ID for {alias} [{hint}]: ").strip()
            if answer:
                ids[alias] = answer
    if ids:
        pref["models"] = ids
    return local


def missing_files(root, config):
    required = [".agents/scripts/rconfigrepo.py", ".agents/skills/_rflow_shared/scripts/rflow_flags.py",
                ".agents/scripts/rinitrepo.py", ".agents/scripts/configuration.py",
                ".agents/scripts/copilot_profiles.py", ".agents/skills/_rflow_shared/portable.md",
                ".agents/skills/_rflow_shared/config.schema.json",
                ".agents/skills/_rflow_shared/scripts/rflow_config.py",
                ".agents/skills/_rflow_shared/scripts/rflow_catalog.py"]
    required.extend(f".agents/skills/{skill}/SKILL.md" for skill in
                    ("rinitrepo", "rconfigrepo", "rcreate", "rfinalize", "rplan", "rexec", "rexecplan", "rexecbatch", "rverify"))
    if config.get("configuration"):
        required.extend((".agents/config/environments.yml", ".agents/config/profiles.yml"))
    return [name for name in required if not contained(root, name).is_file()]


def summary(report):
    if "configurations" in report:
        return "\n".join(f"{key:22} {item['name']}" for key, item in report["configurations"].items())
    env = report.get("environment", {})
    platform = env["platform"] if isinstance(env, dict) else env
    lines = [f"Environment    {report.get('configuration') or platform}",
             f"Model profile  {report.get('model_profile') or 'unselected'}"]
    for role, request in report.get("roles", {}).items():
        setting = request.get("requested", request)
        title = role.replace("_", " ").capitalize()
        lines.append(f"{title:20} {setting['model']}")
    decision = report["execution"]
    if "requested_level" in decision:
        lines.append(f"Execution      {decision['level']} (requested {decision['requested_level']})")
    else:
        lines.append(f"Requested      {decision['level']}")
    if report.get("notice"):
        lines.append(report["notice"])
    if "features" in report:
        lines.append("Specifications " + ("enabled" if report["features"]["specifications"] else "disabled"))
    if "status" in report:
        lines.append(f"Status         {report['status']}")
    if "installation" in report:
        lines.append(f"Installation   {report['installation']}")
    if decision.get("unknown"):
        lines.append("Unverified     " + ", ".join(decision["unknown"]))
    for blocker in dict.fromkeys(decision.get("blockers", [])):
        lines.append("Blocked        " + blocker)
    if "changes" in report:
        lines.append("Files          " + (", ".join(report["changes"]) or "No changes"))
    if any(r.get("notes") for r in report.get("roles", {}).values()):
        lines.append("Confirm model and reasoning settings in your client before dispatch.")
    return "\n".join(lines)


def marked(name, body):
    digest = sha256(body.encode()).hexdigest()
    footer = "# RFlow generated {}" if name.endswith(".toml") else "<!-- RFlow generated {} -->"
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
            template = contained(ROOT, ".codex/agents/rflow-" + filename)
            if not template.is_file():
                raise ValueError("Install the reference .codex/agents templates for Codex support")
            text = template.read_text(encoding="utf-8")
            header, sep, body = text.partition("developer_instructions")
            header = re.sub(r"(?m)^(name|model|model_reasoning_effort)\s*=.*\n", "", header)
            header = f'name = "rflow_local_{role}"\n' + header
            if role != "executor":
                for field, key in (("model", "model"), ("model_reasoning_effort", "effort")):
                    if setting[key] != "inherit":
                        header += f"{field} = {json.dumps(setting[key])}\n"
            text = header + sep + body
            if not tomllib.loads(text).get("developer_instructions"):
                raise ValueError(f"Invalid Codex template {filename}")
            name = ".codex/agents/rflow-local-" + filename
            result[name] = marked(name, text)
    return result


def check_runs(root, prompt_root):
    prompts = contained(root, prompt_root)
    for path in prompts.glob("*/runs/*/*run.json"):
        name = path.relative_to(root).as_posix()
        state = json.loads(contained(root, name).read_text(encoding="utf-8"))
        if (not isinstance(state, dict) or state.get("phase") != "terminal"
                or state.get("cleanup") in ("pending", "in_progress")):
            raise ValueError(f"Unfinished or invalid run {name}. Finish or recover it before switching.")


def plan(root, project, previous, local, config, changes):
    agents = private_agents(config)
    old = {}
    if previous and not {"active", "configuration"}.intersection(previous) and (
            previous.get("environment", {}).get("platform") or project.get("environment", {}).get("platform")) == "copilot":
        legacy = resolve(root, project=project, local=previous)
        old = {name: render(role, legacy["roles"][role]["model"], True)
               for role, name in profile_paths(True).items()}
    names = set(agents)
    candidates = set(profile_paths(True).values())
    candidates.update(".codex/agents/rflow-local-" + role.replace("_", "-") + ".toml"
                      for role in config["roles"] if role != "planner")
    for name in sorted(candidates):
        path = contained(root, name)
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == agents.get(name):
            continue
        if current is not None and current != old.get(name):
            body = "".join(current.splitlines(keepends=True)[:-1])
            if marked(name, body) != current:
                if name not in agents and not previous.get("configuration", previous.get("active")):
                    continue
                raise ValueError(f"Preserve custom edits before updating {name}")
        names.add(name)
        changes[name] = agents.get(name)
    if previous != local:
        path = contained(root, LOCAL)
        if path.exists() and "#" in path.read_text(encoding="utf-8"):
            raise ValueError("Preserve comments in rflow.local.yml. Edit the selection directly and run update.")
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


def apply(root, changes, private, config, snapshot, guard_roots, *, verify=None):
    originals = {}
    for prompt_root in guard_roots:
        check_runs(root, prompt_root)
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
        if verify:
            verify()
    except Exception as failure:
        errors = []
        for name, content in reversed(originals.items()):
            try:
                path = contained(root, name)
                expected = changes[name].encode() if changes[name] is not None else None
                if (path.read_bytes() if path.exists() else None) != expected:
                    raise ValueError(f"Concurrent change to {name}")
                replace(root, name, content)
            except (OSError, ValueError) as error:
                errors.append(f"{name}: {error}")
        if errors:
            raise ValueError(f"Rollback incomplete: {errors}") from failure
        raise
