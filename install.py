"""Install a trusted PFlow Git checkout into an independent Git project."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE / ".agents/scripts"))
from pinitrepo import inspect, setup
from pflow_config import contained, read_settings, resolve
from refresh_skill_discovery import build_manifest, stable_manifest

RECEIPT = ".agents/pflow-install.json"
MANIFEST = ".agents/skill_discovery_manifest.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()


def payload(root, codex):
    paths = subprocess.check_output(["git", "ls-files", "-z", "--", ".agents/skills",
                                     ".agents/scripts", "docs/examples"], cwd=SOURCE).decode()
    files = {".agents/pflow-requirements.txt": (SOURCE / "requirements.txt").read_bytes()}
    for name in paths.split("\0"):
        if not name or name.startswith(".agents/skills/_pflow_env/"):
            continue
        if (name.split("/")[3:4] == ["tests"]
                and not name.startswith(".agents/skills/_pflow_shared/tests/fixtures/speckit-to-pflow/")):
            continue
        target = name.replace("docs/examples/", ".agents/presets/")
        files[target] = contained(SOURCE, name).read_bytes()
    if codex:
        for src in (SOURCE / ".codex/agents").glob("pflow-*.toml"):
            files[src.relative_to(SOURCE).as_posix()] = src.read_bytes()
    manifest = json.loads((SOURCE / MANIFEST).read_bytes())
    generated, errors = build_manifest(SOURCE)
    if errors or stable_manifest(manifest) != stable_manifest(generated):
        raise ValueError("Refresh source skill discovery first")
    if contained(root, ".agents/skills").exists():
        existing, errors = build_manifest(root)
        if errors:
            raise ValueError(str(errors))
        names = {s["name"] for s in manifest["skills"]}
        manifest["skills"].extend(s for s in existing["skills"] if s["name"] not in names)
        manifest["skills"].sort(key=lambda s: s["name"])
        manifest["skill_count"] = len(manifest["skills"])
    files[MANIFEST] = encode(manifest)
    return files


def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes(data)
        if path.exists():
            shutil.copymode(path, temp)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def install(root, *, upgrade=False, dry_run=False, check=False, codex=False):
    root = root.resolve(strict=True)
    info = inspect(root)
    if root == SOURCE or not info["git_root"]:
        raise ValueError("Choose a separate Git root. Run git init there first.")
    receipt = contained(root, RECEIPT)
    previous = json.loads(receipt.read_bytes()) if receipt.exists() else {}
    project = read_settings(root / "pflow.yml") or {
        "version": 1, "features": {"specifications": info["spec_metadata"], "benchmarks": False},
        "paths": {"lessons": ".runtime/pflow/lessons"}}
    if not info["existing_configuration"] and info["rules"]:
        project["rules"] = info["rules"]
    if codex and not info["existing_configuration"]:
        project["environment"] = {"platform": "codex"}
    config = resolve(root, project=project, local={})
    codex = codex or previous.get("codex", False) or config["environment"]["platform"] == "codex"
    files = payload(root, codex)
    setup_files = setup(root, config, project, info, False)
    # Native profiles may carry project-specific pins. Keep them host-managed after setup.
    for name in list(files):
        if name.startswith(".codex/") and contained(root, name).exists():
            del files[name]
            setup_files.pop(name, None)
    runtime = {name: digest(data) for name, data in files.items() if not name.startswith(".codex/")}
    version = digest(encode(runtime))
    files.update({name: data.encode() for name, data in setup_files.items()})
    files[RECEIPT] = encode({"format": 1, "version": version, "codex": codex, "files": runtime})
    changes, conflicts = {}, []
    for name, data in files.items():
        path = contained(root, name)
        before = path.read_bytes() if path.exists() else None
        if before == data:
            continue
        if name in runtime and before is not None:
            if not upgrade or previous.get("files", {}).get(name) != digest(before):
                conflicts.append(name)
        changes[name] = before
    if conflicts:
        raise ValueError(f"Conflicting files. Review edits or use --upgrade for managed files: {conflicts}")
    if check and changes:
        raise ValueError(f"Missing or stale installation: {list(changes)}")
    if not dry_run and changes:
        written = []
        try:
            for name, before in changes.items():
                path = contained(root, name)
                if (path.read_bytes() if path.exists() else None) != before:
                    raise ValueError(f"Concurrent edit to {name}")
                replace(path, files[name])
                written.append(name)
            for name, data in files.items():
                if contained(root, name).read_bytes() != data:
                    raise ValueError(f"Failed verification: {name}")
        except BaseException as error:
            for name in reversed(written):
                try:
                    path = contained(root, name)
                    if path.read_bytes() != files[name]:
                        raise ValueError("concurrent edit")
                    if changes[name] is None:
                        path.unlink()
                    else:
                        replace(path, changes[name])
                except (OSError, ValueError) as failure:
                    error.add_note(f"Review {name}, rollback failed: {failure}")
            raise
    return {"version": version, "changes": list(changes), "dry_run": dry_run}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--codex", action="store_true", help="Include optional native Codex profiles")
    parser.add_argument("--dry-run", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--upgrade", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(install(args.target, upgrade=args.upgrade, dry_run=args.dry_run,
                                 check=args.check, codex=args.codex), indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error("\n".join([str(exc), *getattr(exc, "__notes__", [])]))
