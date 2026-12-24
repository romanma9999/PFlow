---
canonical_path: .agents/skills/_rflow_shared/workflow_state_contract.md
domain: rflow_workflow_state
load_tier: workflow_on_demand
---

# Workflow State Contract

The orchestrator is the sole semantic state writer. A cohesive owner stores one
authoritative `execution_run`; a batch owner stores one `batch_run`.
`reditjson` performs owner-scoped complete-document mechanics and `rstate`
validates/projects state read-only.

Current cohesive writes use `state_version=3` and explicitly persist:

- effective `strict_judge`;
- resolved worker model or legacy alias, execution_settings(CONFIG) and reasoning effort (`low`, `medium`,
  `high`, `xhigh`, `max`, or `ultra`);
- resident worker and judge logical/instance identities and active, parked,
  closed, reconstructed, or replaced lifecycle evidence;
- one permitted reconstruction count and strict judge rotation count;
- previous/current candidate commits and exact candidate identity;
- canonical verdict result reference/digest, audit type/decision/reason, and
  active finding/criterion IDs;
- separate semantic-repair and infrastructure-retry accounting;
- content-stable transition events and active-dispatch bindings;
- dispatch, routing, parked, waiting, repair, delta/full audit,
  artifact-publication, and validation timing; and
- deadline and final acceptance/termination reason.

## Publication and recovery

New owners use `execution_runtime.freeze_source(plan_path, root, artifact_obligations)`
for `source`, plus `execution_settings(CONFIG)` for `settings`. Use the batch
index for the integrated source. The authorized planning input owns the task
and checks. Use `rflow_runtime.tasks.plan_task` to resolve the Task Prompt and
copy its exact text and ledger projection to every role. Legacy prose inside
an explicit Task Prompt remains readable. Replan missing or ambiguous tasks
before dispatch. Never use a whole plan as a substitute. Keep the exact
ordered artifact obligations for judges. Managed wave sources also bind the
verified stage digest. Never send parent state or role history to an agent.

File SHA-256 covers exact bytes. Ledger, task, artifact and integration hashes
use sorted, compact UTF-8 JSON without a newline. Existing assignment and
transition IDs use the runtime's canonical JSON with a final LF. A transport
digest alone grants no authority. Keep source files unchanged until completion.

Use `rstate resume-point <run.json> --json` for the next action and source
digest. Submit a complete successor with that expected digest to the resident
JSON worker. Use `assignments/<dispatch_id>.json` and `results/<dispatch_id>.json`.
Append immutable references with byte digests. Change role membership and
charge a retry with its authorized dispatch. One active turn ends in one
history entry. Record confirmed failures with structured reasons. Preserve
unchanged counters and evidence through later turns.

Only a fresh publication response containing `authorized` permits the named
host operation. Check live capacity, deadline and checkout immediately before
acting. An active dispatch, child reservation or integration intent on restart
means reconcile. Inspect the exact result, host operation ID and Git before
continuing. Ingest an existing result. If success or nonexecution cannot be
established, block and preserve evidence. Never blindly resend. A matching
digest replay returns no authorization. No exactly-once host guarantee exists.

Unversioned and version 2 records are historical. Inspect with rstate. Start
a new execution from the reviewed plan for missing ownership or ledger bindings.
Never backfill authority. Execution policy or structural drift blocks continued execution.
Ignore changes to defaults and lesson preferences when resuming. Use frozen
worker, strict judge, retry, source and capacity fields from the run.
Historical path events remain readable. Omit optional operational records from
new role results. Optional warnings have no effect on acceptance.

Readers treat a missing legacy `strict_judge` as `false`, a missing legacy
`worker_model` as `sol`, and a missing legacy `worker_effort` as `medium`.
Current writes must not omit any of them. Worker runtime settings are immutable
for one cohesive run: resume omissions reuse them and explicit conflicts fail
before state mutation or role spawn. State replacement remains atomic and
expected-digest bound.
Duplicate replay of a recorded transition is a no-op; same-ID/different-content
replay is invalid.

Each resident instance is correlated to exactly one role-created,
role-reconstructed, or strict judge-replaced transition. Active dispatches and
role history cite their exact dispatch-publication transition. The current
verdict projection carries dispatch/judge-instance bindings and is validated
against its immutable artifact. Acceptance and terminal publication are
singletons; terminal publication is last. Current running writes may not be
dated after the stored deadline.

When no dispatch is active in a running cohesive loop, resident roles are
parked rather than polled. A judging resume boundary retains the exact
candidate and audit/verdict state needed to reactivate or, under strict
required-full behavior, replace the judge deterministically.

Batch state explicitly persists `strict_judge`, `worker_model`, and
`worker_effort` in the parent. Every child summary persists the strict-judge
value, and each child run must match both that value and the parent's worker
runtime settings. Batch state otherwise retains compact child summaries and
the separate integrated-audit references.

`rstate summarize` and `rstate resume-point` bind projections to the exact
source path and SHA-256. Cohesive summaries expose the effective worker runtime
settings, including legacy defaults. They never write state, infer a semantic
verdict, or continue execution.
