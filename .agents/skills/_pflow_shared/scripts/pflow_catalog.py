"""Resolve one checkout selection. Only list and the wizard enumerate extensions."""
from functools import cache

from pflow_config import EFFORTS, LEVELS, ROOT, contained, read_mapping, validate

RENAMED = {"codex-openai": "codex", "vscode-codex-openai": "vscode-codex",
           "vscode-copilot-openweight": "vscode-copilot"}


@cache
def built_in_catalog():
    environments = read_mapping(contained(ROOT, ".agents/config/environments.yml"))
    catalog = read_mapping(contained(ROOT, ".agents/config/profiles.yml"))
    if not environments or not isinstance(catalog.get("profiles"), dict):
        raise ValueError("Install both catalogs from .agents/config")
    validate(catalog.get("models", {}), "profiles.yml models", "ids")
    return environments, catalog["profiles"], catalog.get("models", {})


def definition(root, kind, key):
    environments, profiles, models = built_in_catalog()
    environment = kind == "configuration"
    raw = (environments if environment else profiles).get(key)
    value = None
    if raw is not None:
        if not isinstance(raw, dict):
            raise ValueError(f"Invalid {kind} {key}")
        fields = dict(raw)
        if environment:
            choices = fields.pop("profiles", None)
            if not isinstance(choices, list) or not choices:
                raise ValueError(f"{key} needs a list of profiles")
            value = {"host": key, "model_profiles": choices, "models": models,
                     "defaults": {"model_profile": choices[0], "context_mode": "standard"}, **fields}
            if value.get("adapter") == "copilot":
                value.setdefault("execution", {"level": "standard"})
        else:
            value = {"default": fields.pop("default", None), "compact": fields.pop("compact", False),
                     "roles": fields}
        value.update(version=1, id=key)
    # Retain custom v2 extensions. An upgraded installation may still have old built-ins.
    directory = "configurations" if environment else "model-profiles"
    for base in dict.fromkeys((ROOT, root)):
        path = contained(base, f".agents/{directory}/{key}.yml")
        if not path.exists():
            continue
        extra = read_mapping(path)
        if extra.get("id") != key or (value is not None and raw is None and value != extra):
            raise ValueError(f"Conflicting {kind} ID or filename: {path.name}")
        if raw is None:
            value = extra
    if value is None:
        raise ValueError(f"Unknown {kind} {key}. Use pinitrepo list.")
    validate(value, key, kind)
    if environment and value["defaults"]["model_profile"] not in value["model_profiles"]:
        raise ValueError(f"{key}: disallowed default profile")
    return value


def catalog(root):
    environments, profiles, _ = built_in_catalog()
    def entries(kind, directory, items):
        keys = dict.fromkeys(items)
        for base in dict.fromkeys((ROOT, root)):
            for path in sorted(contained(base, ".agents/" + directory).glob("*.yml")):
                if kind == "configuration" and path.stem in RENAMED:
                    continue
                keys[path.stem] = None
        return {key: definition(root, kind, key) for key in keys}
    configs = entries("configuration", "configurations", environments)
    choices = entries("profile", "model-profiles", profiles)
    for key, item in configs.items():
        if not set(item["model_profiles"]) <= choices.keys():
            raise ValueError(f"{key}: unknown model profile")
    return configs, choices


LEGACY_DEFAULTS = {"vscode-copilot-openweight": "laguna-gemma", "vscode-copilot": "anthropic-openai"}


def preferences(local):
    """Convert existing personal settings only when the user changes their selection."""
    if "active" in local:
        return {**local, "preferences": dict(local.get("preferences", {}))}
    result = dict(local, version=2)
    previous = result.pop("configuration", None)
    active = RENAMED.get(previous, previous)
    saved = {}
    for name, ids in result.pop("model_ids", {}).items():
        key = RENAMED.get(name, name)
        entry = saved.setdefault(key, {})
        entry.setdefault("models", {}).update(ids)
    models = result.pop("models", {})
    if active:
        entry = saved.setdefault(active, {})
        if models:
            entry.setdefault("models", {}).update(models)
        if "model_profile" in result or previous in LEGACY_DEFAULTS:
            entry["profile"] = result.pop("model_profile", LEGACY_DEFAULTS.get(previous))
    elif models:
        result["legacy_models"] = models
    return {**result, "active": active, "preferences": saved}


def selected_layer(local):
    if "active" not in local:
        if local.get("configuration") in LEGACY_DEFAULTS and "model_profile" not in local:
            return {**local, "model_profile": LEGACY_DEFAULTS[local["configuration"]]}
        return local
    layer = dict(local)
    key = layer.pop("active")
    pref = layer.pop("preferences", {}).get(key, {})
    layer.update(configuration=key, models=pref.get("models", {}))
    if "profile" in pref:
        layer["model_profile"] = pref["profile"]
    if pref.get("inherit_effort"):
        layer["inherit_effort"] = True
    return layer


def select(root, local):
    key = local["configuration"]
    if key is None:
        if "model_profile" in local:
            raise ValueError("Select a configuration before setting model_profile")
        return {"adapter": "generic", "host": "generic", "defaults": {"context_mode": "standard"}}, None, {}
    item = definition(root, "configuration", RENAMED.get(key, key))
    name = local.get("model_profile", item["defaults"]["model_profile"])
    if name not in item["model_profiles"]:
        raise ValueError(f"{key}: choose a profile from {', '.join(item['model_profiles'])}")
    profile = definition(root, "profile", name)
    if profile.get("compact") or key == "vscode-copilot-openweight":
        item = {**item, "defaults": {**item["defaults"], "context_mode": "compact"},
                "capabilities": {**item.get("capabilities", {}), "parallel_execution": "disabled"}}
    aliases = {role: profile["roles"].get(role, profile["default"]) for role in EFFORTS}
    if name == "custom":
        ids = local.get("models", {})
        aliases = {role: role if role in ids else "default" for role in EFFORTS}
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
