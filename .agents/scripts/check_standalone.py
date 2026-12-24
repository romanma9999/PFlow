"""Check a RFlow checkout without dispatching agents or writing runtime state."""

import argparse
import importlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

from refresh_skill_discovery import DEFAULT_MANIFEST, check, repo_root

ROOT = repo_root()
SKILLS = ROOT / ".agents/skills"
PROFILES = ROOT / ".codex/agents"
sys.path.insert(0, str(SKILLS / "_rflow_shared/scripts"))
from rflow_project import CONFIG, PATHS
REFERENCE = re.compile(
    r"(?<![\w./-])(?:\.agents/skills/|\.codex/agents/|_rflow_shared/|r\w+/|scripts/)"
    r"[\w./-]+\.(?:md|py|toml|ps1|json)\b"
)
LOCAL_PATH = re.compile(r"(?<![\w:])(?:[A-Za-z]:[\\/]|/(?:home|Users|workspace|mnt)/)")


def check_sources():
    native = CONFIG["environment"]["platform"] == "codex"
    roles = ("executor", "judge", "plan-orchestrator", "batch-orchestrator")
    for role in roles if native else ():
        profile = PROFILES / f"rflow-{role}.toml"
        if not profile.is_file():
            yield f"Missing role profile: {profile.relative_to(ROOT)}"

    files = [*PROFILES.glob("rflow-*.toml"), PROFILES / "README.md", ROOT / ".codex/config.toml"] if native else []
    files.extend(p for p in SKILLS.rglob("*") if p.suffix in {".md", ".ps1", ".py"}
                 and not {"tests", "cases", "_rflow_env"}.intersection(p.relative_to(SKILLS).parts))
    for path in files:
        if not path.is_file():
            yield f"Missing file: {path.relative_to(ROOT)}"
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            location = f"{path.relative_to(ROOT)}:{number}"
            if LOCAL_PATH.search(line):
                yield f"{location}: possible machine-specific path"
            if path.suffix in {".toml", ".md"}:
                for ref in REFERENCE.findall(line):
                    if not native and ref.startswith(".codex/"):
                        continue
                    if not any((base / ref).is_file() for base in (ROOT, SKILLS, path.parent)):
                        yield f"{location}: missing reference {ref}"


def check_runtime(require_powershell):
    if sys.version_info < (3, 11):
        yield "Use Python 3.11 or later for the full suite."
    for module in ("jsonschema", "referencing", "filelock", "yaml", "prompt_toolkit"):
        try:
            importlib.import_module(module)
        except ImportError as exc:
            yield f"{module}: {exc}. Install requirements.txt with this interpreter."
    if not (shutil.which("pwsh") or shutil.which("powershell")):
        message = "PowerShell unavailable for the optional legacy client. Python client remains available."
        if require_powershell:
            yield message
        else:
            print(f"Optional: {message}")
    if not shutil.which("git"):
        yield "Install Git to run RFlow execution workflows."
        return
    for path in (PATHS["runtime"] + "/tmp/probe", PATHS["prompts"] + "/.rflow/wt/probe",
                 PATHS["prompts"] + "/example/runs/probe/run.json", PATHS["lessons"] + "/probe.md",
                 ".codex/python-runtime.json", "rflow.local.yml"):
        if subprocess.run(["git", "check-ignore", "-q", "--", path], cwd=ROOT).returncode:
            yield f"Git must ignore {path}. Check your checkout and .gitignore."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-powershell", action="store_true")
    args = parser.parse_args()
    status = check(ROOT, DEFAULT_MANIFEST)
    errors = [*check_sources(), *check_runtime(args.require_powershell)]
    for error in errors:
        print(error, file=sys.stderr)
    if errors or status:
        return 1
    print("OK: RFlow files, Python dependencies and Git ignore rules checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
