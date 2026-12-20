#!/usr/bin/env python3
"""Format and parse timestamps shared by pflow state producers and validators."""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from typing import Any


RFC3339_SCHEMA_PATTERN = (
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$"
)
_RFC3339_RE = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2})T"
    r"(?P<time>\d{2}:\d{2}:\d{2})"
    r"(?P<fraction>\.\d{3})Z$"
)


class TimestampError(ValueError):
    """Raised when a value is outside the pflow timestamp contract."""


def parse_timestamp(value: Any) -> datetime:
    """Parse a canonical UTC RFC 3339 timestamp with millisecond precision."""

    if not isinstance(value, str) or not value:
        raise TimestampError("expected a non-empty RFC 3339 timestamp string")

    match = _RFC3339_RE.fullmatch(value)
    if match is None:
        raise TimestampError(
            "expected YYYY-MM-DDTHH:MM:SS.fffZ"
        )

    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as exc:
        raise TimestampError(f"invalid RFC 3339 date or time: {exc}") from exc
    return parsed.replace(tzinfo=timezone.utc)


def format_timestamp(value: datetime | None = None) -> str:
    """Return canonical UTC RFC 3339 output with millisecond precision."""

    current = datetime.now(timezone.utc) if value is None else value
    if not isinstance(current, datetime):
        raise TimestampError("formatter input must be a datetime")
    if current.tzinfo is None or current.utcoffset() is None:
        raise TimestampError("formatter input must have an explicit timezone")
    utc_value = current.astimezone(timezone.utc)
    milliseconds = utc_value.microsecond // 1000
    return f"{utc_value:%Y-%m-%dT%H:%M:%S}.{milliseconds:03d}Z"


def normalize_timestamp(value: Any) -> str:
    """Validate canonical input and return canonical pflow output."""

    return format_timestamp(parse_timestamp(value))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--value",
        help="Validate a canonical timestamp; omit to emit the current canonical UTC timestamp.",
    )
    args = parser.parse_args(argv)
    try:
        output = format_timestamp() if args.value is None else normalize_timestamp(args.value)
    except TimestampError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
