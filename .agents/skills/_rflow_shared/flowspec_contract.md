---
canonical_path: .agents/skills/_rflow_shared/flowspec_contract.md
domain: flowspec
load_tier: workflow_on_demand
---

# FlowSpec Contract

FlowSpec turns Spec Kit features into indexed execution context for rflow.
Rflow invocations are prompt/skill routing, not shell commands.

Load `_rflow_shared/flowspec_role_prelude.md`,
`_rflow_shared/flowspec_bootstrap_context_contract.md`, and
`_rflow_shared/specexec_contract.md`.

## Ownership

- `rinitrepo` owns initial configuration and managed instruction sections.
- The shared helper owns derived index creation, impact analysis and refresh.
- `rplanspecs` coordinates chunk planning, validation, semantic consistency analysis and ordered wave staging.
  Delegate execution only for explicit `--exec` after successful staging.
- `rexecspecs` owns ordered wave execution.
- `rplan` owns plan content and plan-shape validation.
- `rcreatebatch` owns batch-index composition.
- `rexecbatch` owns independent-wave scheduling and integrated verification.

## Index synchronization

For managed features only, follow the bootstrap contract and
`_rflow_shared/library_contract.md`. Resolve the selected directory directly
under the configured specs root. Use its basename as FEATURE. Inspect spec.md,
governance, design inputs and task IDs as data. Use the configured interpreter
from the project root for this internal preview.

```sh
python -B .agents/skills/_rflow_shared/scripts/speckit.py sync FEATURE
```

- A current index needs no write. For a missing index default to one cohesive
  chunk. For a stale index review changed paths, added, changed and removed IDs,
  chunk ownership, contracts, constitution, affected plans, stages and transitive
  consumers. Reconcile prerequisites before consumers. Leave unrelated features alone.
- Preserve the last good index on missing or renamed sources until the owner
  resolves succession or retirement. Stop on conflicts or unclear ownership.
  Review changes to chunks.yml before writing and repeat the preview after edits.
  Never silently transfer coverage or drop obligations.
- On `--dry-run` or read-only requests report proposed changes and stop before
  writes. Otherwise, only after review, within the caller's authorization and
  without blockers, repeat the helper with `--apply DIGEST` using the preview's
  `sync_sha256`. On drift preview again. Check `status FEATURE` for current
  hashes and coverage. Report unplanned and needs_review chunks. Preserve
  existing plans, staged copies and evidence. Never restamp a stale plan.
- Synchronization cannot edit authoritative sources, plan, stage or execute.
  Status, verify and resume are read-only. Staging uses its own preview and
  authorized --apply. Never treat structural validation as approval to run.

## Internal chunk planning

For each unplanned or eligible needs_review chunk, load the bootstrap
context and `plan_path_contract.md`. Check owned IDs, sources, dependencies,
design, constitution and verification hooks. Resolve material conflicts with
the owner first. Reuse current valid plans unchanged. Preserve reviewed
decisions and historical evidence during replanning.

Use `rcreate`, `rfinalize`, then `rplan --single` for one cohesive plan per
chunk. Carry the approved feature, chunk, source digest and ownership through
the handoff. Supply reviewed Batch Child Metadata for intended parallel waves
with plan_id equal to the chunk ID. Never split the assigned chunk.
Do not execute implementation work. Check the saved plan with
`validate_plan_shape.py --check-lifecycle-proof` and recheck status for planned
coverage before staging. No execution artifacts belong to this step.

## Chunk plan state

Each chunk has one prompts/flowspecs/<feature>/plan-<chunk>.md owned by
rplan. Include a level-two Library Trace heading (legacy Spec Kit Trace allowed)
followed by exactly one
bullet `- spec_sha256: DIGEST` using the current index digest. In each
Criteria Ledger criterion's source string cite the corresponding item IDs
as `[spec:FR-001]`, `[spec:US1.S1]`, `[spec:T001]` and so on. Cover every
owned ID and no foreign IDs. Preserve original acceptance criteria and
link each to checks. The digest binds all feature inputs and the mapping.
Status computes coverage from the current plans and ledger without a second
registry. A changed input invalidates every plan for that feature. Preserve
old plan bytes in existing stages and never restamp without revalidation.

## Staging

Cross-chunk dependencies produce sequential SpecExec waves. Within a wave,
members must be mutually independent under
`_rflow_shared/independence_contract.md`. A multi-child wave contains:

- one copied cohesive plan per chunk;
- `batch-source-order.yml`;
- `independence-assessment.yml`; and
- plan-copy metadata.

Batch indexes are created only during execution through `rcreatebatch`.
Dependencies never appear on batch children.

## Validation Expectations

Validate:

- bootstrap/config/source hashes;
- requirement/scenario coverage;
- chunk ownership and dependency/exclusive-resource metadata;
- one cohesive plan path per planned chunk;
- plan shape and current semantic review of all selected plans;
- pairwise and whole-wave independence;
- wave dependency ordering;
- source-order and copy metadata;
- direct artifact presence/absence; and
- absence of local rflow CLI shims.

Git status alone is not artifact evidence.
