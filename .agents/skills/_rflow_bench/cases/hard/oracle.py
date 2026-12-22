#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


RBENCH_BEHAVIORS = (
    "quota-aggregation-atomicity",
    "quota-deficits-validation-rollback",
    "quota-canonical-receipt",
    "quota-stable-cli",
)


def fail(message: str, observations: list[str]) -> int:
    print(json.dumps({"verdict": "FAIL", "error": message, "observations": observations}, sort_keys=True))
    return 1


def main() -> int:
    repo = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(repo))
    observations: list[str] = []
    try:
        from quota import QuotaConfig, QuotaError, QuotaLedger, reserve_batch

        ledger = QuotaLedger(QuotaConfig({"gpu": 2, "cpu": 5}))
        receipt = reserve_batch(ledger, [("cpu", 1), ("gpu", 1), ("cpu", 2)])
        expected_requested = {"cpu": 3, "gpu": 1}
        expected_remaining = {"cpu": 2, "gpu": 1}
        if receipt["requested"] != expected_requested or receipt["remaining"] != expected_remaining:
            raise AssertionError(f"unexpected receipt: {receipt!r}")
        canonical = json.dumps({"remaining": expected_remaining, "requested": expected_requested}, separators=(",", ":"), sort_keys=True).encode()
        if receipt["receipt_id"] != hashlib.sha256(canonical).hexdigest():
            raise AssertionError("receipt_id is not the canonical SHA-256")
        observations.append("duplicate aggregation and atomic success passed")

        before = ledger.snapshot()
        try:
            reserve_batch(ledger, [("cpu", 3), ("gpu", 3)])
        except QuotaError as exc:
            if exc.deficits != {"cpu": 1, "gpu": 2}:
                raise AssertionError(f"unexpected deficits: {exc.deficits!r}")
        else:
            raise AssertionError("insufficient capacity did not raise QuotaError")
        if ledger.snapshot() != before:
            raise AssertionError("capacity failure mutated the ledger")
        observations.append("deterministic deficits and rollback passed")

        for invalid in ([("cpu", 0)], [("cpu", -1)], [("cpu", 1.5)], [("missing", 1)]):
            before = ledger.snapshot()
            try:
                reserve_batch(ledger, invalid)
            except (QuotaError, TypeError, ValueError):
                pass
            else:
                raise AssertionError(f"invalid request was accepted: {invalid!r}")
            if ledger.snapshot() != before:
                raise AssertionError(f"invalid request mutated ledger: {invalid!r}")
        observations.append("validate-before-mutation boundaries passed")

        exact = QuotaLedger(QuotaConfig({"cpu": 2}))
        reserve_batch(exact, [("cpu", 2)])
        if exact.snapshot() != {"cpu": 0}:
            raise AssertionError("exact-capacity boundary failed")

        payload = json.dumps({"limits": {"gpu": 2, "cpu": 5}, "requests": [["cpu", 1], ["cpu", 2], ["gpu", 1]]})
        env = dict(os.environ)
        env["PYTHONPATH"] = str(repo)
        completed = subprocess.run([sys.executable, "-m", "quota.cli"], input=payload, text=True, capture_output=True, cwd=repo, env=env)
        if completed.returncode != 0 or completed.stderr:
            raise AssertionError(f"CLI failed: rc={completed.returncode}, stderr={completed.stderr!r}")
        decoded = json.loads(completed.stdout)
        if decoded != receipt:
            raise AssertionError(f"CLI JSON differs from service receipt: {decoded!r}")
        if completed.stdout.strip() != json.dumps(decoded, separators=(",", ":"), sort_keys=True):
            raise AssertionError("CLI JSON is not canonical stable-key output")
        observations.append("stable CLI JSON passed")
    except Exception as exc:
        return fail(str(exc), observations)
    print(json.dumps({"verdict": "PASS", "observations": observations}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
