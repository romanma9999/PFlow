---
canonical_path: .agents/skills/_pflow_shared/direct_route_contract.md
domain: pflow_direct_routing
load_tier: workflow_on_demand
---

# Context-Continuity Routing Contract

This file is the single semantic owner for automatic `direct` versus `single`
routing. The retained filename is part of the current pflow loading surface;
the current-format assessment is context-first and has no legacy direct-route
booleans.

Mandatory safety and authorization policy runs before pflow route selection.
It may refuse execution or require safeguards, but after execution is permitted
its attributes are not routing fields and do not select `pexecplan`.

## Context-selected base route

`pplan` assesses context-continuity risk from direct repository evidence. The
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

Context-continuity risk is the only automatic direct-versus-single criterion.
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
recommendation. Normal output, `--dry-run`, `--exec`, and pbench planning
handbacks project that same recommendation; `--exec` follows it without
reconstructing the route.

The normal direct recommendation remains plain `pexec`, which writes direct
development evidence after its bounded fresh review/fix cycle and does not
launch a judge. `pexec --verify` is an explicit user-selected assurance option
that appends one exact terminal `pverify` verdict but still creates no durable
acceptance. `pexecplan` executes one cohesive implementation unit through the
resident worker/judge workflow and owns durable acceptance. Formal acceptance
needs do not change the automatic route. When a low-risk assessment selects
`direct` while formal acceptance was requested, retain plain `pexec` and advise
that the user may select `pexec --verify` for a terminal immutable verdict or
`pexecplan`/`--single` for the durable workflow.

For a direct route, `pplan` writes no implementation plan. It writes one
current-format `direct_execution_handoff` JSON document validated against
`schemas/direct_execution_handoff.schema.json`. The handoff binds the exact
finalized prompt bytes, repository base commit and tree, semantic scope,
artifact obligations, criterion/check projection, routing assessment, and its
own canonical digest. The assessment path and digest let the handoff validator
rerun the router and require `direct` without duplicating recommendation fields.
The criterion projection preserves the finalized criterion IDs and conditions
unchanged; `pplan` adds only the concrete check design and repository bindings.
