---
canonical_path: .agents/skills/_rflow_shared/batch_index_contract.md
domain: rflow_batch_index
load_tier: workflow_on_demand
---

# Batch Index Contract

`rcreatebatch` owns `batch-index.md` composition.
`_rflow_shared/independence_contract.md` owns semantic batch eligibility.
`_rflow_shared/batch_child_metadata_contract.md` owns the embedded child-plan
metadata shape.
`rexecbatch` owns execution.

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
python -B .agents/skills/rexecbatch/scripts/validate_batch_shape.py <batch-index> --lint
```

For execution rplan supplies the original Task Prompt and Criteria Ledger as
level-two Markdown sections after the front matter. rcreatebatch preserves
both verbatim. Each child ledger retains original IDs and conditions or cites
derived origins as `[criterion:ID]` in source. Include its criterion and check
IDs in assessment acceptance_refs and verification_refs. Keep the original
integrated obligations even for criteria spanning multiple children. Older
indexes can still be linted. Supply missing planning evidence before execution.

In preview use `- --lint` with JSON on stdin. Supply `index` (proposed
Markdown), optionally `proof` (independence assessment object) and `plans`
(all child paths mapped to Markdown). Omitted inputs come from the repository.
Use the returned `recommended_max_concurrency` for the command. Report the
independence maximum separately. The scheduler caps dispatch at live capacity
and waits at zero slots.
