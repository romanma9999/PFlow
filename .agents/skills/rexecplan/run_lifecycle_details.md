# Cohesive Resident Run Lifecycle

1. Resolve the canonical main-workspace pain store, and on resume capture the
   paths already in `execution_run.material_events` without inspecting the
   store. Then freeze the task, criteria/check ledger, artifact obligations,
   repository and base identity, run ID, deadline, branch, run folder, and
   worktree namespace. Resolve and validate the worker model/effort invocation
   options before any state mutation or role spawn.
2. Start the owner-scoped JSON worker; create `impl/`; publish current state
   with explicit `strict_judge`, `worker_model`, `worker_effort`, and required
   `material_events`; create one resident worker and one resident judge
   identity. On resume, reuse the durable worker settings and reject explicit
   conflicts before continuing.
3. Dispatch the initial worker from the frozen base with `PAIN_STORE_PATH` only
   in out-of-band carrier context. Create it with the mapped durable model and
   reasoning effort. Correlate its authenticated result, validate required
   path-only `material_events`, mirror them idempotently into run state, and
   recompute the clean immutable candidate from Git.
4. Mechanically execute applicable `candidate` checks once on that exact clean
   candidate, publish schema-valid check-evidence records, and reuse any prior
   record only when candidate tree, procedure digest, environment fingerprint,
   determinism, and artifact integrity still match. Carry deferred `ci` checks
   explicitly; never mark them passed locally.
5. Dispatch the resident judge for `initial_full` in the exact detached
   checkout. Validate and immutably publish its canonical verdict before state
   references it.
6. On `REPAIR_REQUIRED`, park the judge and reactivate the same worker with the
   rejected candidate and exact verdict reference/digest. Accept only a new
   clean repair payload `{previous_commit,current_commit}` whose current endpoint
   is a strict merge-free linear descendant of the rejected endpoint. One or
   more ordinary commits in that range still count as one semantic repair.
   Preserve the same executor-only pain-store context and ingest its required
   material events exactly as in step 3.
7. Reactivate the same judge for `delta` with both candidates, prior exact
   verdict, active finding state, stable ledger, and exact cumulative Git diff.
8. On delta `ACCEPT`, validate normal PASS authority. On `REPAIR_REQUIRED`,
   repeat step 6. On `FULL_AUDIT_REQUIRED`, reuse the judge by default or rotate
   to a fresh context-free judge under `--strict-judge`; perform
   `required_full`. On `TERMINAL_FAIL`, terminate.
9. Reconstruct a failed resident role from durable state at most once. Worker
   reconstruction reuses the same durable model and effort with zero inherited
   history. A second failure of that logical role terminates. Strict rotation
   is not recovery.
10. Persist accepted, failed, or blocked outcome and terminal reason before safe
    cleanup; close roles and the JSON worker. Remove declared run-scoped test
    sources only after their evidence and verdict references are durable, prove
    the tracked checkout returned to the unchanged candidate, and retain dirty
    or ambiguous state.

Every transition has a stable identity and complete-document publication. A
replayed recorded transition is a no-op, so interruption recovery cannot
duplicate role creation, dispatch, verdict publication, repair, audit,
acceptance, or terminal publication. Parked roles never actively poll.

Before terminal publication, finalize known orchestrator pain and all returned
worker pain when possible. A required canonical write failure blocks terminal
completion and emits no event. If cleanup-only friction occurs after durable
exact acceptance, preserve the verdict and acceptance and report the separate
operational failure without manufacturing or downgrading a verdict.

Every accepted, failed, blocked, resumed, and batch-child summary renders only
paths added after the invocation baseline, sorted and deduplicated:
`Pain files created: None` or `Pain files created:` followed by one
repository-relative path per line. Never scan/read the store or report a
pre-existing user-owned file.
