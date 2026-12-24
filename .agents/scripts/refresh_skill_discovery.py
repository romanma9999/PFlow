#!/usr/bin/env python3
"""Refresh and validate the repo-local Codex skill discovery manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


REQUIRED_FIELDS = ("name", "description")
DEFAULT_MANIFEST = Path(".agents/skill_discovery_manifest.json")


class SkillError(Exception):
    pass


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def relpath(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def canonical_file_bytes(path: Path) -> bytes:
    """Return platform-independent bytes for manifest size and hash metadata."""
    content = path.read_bytes()
    return content.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def read_front_matter(skill_file: Path) -> tuple[dict[str, str], list[str]]:
    text = skill_file.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        raise SkillError(f"{skill_file}: missing YAML front matter")

    fields: dict[str, str] = {}
    errors: list[str] = []
    for line_number, raw_line in enumerate(match.group(1).splitlines(), start=2):
        if raw_line[:1].isspace():
            continue
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            errors.append(f"{skill_file}:{line_number}: expected 'key: value'")
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            errors.append(f"{skill_file}:{line_number}: empty front-matter key")
            continue
        if not value and key not in REQUIRED_FIELDS:
            continue
        if not value:
            errors.append(f"{skill_file}:{line_number}: empty value for '{key}'")
            continue
        if not (value.startswith('"') or value.startswith("'")) and ": " in value:
            errors.append(
                f"{skill_file}:{line_number}: unquoted scalar for '{key}' contains ': '"
            )
            continue
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1]
        fields[key] = value
    return fields, errors


def discover_skills(root: Path) -> tuple[list[dict[str, object]], list[str]]:
    skills_dir = root / ".agents" / "skills"
    errors: list[str] = []
    skills: list[dict[str, object]] = []

    if not skills_dir.is_dir():
        return [], [f"{skills_dir}: missing skills directory"]

    seen_names: dict[str, Path] = {}
    for skill_dir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        if skill_dir.name.startswith("_"):
            continue
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            continue
        fields, field_errors = read_front_matter(skill_file)
        errors.extend(field_errors)
        for required in REQUIRED_FIELDS:
            if not fields.get(required):
                errors.append(f"{skill_file}: missing required field '{required}'")
        name = fields.get("name", "")
        if name:
            previous = seen_names.get(name)
            if previous is not None:
                errors.append(f"{skill_file}: duplicate skill name '{name}' also in {previous}")
            seen_names[name] = skill_file
        if name and name != skill_dir.name:
            errors.append(
                f"{skill_file}: skill name '{name}' does not match directory '{skill_dir.name}'"
            )
        content = canonical_file_bytes(skill_file)
        skills.append(
            {
                "name": name,
                "description": fields.get("description", ""),
                "argument_hint": fields.get("argument-hint", ""),
                "path": relpath(skill_file, root),
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        )

    skills.sort(key=lambda item: str(item["name"]))
    return skills, errors


def build_manifest(root: Path) -> tuple[dict[str, object], list[str]]:
    skills, errors = discover_skills(root)
    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": ".agents/skills/*/SKILL.md",
        "skill_count": len(skills),
        "skills": skills,
    }
    return manifest, errors


def stable_manifest(manifest: dict[str, object]) -> dict[str, object]:
    copy = dict(manifest)
    copy["generated_at_utc"] = "<ignored>"
    return copy


def write_manifest(path: Path, manifest: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


def refresh(root: Path, manifest_path: Path) -> int:
    manifest, errors = build_manifest(root)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    write_manifest(root / manifest_path, manifest)
    print(f"Wrote {manifest_path.as_posix()} with {manifest['skill_count']} skills")
    return 0


def check(root: Path, manifest_path: Path) -> int:
    generated, errors = build_manifest(root)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    path = root / manifest_path
    if not path.is_file():
        print(f"{manifest_path.as_posix()}: missing manifest; run refresh", file=sys.stderr)
        return 1
    current = json.loads(path.read_text(encoding="utf-8"))
    if stable_manifest(current) != stable_manifest(generated):
        print(f"{manifest_path.as_posix()}: stale manifest; run refresh", file=sys.stderr)
        return 1

    required = {"rconfigrepo", "rcreate", "rexec", "rexecplan", "rverify", "rplan", "rfinalize"}
    names = {str(skill["name"]) for skill in generated["skills"]}
    missing = sorted(required - names)
    if missing:
        print(f"Missing required skills: {', '.join(missing)}", file=sys.stderr)
        return 1

    print(f"OK: {generated['skill_count']} skills validated")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("refresh", "check"), nargs="?", default="check")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST.as_posix())
    args = parser.parse_args()

    root = repo_root()
    manifest_path = Path(args.manifest)
    if manifest_path.is_absolute():
        print("--manifest must be repo-relative", file=sys.stderr)
        return 1

    if args.command == "refresh":
        return refresh(root, manifest_path)
    return check(root, manifest_path)


if __name__ == "__main__":
    raise SystemExit(main())
