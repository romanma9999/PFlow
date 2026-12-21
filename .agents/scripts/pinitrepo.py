"""Read-only discovery and bounded, idempotent PFlow setup."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

sys.dont_write_bytecode = True

import yaml

SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE / ".agents/skills/_pflow_shared/scripts"))
from copilot_profiles import profile_changes, profile_paths, check_ignored
from pflow_config import (contained, execution_settings, merge, execution_policy, ROUTES, python_path,
                          read_settings, resolve, specification_settings)


def inspect(root):
    files = sorted(p.name for p in root.iterdir() if p.is_file())
    languages = set()
    suggestions = {}
    indicators = []
    for folder in (root, root / "src", root / "tests"):
        if not folder.is_dir() or folder.is_symlink():
            continue
        for f in folder.iterdir():
            if f.suffix in (".py", ".js", ".ts", ".rs", ".java", ".cpp", ".go"):
                languages.add(f.suffix)
    if set(files) & {"pyproject.toml", "pytest.ini", "requirements.txt"} or ".py" in languages:
        suggestions["test_python"] = ["python", "-m", "pytest"]
    if "pyproject.toml" in files:
        table = tomllib.loads(contained(root, "pyproject.toml").read_text(encoding="utf-8"))
        indicators.extend(table.get("tool", {}).keys())
        if "ruff" in indicators:
            suggestions["lint"] = ["ruff", "check", "."]
        if "build-system" in table:
            suggestions["build"] = ["python", "-m", "build"]
    if "package.json" in files:
        package = json.loads(contained(root, "package.json").read_text(encoding="utf-8"))
        indicators.extend(package.get("dependencies", {}).keys())
        for key in ("test", "lint", "format", "build"):
            if key in package.get("scripts", {}):
                suggestions[key] = ["npm", "run", key]
    git = shutil.which("git")
    repo = git and subprocess.run([git, "rev-parse", "--show-toplevel"], cwd=root,
                                  capture_output=True, text=True).stdout.strip()
    spec_root = root / "specs"
    detected = (root / ".specify").is_dir() or (
        spec_root.is_dir() and not spec_root.is_symlink() and any(
            not child.is_symlink() and (child / "spec.md").is_file()
            for child in spec_root.iterdir() if re.match(r"^\d{3,}-", child.name)))
    return {"rules": [p for p in ("AGENTS.md", "agents.md", "CLAUDE.md") if p in files],
            "languages": sorted(languages), "tool_hints": sorted(indicators),
            "suggested_commands": suggestions, "os": sys.platform,
            "shell": os.getenv("SHELL") or os.getenv("COMSPEC"),
            "git_root": bool(repo and Path(repo).resolve() == root),
            "spec_metadata": detected, "legacy_spec_config": "pflow-specs.yml" in files,
            "existing_configuration": "pflow.yml" in files}


def managed(original, body, comment):
    begin, end = [comment.format(s) for s in ("PFlow setup begin", "PFlow setup end")]
    block = f"{begin}\n{body}\n{end}"
    if begin not in original and end not in original:
        return original + ("\n" if original and not original.endswith("\n") else "") + block + "\n"
    if (original.splitlines().count(begin) != 1 or original.splitlines().count(end) != 1
            or original.index(end) < original.index(begin)):
        raise ValueError("Ambiguous PFlow setup markers. Repair the managed section first.")
    return original.split(begin)[0] + block + original.split(end)[1]


def setup(root, settings, project, info, patch):
    changes = {}
    def old(name):
        target = contained(root, name)
        return target.read_bytes().decode() if target.exists() else ""

    def update(name, value):
        if value != old(name):
            changes[name] = value

    if not info["existing_configuration"] or (patch and project != read_settings(root / "pflow.yml")):
        if "#" in old("pflow.yml"):
            raise ValueError("Preserve comments: edit the requested YAML keys directly, then run --update")
        update("pflow.yml", yaml.safe_dump(project, sort_keys=False))
    paths = settings["paths"]
    rules = ["/pflow.local.yml", "/.github/agents/pflow-local-*.agent.md",
             "/.codex/python-runtime.json", "__pycache__/",
             f"/{paths['runtime']}/", f"/{paths['prompts']}/.pflow/",
             f"/{paths['prompts']}/**/runs/", f"/{paths['lessons']}/*.md"]
    update(".gitignore", managed(old(".gitignore"), "\n".join(rules), "# {}"))
    instruction = next(iter(info["rules"]), "AGENTS.md")
    guide = ("Read the invoked .agents/skills/<name>/SKILL.md and its applicable contracts. "
             "Use .agents/skills/_pflow_shared/portable.md for settings and capability checks.")
    if settings["features"]["specifications"]:
        guide += "\nTreat Spec Kit sources as read-only except authorized task sync. Follow the FlowSpec contract for staging."
    update(instruction, managed(old(instruction), guide, "<!-- {} -->"))
    if settings["environment"]["platform"] == "codex":
        for filename in ("README.md", "pflow-executor.toml", "pflow-judge.toml",
                         "pflow-plan-orchestrator.toml", "pflow-batch-orchestrator.toml"):
            src = SOURCE / ".codex/agents" / filename
            name = src.relative_to(SOURCE).as_posix()
            text = old(name) if contained(root, name).exists() else src.read_text(encoding="utf-8")
            if filename == "README.md":
                if not contained(root, name).exists():
                    update(name, text)
                continue
            role = src.stem.removeprefix("pflow-").replace("-", "_")
            if tomllib.loads(text).get("name") != "pflow_" + role:
                raise ValueError(f"Profile conflict in {name}")
            if role != "executor":
                profile = tomllib.loads(text)
                expected = settings["roles"][role]
                if (profile.get("model", "inherit") == expected["model"]
                        and profile.get("model_reasoning_effort", "inherit") == expected["effort"]):
                    update(name, text)
                    continue
                header, sep, body = text.partition("developer_instructions")
                if not sep:
                    raise ValueError(f"Unrecognized profile in {name}")
                header = re.sub(r"(?m)^model(?:_reasoning_effort)?\s*=.*\n", "", header)
                for field, key in (("model", "model"), ("model_reasoning_effort", "effort")):
                    value = settings["roles"][role][key]
                    if value != "inherit":
                        header += f"{field} = {json.dumps(value)}\n"
                text = header + sep + body
                tomllib.loads(text)
            update(name, text)
        if not contained(root, ".codex/config.toml").exists():
            update(".codex/config.toml", (SOURCE / ".codex/config.toml").read_text(encoding="utf-8"))
    if project.get("environment", {}).get("platform") == "copilot":
        changes.update(profile_changes(root, settings))
    return changes


def origins(project, local):
    """List explicit keys without reporting private command lines or values."""
    result = {}
    def walk(layer, prefix, source):
        for key, value in layer.items():
            path = prefix + key
            if isinstance(value, dict):
                walk(value, path + ".", source)
            else:
                result[path] = source
    walk(project, "", "pflow.yml")
    walk(local, "", "pflow.local.yml")
    return {"explicit": result, "otherwise": "host and built-in defaults"}


def run(args):
    root = args.root.resolve(strict=True)
    project = read_settings(root / "pflow.yml")
    info = {} if args.show_config else inspect(root)
    preview = not (args.show_config or args.validate)
    personal_edit = args.personal_preset or args.personal_patch
    if personal_edit and (args.patch or not (args.dry_run or args.update)):
        raise ValueError("Preview or update personal settings separately from shared settings")
    if args.local_copilot and (args.patch or not (args.dry_run or args.update or args.validate)):
        raise ValueError("Use --local-copilot with --dry-run, --update or --validate and no shared patch")
    if not project and preview and not (args.local_copilot or personal_edit):
        project = {"version": 1, "features": {"specifications": info["spec_metadata"], "benchmarks": False},
                   "paths": {"lessons": ".runtime/pflow/lessons"}}
        if info["rules"]:
            project["rules"] = info["rules"]
    if args.patch:
        if not (args.update or args.dry_run):
            raise ValueError("Use --patch with --dry-run or --update")
        patch = json.loads(args.patch)
        if not isinstance(patch, dict):
            raise ValueError("Expected a JSON object")
        project = merge(project, patch)
    local = read_settings(root / "pflow.local.yml")
    original = local
    if personal_edit:
        if not info["git_root"]:
            raise ValueError("Personal settings require a Git root and ignore rules")
        check_ignored(root, [])
        if args.personal_preset:
            folder = SOURCE / ".agents/presets"
            if not folder.exists():
                folder = SOURCE / "docs/examples"
            preset = read_settings(folder / (args.personal_preset + ".yml"))
            if not preset:
                raise ValueError("Missing preset. Check your installation.")
            local = merge(local, preset)
        if args.personal_patch:
            patch = json.loads(args.personal_patch)
            if not isinstance(patch, dict):
                raise ValueError("Personal patch must be a JSON mapping")
            local = merge({"version": 1}, merge(local, patch))
    config = resolve(root, project=project, local=local)
    if args.show_config:
        if args.section == "origins":
            return origins(project, local)
        if args.section == "specifications":
            return {"task_sync": "disabled", **specification_settings(config)}
        if args.section == "settings":
            return execution_settings(config)
        return config[args.section] if args.section else config
    capabilities = json.loads(args.observed)
    if not isinstance(capabilities, dict):
        raise ValueError("Expected host observations as capability names with boolean values")
    if capabilities.get("git_worktrees") is True:
        capabilities["git_worktrees"] = bool(info["git_root"] and
            subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True).returncode == 0
            and subprocess.run(["git", "worktree", "list"], cwd=root, capture_output=True).returncode == 0)
    elif not info["git_root"] and "git_worktrees" not in capabilities:
        capabilities["git_worktrees"] = False
    decision = execution_policy(config, capabilities, args.available_model, args.available_effort,
                                route=args.route, role=args.role)
    report = {"environment": config["environment"]["platform"], "python": python_path(root, config=config),
              "discovery": info, "execution": decision, "features": config["features"]}
    if config["features"]["specifications"]:
        specs = {"task_sync": "disabled", **specification_settings(config)}
        report["specifications"] = {**specs, "constitution_present": contained(root, specs["constitution"]).is_file()}
    if args.role:
        report["role"] = decision["roles"][args.role]
    shell = config["environment"]["shell"]
    if shell != "auto" and not shutil.which(shell):
        decision["blockers"].append("Configured shell is unavailable")
    copilot = config["environment"]["platform"] == "copilot"
    personal = args.local_copilot or (args.validate and copilot and
                                      any((root / name).exists() for name in profile_paths(True).values()))
    if personal:
        if not copilot or not local:
            raise ValueError("Personal Copilot agents need pflow.local.yml and the Copilot platform")
        if not info["git_root"]:
            raise ValueError("Personal Copilot agents require a Git project root")
        report["copilot_agents"] = profile_paths(True)
        changes = profile_changes(root, config, local=True)
    if args.validate:
        if personal:
            for name in changes:
                decision["blockers"].append(f"Missing or stale {name}. Run --local-copilot --update.")
        elif copilot and project.get("environment", {}).get("platform") == "copilot":
            shared = resolve(root, project=project, local={})
            for name in profile_changes(root, shared):
                decision["blockers"].append(f"Missing or stale {name}. Run --update.")
            for role, setting in config["roles"].items():
                if setting["model"] != shared["roles"][role]["model"]:
                    report.setdefault("profile_mismatches", []).append(role)
                    if (args.role == role or role in ROUTES.get(args.route, ())) and not decision["available"]["model_selection"]:
                        decision["blockers"].append("Profile mismatch. Verify Copilot model selection.")
        if config["environment"]["platform"] == "codex":
            for role in ("plan_orchestrator", "batch_orchestrator", "judge", "executor"):
                profile = contained(root, ".codex/agents/pflow-" + role.replace("_", "-") + ".toml")
                if not profile.is_file():
                    decision["blockers"].append(f"Missing Codex profile {role}. Run --update from a full installation.")
                    continue
                actual = tomllib.loads(profile.read_text(encoding="utf-8"))
                if actual.get("name") != "pflow_" + role:
                    decision["blockers"].append(f"Incorrect profile {role}")
                if role != "executor":
                    pinned = {"model": actual.get("model", "inherit"),
                              "effort": actual.get("model_reasoning_effort", "inherit")}
                    if pinned != config["roles"][role]:
                        report.setdefault("profile_mismatches", []).append(role)
                        if (args.role == role or role in ROUTES.get(args.route, ())) and not decision["available"]["model_selection"]:
                            decision["blockers"].append("Profile mismatch. Run --update or verify host overrides.")
        if decision["blockers"]:
            raise ValueError(f"Missing required capabilities: {decision['blockers']}")
        return report
    # Never write local preferences into tracked native profiles.
    if personal_edit:
        if not personal:
            changes = {}
        report["origins"] = origins(project, local)
        if original != local:
            path = contained(root, "pflow.local.yml")
            if path.exists() and "#" in path.read_text(encoding="utf-8"):
                raise ValueError("Preserve comments by editing pflow.local.yml directly")
            changes["pflow.local.yml"] = yaml.safe_dump(local, sort_keys=False)
    elif not personal:
        shared = resolve(root, project=project, local={})
        changes = setup(root, shared, project, info, args.patch)
    report["changes"] = list(changes)
    report["dry_run"] = args.dry_run
    if not args.dry_run:
        for name, content in changes.items():
            dest = contained(root, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
                temp.write(content.encode())
            try:
                if dest.exists():
                    shutil.copymode(dest, temp.name)
                os.replace(temp.name, dest)
            finally:
                Path(temp.name).unlink(missing_ok=True)
    return report


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    for flag in ("dry-run", "update", "validate", "show-config"):
        mode.add_argument("--" + flag, action="store_true")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--local-copilot", action="store_true",
                        help="Manage only ignored pflow-local-* agents from pflow.local.yml")
    parser.add_argument("--personal-preset", choices=["copilot-opus-sol", "copilot-laguna-gemma"])
    parser.add_argument("--personal-patch", help="JSON mapping for ignored pflow.local.yml")
    parser.add_argument("--section")
    parser.add_argument("--route", choices=ROUTES)
    parser.add_argument("--role", choices=["planner", "plan_orchestrator", "batch_orchestrator", "executor", "judge"])
    parser.add_argument("--available-model", action="append")
    parser.add_argument("--available-effort", action="append")
    parser.add_argument("--observed", default="{}", help="Verified host capabilities as JSON")
    parser.add_argument("--patch", help="Explicit project settings as a JSON mapping")
    return parser


if __name__ == "__main__":
    parser = argument_parser()
    try:
        args = parser.parse_args()
        if (args.role or args.route or args.available_model or args.available_effort) and not args.validate:
            parser.error("Use --validate for host role checks")
        if args.section and not args.show_config:
            parser.error("Use --show-config for sections")
        print(json.dumps(run(args), indent=2))
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))
