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
- `rcreatespecs` owns initial chunk derivation.
- `rupdatespecs` owns incremental reconciliation and impact.
- `rcreateplan` owns one forced-single cohesive plan per chunk.
- `rplanspecs` owns validation and ordered wave staging.
- `rexecspecs` owns ordered wave execution.
- `rplan` owns plan content and plan-shape validation.
- `rcreatebatch` owns batch-index composition.
- `rexecbatch` owns independent-wave scheduling and integrated verification.

## Chunk plan state

Run the shared scripts/speckit.py helper from the project root with Python
and -B. It reads feature documents only. Commands create, update and stage
preview by default. Append --apply only under the owning role. Status,
verify and resume are read-only checks. Never treat structural validation
as a semantic review or authorization to run.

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
- plan shape;
- pairwise and whole-wave independence;
- wave dependency ordering;
- source-order and copy metadata;
- direct artifact presence/absence; and
- absence of local rflow CLI shims.

Git status alone is not artifact evidence.
