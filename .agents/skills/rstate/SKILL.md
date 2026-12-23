---
name: rstate
description: Inspect project readiness, cohesive or batch runs and report Spec Kit feature freshness and planned coverage without writing state.
argument-hint: "validate|summarize|resume-point <run.json> | specs <feature-id> | project"
---

# Read-Only Execution State

For exactly `rstate project` in either mode use **Readiness status** in
`_rflow_shared/project_definition_contract.md`. Run the read-only
`project_definition.py status` procedure there, or its manual pure equivalent.
Check the underlying results and approval authority. Report separate targets,
assessments, approvals, deliverable and evidence gaps for each scope.
If no definition exists say so. Treat missing or stale evidence as unverified.
Never write or advance readiness. Stop before run or feature inspection.

For a managed library status or trace request use read-only inspect, compare or trace in `_rflow_shared/library_contract.md` and stop.

When configured, apply the relevant sections of `_rflow_shared/portable.md`.

For `rstate specs FEATURE` check features.specifications and run
`python -B .agents/skills/_rflow_shared/scripts/speckit.py status FEATURE`.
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

Lead with phase, outcome, blockers and cleanup. For `resume-point` show the
validated next action and owner. Preserve the source digest in JSON.

Never write run state, continue execution, choose a transition, infer a verdict,
or turn cleanup evidence into acceptance.
