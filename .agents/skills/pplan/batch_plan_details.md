---
canonical_path: .agents/skills/pplan/batch_plan_details.md
domain: pflow_independent_batch_planning
load_tier: workflow_on_demand
---

# Independent Batch Planning

Load this file only after repository-backed independence evidence appears
plausible. The independence contract remains authoritative.

## Assessment

1. Identify at least two cohesive outcomes.
2. Inspect current files, interfaces, schemas, protocols, ownership, generated
   artifacts, mutable resources, tests, and integration behavior.
3. Build child-local acceptance and verification.
4. Prove every unordered pair.
5. Prove the whole set, including absence of a shared correctness invariant.
6. Save or preview `independence-assessment.yml`.
7. Run `independence_gate.py --require-batch`.

Any failure rejects the batch and returns to the already retained
context-selected base route. Never improve an uncertain assessment by
assertion.

## Saved shape

Use:

```text
prompts/<group>/batch-<topic>/
  batch-index.md
  batch-source-order.yml
  independence-assessment.yml
  plans/
    01-<child>/plan-<child>.md
    02-<child>/plan-<child>.md
```

`batch-source-order.yml` has an ordered `children` list
containing `plan_id` and `folder`. It has no dependency field.

After saving child plans, delegate batch-index composition to `pcreatebatch`.
Validate the resulting index using the assessment's safe maximum.

## Dry run

Report:

- selected mode;
- direct repository evidence;
- proposed child ids and ownership;
- pairwise and whole-set proof status;
- proposed artifact paths;
- safe maximum concurrency; and
- the retained base route and batch-rejection reason if the gate does not pass.

Write no files and invoke no execution role.
