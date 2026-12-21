"""Data-only checkout configurations and model assignments."""
from __future__ import annotations

from pflow_config import EFFORTS, LEVELS, ROOT, contained, read_mapping, validate


def definitions(root, directory, kind):
    entries = {}
    # --root can target a project using the helper from a separate installation.
    for base in dict.fromkeys((ROOT, root)):
        folder = contained(base, ".agents/" + directory)
        for path in sorted(folder.glob("*.yml")):
            value = read_mapping(path)
            validate(value, path.name, kind)
            key = value["id"]
            if key != path.stem or key in entries and entries[key] != value:
                raise ValueError(f"Conflicting {kind} ID or filename: {path.name}")
            entries[key] = value
    return entries


def catalog(root):
    profiles = definitions(root, "model-profiles", "profile")
    configs = definitions(root, "configurations", "configuration")
    for key, item in configs.items():
        allowed = item["model_profiles"]
        if item["defaults"]["model_profile"] not in allowed or not set(allowed) <= profiles.keys():
            raise ValueError(f"{key}: unknown or disallowed model profile")
    return configs, profiles


def select(root, local):
    key = local["configuration"]
    if key is None:
        if "model_profile" in local:
            raise ValueError("Select a configuration before setting model_profile")
        return {"adapter": "generic", "host": "generic", "defaults": {"context_mode": "standard"}}, None, {}
    configs, profiles = catalog(root)
    if key not in configs:
        raise ValueError(f"Unknown configuration {key}. Use pinitrepo list.")
    item = configs[key]
    name = local.get("model_profile", item["defaults"]["model_profile"])
    if name not in item["model_profiles"]:
        raise ValueError(f"{key}: choose a profile from {', '.join(item['model_profiles'])}")
    profile = profiles[name]
    aliases = {role: profile["roles"].get(role, profile["default"]) for role in EFFORTS}
    return item, name, aliases


def activate(root, data, local):
    item, name, aliases = select(root, local)
    key = local["configuration"]
    ids = {**item.get("models", {}), **local.get("models", {})}
    if "inherit" in ids or any(v != v.strip() or v == "inherit" for v in ids.values()):
        raise ValueError("Use exact model IDs. The alias inherit is reserved.")
    missing = set(aliases.values()) - ids.keys() - {"inherit"}
    if missing:
        raise ValueError("Supply verified provider IDs with " +
                         " ".join(f"--model {alias}=ID" for alias in sorted(missing)))
    data.pop("legacy_models", None)
    data.update(configuration=key, model_profile=name, host=item["host"],
                context_mode=item["defaults"]["context_mode"], model_ids={k: v for k, v in ids.items() if k in aliases.values()})
    data["environment"] = {**data["environment"], "platform": item["adapter"]}
    data["models"] = {role: {"model": ids.get(alias, "inherit")} for role, alias in aliases.items()}
    if not aliases:
        data["models"] = {"default": "inherit"}
    # A preset can lower execution limits. Project requirements still apply.
    execution = data["execution"] = dict(data["execution"])
    limits = item.get("execution", {})
    level = limits.get("level", "auto")
    if level != "auto" and (execution["level"] == "auto" or LEVELS.index(level) < LEVELS.index(execution["level"])):
        execution["level"] = level
    if "max_concurrency" in limits:
        execution["max_concurrency"] = min(execution["max_concurrency"], limits["max_concurrency"])
    caps = data["capabilities"] = dict(data["capabilities"])
    for cap, mode in item.get("capabilities", {}).items():
        if mode == "auto":
            continue
        if caps[cap] not in ("auto", mode):
            raise ValueError(f"{key} conflicts with capabilities.{cap}")
        caps[cap] = mode
