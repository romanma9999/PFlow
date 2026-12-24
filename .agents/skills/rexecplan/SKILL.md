---
name: rexecplan
description: Execute one cohesive plan through resident worker/judge repair cycles, exact Git candidates, and durable owner-scoped acceptance.
argument-hint: "[--assurance <level>] [--model <worker-alias>] [--effort <effort>] <plan> | resume <run.json>"
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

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

Use skill="rexecplan" with the worker parser. Read effective [--strict-judge]
as --assurance strict. Worker flags [--model <worker-alias>] and
[--effort <low|medium|high|xhigh|max|ultra>] apply only to implementation.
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
and resume steps. Use `state_version=3` and explicit `strict_judge`.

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

Follow the lifecycle for initial and delta audits, repair, reconstruction
and termination. Only `--strict-judge` rotates the resident judge to a fresh
independent judge on `FULL_AUDIT_REQUIRED`. A failing replacement becomes
resident. Persist terminal outcome before cleanup.

Accept only the current exact candidate through the immutable assignment plus
schema-valid `judge_result` containing `PASS`/`ACCEPT`, validated by
`scripts/validate_execution_evidence.py`.

Lead with changes, checks, acceptance status, blockers and next action.
Report useful operational warnings separately when present.
