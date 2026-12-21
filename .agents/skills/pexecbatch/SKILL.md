---
name: pexecbatch
description: Schedule a validated independent batch as resident-role cohesive child runs, integrate exact commits, and require a separate integrated audit.
argument-hint: "<batch-index> | resume <run.json> [--max-concurrency <positive-int>] [--strict-judge] [--model <sol|terra>] [--effort <low|medium|high|xhigh|max|ultra>]"
---

# Independent Batch Execution

Apply `_pflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

Use only on a validated flat independent batch. The batch orchestrator owns
scheduling, compact child summaries, deterministic integration, the separate
integrated audit, terminal outcome, and cleanup. It never implements child work
or repairs cross-child defects.

Load `../_pflow_shared/execution_architecture_contract.md`,
`../_pflow_shared/independence_contract.md`,
`../_pflow_shared/json_tooling_contract.md`, `scheduling_details.md`, and
`verification_merge_details.md`.

Use the shared execution runtime's `parse_worker_runtime_invocation` to parse
`--model` and `--effort` before state creation, mutation, or role spawn, with
the same accepted values, defaults, duplicate/missing-value failures, and
resume consistency as `pexecplan`. Persist the effective aliases as
`worker_model` and `worker_effort` in current batch state. On resume, omitted
flags reuse the durable values and explicit conflicts fail before mutation or
spawn; missing legacy values resolve to `sol` and `medium` and are persisted by
the next current state write.

Persist current batch state with explicit `strict_judge`, `worker_model`, and
`worker_effort`. Propagate the strict-judge boolean into every child cohesive
assignment/summary and child `execution_run`; reject any missing or changed
current-format value. Invoke every child `pexecplan` with the parent's exact
`--model` and `--effort` values and require the child run to persist matching
worker settings. Each child is a distinct `pexecplan` owner with one resident
implementation worker, one resident judge, its own JSON worker, and isolated
mutable state. Never apply the worker settings to a batch orchestrator, child
or integrated judge, or integrated audit.

`--strict-judge` affects only a child's response to delta
`FULL_AUDIT_REQUIRED`: the child rotates to a fresh independent full-audit
judge. Without the flag, it reuses its resident judge. The worker remains
resident in either case.

Effective concurrency is the minimum of the user cap, configured limit,
independence-safe cap, and platform capacity, with live slot observation,
deterministic waves, honest timing, and no semantic substitution. Parked roles
do not poll and do not count as active work.

After every child is accepted, merge exact child commits in declared source
order. Any conflict or semantic reconciliation need invalidates independence.
Dispatch a fresh zero-history `integrated_full` judge and require its canonical
exact-candidate `PASS`/`ACCEPT`. The batch `--strict-judge` flag does not change,
replace, or precondition this separate integrated audit.
