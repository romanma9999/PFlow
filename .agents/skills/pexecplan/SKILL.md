---
name: pexecplan
description: Execute one cohesive plan through resident worker/judge repair cycles, exact Git candidates, and durable owner-scoped acceptance.
argument-hint: "<cohesive-plan-path> | resume <run.json> [--strict-judge] [--model <sol|terra>] [--effort <low|medium|high|xhigh|max|ultra>]"
---

# Cohesive Plan Execution

Apply `_pflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

Apply `../_pflow_shared/testing_design_principles.md` when testing or
verification execution is affected. Trust the already validated plan
projection, stage checks by cost and risk, and reuse mechanically bound
exact-candidate evidence without transferring semantic acceptance authority
away from the judge.

Use only when explicitly invoked on one cohesive plan. The plan orchestrator is
the sole team manager, message router, and semantic owner of `run.json`,
assignments, immutable results/verdicts, acceptance, and cleanup. It never
implements code, edits a candidate, or defines judge evidence.

Use the shared execution runtime's `parse_worker_runtime_invocation` to parse
`--model` and `--effort` before state creation, mutation, or role spawn.
Each flag is optional and may appear once; reject a missing value, duplicate,
or unsupported value. `--model` accepts the configured executor ID and the
legacy aliases `sol` and `terra`. `--effort` accepts `low`, `medium`, `high`,
`xhigh`, `max`, and `ultra`. Use resolved executor defaults for new runs. Persist
the selected aliases as `worker_model` and `worker_effort` in current cohesive
state.

On resume, omitted flags reuse the durable worker settings. An explicitly
supplied model or effort must equal the persisted value or the invocation fails
before state mutation or role spawn. A legacy run missing either field has the
effective defaults `worker_model=sol` and `worker_effort=medium`; the next
current state write persists both explicitly.

Load these contracts completely:

- `../_pflow_shared/execution_architecture_contract.md`;
- `../_pflow_shared/execution_evidence_contract.md`;
- `../_pflow_shared/agent_isolation_contract.md`;
- `../_pflow_shared/json_tooling_contract.md`;
- `../_pflow_shared/workflow_state_contract.md`;
- `../_pflow_shared/pain_store_contract.md`;
- `../_pflow_shared/testing_design_principles.md` when verification is active;
- `run_lifecycle_details.md` and `delegation_details.md`.

When the top-level assignment is a `pbench_role_dispatch`, also load
`../_pflow_shared/pbench_dispatch_contract.md`. Respect the assigned work
deadline and reserved finalization interval.

Before creating or resuming state, resolve the invoking/main workspace's
canonical absolute `PAIN_STORE_PATH` once and keep it only in transient
orchestrator context. On resume, capture the repository-relative paths already
present in `execution_run.material_events` as the invocation baseline; never
inspect the store. Then validate Python, start one owner-scoped resident
`peditjson` worker, verify ignored runtime roots, and create `impl/`. Persist
current `state_version=2`, explicit `strict_judge`, `worker_model`,
`worker_effort`, and `material_events` (`[]` when empty). Missing legacy
`strict_judge` means `false`; missing legacy worker settings use the defaults
above.

Create one zero-history `pflow_executor` and one zero-history `pflow_judge`,
then reuse/park those same logical roles throughout ordinary repairs. All
messages pass through the orchestrator. For every turn, materialize and hash
the authoritative assignment, stage its exact transport copy, and send only
the stable profile plus relative Workspace path, relative Assignment path, and
authoritative SHA-256.

The `pflow_executor` profile remains behaviorally stable but does not pin its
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

The initial judge performs `initial_full`. A rejected candidate returns to the
resident worker with the exact immutable verdict reference. A verified
merge-free linear-descendant repair returns to the resident judge for `delta`.
Delta evidence may accept a bounded repair, request another repair, require a
complete audit, or terminate.

Without `--strict-judge`, a required complete audit reuses the resident judge.
With `--strict-judge`, close it and create a fresh independent judge with no
prior verdict/findings/rationale. A failing fresh judge becomes resident. The
flag never creates a general strict mode.

Permit one durable-state reconstruction for a failed worker and one for a
failed judge. A repeated failure of the reconstructed logical role terminates
the run. Persist idempotent lifecycle transitions, separate retry/repair
counters, role/timing evidence, and terminal outcome before cleanup.

Accept only the current exact candidate through the immutable assignment plus
schema-valid `judge_result` containing `PASS`/`ACCEPT`, validated by
`scripts/validate_execution_evidence.py`.

Every accepted, failed, blocked, resumed, and batch-child summary includes the
exact current-invocation `Pain files created` section. Subtract the invocation
baseline, then render sorted unique repository-relative paths without scanning
the store. A pre-terminal canonical write failure blocks terminal publication.
Cleanup-only friction after durable exact acceptance preserves that verdict and
acceptance; retain incomplete cleanup evidence as appropriate and report the
operational failure separately.
