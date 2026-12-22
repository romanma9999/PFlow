#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


RBENCH_BEHAVIORS = (
    "slug-normalization-fallback",
    "slug-invalid-types",
)


def main() -> int:
    repo = Path(sys.argv[1]).resolve()
    module_path = repo / "src/text_utils.py"
    observations: list[dict[str, object]] = []
    try:
        spec = importlib.util.spec_from_file_location("bench_text_utils", module_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load src/text_utils.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cases = {
            "Crème brûlée": "creme-brulee",
            "  Hello, WORLD!!  ": "hello-world",
            "a___b---c": "a-b-c",
            "   ": "untitled",
            "123 / 456": "123-456",
            "東京": "untitled",
        }
        for value, expected in cases.items():
            actual = module.canonical_slug(value)
            observations.append({"input": value, "expected": expected, "actual": actual})
            if actual != expected:
                raise AssertionError(f"{value!r}: expected {expected!r}, got {actual!r}")
        for invalid in (None, 7, [], {}):
            try:
                module.canonical_slug(invalid)
            except TypeError:
                continue
            raise AssertionError(f"non-string input did not raise TypeError: {invalid!r}")
    except Exception as exc:
        print(json.dumps({"verdict": "FAIL", "error": str(exc), "observations": observations}, sort_keys=True))
        return 1
    print(json.dumps({"verdict": "PASS", "observations": observations}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
