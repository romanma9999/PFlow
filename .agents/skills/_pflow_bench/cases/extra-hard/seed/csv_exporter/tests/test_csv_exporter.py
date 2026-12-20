from __future__ import annotations

import io
import unittest

from csv_exporter.exporter import write_csv


class CsvInterfaceTests(unittest.TestCase):
    def test_callable(self) -> None:
        self.assertTrue(callable(write_csv))

    def test_normalizes_record_and_embedded_newlines_to_lf(self) -> None:
        stream = io.StringIO()

        write_csv(
            [{"crlf": "a\r\nb", "cr": "c\rd", "lf": "e\nf"}],
            stream,
        )

        self.assertEqual(
            stream.getvalue(),
            'cr,crlf,lf\n"c\nd","a\nb","e\nf"\n',
        )


if __name__ == "__main__":
    unittest.main()
