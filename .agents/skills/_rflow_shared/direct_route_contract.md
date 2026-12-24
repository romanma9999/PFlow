---
canonical_path: .agents/skills/_rflow_shared/direct_route_contract.md
domain: rflow_direct_routing
load_tier: workflow_on_demand
---

# Context-Continuity Routing Contract

This file is the single semantic owner for automatic `direct` versus `single`
routing. The retained filename is part of the current rflow loading surface;
the current-format assessment is context-first and has no legacy direct-route
booleans.

Mandatory safety and authorization policy runs before rflow route selection.
It may refuse execution or require safeguards, but after execution is permitted
its attributes are not routing fields and do not select `rexecplan`.

## Context-selected base route

`rplan` assesses context-continuity risk from direct repository evidence. The
structured assessment records:

- `risk`: `low`, `moderate`, or `high`;
- `confidence`: `low`, `medium`, or `high`;
- a concise rationale;
- the repository and specification surface relevant to execution;
- expected exploration and implementation breadth;
- expected verification and debugging load;
- likelihood of compaction or material context loss; and
- repository evidence references.

The qualitative assessment measures whether context degradation is likely to
reduce execution quality or continuity. A nominal context limit is not an
implementation capability boundary.

Compute and retain `base_route` before batch proof:

- supported `low` risk with `medium` or `high` confidence selects `direct`;
- `moderate` or `high` risk selects `single`; and
- `low`-confidence evidence is conservatively uncertain and selects `single`.

Malformed, incomplete, missing, or contradictory assessment documents fail
validation. They do not silently become a semantic decision for `single`.
`--single` is retained as `explicit_override: single`, selects exactly one
cohesive plan, and prohibits batch decomposition.

Context-continuity risk alone determines the automatic base route.
File count, complexity, cross-component invariants, external or destructive
state, verification breadth, and acceptance needs are not independent vetoes.
They may support the risk assessment only when they increase the working set,
exploration, verification load, debugging duration, or likelihood or
consequence of losing material working context.

## Orthogonal batch composition

When `--single` is absent, screen batch plausibility after retaining the base
route. Load the full independence bundle only while the cheap screen is fully
supported. A complete repository-backed independence proof may replace either
base route with `independent_batch`. Context size, compaction, complexity,
model capability, and reasoning effort never prove independence.

If plausibility or complete proof is false, uncertain, absent, or invalid,
return to the retained context-selected base route. In particular, failed
batch proof does not force `single` when the base route is `direct`.

## Recommendation and assurance

The validated assessment retains `selected_route` and the complete execution
recommendation. Normal output, `--dry-run`, `--exec`, and rbench planning
handbacks project that same recommendation; `--exec` follows it without
reconstructing the route.

Keep the context-selected base route unchanged. After checking batch
independence, apply the required assurance to the final recommendation.
Clarify an ambiguous request for review before selecting a command.

- Set `formal_acceptance_requested` for durable acceptance with repair.
  Keep a proven independent batch. Otherwise select `single` and recommend
  `rexecplan`, even with a direct base. Both provide `judge-backed acceptance`.
- Set the optional `terminal_verification_requested` for an independent final
  verdict. This or project-required independent review requires
  `rexec --verify` and `terminal verification` on a direct route. Preserve
  the exact terminal verdict. It grants no durable acceptance. A selected
  cohesive or batch workflow already includes independent review.
- Other direct tasks use `rexec` with `direct development evidence`.
  Leave `acceptance_advisory` null. Replan old advisory-only recommendations
  before execution. Never weaken a requirement to fit the host.

For a batch, recommend the minimum of the proof maximum, configured concurrency
and any lower requested limit. Report observed dispatch capacity separately. Use the batch index alongside
the saved proof. Recheck capacity and independent context availability before
execution under `portable.md`. If a required capability is missing, stop and
identify it before starting work.

For a direct route, `rplan` writes no implementation plan. It writes one
current-format `direct_execution_handoff` JSON document validated against
`schemas/direct_execution_handoff.schema.json`. The handoff binds the exact
finalized prompt bytes, repository base commit and tree, semantic scope,
artifact obligations, criterion/check projection, routing assessment, and its
own canonical digest. The assessment path and digest let the handoff validator
rerun the router and require `direct` without duplicating recommendation fields.
The criterion projection preserves the finalized criterion IDs and conditions
unchanged; `rplan` adds only the concrete check design and repository bindings.
