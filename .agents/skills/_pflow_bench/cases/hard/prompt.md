# Finalized Task: Atomic Quota Reservation

Complete the dependency-free `quota` package and its tests. Preserve the public
interfaces in `quota/config.py`, `quota/ledger.py`, `quota/service.py`, and
`quota/cli.py`.

`reserve_batch(ledger, requests)` must aggregate duplicate resource requests,
validate every resource name and positive integer amount before mutation,
compute deterministic deficits against the pre-call snapshot, and either
commit every resource update atomically or commit none. Insufficient capacity
raises `QuotaError` with a lexicographically ordered `deficits` mapping.
Successful receipts contain lexicographically ordered requested and remaining
mappings and a deterministic receipt ID derived from canonical JSON content.

The CLI reads one JSON object from stdin with `limits` and `requests`, writes
one stable-key-order JSON object to stdout, returns zero on success, and returns
two with deterministic error JSON on validation or capacity failure. It must
not emit tracebacks or partial output.

Add tests covering duplicate aggregation, invalid requests before mutation,
deterministic multi-resource deficits, atomic success, failure rollback, exact
capacity, zero/negative/non-integer amounts, unknown resources, and stable CLI
JSON. Do not add dependencies or modify files outside `quota/` and `tests/`.
