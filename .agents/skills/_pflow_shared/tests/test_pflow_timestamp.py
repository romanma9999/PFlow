"""Regression coverage for the shared pflow timestamp contract."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jsonschema


REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT_ROOT = REPO_ROOT / ".agents/skills/_pflow_shared/scripts"
SCHEMA_ROOT = REPO_ROOT / ".agents/skills/_pflow_shared/schemas"
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))
PEDITJSON_SCRIPT_ROOT = REPO_ROOT / ".agents/skills/peditjson/scripts"
if str(PEDITJSON_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(PEDITJSON_SCRIPT_ROOT))

from pflow_timestamp import (  # noqa: E402
    RFC3339_SCHEMA_PATTERN,
    TimestampError,
    format_timestamp,
    normalize_timestamp,
    parse_timestamp,
)
from peditjson_engine import PFLOW_FORMAT_CHECKER  # noqa: E402


class PflowTimestampTests(unittest.TestCase):
    def test_formatter_emits_canonical_utc_milliseconds(self) -> None:
        source = datetime(
            2026,
            7,
            2,
            18,
            30,
            0,
            123999,
            tzinfo=timezone(timedelta(hours=3)),
        )
        self.assertEqual(format_timestamp(source), "2026-07-02T15:30:00.123Z")
        self.assertEqual(
            normalize_timestamp("2026-07-02T15:30:00.123Z"),
            "2026-07-02T15:30:00.123Z",
        )

    def test_formatter_rejects_naive_datetime(self) -> None:
        with self.assertRaisesRegex(TimestampError, "explicit timezone"):
            format_timestamp(datetime(2026, 7, 2, 18, 30, 0))

    def test_schema_and_parser_accept_only_the_canonical_shape(self) -> None:
        cases = {
            "utc_whole_second": ("2026-07-02T18:30:00Z", False),
            "utc_millisecond": ("2026-07-02T18:30:00.123Z", True),
            "utc_microsecond": ("2026-07-02T18:30:00.123456Z", False),
            "seven_digit": ("2026-07-02T18:30:00.1234567Z", False),
            "explicit_offset": ("2026-07-02T18:30:00.123+03:00", False),
            "invalid_date": ("2026-02-30T18:30:00.123Z", False),
            "missing_timezone": ("2026-07-02T18:30:00.123", False),
            "malformed_separator": ("2026-07-02 18:30:00.123Z", False),
            "empty_fraction": ("2026-07-02T18:30:00.Z", False),
        }
        schema = {
            "type": "string",
            "format": "date-time",
            "pattern": RFC3339_SCHEMA_PATTERN,
        }
        validator = jsonschema.Draft202012Validator(
            schema,
            format_checker=PFLOW_FORMAT_CHECKER,
        )
        for label, (value, expected) in cases.items():
            with self.subTest(label=label):
                schema_accepts = not list(validator.iter_errors(value))
                try:
                    parse_timestamp(value)
                except TimestampError:
                    parser_accepts = False
                else:
                    parser_accepts = True
                self.assertEqual(schema_accepts, expected)
                self.assertEqual(parser_accepts, expected)
                self.assertEqual(schema_accepts, parser_accepts)

    def test_every_lifecycle_timestamp_schema_uses_the_shared_policy(self) -> None:
        checked = []

        def walk(value, path: str) -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    child_path = f"{path}.{key}"
                    if (
                        (key == "timestamp" or key.endswith("_at"))
                        and isinstance(child, dict)
                        and child
                    ):
                        if "$ref" in child:
                            self.assertTrue(
                                child["$ref"].endswith("/timestamp"),
                                child_path,
                            )
                        else:
                            self.assertEqual(child.get("format"), "date-time", child_path)
                            self.assertEqual(
                                child.get("pattern"),
                                RFC3339_SCHEMA_PATTERN,
                                child_path,
                            )
                        checked.append(child_path)
                    walk(child, child_path)
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    walk(child, f"{path}[{index}]")

        for schema_path in sorted(SCHEMA_ROOT.glob("*.schema.json")):
            walk(json.loads(schema_path.read_text(encoding="utf-8")), schema_path.name)
        # Keep a floor across the compact current plan and execution schemas.
        self.assertGreaterEqual(len(checked), 4)

    def test_cli_validates_canonical_input(self) -> None:
        command = [
            sys.executable,
            str(SCRIPT_ROOT / "pflow_timestamp.py"),
            "--value",
            "2026-07-02T15:30:00.123Z",
        ]
        result = subprocess.run(
            command,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "2026-07-02T15:30:00.123Z")


if __name__ == "__main__":
    unittest.main()
