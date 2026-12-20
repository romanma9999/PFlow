---
canonical_path: .agents/skills/pcreatebatch/source_order_details.md
domain: pflow_batch_source_order
load_tier: workflow_on_demand
---

# Batch Source Order

`batch-source-order.yml` is the sole deterministic ordering input for discovery,
scheduling ties, and merge ties. It is not a dependency graph.

Required shape:

```yaml
created_at: <YYYY-MM-DDTHH:MM:SS.fffZ>
children:
  - plan_id: <slug>
    folder: <batch-relative child folder>
```

Require at least two unique child ids and folders. Every folder must stay inside
the batch folder. The order must match `batch-index.md`. Reject dependency,
priority, ready-after, consumes, or forced-sequential fields.

If the file is missing, malformed, escaping, duplicated, or mismatched, stop
composition. Do not infer order from timestamps or directory enumeration.
