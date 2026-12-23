---
name: rexecplan
description: Execute one cohesive plan through resident worker/judge repair cycles, exact Git candidates, and durable owner-scoped acceptance.
argument-hint: "<cohesive-plan-path> | resume <run.json> [--strict-judge] [--model <worker-alias>] [--effort <low|medium|high|xhigh|max|ultra>]"
---

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

# Cohesive Plan Execution

In managed mode apply `_rflow_shared/library_contract.md` within this role’s existing authority.

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.
Before dispatch, resume and acceptance, recheck applicable project rules
against the plan revision. Preserve required case IDs and evidence gates
through child assignments and audits. Stop affected work on drift.

Apply `../_rflow_shared/testing_design_principles.md` when testing or
verification execution is affected. Trust the already validated plan
projection, stage checks by cost and risk, and reuse mechanically bound
exact-candidate evidence without transferring semantic acceptance authority
away from the judge.

Use only when explicitly invoked on one cohesive plan. The plan orchestrator is
the sole team manager, message router, and semantic owner of `run.json`,
assignments, immutable results/verdicts, acceptance, and cleanup. It never
implements code, edits a candidate, or defines judge evidence.

Before mutation or dispatch call `parse_worker_runtime_invocation` with the
new invocation and any resume state. It owns flag validation, configured
defaults and legacy values. Persist `worker_model` and `worker_effort`.
Omitted flags reuse durable settings. Reject conflicts before resuming.

Follow `run_lifecycle_details.md` and the shared contracts in `../_rflow_shared/`:

- At startup use `execution_architecture_contract.md`, `workflow_state_contract.md`
  and `json_tooling_contract.md`. Load `pain_store_contract.md` for enabled lessons.
- Before dispatch use `delegation_details.md` and `agent_isolation_contract.md`.
- Before checks or verdict handling use `execution_evidence_contract.md`.

When the top-level assignment is a `rbench_role_dispatch`, also load
`../_rflow_shared/rbench_dispatch_contract.md`. Respect the assigned work
deadline and reserved finalization interval.

Validate Python and ignored runtime roots. Follow the lifecycle's startup
and resume steps. Use `state_version=2`, explicit `strict_judge` (legacy
default `false`) and `material_events` (`[]` when empty). Omit pain-store
context and operations throughout if lessons are disabled.

Create one zero-history `rflow_executor` and one zero-history `rflow_judge`,
then reuse/park those same logical roles throughout ordinary repairs. All
messages pass through the orchestrator. For every turn, materialize and hash
the authoritative assignment, stage its exact transport copy, and send only
the stable profile plus relative Workspace path, relative Assignment path, and
authoritative SHA-256.

The `rflow_executor` profile remains behaviorally stable but does not pin its
model or effort. On initial worker creation and the one permitted worker
reconstruction, use `fork_turns=none`, map durable `worker_model` to the runtime
model, and pass durable `worker_effort` as `reasoning_effort`. Ordinary
reactivation continues the same resident worker without changing runtime
settings. Never apply either worker setting to any judge creation,
reactivation, replacement, reconstruction, or terminal verification.

Append the same `PAIN_STORE_PATH` only to every worker's out-of-band carrier:
initial spawn, ordinary reactivation, repair, and one reconstruction. Omit it
entirely from every judge dispatch, including delta, required-full, strict
replacement, reconstruction, and terminal verification. Validate each
worker-result `material_events` array and mirror new events idempotently into
`execution_run.material_events`. The orchestrator may record only qualifying
orchestration friction it directly observes. Pain observations never alter
candidate, repair, retry, audit, routing, verification, or acceptance behavior.

Follow the lifecycle for initial and delta audits, repair, reconstruction
and termination. Only `--strict-judge` rotates the resident judge to a fresh
independent judge on `FULL_AUDIT_REQUIRED`. A failing replacement becomes
resident. Persist terminal outcome before cleanup.

Accept only the current exact candidate through the immutable assignment plus
schema-valid `judge_result` containing `PASS`/`ACCEPT`, validated by
`scripts/validate_execution_evidence.py`.

Lead with changes, checks, acceptance status, blockers and next action.
Every accepted, failed, blocked, resumed, and batch-child summary includes the
exact current-invocation `Pain files created` section. Subtract the invocation
baseline, then render sorted unique repository-relative paths without scanning
the store. A pre-terminal canonical write failure blocks terminal publication.
Cleanup-only friction after durable exact acceptance preserves that verdict and
acceptance; retain incomplete cleanup evidence as appropriate and report the
operational failure separately.
