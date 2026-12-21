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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from routing_validator import RoutingError, parse_document, recommendation_projection
from validate_plan_shape import validate_criteria_ledger_semantics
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
    return _validate_file(path, repo_root)[0]


def _validate_file(path: Path, repo_root: Path) -> tuple[list[str], str | None]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return [f"unreadable handoff: {exc}"], None
    errors = validate_document(document, path, repo_root)
    return errors, None if errors else document["handoff_sha256"]


def validate_document(document: Any, path: Path, repo_root: Path) -> list[str]:
    """Validate prepared or persisted content against its final destination."""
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
    projection = document["criteria_projection"]
    checks = projection["required_checks"]
    ledger = {
        "criteria": [dict(c, criterion_id=c["id"], condition=c["text"])
                     for c in projection["acceptance_criteria"]],
        "checks": [dict(c, check_id=c["id"]) for c in checks],
    }
    messages.extend(validate_criteria_ledger_semantics(ledger, "criteria_projection"))
    scoped = {c["id"] for c in checks if c["lifecycle"] == "run_scoped"}
    if scoped != set(projection["run_scoped_check_ids"]):
        messages.append("run_scoped_check_ids must match run-scoped checks")
    scope = document["scope"]
    overlap = set(scope["required_present"]).intersection(scope["required_absent"])
    if overlap:
        messages.append("Artifacts required both present and absent: " + ", ".join(sorted(overlap)))
    expected = canonical_digest(document)
    if document["handoff_sha256"] != expected:
        messages.append("handoff_sha256 does not match canonical handoff content")
    if messages:
        return messages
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
    try:
        data = assessment.read_bytes()
        if hashlib.sha256(data).hexdigest() != document["routing"]["assessment_sha256"]:
            messages.append("routing assessment digest mismatch")
        else:
            recommendation = recommendation_projection(parse_document(data))
            relative = path.resolve().relative_to(repo_root.resolve()).as_posix()
            if recommendation["execution"] != f"pexec {relative}":
                messages.append("routing recommendation does not bind this direct handoff path")
    except FileNotFoundError:
        messages.append("routing assessment is missing")
    except (OSError, ValueError, RoutingError) as exc:
        messages.append(f"Cannot validate direct routing assessment: {exc}")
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
    errors, digest = _validate_file(path, repo_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.emit_digest:
        print(digest)
    else:
        print("OK: immutable direct-execution handoff valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
