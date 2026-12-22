#!/usr/bin/env python3
"""Validate phase-gate manifest fixture behavior."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]
VALIDATOR = REPO_ROOT / ".agents/skills/_rflow_shared/scripts/validate_phase_gates.py"
FIXTURE_ROOT = REPO_ROOT / ".agents/skills/_rflow_shared/tests/fixtures/phase-gates"


class FixtureFailure(Exception):
    """Raised when a phase-gate fixture expectation fails."""


def run_validator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def require_fixture(path: Path) -> None:
    if not path.is_file():
        raise FixtureFailure(f"missing fixture: {path.relative_to(REPO_ROOT).as_posix()}")
    if path.stat().st_size <= 0:
        raise FixtureFailure(f"empty fixture: {path.relative_to(REPO_ROOT).as_posix()}")


def expect_pass(label: str, *args: str, contains: str) -> str:
    result = run_validator(*args)
    if result.returncode != 0:
        raise FixtureFailure(
            f"{label} expected pass, got exit {result.returncode}: {result.stderr.strip()}"
        )
    if contains not in result.stdout:
        raise FixtureFailure(f"{label} output missing {contains!r}: {result.stdout.strip()}")
    print(f"OK: {label}: {result.stdout.strip()}")
    return result.stdout.strip()


def expect_fail(label: str, *args: str, contains: str) -> str:
    result = run_validator(*args)
    if result.returncode == 0:
        raise FixtureFailure(f"{label} expected failure, got pass: {result.stdout.strip()}")
    combined = result.stdout + result.stderr
    if contains not in combined:
        raise FixtureFailure(f"{label} failure missing {contains!r}: {combined.strip()}")
    print(f"OK: {label}: rejected with {contains}")
    return combined.strip()


def validate_fixtures(fixture_root: Path) -> list[str]:
    valid = fixture_root / "valid-minimal.json"
    invalid_placeholder = fixture_root / "invalid-placeholder.json"
    invalid_duplicate_check = fixture_root / "invalid-duplicate-check.json"
    invalid_missing_source = fixture_root / "invalid-missing-source.json"
    invalid_missing_semantics = fixture_root / "invalid-missing-semantics.json"

    for path in (
        valid,
        invalid_placeholder,
        invalid_duplicate_check,
        invalid_missing_source,
        invalid_missing_semantics,
    ):
        require_fixture(path)

    evidence = [
        expect_pass(
            "default active manifests",
            contains=".agents/skills/rverify/phase_gates.json",
        ),
        expect_pass(
            "explicit rexecplan manifest",
            ".agents/skills/rexecplan/phase_gates.json",
            contains=".agents/skills/rexecplan/phase_gates.json",
        ),
        expect_pass(
            "valid minimal fixture",
            str(valid.relative_to(REPO_ROOT)),
            contains="valid-minimal.json",
        ),
        expect_fail(
            "placeholder wording rejection",
            str(invalid_placeholder.relative_to(REPO_ROOT)),
            contains="vague placeholder wording",
        ),
        expect_fail(
            "duplicate check id rejection",
            str(invalid_duplicate_check.relative_to(REPO_ROOT)),
            contains="duplicate check id",
        ),
        expect_fail(
            "missing source ref rejection",
            str(invalid_missing_source.relative_to(REPO_ROOT)),
            contains="source ref does not exist",
        ),
        expect_fail(
            "missing semantics field rejection",
            str(invalid_missing_semantics.relative_to(REPO_ROOT)),
            contains="semantics.rverify_audit must be a non-empty string",
        ),
    ]
    return evidence


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture-root",
        default=str(FIXTURE_ROOT),
        help="Phase-gate fixture root. Defaults to the owner-local fixture directory.",
    )
    args = parser.parse_args()

    fixture_root = Path(args.fixture_root)
    if not fixture_root.is_absolute():
        fixture_root = (REPO_ROOT / fixture_root).resolve()

    try:
        evidence = validate_fixtures(fixture_root)
    except FixtureFailure as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        "OK: phase-gate fixtures passed; active manifests accepted; "
        "placeholder, duplicate id, missing source, and missing semantics cases rejected"
    )
    print(f"- checks run: {len(evidence)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
