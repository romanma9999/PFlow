---
name: rexecbatch
description: Schedule a validated independent batch as resident-role cohesive child runs, integrate exact commits, and require a separate integrated audit.
argument-hint: "[--assurance <level>] [--model <worker-alias>] [--effort <effort>] [--max-concurrency <N>] <batch-index> | resume <run.json>"
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

# Independent Batch Execution

In managed mode apply `_rflow_shared/library_contract.md` within this role’s existing authority.

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.
Before dispatch, resume and acceptance, recheck applicable project rules
against the plan revision. Preserve required case IDs and evidence gates
through child assignments and audits. Stop affected work on drift.

Use only on a validated flat independent batch. The batch orchestrator owns
scheduling, compact child summaries, deterministic integration, the separate
integrated audit, terminal outcome, and cleanup. It never implements child work
or repairs cross-child defects.

Load `../_rflow_shared/workflow_state_contract.md`,
`../_rflow_shared/execution_architecture_contract.md`,
`../_rflow_shared/independence_contract.md`,
`../_rflow_shared/json_tooling_contract.md`, `scheduling_details.md`, and
`verification_merge_details.md`.

Use skill="rexecbatch" with the worker parser. Read effective [--strict-judge]
as --assurance strict. Worker flags [--model <worker-alias>] and
[--effort <low|medium|high|xhigh|max|ultra>] apply only to implementation.
Before mutation or dispatch call `parse_worker_runtime_invocation` with the
invocation and any resume state. It owns defaults, legacy compatibility and
flag validation. Reject explicit conflicts before resuming.

Use rstate resume-point and the version 3 publication protocol.
Persist current batch state with explicit `strict_judge`, `worker_model`, and
`worker_effort`. Propagate the strict-judge boolean into every child cohesive
assignment/summary and child `execution_run`; reject any missing or changed
current-format value. Invoke every child `rexecplan` with the parent's exact
`--model` and `--effort` values and require the child run to persist matching
worker settings. Each child is a distinct `rexecplan` owner with one resident
implementation worker, one resident judge, its own JSON worker, and isolated
mutable state. Never apply the worker settings to a batch orchestrator, child
or integrated judge, or integrated audit.

`--strict-judge` affects only a child's response to delta
`FULL_AUDIT_REQUIRED`: the child rotates to a fresh independent full-audit
judge. Without the flag, it reuses its resident judge. The worker remains
resident in either case.

Follow `scheduling_details.md` for user, proof, project and platform caps, live slots,
scheduling and timing. Report achieved concurrency, child outcomes,
integrated verdict, blockers and cleanup. Preserve required disclosures.

After every child is accepted, merge exact child commits in declared source
order. Any conflict or semantic reconciliation need invalidates independence.
Dispatch a fresh zero-history `integrated_full` judge and require its canonical
exact-candidate `PASS`/`ACCEPT`. The batch `--strict-judge` flag does not change,
replace, or precondition this separate integrated audit.
