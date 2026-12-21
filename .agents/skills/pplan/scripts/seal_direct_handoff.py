#!/usr/bin/env python3
"""Seal a prepared direct handoff with its canonical self-digest."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from validate_direct_handoff import canonical_digest, validate_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff")
    parser.add_argument("--repo-root")
    args = parser.parse_args(argv)
    path = Path(args.handoff)
    try:
        original = path.read_bytes()
        document = json.loads(original.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read handoff: {exc}", file=sys.stderr)
        return 1
    if not isinstance(document, dict):
        print("ERROR: handoff must be a JSON object", file=sys.stderr)
        return 1
    existing = document.get("handoff_sha256")
    if existing not in (None, "", "0" * 64):
        print("ERROR: refusing to reseal a handoff with a non-placeholder digest", file=sys.stderr)
        return 1
    document["handoff_sha256"] = canonical_digest(document)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[4]
    errors = validate_document(document, path, repo_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / path.name
        temporary.write_text(
            json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n",
        )
        if path.read_bytes() != original:
            print("ERROR: handoff changed during validation. Review the current draft.", file=sys.stderr)
            return 1
        temporary.replace(path)
    print(document["handoff_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
