# Pcreatebatch Fixture Smoke Checks

`pcreatebatch` is a composition workflow, not an execution engine.

## Source-order behavior

- It records each cohesive child `plan_id` in deterministic source order.
- Source order is only a scheduling and merge tie-breaker.
- Dependency fields, duplicate identities, and repository-escaping entries fail.

## Child detection

- Each prepared child folder contains exactly one cohesive plan accepted by
  `validate_plan_shape.py`.
- Ambiguous child detection fails before any output is written.
- Nested batch indexes fail.

## Independence evidence

- `independence-assessment.yml` must validate pairwise and whole-set evidence.
- Child ownership projections in the index must match the assessment exactly.
- Any unknown, incomplete, conflicting, or dependent evidence fails closed.

## Dry-run

A dry-run reports the selected children, source order, ownership, safe maximum
concurrency, blockers, and exact would-write paths without creating or modifying
batch artifacts.
