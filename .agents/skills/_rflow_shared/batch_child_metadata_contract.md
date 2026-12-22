---
canonical_path: .agents/skills/_rflow_shared/batch_child_metadata_contract.md
domain: rflow_batch_child_metadata
load_tier: workflow_on_demand
---

# Batch Child Metadata Contract

Every plan admitted to an independent batch must contain this exact section and
one fenced YAML mapping:

````markdown
## Batch Child Metadata

```yaml
plan_kind: single
plan_id: <slug>
semantic_write_scopes: [<repo-relative scopes>]
artifact_outputs: [<repo-relative artifacts>]
mutable_resources: [<resource ids>]
verification_scope: <independently meaningful scope>
```
````

No other keys are allowed. The fields are descriptive inputs to structured
independence validation, not proof by themselves. When batched, all six fields
must exactly match `batch-index.md`; the plan id, ownership fields, and
verification scope must also exactly match `independence-assessment.yml`.

Do not include dependencies, consumes, forced-sequential metadata, or overlap
exceptions. Missing or uncertain ownership prevents batch composition.
