---
canonical_path: .agents/skills/_pflow_shared/phase_gate_contract.md
domain: pflow_phase_gates
load_tier: workflow_on_demand
---

# Phase Gate Contract

Role-local `phase_gates.json` manifests define entry, during, and exit checks.
Each check has a unique id, source, concrete check, evidence refs, and explicit
failure behavior. Placeholder wording is invalid.

At role entry, load this contract, but do not load the complete role-local
manifest into model context. Before each boundary, run the side-effect-free
selector with one explicit manifest and the exact active `phase` and
`lifecycle`:

```text
python .agents/skills/_pflow_shared/scripts/validate_phase_gates.py --select --phase <phase> --lifecycle <entry|during|exit> <role-local-phase_gates.json>
```

The selector validates the complete manifest from disk before emitting a
deterministic JSON projection. The projection contains the manifest path and
exact SHA-256, skill, selector values, counts, and only the matching complete
gate/check objects. A missing selector value, multiple or implicit manifests,
an invalid manifest, or an empty match fails closed. Normal validation without
`--select` retains its existing all-manifest behavior.

A projection is valid only for its exact manifest SHA-256 and selected
boundary. Manifest drift or a phase/lifecycle change requires a fresh selector
run before any gate is evaluated or reused.

The selector does not evaluate `applies_when`; evaluate that condition against
the current runtime boundary after selection. Load only sources/evidence
referenced by selected gates whose condition applies, run every applicable
check, and apply `on_fail` before proceeding. Do not preload the full manifest,
unselected gates, or inactive-phase sources.

Record each evaluated gate/check id, outcome, evidence refs, and boundary
identity in the owning orchestrator state or role result. Reuse same-boundary
successful evidence when still current; never reuse evidence across candidate,
tree, role, generation, attempt, or mode changes.

When the owning schema exposes only `evidence_refs`, record the compact marker
`phase-gate:<gate-id>:<check-id>:<PASS|FAIL|BLOCKED>:<boundary-id>` alongside
the direct evidence refs. Planning and read-only roles may emit the same fields
in their structured user-facing evidence.

For planning, direct-route/handoff, independence, and plan-shape validation are
blocking at their owners. Execution no longer consumes phase manifests; its run
schema, immutable resident-role assignments, exact Git identity,
candidate-attempt limit, and authoritative judge PASS are the blocking
boundaries. For batches, child terminal evidence,
deterministic merge, integrated complete audit, and interaction invalidation
are blocking.

Gate outcomes are recorded by the owning orchestrator or role result. A worker
does not write another role's or central state. `pverify` audits semantic gate
coverage but does not mutate workflow state.
