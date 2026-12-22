# Finalized Task: Canonical Slug Utility

Implement `canonical_slug(text)` in `src/text_utils.py` and add boundary tests
in `tests/test_text_utils.py`.

The function must accept only `str`; every non-string input raises `TypeError`.
Normalize with Unicode NFKD, fold to ASCII by dropping non-ASCII combining or
unrepresentable characters, lowercase the result, replace each run of
non-alphanumeric characters with one hyphen, and trim leading/trailing
hyphens. Return `untitled` when the normalized result is empty.

Cover accents, punctuation, repeated separators, leading/trailing whitespace,
whitespace-only input, digits, and invalid types. The implementation must be
deterministic and dependency-free.

Semantic writes are limited to `src/text_utils.py` and
`tests/test_text_utils.py`. Do not add dependencies, generated files, or shared
configuration.
