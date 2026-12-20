#!/usr/bin/env python3
"""Validate a digest-bound pplan direct-execution handoff."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[4]
SHARED_SCRIPTS = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))
from json_schema_registry import SchemaRegistryError, build_validator  # noqa: E402


SCHEMA = REPO_ROOT / ".agents/skills/_pflow_shared/schemas/direct_execution_handoff.schema.json"


def canonical_digest(document: dict[str, Any]) -> str:
    payload = dict(document)
    payload.pop("handoff_sha256", None)
    canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def validate_handoff(path: Path, repo_root: Path = REPO_ROOT) -> list[str]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"unreadable handoff: {exc}"]
    if not isinstance(document, dict):
        return ["handoff must be a JSON object"]
    try:
        validator = build_validator(SCHEMA)
    except SchemaRegistryError as exc:
        return [str(exc)]
    errors = sorted(validator.iter_errors(document), key=lambda item: list(item.path))
    messages = [
        "$" + "".join(f"[{part!r}]" for part in error.path) + f": {error.message}"
        for error in errors
    ]
    if messages:
        return messages
    expected = canonical_digest(document)
    if document["handoff_sha256"] != expected:
        messages.append("handoff_sha256 does not match canonical handoff content")
    prompt = (repo_root / document["finalized_prompt"]["path"]).resolve()
    try:
        prompt.relative_to(repo_root.resolve())
    except ValueError:
        messages.append("finalized prompt path escapes repository")
        return messages
    if not prompt.is_file():
        messages.append("finalized prompt is missing")
    elif hashlib.sha256(prompt.read_bytes()).hexdigest() != document["finalized_prompt"]["sha256"]:
        messages.append("finalized prompt digest mismatch")
    assessment = (repo_root / document["routing"]["assessment_path"]).resolve()
    try:
        assessment.relative_to(repo_root.resolve())
    except ValueError:
        messages.append("routing assessment path escapes repository")
        return messages
    if not assessment.is_file():
        messages.append("routing assessment is missing")
    elif hashlib.sha256(assessment.read_bytes()).hexdigest() != document["routing"]["assessment_sha256"]:
        messages.append("routing assessment digest mismatch")
    else:
        completed = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("routing_validator.py")),
                assessment.relative_to(repo_root).as_posix(),
                "--require-route",
                "direct",
                "--json",
            ],
            cwd=repo_root,
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            messages.append("routing assessment does not validate as direct")
        else:
            try:
                routing_result = json.loads(completed.stdout)
                handoff_relative = path.resolve().relative_to(repo_root.resolve()).as_posix()
                expected_execution = f"pexec {handoff_relative}"
                if routing_result["recommendation"]["execution"] != expected_execution:
                    messages.append("routing recommendation does not bind this direct handoff path")
            except (ValueError, KeyError, json.JSONDecodeError):
                messages.append("routing validator did not return a usable recommendation projection")
    try:
        if _git(repo_root, "rev-parse", document["repository"]["base_commit"]) != document["repository"]["base_commit"]:
            messages.append("repository base commit is not canonical")
        tree = _git(repo_root, "rev-parse", f"{document['repository']['base_commit']}^{{tree}}")
        if tree != document["repository"]["base_tree"]:
            messages.append("repository base tree mismatch")
    except (OSError, subprocess.CalledProcessError) as exc:
        messages.append(f"repository identity check failed: {exc}")
    return messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff")
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument("--emit-digest", action="store_true")
    args = parser.parse_args(argv)
    path = Path(args.handoff)
    repo_root = Path(args.repo_root).resolve()
    errors = validate_handoff(path, repo_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.emit_digest:
        document = json.loads(path.read_text(encoding="utf-8"))
        print(document["handoff_sha256"])
    else:
        print("OK: immutable direct-execution handoff valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
