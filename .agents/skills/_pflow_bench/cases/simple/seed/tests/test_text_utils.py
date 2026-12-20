from __future__ import annotations

import unittest

from src.text_utils import canonical_slug


class CanonicalSlugTests(unittest.TestCase):
    def test_normalization_separator_and_empty_fallback_contract(self) -> None:
        self.assertEqual("creme-brulee", canonical_slug("Crème brûlée"))
        self.assertEqual("hello-world", canonical_slug("  Hello, WORLD!!  "))
        self.assertEqual("a-b-c", canonical_slug("a___b---c"))
        self.assertEqual("123-456", canonical_slug("123 / 456"))
        self.assertEqual("untitled", canonical_slug("   "))
        self.assertEqual("untitled", canonical_slug("東京"))

    def test_non_string_inputs_raise_type_error(self) -> None:
        for value in (None, 7, [], {}):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    canonical_slug(value)


if __name__ == "__main__":
    unittest.main()
