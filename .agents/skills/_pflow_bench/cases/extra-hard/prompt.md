# Finalized Task: Three Independent Exporters

Implement the three predeclared dependency-free exporter interfaces. Each
exporter owns a disjoint source, test, and fixture subtree. Do not add or edit
shared files, package roots, configuration, helpers, generated indexes, or
cross-exporter imports.

## CSV exporter

Implement `csv_exporter/exporter.py::write_csv(rows, stream)`. Determine
columns as the sorted union of mapping keys, write RFC-4180-compatible CSV with
LF (`\n`) line endings, escape through the standard library `csv` module,
render missing values as empty fields, and stream incrementally through the
supplied text stream without building one full output string. Normalize CRLF
and bare CR inside string field values to LF before CSV escaping.

## JSONL exporter

Implement `jsonl_exporter/exporter.py::iter_jsonl(records)`. Yield one compact
JSON line per input record in input order with mapping keys recursively sorted.
Each yielded line must end in exactly one LF (`\n`).
Normalize tuples as arrays, `date`/`datetime` as ISO-8601 strings, and
`Decimal` as its exact string representation. Reject unsupported values with
`TypeError`. Do not buffer all records.

## Markdown exporter

Implement `markdown_exporter/exporter.py::render_markdown(headers, rows)`.
Return a padded pipe table with one header row, a hyphen separator row, and
data rows. Escape backslashes before pipe characters, render embedded newlines
as `<br>`, stringify `None` as empty, size columns to escaped content with a
minimum width of three, and end with one newline.

Add exporter-local tests and fixtures only. Preserve the stable interfaces and
keep all semantic writes within the corresponding `csv_exporter/`,
`jsonl_exporter/`, or `markdown_exporter/` subtree.
