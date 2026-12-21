"""Read-only readiness report. Never launches roles, project checks or installers."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents/skills/_pflow_shared/scripts"))


def diagnose(models=None):
    checks = []

    def report(name, status, detail):
        checks.append({"check": name, "status": status, "detail": detail})

    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)

    report("python", "PASS" if sys.version_info >= (3, 11) else "BLOCKED", "Python 3.11+ required")
    for module in ("yaml", "jsonschema", "referencing", "filelock"):
        try:
            importlib.import_module(module)
            report(module, "PASS", "Importable")
        except ImportError:
            report(module, "BLOCKED", "Install the PFlow dependencies with this interpreter")
    try:
        from refresh_skill_discovery import build_manifest, stable_manifest, DEFAULT_MANIFEST
        manifest, errors = build_manifest(ROOT)
        if errors or stable_manifest(manifest) != stable_manifest(json.loads((ROOT / DEFAULT_MANIFEST).read_bytes())):
            raise ValueError("Review skills and refresh discovery")
        report("discovery", "PASS", f'{manifest["skill_count"]} skills')
    except (ImportError, ValueError, OSError, TypeError) as exc:
        report("discovery", "BLOCKED", f"{exc}. Check the installation.")
    try:
        from pflow_config import contained
        receipt = contained(ROOT, ".agents/pflow-install.json")
        if receipt.exists():
            files = json.loads(receipt.read_bytes())["files"]
            damaged = [name for name, expected in files.items()
                       if hashlib.sha256(contained(ROOT, name).read_bytes()).hexdigest() != expected]
            if damaged or not files:
                raise ValueError(f"Review changed runtime files {damaged} before upgrading")
            report("installation", "PASS", f"{len(files)} files match installation receipt")
        else:
            report("installation", "UNKNOWN", "No installer receipt. Run check_standalone.py.")
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report("installation", "BLOCKED", f"{exc}. Check dependencies and repair from a trusted checkout.")
    try:
        repo = git("rev-parse", "--show-toplevel")
        if repo.returncode or Path(repo.stdout.strip()).resolve() != ROOT:
            raise ValueError("Initialize Git at the project root")
        ready = git("rev-parse", "--verify", "HEAD").returncode == git("worktree", "list").returncode == 0
        report("git", "PASS" if ready else "BLOCKED",
               "HEAD and worktree listing accessible" if ready else "Check Git worktrees and create an initial commit")
        for name in ("pflow.local.yml", ".github/agents/pflow-local-judge.agent.md"):
            if git("check-ignore", "-q", "--", name).returncode:
                report("privacy", "WARNING", f"Check tracking and ignore rules for {name}")
    except (ValueError, OSError) as exc:
        report("git", "BLOCKED", str(exc))
    try:
        from pflow_config import resolve, execution_policy, contained
        from pinitrepo import argument_parser, run
        config = resolve(ROOT)
        report("configuration", "PASS", config["environment"]["platform"])
        for key, name in config["paths"].items():
            path = contained(ROOT, name)
            while not path.exists():
                path = path.parent
            if not os.access(path, os.R_OK | os.X_OK | (0 if key == "specs" else os.W_OK)):
                report(key, "BLOCKED", f"Check permissions for {name}")
        policy = execution_policy(config, {}, models)
        if models is not None:
            report("inventory", "UNKNOWN", "Supplied model list only. Confirm availability at dispatch.")
        report("host", "UNKNOWN", f"Confirm host capabilities {policy['unknown']} before dispatch")
        for name, role in policy["roles"].items():
            if role["blockers"]:
                report(name, "BLOCKED", f"{role['blockers']}. Review model IDs in pinitrepo.")
            else:
                report(name, "UNKNOWN", f"Verify role and {role['requested']['model']} with your host")
        sys.path.insert(0, str(ROOT / ".agents/skills/pstate/scripts"))
        from state_semantics import history
        problems = history(ROOT, "blocked")
        report("recovery", "WARNING" if problems else "PASS",
               f"{len(problems)} blocked, failed or invalid runs. Inspect pstate blocked.")
        if config["features"]["specifications"]:
            from speckit import Project
            project = Project(ROOT)
            features = list(contained(ROOT, config["paths"]["specs"]).glob("*/spec.md"))
            if not features:
                report("specs", "WARNING", "No Spec Kit features found. Check paths.specs if needed.")
            for spec in features:
                feature = spec.parent.name
                status = project.sync(feature, "status")
                report(feature, "PASS" if status["state"] == "current" and not status["blockers"] else "WARNING",
                       f"{status['state']}. See pstate specs {feature}")
        else:
            report("specs", "SKIPPED", "Spec Kit disabled")
        run(argument_parser().parse_args(["--root", str(ROOT), "--validate"]))
        report("setup", "PASS", "Static profile and interpreter checks passed")
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report("setup", "BLOCKED", f"{exc}. Review pinitrepo --validate and host observations.")
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--available-model", action="append", help="Compare against supplied inventory")
    args = parser.parse_args()
    checks = diagnose(args.available_model)
    if args.json:
        print(json.dumps(checks, indent=2))
    else:
        for check in checks:
            print("{status:8} {check}  {detail}".format(**check))
    sys.exit(int(any(check["status"] == "BLOCKED" for check in checks)))
