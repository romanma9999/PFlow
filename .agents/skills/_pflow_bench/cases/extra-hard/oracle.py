#!/usr/bin/env python3
from __future__ import annotations

import datetime as dt
import importlib.util
import io
import json
import sys
from decimal import Decimal
from pathlib import Path


PBENCH_BEHAVIORS = (
    "csv-lf-escaping-streaming",
    "jsonl-normalization-terminal-newline",
    "markdown-padding-escaping-newline",
)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CountingStream(io.StringIO):
    def __init__(self) -> None:
        super().__init__()
        self.write_count = 0

    def write(self, value: str) -> int:
        self.write_count += 1
        return super().write(value)


def main() -> int:
    repo = Path(sys.argv[1]).resolve()
    observations: list[str] = []
    try:
        csv_module = load(repo / "csv_exporter/exporter.py", "bench_csv_exporter")
        stream = CountingStream()
        csv_module.write_csv(iter([{"name": "Ada", "note": "comma,quote\""}, {"note": "line\nbreak", "name": "Linus"}]), stream)
        expected_csv = 'name,note\nAda,"comma,quote"""\nLinus,"line\nbreak"\n'
        if stream.getvalue() != expected_csv:
            raise AssertionError(f"CSV mismatch: {stream.getvalue()!r}")
        if stream.write_count < 3:
            raise AssertionError("CSV exporter did not stream incrementally")
        observations.append("CSV ordering, escaping, and streaming passed")

        jsonl_module = load(repo / "jsonl_exporter/exporter.py", "bench_jsonl_exporter")
        lines = list(jsonl_module.iter_jsonl(iter([{"z": 1, "a": (2, 3)}, {"when": dt.date(2026, 8, 2), "amount": Decimal("1.230")}])) )
        if lines != ['{"a":[2,3],"z":1}\n', '{"amount":"1.230","when":"2026-08-02"}\n']:
            raise AssertionError(f"JSONL mismatch: {lines!r}")
        try:
            list(jsonl_module.iter_jsonl([{"bad": object()}]))
        except TypeError:
            pass
        else:
            raise AssertionError("JSONL accepted an unsupported value")
        observations.append("JSONL normalization, order, and streaming passed")

        markdown_module = load(repo / "markdown_exporter/exporter.py", "bench_markdown_exporter")
        rendered = markdown_module.render_markdown(["Name", "Note"], [["A", "x|y"], ["Long", "line\nbreak"]])
        expected_markdown = "| Name | Note          |\n| ---- | ------------- |\n| A    | x\\|y          |\n| Long | line<br>break |\n"
        if rendered != expected_markdown:
            raise AssertionError(f"Markdown mismatch: {rendered!r}")
        observations.append("Markdown padding, escaping, and normalization passed")
    except Exception as exc:
        print(json.dumps({"verdict": "FAIL", "error": str(exc), "observations": observations}, sort_keys=True))
        return 1
    print(json.dumps({"verdict": "PASS", "observations": observations}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
