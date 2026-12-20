---
canonical_path: .agents/skills/_pflow_shared/flowspec_contract.md
domain: flowspec
load_tier: workflow_on_demand
---

# FlowSpec Contract

FlowSpec turns OpenSpec source requirements into domain/chunk context for pflow.
Pflow invocations are prompt/skill routing, not shell commands.

Load `_pflow_shared/flowspec_role_prelude.md`,
`_pflow_shared/flowspec_bootstrap_context_contract.md`, and
`_pflow_shared/specexec_contract.md`.

## Ownership

- `pinitrepo` owns initial configuration and managed instruction sections.
- `pcreatespecs` owns initial chunk derivation.
- `pupdatespecs` owns incremental reconciliation and impact.
- `pcreateplan` owns one forced-single cohesive plan per chunk.
- `pplanspecs` owns validation and ordered wave staging.
- `pexecspecs` owns ordered wave execution.
- `pplan` owns plan content and plan-shape validation.
- `pcreatebatch` owns batch-index composition.
- `pexecbatch` owns independent-wave scheduling and integrated verification.

## Chunk plan state

Every planned chunk records one `plan_path`, hashes, context profile,
shape-validation evidence, owner status, lifecycle state, blockers, and
timestamps.

## Staging

Cross-chunk dependencies produce sequential SpecExec waves. Within a wave,
members must be mutually independent under
`_pflow_shared/independence_contract.md`. A multi-child wave contains:

- one copied cohesive plan per chunk;
- `batch-source-order.yml`;
- `independence-assessment.yml`; and
- plan-copy metadata.

Batch indexes are created only during execution through `pcreatebatch`.
Dependencies never appear on batch children.

## Validation Expectations

Validate:

- bootstrap/config/source hashes;
- requirement/scenario coverage;
- chunk ownership and dependency/exclusive-resource metadata;
- one cohesive plan path per planned chunk;
- plan shape;
- pairwise and whole-wave independence;
- wave dependency ordering;
- source-order and copy metadata;
- direct artifact presence/absence; and
- absence of local pflow CLI shims.

Git status alone is not artifact evidence.
