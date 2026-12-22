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

Current cohesive writes use `state_version=2` and explicitly persist:

- effective `strict_judge`;
- resolved worker model or legacy alias, optional settings projection for configured runs and reasoning effort (`low`, `medium`,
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

Current `state_version=2` cohesive writes also require `material_events`, using
`[]` when no pain file was created. It contains only canonical path-only
`pain_file_created` facts. Validated worker events may be mirrored there
idempotently. Pain facts never enter `lifecycle.events`, `artifact_refs`,
criteria/check evidence, judge inputs/verdicts, or acceptance evidence, and the
absolute `PAIN_STORE_PATH` is never durable state.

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
