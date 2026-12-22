---
canonical_path: .agents/skills/rcreatebatch/composition_details.md
domain: rflow_batch_composition
load_tier: workflow_on_demand
---

# Batch Composition Details

## Child discovery

Walk only the listed source-order child folders. Ignore `runs/`, generated
reports, hidden scratch, and unrelated nested directories. Each child folder
must resolve to exactly one Markdown plan with executable checkboxes.

Reject:

- zero or multiple candidate plans;
- a `batch-index.md` child;
- non-`single` plan metadata;
- duplicate plan ids;
- dependencies or consumed intermediate outputs;
- missing ownership or verification metadata; and
- a child folder outside the batch folder.

Validate each plan with `rplan/scripts/validate_plan_shape.py`.

## Assessment correlation

Require a schema-valid `independence-assessment.yml`. Its child ids must equal
the discovered child set. For every child, semantic write scopes, artifact
outputs, mutable resources, and verification scope must match the plan metadata
and index exactly. All unordered pairs must be present and the whole-set proof
must pass.

## Index materialization

Write one `batch-index.md` with YAML front matter:

```yaml
batch_id: <slug>
title: <title>
created_at: <YYYY-MM-DDTHH:MM:SS.fffZ>
independence_assessment_path: <repo-relative path>
batch_safe_max_concurrency: <integer at least 2>
children:
  - plan_id: <slug>
    title: <title>
    plan_kind: single
    plan_path: <repo-relative path>
    semantic_write_scopes: [<scopes>]
    artifact_outputs: [<artifacts>]
    mutable_resources: [<resources>]
    verification_scope: <scope>
```

Source order determines list order only. The index has no scheduler graph,
stop-policy, forced-sequential, consumes, or dependency fields.
