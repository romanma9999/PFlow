"""Project settings. Resolution is read-only and never runs project commands."""
from __future__ import annotations

from functools import cache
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
CAPS = ("multi_agent", "parallel_execution", "independent_context",
        "persistent_agents", "git_worktrees", "model_selection")
LEVELS = ("basic", "standard", "advanced")
DEFAULTS = {
    "version": 1,
    "environment": {"platform": "auto", "python": "auto", "shell": "auto"},
    "capabilities": dict.fromkeys(CAPS, "auto"),
    "models": {},
    "execution": {"level": "auto", "max_concurrency": 4, "max_repairs": 2, "allow_fallback": True},
    "paths": {"prompts": "prompts", "runtime": ".runtime", "specs": "specs",
              "reports": "reports", "lessons": ".agents/skills/_rflow_env"},
    "features": {"specifications": False, "benchmarks": True, "lessons_learned": False},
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
    return parse_mapping(path.read_text(encoding="utf-8"), path.name)


def parse_mapping(text, source):
    """Read unique string keys from standalone or embedded YAML."""
    import yaml

    class UniqueLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            values = super().construct_mapping(node, deep)
            if len(values) != len(node.value) or not all(isinstance(k, str) for k in values):
                raise ValueError(f"{source}: expected unique string keys")
            return values

    try:
        value = yaml.load(text, Loader=UniqueLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"{source}: invalid YAML near {getattr(exc, 'problem_mark', None)}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{source}: expected a mapping")
    return value


def read_settings(path):
    value = read_mapping(path)
    if path.exists():
        validate(value, path.name)
    return value


@cache
def schema_validator():
    from jsonschema import Draft202012Validator
    return Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))


def validate(value, source, definition=None):
    validator = schema_validator()
    if definition:
        validator = validator.evolve(schema=validator.schema["$defs"][definition])
    for error in validator.iter_errors(value):
        raise ValueError(f"{source} {error.json_path}: {error.message}")


def contained(root, name, *, inspect=True):
    if not re.fullmatch(r"[.A-Za-z0-9_-][.A-Za-z0-9_ /-]*", name):
        raise ValueError(f"Expected a repository-relative path: {name!r}")
    path = root
    for part in name.split("/"):
        if part.lower() in ("", ".", "..", ".git") or part.endswith((".", " ")) or part.startswith(" "):
            raise ValueError(f"Unsafe path: {name!r}")
        path /= part
        if inspect and (path.is_symlink() or not path.resolve().is_relative_to(root.resolve())):
            raise ValueError(f"Unsafe path or symlink: {name!r}")
    return path


def check_paths(root, paths):
    for key, name in paths.items():
        path = contained(root, name, inspect=key != "lessons")
        if key != "lessons" and path.exists() and not path.is_dir():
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
    if ceiling != "auto":
        requested = effective["execution"]["level"]
        if requested == "auto":
            effective["execution"]["level"] = ceiling
        elif LEVELS.index(requested) > LEVELS.index(ceiling):
            raise ValueError(f"execution.level exceeds project limit {ceiling}")
        elif requested != ceiling and not limits.get("allow_fallback", True):
            raise ValueError(f"Project requires execution.level {ceiling} without fallback")
    for key in ("max_concurrency", "max_repairs", "allow_fallback"):
        if key in limits and effective["execution"][key] > limits[key]:
            raise ValueError(f"Cannot raise project limit {key}")


def provider_for(config):
    if config["library"]["mode"] == "pure":
        return None
    if config["library"]["provider"] == "speckit":
        import speckit_provider
        return speckit_provider
    raise ValueError("Unsupported library provider")


def specification_settings(config):
    if not config["features"]["specifications"]:
        return {}
    return provider_for(config).settings(config)


