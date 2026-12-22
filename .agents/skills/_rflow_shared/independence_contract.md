---
canonical_path: .agents/skills/_rflow_shared/independence_contract.md
domain: rflow_independence
load_tier: workflow_on_demand
---

# Independence Contract

This file is the single semantic owner for deciding whether implementation work
may be decomposed into a concurrent rflow batch.

## Decision boundary

`rplan` is the sole decomposition owner. It emits either one cohesive `single`
plan or one `independent_batch` containing at least two cohesive single plans.
Complexity, file count, context size, compaction risk, context-continuity risk,
model capability, and reasoning effort never establish independence. They may
select or support the separately retained direct-versus-single base route, but
batch selection remains exclusively repository-backed.

Select `independent_batch` only after inspecting direct repository evidence and
proving every condition below for every child, every child pair, and the whole
set:

- execution order does not affect meaning;
- interfaces needed by each child already exist and are stable;
- no child consumes another child's code, decisions, discoveries, or
  intermediate state;
- no unresolved shared schema, protocol, migration, algorithmic, lifecycle, or
  other correctness invariant crosses child boundaries;
- each child has independently meaningful acceptance criteria and verification;
- one child can fail without invalidating or partially committing another;
- semantic write scopes, artifact outputs, and mutable resources are disjoint;
- integration is deterministic and requires no semantic reconciliation; and
- concurrent execution has a material benefit.

False, unknown, optimistic, incomplete, or difficult-to-prove evidence rejects
the batch and returns to rplan's already retained context-selected base route.
Shared mechanical writes are not an exception. Sequential dependencies stay
inside one cohesive plan.

Compare repository-relative ownership by complete path components. Normalize
backslashes, redundant separators and dot components. Reject traversal,
absolute paths, empty scopes and symlink aliases even for future outputs.

## Structured evidence

The authoritative saved evidence is
`independence-assessment.yml`, validated against
`schemas/independence_assessment.schema.json` and the semantic checks in
`rplan/scripts/independence_gate.py`.

The assessment must:

- identify every child exactly once;
- include direct repository evidence references;
- include every unordered child pair exactly once;
- prove every pair-level condition, including shared-invariant absence,
  meaningful acceptance, failure isolation, and material parallel benefit;
- prove pairwise and cross-field semantic ownership without overlaps;
- prove every whole-set condition;
- match child ownership and verification metadata in each child plan and
  `batch-index.md`; and
- declare a safe maximum concurrency of at least two and no greater than the
  child count.

Source order is a deterministic scheduling and merge tie-breaker only. It is not
a dependency declaration.

## Runtime invalidation

`rexecbatch` may reduce concurrency but never weaken this gate. A fresh
integrated-candidate audit that finds a cross-child interaction emits
`INDEPENDENCE_INVALIDATED`. The batch stops without an improvised repair and
must return to rplan for fresh context-first route selection.
