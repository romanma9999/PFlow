"""Read-only discovery and bounded, idempotent RFlow setup."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

sys.dont_write_bytecode = True

import yaml

SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE / ".agents/skills/_rflow_shared/scripts"))
from copilot_profiles import check_ignored, profile_changes, profile_paths
import configuration as active
from rflow_catalog import catalog
from rflow_config import (contained, execution_settings, merge, negotiate, python_path,
                          read_settings, resolve, role_settings, specification_settings)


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
            "spec_metadata": detected, "legacy_spec_config": "rflow-specs.yml" in files,
            "existing_configuration": "rflow.yml" in files}


def managed(original, body, comment):
    begin, end = [comment.format(s) for s in ("RFlow setup begin", "RFlow setup end")]
    block = f"{begin}\n{body}\n{end}"
    if begin not in original and end not in original:
        return original + ("\n" if original and not original.endswith("\n") else "") + block + "\n"
    if (original.splitlines().count(begin) != 1 or original.splitlines().count(end) != 1
            or original.index(end) < original.index(begin)):
        raise ValueError("Ambiguous RFlow setup markers. Repair the managed section first.")
    return original.split(begin)[0] + block + original.split(end)[1]


def retained_rules(root):
    # Keep previous artifact roots protected even after manual path changes.
    path = contained(root, ".gitignore")
    if not path.is_file():
        return []
    block = path.read_text(encoding="utf-8").partition("# RFlow setup begin\n")[2].partition("# RFlow setup end")[0]
    return [line for line in block.splitlines() if line.startswith("/") and line.endswith(("/", "/*.md"))]


def setup(root, settings, project, info, patch, *, native=True):
    changes = {}
    def old(name):
        target = contained(root, name)
        return target.read_bytes().decode() if target.exists() else ""

    def update(name, value):
        if value != old(name):
            changes[name] = value

    if not info["existing_configuration"] or (patch and project != read_settings(root / "rflow.yml")):
        if "#" in old("rflow.yml"):
            raise ValueError("Preserve comments: edit the requested YAML keys directly, then run --update")
        update("rflow.yml", yaml.safe_dump(project, sort_keys=False))
    paths = settings["paths"]
    rules = ["/rflow.local.yml", active.CODEX, "/.github/agents/rflow-local-*.agent.md",
             "/.codex/python-runtime.json", "__pycache__/",
             f"/{paths['runtime']}/", f"/{paths['prompts']}/.rflow/",
             f"/{paths['prompts']}/**/runs/", f"/{paths['lessons']}/*.md"]
    rules.extend(line for line in retained_rules(root) if line not in rules)
    update(".gitignore", managed(old(".gitignore"), "\n".join(rules), "# {}"))
    instruction = next(iter(info["rules"]), "AGENTS.md")
    guide = ("Read the invoked .agents/skills/<name>/SKILL.md and its applicable contracts. "
             "Use .agents/skills/_rflow_shared/portable.md for settings and capability checks.")
    if settings["features"]["specifications"]:
        guide += "\nUse the shared Spec Kit library through the RFlow library contract. Follow the FlowSpec contract for staging."
    update(instruction, managed(old(instruction), guide, "<!-- {} -->"))
    if not native:
        return changes
    if settings["environment"]["platform"] == "codex":
        for filename in ("README.md", "rflow-executor.toml", "rflow-judge.toml",
                         "rflow-plan-orchestrator.toml", "rflow-batch-orchestrator.toml"):
            src = SOURCE / ".codex/agents" / filename
            name = src.relative_to(SOURCE).as_posix()
            text = old(name) if contained(root, name).exists() else src.read_text(encoding="utf-8")
            if filename == "README.md":
                if not contained(root, name).exists():
                    update(name, text)
                continue
            role = src.stem.removeprefix("rflow-").replace("-", "_")
            if tomllib.loads(text).get("name") != "rflow_" + role:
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


def run(args, *, managed_setup=False):
    root = args.root.resolve(strict=True)
    if args.command == "list":
        configs, profiles = catalog(root)
        return {"configurations": configs, "model_profiles": profiles}
    project = read_settings(root / "rflow.yml")
    previous = read_settings(root / "rflow.local.yml")
    if args.command == "wizard":
        args.command, args.name, args.profile = active.wizard(root, previous)
        if args.command == "advanced":
            return {"help": "Use list, models --profile NAME, use NAME --model ALIAS=ID, update or reset. "
                            "Use --dry-run to preview and --help for all flags."}
        if args.command == "keep":
            args.show_config = True
        if args.command == "doctor":
            args.validate = True
    original_prompts = project.get("paths", {}).get("prompts", "prompts")
    sources = ["rflow.yml"] if project else []
    info = {} if args.show_config else inspect(root)
    preview = not (args.show_config or args.validate)
    selecting = args.command in ("use", "models", "wizard", "reset")
    if args.local_copilot and (args.patch or not (args.dry_run or args.update or args.validate)):
        raise ValueError("Use --local-copilot with --dry-run, --update or --validate and no shared patch")
    if managed_setup and (project or not preview or args.command not in ("init", "use")):
        raise ValueError("Use the library migration procedure for an existing installation.")
    if not project and preview and not args.local_copilot:
        project = {"version": 2 if selecting or args.command == "init" else 1, "features": {"benchmarks": False},
                   "paths": {"lessons": ".runtime/rflow/lessons"}}
        if managed_setup:
            project["library"] = {"mode": "managed", "provider": "speckit"}
        if info["rules"]:
            project["rules"] = info["rules"]
    if args.patch:
        if not (args.update or args.dry_run):
            raise ValueError("Use --patch with --dry-run or --update")
        patch = json.loads(args.patch)
        if not isinstance(patch, dict):
            raise ValueError("Expected a JSON object")
        project = merge(project, patch)
    local = active.selection(root, previous, args) if selecting else previous
    if args.command == "init":
        local = {}
    selected = bool({"active", "configuration"}.intersection(local))
    if selected and args.local_copilot:
        raise ValueError("Use models or update for a catalog configuration")
    config = resolve(root, project=project, local=local)
    fallback = False
    if (selecting and config["environment"]["platform"] == "codex" and args.available_effort
            and config["execution"]["allow_fallback"] and any(
                role["effort"] != "inherit" and role["effort"] not in args.available_effort
                for role in config["roles"].values())):
        # Persist the fallback so generation, subsequent processes and resume all agree.
        fallback = True
        local["preferences"][local["active"]]["inherit_effort"] = True
        config = resolve(root, project=project, local=local)
    if args.show_config:
        if args.section == "specifications":
            return specification_settings(config)
        if args.section == "settings":
            return execution_settings(config)
        if args.section and args.section not in config:
            options = sorted(set(config) | {"settings", "specifications"})
            raise ValueError(f"Unknown section {args.section!r}. Choose from {', '.join(options)}")
        return config[args.section] if args.section else config
    capabilities = json.loads(args.observed)
    if not isinstance(capabilities, dict) or any(type(v) is not bool or k not in config["capabilities"]
                                               for k, v in capabilities.items()):
        raise ValueError("Expected host observations as capability names with boolean values")
    if not info["git_root"]:
        capabilities["git_worktrees"] = False
    decision = negotiate(config, capabilities)
    if local:
        sources.append("rflow.local.yml")
    if args.patch:
        sources.append("--patch")
    report = {"configuration_sources": sources, "environment": config["environment"]["platform"],
              "python": python_path(root, config=config), "discovery": info,
              "execution": decision, "features": config["features"], "library": config["library"]}
    if fallback:
        report["notice"] = "Some Codex efforts are unavailable. All roles will inherit effort from the client."
    if config["features"]["specifications"]:
        specs = specification_settings(config)
        report["specifications"] = {**specs, "constitution_present": contained(root, specs["constitution"]).is_file(),
                                    "before_authoring": "If approval is missing, use rinitproject, rclarify, then rfinalize --spec"}
    if selected:
        for key in ("configuration", "model_profile", "host", "context_mode"):
            report[key] = config[key]
        if not info["git_root"]:
            raise ValueError("Configuration selection requires a Git project root")
    if args.validate or selected:
        roles = [args.role] if args.role else config["roles"]
        report["roles"] = {}
        for role in roles:
            request = role_settings(config, role, capabilities, args.available_model, args.available_effort)
            report["roles"][role] = request
            decision["blockers"].extend(request["blockers"])
        if args.role:
            report["role"] = report["roles"][args.role]
    shell = config["environment"]["shell"]
    if shell != "auto" and not shutil.which(shell):
        decision["blockers"].append("Configured shell is unavailable")
    copilot = config["environment"]["platform"] == "copilot"
    personal = args.local_copilot or (args.validate and copilot and
                                      any((root / name).exists() for name in profile_paths(True).values()))
    if selected:
        personal = False
        if copilot:
            report["copilot_agents"] = profile_paths(True)
        if config["environment"]["platform"] == "codex":
            report["codex_agents"] = {role: "rflow_local_" + role for role in config["roles"] if role != "planner"}
    if personal:
        if not copilot or not local:
            raise ValueError("Personal Copilot agents need rflow.local.yml and the Copilot platform")
        if not info["git_root"]:
            raise ValueError("Personal Copilot agents require a Git project root")
        report["copilot_agents"] = profile_paths(True)
        changes = profile_changes(root, config, local=True)
    if args.validate:
        if selected:
            agents = active.private_agents(config)
            check_ignored(root, agents)
            for name, expected in agents.items():
                path = contained(root, name)
                if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                    decision["blockers"].append(f"Missing or stale {name}. Run update.")
        elif personal:
            for name in changes:
                decision["blockers"].append(f"Missing or stale {name}. Run --local-copilot --update.")
        elif copilot and project.get("environment", {}).get("platform") == "copilot":
            shared = resolve(root, project=project, local={})
            for name in profile_changes(root, shared):
                decision["blockers"].append(f"Missing or stale {name}. Run --update.")
            for role, setting in config["roles"].items():
                if setting["model"] != shared["roles"][role]["model"]:
                    report.setdefault("profile_mismatches", []).append(role)
                    if args.role == role and not decision["available"]["model_selection"]:
                        decision["blockers"].append("Profile mismatch. Verify Copilot model selection.")
        if not selected and config["environment"]["platform"] == "codex":
            for role in ("plan_orchestrator", "batch_orchestrator", "judge", "executor"):
                profile = contained(root, ".codex/agents/rflow-" + role.replace("_", "-") + ".toml")
                if not profile.is_file():
                    decision["blockers"].append(f"Missing Codex profile {role}. Run --update from a full installation.")
                    continue
                actual = tomllib.loads(profile.read_text(encoding="utf-8"))
                if actual.get("name") != "rflow_" + role:
                    decision["blockers"].append(f"Incorrect profile {role}")
                if role != "executor":
                    pinned = {"model": actual.get("model", "inherit"),
                              "effort": actual.get("model_reasoning_effort", "inherit")}
                    if pinned != config["roles"][role]:
                        report.setdefault("profile_mismatches", []).append(role)
                        if args.role in (None, role):
                            decision["blockers"].append(f"Codex profile mismatch for {role}. Reconcile the pinned settings.")
        if args.command == "doctor":
            missing = active.missing_files(root, config)
            report["installation"] = "incomplete" if missing else "present"
            if missing:
                decision["blockers"].append("Install missing RFlow files: " + ", ".join(missing))
            report["status"] = "blocked" if decision["blockers"] else (
                "unverified" if decision["unknown"] or any(r["notes"] for r in report["roles"].values()) else "configured")
            return report
        if decision["blockers"]:
            blockers = ". ".join(dict.fromkeys(decision["blockers"]))
            unknown = ", ".join(decision["unknown"])
            hint = f". Verify {unknown} and supply known values via --observed" if unknown else ""
            raise ValueError(f"Cannot validate {decision['requested_level']} execution: {blockers}{hint}")
        return report
    private = None
    if selected:
        changes = {}
        if not info["existing_configuration"] or args.patch or not (root / ".gitignore").exists():
            shared = resolve(root, project=project, local={})
            changes = setup(root, shared, project, info, args.patch, native=False)
        private = active.plan(root, project, previous, local, config, changes)
        if ".gitignore" not in changes:
            check_ignored(root, private)
        if any(r["blockers"] for r in report["roles"].values()):
            raise ValueError(". ".join(dict.fromkeys(decision["blockers"])))
    elif not personal:
        shared = resolve(root, project=project, local={})
        changes = setup(root, shared, project, info, args.patch, native=args.command != "init")
    guard_roots = set()
    if changes:
        guard_roots = {original_prompts, config["paths"]["prompts"]}
        guard_roots.update(line[1:-len("/**/runs/")] for line in retained_rules(root) if line.endswith("/**/runs/"))
        for prompt_root in sorted(guard_roots):
            active.check_runs(root, prompt_root)
    report["changes"] = list(changes)
    report["dry_run"] = args.dry_run
    snapshot = {name: (root / name).read_bytes() if (root / name).exists() else None for name in changes}
    if args.command == "wizard" and not args.dry_run:
        print(active.summary(report))
        if input("Apply configuration? [y/N] ").lower() not in ("y", "yes"):
            report["dry_run"] = True
    if changes and not report["dry_run"]:
        active.apply(root, changes, private, config, snapshot, guard_roots)
    return report


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use menu for interactive settings or menu --json to inspect choices.")
    parser.add_argument("command", nargs="?", choices=["wizard", "init", "list", "use", "models", "show",
                                                      "validate", "doctor", "update", "reset"])
    parser.add_argument("name", nargs="?", help="Configuration ID for use")
    parser.add_argument("--profile", help="Model profile ID")
    parser.add_argument("--model", action="append", default=[], metavar="ALIAS=ID")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Machine-readable output")
    output.add_argument("--text", action="store_true", help="Readable summary even when piped")
    mode = parser.add_mutually_exclusive_group()
    for flag in ("dry-run", "update", "validate", "show-config"):
        mode.add_argument("--" + flag, action="store_true")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--local-copilot", action="store_true",
                        help="Manage only ignored rflow-local-* agents from rflow.local.yml")
    parser.add_argument("--section")
    parser.add_argument("--role", choices=["planner", "plan_orchestrator", "batch_orchestrator", "executor", "judge"])
    parser.add_argument("--available-model", action="append")
    parser.add_argument("--available-effort", action="append")
    parser.add_argument("--observed", default="{}", help="Verified host capabilities as JSON")
    parser.add_argument("--patch", help="Explicit project settings as a JSON mapping")
    return parser


if __name__ == "__main__":
    parser = argument_parser()
    try:
        if sys.argv[1:2] == ["menu"] or (len(sys.argv) == 1 and sys.stdin.isatty() and sys.stdout.isatty()):
            from settings_menu import launch
            sys.exit(launch("rinitrepo", sys.argv[1:]))
        args = parser.parse_args()
        if not args.command and sys.stdin.isatty() and not any((
                args.update, args.validate, args.show_config, args.dry_run, args.local_copilot, args.patch)):
            args.command = "wizard"
        if args.command and (args.validate or args.show_config or args.update or args.patch or args.local_copilot):
            parser.error("Use either a command or legacy mode flags")
        if (args.command == "use") != bool(args.name):
            parser.error("Use rinitrepo use NAME")
        if (args.model or args.profile) and args.command not in ("use", "models"):
            parser.error("Use --model and --profile with use or models")
        if args.command in ("validate", "doctor"):
            args.validate = True
        if args.command == "show":
            args.show_config = True
        if args.command == "models" and not (args.profile or args.model):
            args.show_config, args.section = True, "roles"
            args.command = "show"
        if args.role and not args.validate:
            parser.error("Use --role with validate or doctor")
        if (args.available_model or args.available_effort) and not args.validate and args.command not in ("use", "models", "wizard"):
            parser.error("Use --validate for host role checks")
        if args.section and not args.show_config:
            parser.error("Use --show-config for sections")
        human = args.text or (not args.json and (args.command == "wizard" or (args.command and sys.stdout.isatty())))
        if args.json and args.command == "wizard":
            from contextlib import redirect_stdout
            with redirect_stdout(sys.stderr):
                result = run(args)
        else:
            result = run(args)
        if human and not args.section:
            if "help" in result:
                print(result["help"])
            elif args.command == "wizard" and not args.dry_run:
                print("No changes applied." if result["dry_run"] else "Configuration applied.")
            else:
                print(active.summary(result))
        else:
            print(json.dumps(result, indent=2))
    except (ValueError, OSError, KeyError, EOFError) as error:
        parser.error(str(error))
