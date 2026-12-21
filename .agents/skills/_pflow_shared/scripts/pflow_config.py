"""Project settings. Resolution is read-only and never runs project commands."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCHEMA = Path(__file__).resolve().parents[1] / "config.schema.json"
ALIASES = {"sol": "gpt-6.2-sol", "terra": "gpt-5.6-terra"}
COPILOT_ALIASES = {**ALIASES, "opus": "claude-opus-5.5"}
EFFORTS = {"planner": "high", "plan_orchestrator": "high",
           "batch_orchestrator": "high", "executor": "medium", "judge": "xhigh"}
SPEC_DEFAULTS = {"provider": "speckit", "constitution": ".specify/memory/constitution.md",
                 "task_source": "auto", "persistence": "living"}
LEVELS = ("basic", "standard", "advanced")
CAPS = ("multi_agent", "parallel_execution", "independent_context",
        "persistent_agents", "git_worktrees", "model_selection")
DEFAULTS = {
    "version": 1,
    "environment": {"platform": "auto", "python": "auto", "shell": "auto"},
    "capabilities": dict.fromkeys(CAPS, "auto"),
    "models": {},
    "execution": {"level": "auto", "max_concurrency": 4, "max_repairs": 2, "allow_fallback": True},
    "paths": {"prompts": "prompts", "runtime": ".runtime", "specs": "specs",
              "reports": "reports", "lessons": ".agents/skills/_pflow_env"},
    "features": {"specifications": True, "benchmarks": True, "lessons_learned": True},
    "verification": {"strategy": "proportional", "independent_review": "preferred", "commands": {}},
    "rules": [],
}


def merge(base, overlay):
    result = dict(base)
    for key, value in overlay.items():
        result[key] = merge(base.get(key, {}), value) if isinstance(value, dict) else value
    return result


def read_mapping(path):
    if path.is_symlink():
        raise ValueError(f"{path.name}: configuration must be a regular local file")
    if not path.exists():
        return {}
    import yaml

    class UniqueLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            values = super().construct_mapping(node, deep)
            if len(values) != len(node.value) or not all(isinstance(k, str) for k in values):
                raise ValueError(f"{path.name}: expected unique string keys")
            return values

    try:
        value = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"{path.name}: invalid YAML near {getattr(exc, 'problem_mark', None)}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path.name}: expected a mapping")
    return value


def read_settings(path):
    value = read_mapping(path)
    if path.exists():
        validate(value, path.name)
    return value


def validate(value, source):
    from jsonschema import Draft202012Validator
    validator = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    for error in validator.iter_errors(value):
        raise ValueError(f"{source} {error.json_path}: {error.message}")


def contained(root, name):
    if not re.fullmatch(r"[.A-Za-z0-9_-][.A-Za-z0-9_ /-]*", name):
        raise ValueError(f"Expected a repository-relative path: {name!r}")
    path = root
    for part in name.split("/"):
        if part.lower() in ("", ".", "..", ".git") or part.endswith((".", " ")) or part.startswith(" "):
            raise ValueError(f"Unsafe path: {name!r}")
        path /= part
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Unsafe path or symlink: {name!r}")
    return path


def check_paths(root, paths):
    for key, name in paths.items():
        path = contained(root, name)
        if path.exists() and not path.is_dir():
            raise ValueError(f"paths.{key} is not a directory")
        if name.split('/')[0].lower() in ('.codex', '.agents') and not (
                key == "lessons" and name == DEFAULTS["paths"]["lessons"]):
            raise ValueError(f"paths.{key} overlaps framework files")
        for other, parent in paths.items():
            if other == key:
                continue
            if name.lower() == parent.lower() or (name.lower().startswith(parent.lower() + "/")
                    and (key, other) != ("lessons", "runtime")):
                raise ValueError(f"Conflicting paths: {key} and {other}")


def enforce(project, effective):
    policy = project.get("verification", {})
    for field, strict in (("independent_review", "required"), ("strategy", "full")):
        if policy.get(field) == strict and effective["verification"][field] != strict:
            raise ValueError(f"Cannot weaken verification.{field}")
    for name, cmd in policy.get("commands", {}).items():
        if effective["verification"]["commands"].get(name) != cmd:
            raise ValueError(f"Cannot override project check {name}")
    if not set(project.get("rules", [])) <= set(effective["rules"]):
        raise ValueError("Cannot remove project rules")
    for key, enabled in project.get("features", {}).items():
        if not enabled and effective["features"][key]:
            raise ValueError(f"Cannot re-enable disabled project feature {key} locally")
    for key, mode in project.get("capabilities", {}).items():
        if mode != "auto" and effective["capabilities"][key] != mode:
            raise ValueError(f"Cannot override project capability {key}")
    limits = project.get("execution", {})
    ceiling = limits.get("level", "auto")
    level = effective["execution"]["level"]
    if ceiling != "auto" and (level == "auto" or LEVELS.index(level) > LEVELS.index(ceiling)):
        raise ValueError(f"Cannot raise project execution.level above {ceiling}. Remove the local override.")
    if limits.get("allow_fallback") is False and ceiling != "auto" and level != ceiling:
        raise ValueError("Project forbids fallback from its required execution level")
    for key in ("max_concurrency", "max_repairs", "allow_fallback"):
        if key in limits and effective["execution"][key] > limits[key]:
            raise ValueError(f"Cannot raise project limit {key}")


def specification_settings(config):
    return {**SPEC_DEFAULTS, "root": config["paths"]["specs"], **config.get("specifications", {})}


def resolve(root=ROOT, *, project=None, local=None, overrides=None):
    root = Path(root).resolve()
    if project is None:
        project = read_settings(root / "pflow.yml")
    if local is None:
        local = read_settings(root / "pflow.local.yml")
    for source, layer in (("project", project), ("local", local), ("arguments", overrides)):
        if layer is not None and layer != {}:
            validate(layer, source)
    if "paths" in local or (overrides and "paths" in overrides):
        raise ValueError("Keep shared artifact paths in pflow.yml")
    data = merge(merge(merge(DEFAULTS, project), local), overrides or {})
    enforce(project, data)
    if "specifications" in local or "specifications" in (overrides or {}):
        raise ValueError("Keep specification sources in shared pflow.yml")
    if "specifications" in project:
        specs = data["specifications"] = specification_settings(data)
        if "specs" in project.get("paths", {}) and specs["root"] != data["paths"]["specs"]:
            raise ValueError("Conflicting specifications.root and paths.specs")
        data["paths"] = {**data["paths"], "specs": specs["root"]}
        constitution = contained(root, specs["constitution"])
        if constitution.is_relative_to(contained(root, data["paths"]["prompts"])):
            raise ValueError("Keep the constitution outside generated prompts")
        if ("constitution" in project["specifications"] and data["features"]["specifications"]
                and not constitution.is_file()):
            raise ValueError("Missing configured Spec Kit constitution")
    check_paths(root, data["paths"])
    for rule in data["rules"]:
        if not contained(root, rule).is_file():
            raise ValueError(f"Missing project rule: {rule}")
    if any(" " in data["paths"][key] for key in ("prompts", "lessons")):
        raise ValueError("Prompt and lesson roots must be space-free for portable assignments")
    env = data["environment"] = dict(data["environment"])
    if env["platform"] == "auto":
        platform = os.environ.get("PFLOW_PLATFORM")
        if platform and platform not in ("generic", "codex", "copilot"):
            raise ValueError("PFLOW_PLATFORM must be generic, codex or copilot")
        env["platform"] = platform or ("codex" if (root / ".codex/agents/pflow-judge.toml").is_file() else "generic")
    models = data.pop("models")
    copilot = env["platform"] == "copilot"
    aliases = COPILOT_ALIASES if copilot else ALIASES
    if copilot and not any("level" in layer.get("execution", {}) for layer in (project, local, overrides or {})):
        data["execution"] = {**data["execution"], "level": "standard"}
    roles = {}
    for role, effort in EFFORTS.items():
        common = models.get("orchestrator", {}) if role.endswith("_orchestrator") else {}
        default = "inherit" if env["platform"] == "generic" else "sol"
        if copilot:
            effort = "inherit"
            if role in ("planner", "judge"):
                default = "opus"
        setting = {"model": models.get("default", default), "effort": effort, **common, **models.get(role, {})}
        setting["model"] = aliases.get(setting["model"], setting["model"])
        if data["capabilities"]["model_selection"] == "disabled":
            if "model" in models.get(role, {}) or "model" in common or "default" in models:
                if setting["model"] != "inherit":
                    raise ValueError("Model selection disabled: use inherit")
            setting = {"model": "inherit", "effort": "inherit"}
        roles[role] = setting
    if env["shell"] != "auto" and not env["shell"].strip():
        raise ValueError("Invalid shell")
    data["roles"] = roles
    data["planner_effort_override"] = (roles["planner"]["effort"] if copilot or
                                       data["capabilities"]["model_selection"] == "disabled"
                                       else models.get("planner", {}).get("effort"))
    caps = data["capabilities"]
    review = data["verification"]["independent_review"]
    if review == "required" and (data["execution"]["level"] == "basic" or
            "disabled" in (caps["multi_agent"], caps["independent_context"])):
        raise ValueError("Independent review required but disabled by configuration")
    if caps["multi_agent"] == "disabled" and any(caps[k] == "enabled" for k in
            ("independent_context", "persistent_agents", "parallel_execution")):
        raise ValueError("Conflicting multi-agent capabilities")
    if caps["parallel_execution"] == "disabled" or data["execution"]["level"] in ("basic", "standard"):
        data["execution"] = {**data["execution"], "max_concurrency": 1}
    if data["execution"]["level"] == "advanced" and (
            any(caps[k] == "disabled" for k in CAPS if k != "model_selection") or review == "disabled"):
        raise ValueError("Advanced execution conflicts with disabled capabilities")
    return data


def interpreter(root, explicit=None, config=None):
    configured = (config or resolve(root))["environment"]["python"]
    for key, value in (("argument", explicit), ("PFLOW_PYTHON", os.getenv("PFLOW_PYTHON")),
                       ("environment.python", configured if configured != "auto" else None),
                       ("CODEX_WORKSPACE_PYTHON", os.getenv("CODEX_WORKSPACE_PYTHON"))):
        if value:
            return str((root / value).absolute()), key
    legacy = root / ".codex/python-runtime.json"
    if legacy.is_file():
        value = json.loads(legacy.read_text(encoding="utf-8")).get("python_executable")
        if not isinstance(value, str) or not value:
            raise ValueError("Invalid local Python runtime configuration")
        return str((root / value).absolute()), ".codex/python-runtime.json"
    return sys.executable, "controller_invocation"


def python_path(root, explicit=None, config=None):
    path = Path(interpreter(root, explicit, config)[0])
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError(f"Missing Python executable: {path}")
    return str(path)


def role_settings(config, role, observed, models=None, efforts=None):
    """Resolve a dispatch request, never report it as an observed launch."""
    setting = dict(config["roles"][role])
    blockers, notes = [], []
    for field, options in (("model", models), ("effort", efforts)):
        value = setting[field]
        if value == "inherit":
            continue
        if (options is not None and value not in options) or (
                field == "model" and observed.get("model_selection") is False):
            if field == "model" or not config["execution"]["allow_fallback"]:
                blockers.append(f"Unavailable {field}: {value}")
            else:
                notes.append(f"Unsupported effort {value} omitted")
                setting[field] = "inherit"
        elif options is None:
            notes.append(f"Verify {field} at dispatch")
    return {"requested": setting, "blockers": blockers, "notes": notes}


def negotiate(config, observed):
    """Only a host observation can establish support. Never synthesize authority."""
    policy = config["capabilities"]
    active = {key: policy[key] != "disabled" and observed.get(key) is True for key in CAPS}
    blockers = [key for key in CAPS if policy[key] == "enabled" and not active[key]]
    execution = config["execution"]
    review = config["verification"]["independent_review"]
    independent = active["multi_agent"] and active["independent_context"] and review != "disabled"
    advanced = independent and active["persistent_agents"] and active["parallel_execution"] and active["git_worktrees"]
    levels = LEVELS
    available = 2 if advanced else 1 if independent else 0
    requested = execution["level"]
    desired = available if requested == "auto" else levels.index(requested)
    if desired > available and not execution["allow_fallback"]:
        blockers.append(requested)
    level = levels[min(desired, available)]
    if level == "basic" and review == "required":
        blockers.append("independent review")
    return {"level": level, "blockers": blockers, "available": active,
            "concurrency": execution["max_concurrency"] if level == "advanced" else 1,
            "unknown": [k for k in CAPS if k not in observed and policy[k] != "disabled"]}


ROUTES = {
    "direct": (),
    "verify": ("judge",),
    "single": ("plan_orchestrator", "executor", "judge"),
    "independent_batch": ("batch_orchestrator", "plan_orchestrator", "executor", "judge"),
}


def execution_policy(config, observed, models=None, efforts=None, *, route=None, role=None, formal=False):
    """Return host eligibility separately from plan shape and user authorization."""
    if not isinstance(observed, dict) or any(k not in CAPS or type(v) is not bool for k, v in observed.items()):
        raise ValueError("Expected host observations as capability names with boolean values")
    decision = negotiate(config, observed)
    active = decision["available"]
    roles = {name: role_settings(config, name, observed, models, efforts) for name in config["roles"]}
    decision["roles"] = roles
    requested = config["execution"]["level"]
    decision["fallback"] = requested if requested not in ("auto", decision["level"]) else None
    decision["unavailable"] = [k for k in CAPS if observed.get(k) is False]
    reasons = {}
    for mode, required in ROUTES.items():
        issues = list(decision["blockers"])
        if mode == "direct" and (formal or config["verification"]["independent_review"] == "required"):
            issues.append("Independent review required. Use verified execution.")
        if required and decision["level"] == "basic":
            issues.append("Requires standard execution with independent context")
        if mode in ("single", "independent_batch"):
            for key in ("persistent_agents", "git_worktrees"):
                if not active[key]:
                    issues.append(f"Confirm required capability {key}")
        for name in required:
            issues.extend(f"{name}: {msg}" for msg in roles[name]["blockers"])
            if roles[name]["requested"]["model"] != "inherit" and models is None:
                issues.append(f"{name}: confirm model inventory with --available-model")
        reasons[mode] = issues
    decision["route_blockers"] = reasons
    decision["eligible_routes"] = [mode for mode, issues in reasons.items() if not issues]
    if route:
        decision["blockers"] = list(reasons[route])
    else:
        for name in ([role] if role else roles):
            decision["blockers"].extend(f"{name}: {msg}" for msg in roles[name]["blockers"])
    return decision


def execution_settings(config, *, legacy=False):
    """Persist a fingerprint instead of local files, commands or credential values."""
    from hashlib import sha256
    identity = config
    if not legacy:
        # Report destinations have no execution effect. Batch validation checks
        # the immutable plan against live capacity, including any reduced cap.
        identity = {**config, "paths": dict(config["paths"]), "execution": dict(config["execution"])}
        del identity["paths"]["reports"]
        del identity["execution"]["max_concurrency"]
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    settings = {"settings_sha256": sha256(encoded).hexdigest(), "roles": config["roles"]}
    if not legacy:
        settings["version"] = 2
    return settings
