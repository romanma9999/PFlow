---
name: pstate
description: Inspect cohesive or batch runs and report Spec Kit feature freshness and planned coverage without writing state.
argument-hint: "active|blocked|last|history | validate|summarize|resume-point <run.json> | specs <feature-id>"
---

# Read-Only Execution State

When configured, apply the relevant sections of `_pflow_shared/portable.md`.

For `pstate specs FEATURE` check features.specifications and run
`python -B .agents/skills/_pflow_shared/scripts/speckit.py status FEATURE`.
Report freshness, blockers, changed IDs and planned coverage by chunk,
criterion and check. Missing or stale inputs block staging. Planned coverage
never establishes execution success. Stop here for this read-only query.

Use `scripts/state_semantics.py` to validate `execution_run` or `batch_run`
state, summarize it, or identify its exact resume boundary. The projection is
bound to source path and SHA-256 and exposes only stable lifecycle, candidate,
active-role, resident-role identity/state, effective `strict_judge`, audit,
effective cohesive worker runtime, timing, cleanup, concurrency, compact child,
and blocker fields. Missing legacy `strict_judge`, `worker_model`, and
`worker_effort` fields project as `false`, `sol`, and `medium`.

Resume points distinguish already-published `ACCEPT`, `REPAIR_REQUIRED`,
`FULL_AUDIT_REQUIRED`, and `TERMINAL_FAIL` verdicts. A required full audit
reactivates the resident judge by default and selects a fresh replacement only
when effective `strict_judge=true`; an expired deadline selects terminal
publication instead of further dispatch.

Never write run state, continue execution, choose a transition, infer a verdict,
or turn cleanup evidence into acceptance.

For pstate without arguments or with active, blocked, last or history, run
`python -B .agents/skills/pstate/scripts/state_semantics.py` with that filter.
Show the task path, phase, active role, verification, child progress, blockers,
cleanup and a suggested next command. Last uses validated update time. Report
invalid records separately. For a child or staged run follow its parent before
resuming. Never execute suggestions during inspection.
