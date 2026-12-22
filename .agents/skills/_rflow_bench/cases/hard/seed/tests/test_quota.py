from __future__ import annotations

import unittest

import hashlib
import json
import os
import subprocess
import sys

from quota import QuotaConfig, QuotaError, QuotaLedger, reserve_batch


class QuotaInterfaceTests(unittest.TestCase):
    def test_snapshot_is_a_copy(self) -> None:
        ledger = QuotaLedger(QuotaConfig({"cpu": 2}))
        snapshot = ledger.snapshot()
        snapshot["cpu"] = 0
        self.assertEqual(2, ledger.snapshot()["cpu"])

    def test_duplicate_aggregation_atomic_success_and_canonical_receipt(self) -> None:
        ledger = QuotaLedger(QuotaConfig({"gpu": 2, "cpu": 5}))
        receipt = reserve_batch(ledger, [("cpu", 1), ("gpu", 1), ("cpu", 2)])
        requested = {"cpu": 3, "gpu": 1}
        remaining = {"cpu": 2, "gpu": 1}
        self.assertEqual(requested, receipt["requested"])
        self.assertEqual(remaining, receipt["remaining"])
        canonical = json.dumps(
            {"remaining": remaining, "requested": requested},
            separators=(",", ":"),
            sort_keys=True,
        ).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), receipt["receipt_id"])

    def test_deficits_validation_and_failures_do_not_mutate(self) -> None:
        ledger = QuotaLedger(QuotaConfig({"gpu": 2, "cpu": 5}))
        before = ledger.snapshot()
        with self.assertRaises(QuotaError) as caught:
            reserve_batch(ledger, [("cpu", 6), ("gpu", 4)])
        self.assertEqual({"cpu": 1, "gpu": 2}, caught.exception.deficits)
        self.assertEqual(before, ledger.snapshot())
        for invalid in ([("cpu", 0)], [("cpu", -1)], [("cpu", 1.5)], [("missing", 1)]):
            with self.subTest(invalid=invalid):
                before = ledger.snapshot()
                with self.assertRaises((QuotaError, TypeError, ValueError)):
                    reserve_batch(ledger, invalid)
                self.assertEqual(before, ledger.snapshot())

    def test_cli_emits_one_canonical_json_document(self) -> None:
        payload = json.dumps({"limits": {"gpu": 2, "cpu": 5}, "requests": [["cpu", 3], ["gpu", 1]]})
        environment = dict(os.environ)
        environment["PYTHONPATH"] = os.getcwd()
        completed = subprocess.run(
            [sys.executable, "-m", "quota.cli"],
            input=payload,
            text=True,
            capture_output=True,
            env=environment,
            check=False,
        )
        self.assertEqual(0, completed.returncode)
        self.assertEqual("", completed.stderr)
        decoded = json.loads(completed.stdout)
        self.assertEqual(
            json.dumps(decoded, separators=(",", ":"), sort_keys=True),
            completed.stdout.strip(),
        )


if __name__ == "__main__":
    unittest.main()