def library_policy(project):
    """Read the repository decision independently of checkout and host defaults."""
    policy = project.get("library")
    enabled = project.get("features", {}).get("specifications")
    legacy = project.get("specifications")
    if policy is None:
        if legacy is not None:
            policy = {"mode": "managed", "provider": legacy.get("provider", "speckit")}
        elif enabled:
            raise ValueError("Ambiguous legacy flag. Declare library.mode and provider in shared rflow.yml")
        else:
            policy = {"mode": "pure"}
    managed = policy["mode"] == "managed"
    if enabled is not None and managed != enabled:
        raise ValueError("Conflicting library.mode and features.specifications")
    if managed:
        if policy.get("provider") != "speckit":
            raise ValueError("Missing or unsupported managed library.provider")
    elif policy.get("engineering"):
        raise ValueError("Engineering lifecycle checks require managed mode")
    elif "provider" in policy or legacy is not None:
        raise ValueError("Pure library cannot select a provider or specifications settings")
    return policy


def resolve(root=ROOT, *, project=None, local=None, overrides=None):
    root = Path(root).resolve()
    provided = (("project", project), ("local", local), ("arguments", overrides))
    if project is None:
        project = read_settings(root / "rflow.yml")
    if local is None:
        local = read_settings(root / "rflow.local.yml")
    for source, layer in provided:
        if layer is not None and layer != {}:
            validate(layer, source)
    for layer in (local, overrides or {}):
        if "library" in layer or "specifications" in layer or "specifications" in layer.get("features", {}):
            raise ValueError("Keep library policy and specification sources in shared rflow.yml")
    if "paths" in local or (overrides and "paths" in overrides):
        raise ValueError("Keep shared artifact paths in rflow.yml")
    if any({"configuration", "active"}.intersection(layer) for layer in (project, overrides or {})):
        raise ValueError("Keep the active configuration in rflow.local.yml")
    if {"active", "configuration"}.intersection(local):
        from rflow_catalog import selected_layer
        local = selected_layer(local)
    data = merge(merge(merge(DEFAULTS, project), local), overrides or {})
    if project.get("version") == 2 and "configuration" not in local and data["environment"]["platform"] == "auto":
        data["environment"] = {**data["environment"], "platform": "generic"}
    inherit_effort = data.pop("inherit_effort", False)
    if "configuration" in local:
        from rflow_catalog import activate
        activate(root, data, local)
    data["library"] = library_policy(project)
    if (root / ".rflow-library.json").exists() and data["library"]["mode"] != "managed":
        raise ValueError("Migrated library requires its shared managed configuration")
    data["features"] = {**data["features"], "specifications": data["library"]["mode"] == "managed"}
    enforce(project, data)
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
        platform = os.environ.get("RFLOW_PLATFORM")
        if platform and platform not in ("generic", "codex", "copilot"):
            raise ValueError("RFLOW_PLATFORM must be generic, codex or copilot")
        env["platform"] = platform or ("codex" if (root / ".codex/agents/rflow-judge.toml").is_file() else "generic")
    models = data.pop("models")
    copilot = env["platform"] == "copilot"
    aliases = COPILOT_ALIASES if copilot else ALIASES
    selected = "configuration" in local
    if copilot and not selected and not any(
            "level" in layer.get("execution", {}) for layer in (project, local, overrides or {})):
        data["execution"] = {**data["execution"], "level": "standard"}
    roles = {}
    for role, effort in EFFORTS.items():
        common = models.get("orchestrator", {}) if role.endswith("_orchestrator") else {}
        default = "inherit" if env["platform"] == "generic" else "sol"
        if selected and (inherit_effort or env["platform"] == "generic" or models.get(role, {}).get("model") == "inherit"):
            effort = "inherit"
        if copilot:
            effort = "inherit"
            if role in ("planner", "judge"):
                default = "opus"
        setting = {"model": models.get("default", default), "effort": effort, **common, **models.get(role, {})}
        if not selected:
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
    planner = roles["planner"]
    inherit = copilot or (selected and planner["effort"] == "inherit") or data["capabilities"]["model_selection"] == "disabled"
    data["planner_effort_override"] = planner["effort"] if inherit else models.get("planner", {}).get("effort")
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
    from rflow_flags import configure, PERSONAL
    configure(data, project, local, overrides)
    if any(row.get(key) for row in data["defaults"].values() for key in PERSONAL):
        import subprocess
        ignored = subprocess.run(["git", "check-ignore", "-q", "--", "rflow.local.yml"], cwd=root)
        if ignored.returncode:
            raise ValueError("Automatic actions require an ignored, untracked rflow.local.yml")
    lessons = data.get("lessons", {})
    if project.get("features", {}).get("lessons_learned") is False and any(lessons.values()):
        raise ValueError("Cannot re-enable disabled project lessons locally")
    if lessons:
        data["lessons"] = {"recording": lessons.get("recording", data["features"]["lessons_learned"]),
                           "retrieval": lessons.get("retrieval", False)}
        data["features"]["lessons_learned"] = any(data["lessons"].values())
        if data["features"]["lessons_learned"]:
            store = contained(root, data["paths"]["lessons"])
            if store.exists() and not store.is_dir():
                raise ValueError("paths.lessons must be a directory")
    return data


