from __future__ import annotations

import unittest
import datetime as dt
from decimal import Decimal

from jsonl_exporter.exporter import iter_jsonl


class JsonlInterfaceTests(unittest.TestCase):
    def test_recursive_normalization_streaming_and_terminal_newline(self) -> None:
        records = iter(
            [
                {"z": 1, "a": (2, 3)},
                {"when": dt.date(2026, 8, 2), "amount": Decimal("1.230")},
            ]
        )
        lines = list(iter_jsonl(records))
        self.assertEqual(
            ['{"a":[2,3],"z":1}\n', '{"amount":"1.230","when":"2026-08-02"}\n'],
            lines,
        )
        self.assertTrue(all(line.endswith("\n") and not line.endswith("\n\n") for line in lines))

    def test_unsupported_values_raise_type_error(self) -> None:
        with self.assertRaises(TypeError):
            list(iter_jsonl([{"bad": object()}]))


if __name__ == "__main__":
    unittest.main()
