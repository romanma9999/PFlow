---
name: peditjson
description: Inspect, validate, format, and mechanically publish repository-local JSON under current schemas and one execution-owner scope.
argument-hint: "classify|get|exists|init|set|append|patch|validate|format|batch [options]"
---

# JSON Mechanics

When configured, apply the relevant sections of `_pflow_shared/portable.md`.

Use `scripts/peditjson.py` for one-shot generic JSON classification, reads,
validation, formatting, and mutations. Protected execution JSON is read-only at
that boundary.

For protected execution publication or repeated full-document JSON replacement
inside an owner's worktree namespace, start `scripts/peditjson_worker.py` once
per execution owner through `scripts/peditjson_client.py`. The launcher must
resolve a compatible Python executable from bundled workspace configuration,
`CODEX_WORKSPACE_PYTHON`, explicit input, or validated repository configuration;
it must never select an unqualified command from PATH.

The resident worker is immutably bound to repository, execution kind, full run
ID, run folder, and worktree namespace. Only the orchestrator holds its opaque
owner token. Submit complete replacement documents with expected current digest
and deterministic request ID. Ordered batches preserve request order. On
uncertain transport, probe the durable digest and retry only an unchanged,
idempotent replacement. Stop the worker explicitly when the owner terminates.

Use the client's `preflight` action before timed pbench dispatches. It launches
the worker's non-serving preflight with the same configured runtime, imports,
registry, and owner scope validation, but creates no token, socket, endpoint,
resident process, or publication. Missing dependencies fail closed; the
preflight never installs them.

The engine validates containment, current schema, semantic-owner invariants,
preconditions, deterministic formatting, and atomic replacement. It never
chooses workflow semantics or acceptance.

For explicit pbench handbacks, use execution kind `pbench` with both owner
scopes bound to `.pbench`. The immutable public dispatch assignment owns task,
action, phase, role, and target correlation. Peditjson alone publishes
`.pbench/dispatch-evidence-*.json`; it does not choose status, route,
candidate, lifecycle reason, or authority facts.