def interpreter(root, explicit=None, config=None):
    configured = (config or resolve(root))["environment"]["python"]
    for key, value in (("argument", explicit), ("RFLOW_PYTHON", os.getenv("RFLOW_PYTHON")),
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
            if field == "effort" and config.get("configuration"):
                blockers.append(f"Unsupported pinned effort for {role}. Reconfigure with the available efforts.")
            elif field == "model" or not config["execution"]["allow_fallback"]:
                blockers.append(f"Unavailable {field}: {value}")
            else:
                notes.append(f"Unsupported effort {value} omitted")
                setting[field] = "inherit"
        elif options is None:
            notes.append(f"Verify {field} at dispatch")
    return {"requested": setting, "blockers": blockers, "notes": notes}


def concurrency_limit(requested, *limits):
    """Apply known caps to a validated request. Zero live slots means wait."""
    return min(value for value in (requested, *limits) if value is not None)


def negotiate(config, observed):
    """Only a host observation can establish support. Never synthesize authority."""
    policy = config["capabilities"]
    active = {key: policy[key] != "disabled" and observed.get(key) is True for key in CAPS}
    blockers = [key for key in CAPS if policy[key] == "enabled" and not active[key]]
    execution = config["execution"]
    review = config["verification"]["independent_review"]
    independent = active["multi_agent"] and active["independent_context"] and review != "disabled"
    advanced = independent and active["persistent_agents"] and active["parallel_execution"] and active["git_worktrees"]
    available = 2 if advanced else 1 if independent else 0
    requested = execution["level"]
    desired = available if requested == "auto" else LEVELS.index(requested)
    if desired > available and not execution["allow_fallback"]:
        blockers.append(requested)
    level = LEVELS[min(desired, available)]
    if level == "basic" and review == "required":
        blockers.append("independent review")
    return {"requested_level": requested, "level": level, "blockers": blockers, "available": active,
            "disabled": [k for k in CAPS if policy[k] == "disabled"],
            "unavailable": [k for k in CAPS if observed.get(k) is False and policy[k] != "disabled"],
            "concurrency": execution["max_concurrency"] if level == "advanced" else 1,
            "unknown": [k for k in CAPS if k not in observed and policy[k] != "disabled"]}


def execution_settings(config):
    """Persist a fingerprint instead of local files, commands or credential values."""
    from hashlib import sha256
    policy = dict(config, features={k: v for k, v in config["features"].items() if k != "lessons_learned"},
                  paths={k: v for k, v in config["paths"].items() if k != "lessons"})
    # Flag choices are frozen as worker, judge, retry and scheduling fields in v3.
    # Keep pre-defaults v3 digests valid and recheck current mandatory policy.
    for key in ("defaults", "default_sources", "lessons"):
        policy.pop(key, None)
    encoded = json.dumps(policy, sort_keys=True, separators=(",", ":")).encode()
    return {"settings_sha256": sha256(encoded).hexdigest(), "roles": config["roles"]}
