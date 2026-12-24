"""Public workflow options. Parse only prompt tokens, never execute a command."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Flag:
    default: object
    parameter: str = ""
    choices: tuple = ()
    minimum: int | None = None

    def schema(self):
        if not self.parameter:
            return {"type": "boolean"}
        if self.choices:
            return {"enum": list(self.choices)}
        if self.minimum is not None:
            number = {"type": "integer", "minimum": self.minimum}
            return {"anyOf": [number, {"const": "auto"}]} if self.default == "auto" else number
        return {"type": "string", "minLength": 1, "pattern": r"^[^\s\x00-\x1f]+$"}


FLAGS = {
    "exec": Flag(False), "save": Flag(False), "plan": Flag(False),
    "spec": Flag(False), "auto": Flag(False), "dry_run": Flag(False),
    "route": Flag("auto", "route", ("auto", "direct", "single", "batch")),
    "assurance": Flag("auto", "level", ("auto", "development", "verify", "accept", "strict")),
    "fix_cycles": Flag("auto", "N|auto", minimum=0),
    "max_concurrency": Flag(None, "N", minimum=1),
    "model": Flag(None, "worker-alias"),
    "effort": Flag(None, "effort", ("low", "medium", "high", "xhigh", "max", "ultra", "inherit")),
    "plan_group": Flag(None, "subpath"), "plan_prefix": Flag(None, "slug"),
    "candidate": Flag(None, "git-ref"), "repetitions": Flag(None, "N", minimum=1),
    "timeout_seconds": Flag(None, "N", minimum=1), "baseline_result": Flag(None, "result"),
    "matrix": Flag(None, "file"), "search_space": Flag(None, "file"),
}
WORKER = ("assurance", "model", "effort")
PLANNING = ("exec", "route", *WORKER, "fix_cycles", "max_concurrency", "plan_group", "plan_prefix")
SKILLS = {
    "rfinalize": ("save", "plan", "spec", *PLANNING),
    "rplan": ("dry_run", *PLANNING),
    "rrefine": ("auto",),
    "rexec": ("assurance", "fix_cycles"),
    "rexecplan": WORKER,
    "rexecbatch": (*WORKER, "max_concurrency"),
    "rcreatebatch": ("dry_run",),
    "rplanspecs": ("dry_run", "exec"),
    "rexecspecs": ("dry_run",),
    "rbench": ("model", "effort", "max_concurrency", "candidate", "repetitions",
               "timeout_seconds", "baseline_result", "matrix", "search_space"),
}
# Specification publication always requires an explicit invocation and diff approval.
PERSONAL = {"exec", "auto"}
ALIASES = {
    ("rfinalize", "--direct"): {"exec": True, "route": "direct"},
    ("rfinalize", "--plan-exec"): {"exec": True, "route": "auto"},
    ("rplan", "--single"): {"route": "single"},
    ("rexec", "--verify"): {"assurance": "verify"},
    ("rexecplan", "--strict-judge"): {"assurance": "strict"},
    ("rexecbatch", "--strict-judge"): {"assurance": "strict"},
}


def defaults_schema():
    def fields(names):
        return {"type": "object", "additionalProperties": False,
                "properties": {k: {"$ref": f"#/properties/defaults/properties/global/properties/{k}"}
                               for k in names if k != "spec"}}
    return {"type": "object", "additionalProperties": False, "properties": {
        "global": {"type": "object", "additionalProperties": False,
                   "properties": {k: flag.schema() for k, flag in FLAGS.items() if k != "spec"}},
        "skills": {"type": "object", "additionalProperties": False,
                   "properties": {s: fields(keys) for s, keys in SKILLS.items()}}}}


def hint(skill):
    options = []
    for key in SKILLS[skill]:
        flag = FLAGS[key]
        name = key.replace("_", "-")
        if flag.parameter:
            options.append(f"[--{name} <{flag.parameter}>]")
        else:
            options.append(f"[--{name}]" if key == "spec" else f"[--{name}|--no-{name}]")
    return " ".join(options)


def parse(skill, tokens):
    """Return explicit overrides and untouched positional arguments."""
    if skill not in SKILLS:
        raise ValueError(f"Unknown workflow {skill}")
    args, values = [], {}
    tokens = iter(tokens)
    for token in tokens:
        if token == "--":
            args.extend(tokens)
            break
        if not token.startswith("-"):
            args.append(token)
            continue
        if skill == "rexec" and args:
            raise ValueError("rexec options must precede the task source")
        changes = ALIASES.get((skill, token))
        if changes is None:
            negative = token.startswith("--no-")
            name = token[5:] if negative else token[2:]
            key = name.replace("-", "_")
            if not token.startswith("--") or "_" in name or key not in SKILLS[skill]:
                raise ValueError(f"Unknown {skill} option: {token}")
            flag = FLAGS[key]
            if negative and (flag.parameter or key == "spec"):
                raise ValueError(f"Unsupported option: {token}")
            value = not negative
            if flag.parameter:
                value = next(tokens, None)
                if not value or value.startswith("-"):
                    raise ValueError(f"{token} requires a value")
                if flag.minimum is not None and not (value == "auto" and flag.default == "auto"):
                    if not re.fullmatch("[0-9]+", value) or int(value) < flag.minimum:
                        raise ValueError(f"{token} requires an integer >= {flag.minimum}")
                    value = int(value)
                if flag.choices and value not in flag.choices:
                    raise ValueError(f"Unsupported worker {key} {value!r}. Choose from {flag.choices}")
            changes = {key: value}
        if values.keys() & changes.keys():
            raise ValueError(f"{token} may be specified only once")
        values.update(changes)
    return values, args


def _check(skill, values, config):
    route = values.get("route", "auto")
    level = values.get("assurance", "auto")
    if (skill == "rexec" or route == "direct") and level in ("accept", "strict"):
        raise ValueError("Durable acceptance requires single or batch execution")
    if (skill in ("rexecplan", "rexecbatch") or route in ("single", "batch")) and level == "development":
        raise ValueError("Planned execution requires independent acceptance")
    if level == "development" and config["verification"]["independent_review"] == "required":
        raise ValueError("Project requires independent review")
    if values.get("max_concurrency") is not None:
        if values["max_concurrency"] > config["execution"]["max_concurrency"]:
            raise ValueError("max_concurrency exceeds project or environment limit")
    group = values.get("plan_group")
    if group and any(not re.fullmatch(r"[a-zA-Z0-9_-]+", part) for part in group.split("/")):
        raise ValueError("Unsafe plan_group")
    if values.get("plan_prefix") and not re.fullmatch(r"[a-zA-Z0-9_-]+", values["plan_prefix"]):
        raise ValueError("Unsafe plan_prefix")
    if values.get("model"):
        from rflow_config import ALIASES
        aliases = config.get("model_ids", ALIASES)
        model = values["model"]
        executor = config["roles"]["executor"]["model"]
        if model not in aliases and (model != executor or executor in aliases.values()):
            raise ValueError(f"Unsupported worker model {model!r}")
        if config.get("configuration") and config["environment"]["platform"] == "copilot" and aliases.get(model, model) != executor:
            raise ValueError("Copilot executor is pinned")
    if config["capabilities"]["model_selection"] == "disabled" and any(
            values.get(k) not in (None, "inherit") for k in ("model", "effort")):
        raise ValueError("Worker model selection is disabled")


def configure(config, project, local, overrides):
    """Flatten *after* applying each layer's skill-specific overrides."""
    layers = [("rflow.yml", project), ("rflow.local.yml", local), ("arguments", overrides or {})]
    defaults, sources = {}, {}
    for source, layer in layers:
        d = layer.get("defaults", {})
        for row in [d.get("global", {}), *d.get("skills", {}).values()]:
            if any(row.get(k) for k in PERSONAL):
                if source != "rflow.local.yml":
                    raise ValueError("Enable exec or auto only through trusted personal settings")
    for skill, names in SKILLS.items():
        row, origins = {}, {}
        for source, layer in layers:
            d = layer.get("defaults", {})
            for scope, fields in (("global", d.get("global", {})),
                                  (skill, d.get("skills", {}).get(skill, {}))):
                for name in fields.keys() & set(names):
                    row[name], origins[name] = fields[name], f"{source} ({scope})"
        if row:
            defaults[skill], sources[skill] = row, origins
    config["defaults"], config["default_sources"] = defaults, sources
    for skill in defaults:
        resolve_flags(config, skill)


