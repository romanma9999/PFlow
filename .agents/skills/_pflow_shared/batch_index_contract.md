---
canonical_path: .agents/skills/_pflow_shared/batch_index_contract.md
domain: pflow_batch_index
load_tier: workflow_on_demand
---

# Batch Index Contract

`pcreatebatch` owns `batch-index.md` composition.
`_pflow_shared/independence_contract.md` owns semantic batch eligibility.
`_pflow_shared/batch_child_metadata_contract.md` owns the embedded child-plan
metadata shape.
`pexecbatch` owns execution.

A current batch references adjacent source-order evidence and a
validator-backed `independence-assessment.yml`, and contains at least two
cohesive `plan_kind: single` children.

The index records:

- batch id, title, and timestamp;
- independence-assessment path;
- safe maximum concurrency;
- ordered child id/title/plan path;
- child semantic write scopes, artifact outputs, mutable resources, and
  verification scope.

The index is a concurrent set. It must not contain implementation dependency
edges, consumes/produces coupling, forced-sequential reasons, stop policies, or
nested batches.

`batch-source-order.yml` is the only stable tie-breaker. It has no dependency
meaning.

Validate with:

```text
python .agents/skills/pexecbatch/scripts/validate_batch_shape.py <batch-index> --lint --max-concurrency 1
```
