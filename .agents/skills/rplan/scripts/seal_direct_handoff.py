#!/usr/bin/env python3
"""Seal a prepared direct handoff with its canonical self-digest."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from validate_direct_handoff import REPO_ROOT, canonical_digest, validate_handoff_document


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("handoff")
    parser.add_argument("--repo-root")
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else REPO_ROOT
    path = repo_root / args.handoff
    try:
        original = path.read_bytes()
        document = json.loads(original.decode("utf-8"))
    except (OSError, ValueError) as exc:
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
    errors = validate_handoff_document(document, path, repo_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
            data = json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
            handle.write(data.encode("utf-8"))
        if path.is_symlink() or path.read_bytes() != original:
            raise ValueError("Handoff changed during sealing. Review it before retrying.")
        temporary.replace(path)
    except (OSError, ValueError) as exc:
        print(f"ERROR: cannot publish handoff: {exc}", file=sys.stderr)
        return 1
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(document["handoff_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
