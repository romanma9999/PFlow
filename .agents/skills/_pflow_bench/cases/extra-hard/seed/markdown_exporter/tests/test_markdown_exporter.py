from __future__ import annotations

import unittest

from markdown_exporter.exporter import render_markdown


class MarkdownInterfaceTests(unittest.TestCase):
    def test_padded_escaping_newlines_and_terminal_newline(self) -> None:
        rendered = render_markdown(
            ["Name", "Note"],
            [["A", "x|y"], ["Long", "line\nbreak"], [None, "\\|"],],
        )
        self.assertTrue(rendered.endswith("\n"))
        self.assertIn("x\\|y", rendered)
        self.assertIn("line<br>break", rendered)
        self.assertIn("\\\\\\|", rendered)
        lines = rendered.splitlines()
        self.assertGreaterEqual(len(lines), 5)
        self.assertTrue(all(line.startswith("|") and line.endswith("|") for line in lines))


if __name__ == "__main__":
    unittest.main()