def resolve_flags(config, skill, tokens=(), *, resume=False):
    explicit, args = parse(skill, tokens)
    values = {k: FLAGS[k].default for k in SKILLS[skill]}
    sources = dict.fromkeys(values, "built-in")
    if not resume:
        values.update(config.get("defaults", {}).get(skill, {}))
        sources.update(config.get("default_sources", {}).get(skill, {}))
    values.update(explicit)
    sources.update(dict.fromkeys(explicit, "explicit"))
    modes = ("exec", "plan", "save", "spec")
    selected = [k for k in modes if explicit.get(k)]
    if len(selected) > 1 or (explicit.get("exec") and explicit.get("dry_run")):
        raise ValueError("Choose one operation. Preview and execution are mutually exclusive")
    if explicit.get("spec") and len(explicit) != 1:
        raise ValueError("--spec must be used alone")
    if selected:
        for k in modes:
            if k in values and k not in selected and values[k]:
                values[k], sources[k] = False, "suppressed by explicit mode"
    if values.get("dry_run") and values.get("exec"):
        if explicit.get("exec"):
            raise ValueError("Preview is enabled. Use --no-dry-run --exec to execute")
        values["exec"], sources["exec"] = False, "suppressed by preview"
    if sum(bool(values.get(k)) for k in modes) > 1:
        raise ValueError("Conflicting default operations")
    if skill == "rfinalize" and not (values["plan"] or values["exec"]) and set(explicit) - set(modes):
        raise ValueError("Routing options require --plan or --exec")
    if values.get("route") in ("single", "batch") and "fix_cycles" in explicit:
        raise ValueError("--fix-cycles applies only to direct work")
    if values.get("route") in ("single", "direct") and "max_concurrency" in explicit:
        raise ValueError("--max-concurrency requires batch work")
    if skill == "rfinalize" and values["exec"] and values["route"] == "direct" and (
            {"plan_group", "plan_prefix"} & explicit.keys()):
        raise ValueError("Direct execution does not produce a plan")
    if values.get("route") == "direct" and {"model", "effort"} & explicit.keys():
        raise ValueError("Worker overrides require a planned route")
    if not values.get("spec"):
        _check(skill, values, config)
    result = {"skill": skill, "values": values, "sources": sources, "arguments": args}
    if skill == "rfinalize" and (values["exec"] or values["plan"]):
        target = "rexec" if values["exec"] and values["route"] == "direct" else "rplan"
        forwarded = []
        for k in SKILLS[target]:
            if k == "exec":
                forwarded.append("--exec" if values["exec"] else "--no-exec")
            elif k in values and sources[k] != "built-in":
                if k in ("model", "effort", "fix_cycles", "max_concurrency") and k not in explicit:
                    # Route-specific defaults remain optional until a route is selected.
                    if values["route"] == "auto" and target == "rplan" and "global" in sources[k]:
                        continue
                    if values["route"] != "batch" and k == "max_concurrency":
                        continue
                    if values["route"] in ("single", "batch") and k == "fix_cycles":
                        continue
                    if values["route"] == "direct" and k in ("model", "effort"):
                        continue
                forwarded.extend(["--" + k.replace("_", "-"), str(values[k])])
        # Validate the destination before saving anything. A plan-only handoff must stop.
        child = resolve_flags(config, target, forwarded)
        result["delegation"] = {"skill": target, "options": forwarded,
                                "values": child["values"], "sources": child["sources"]}
    return result
