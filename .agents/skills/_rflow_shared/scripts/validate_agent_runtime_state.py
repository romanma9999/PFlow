from __future__ import annotations

import argparse
import json
from pathlib import Path

from execution_runtime import (
    ExecutionValidationError,
    read_json,
    validate_batch_run,
    validate_execution_run,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate current execution run state")
    parser.add_argument("state")
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        path = Path(args.state).resolve()
        document = read_json(path)
        repo_root = Path(args.repo_root).resolve()
        if document.get("kind") == "execution_run":
            validate_execution_run(document, repo_root=repo_root)
        elif document.get("kind") == "batch_run":
            validate_batch_run(document, repo_root=repo_root)
        else:
            raise ExecutionValidationError("State kind must be execution_run or batch_run")
    except ExecutionValidationError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}) if args.json else f"ERROR: {exc}")
        return 2
    result = {"ok": True, "kind": document["kind"], "path": str(path)}
    print(json.dumps(result, sort_keys=True) if args.json else f"OK: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
