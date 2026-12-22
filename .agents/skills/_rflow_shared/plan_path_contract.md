---
canonical_path: .agents/skills/_rflow_shared/plan_path_contract.md
domain: rflow_plan_paths
load_tier: workflow_on_demand
---

# Plan Path Contract

All planning artifacts stay under the resolved repository-local paths.prompts. The examples use the default `prompts/`.

## Cohesive plan

```text
prompts/<group>/plan-<topic>.md
```

When `plan_group` is empty, omit `<group>/`. `plan_prefix` changes only the
stable filename slug.

## Independent batch

```text
prompts/<group>/batch-<topic>/
  batch-index.md
  batch-source-order.yml
  independence-assessment.yml
  plans/
    01-<child>/plan-<child>.md
    02-<child>/plan-<child>.md
```

Every path must be repository-relative, traversal-free, deterministic, and
within its owning folder. No alternate multi-part/index/part shape exists.

Saved artifact reporting includes exact paths, created timestamp, selected mode,
and validator result. Do not claim an unsaved or invalid artifact.
