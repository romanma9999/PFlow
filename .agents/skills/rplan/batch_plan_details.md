---
canonical_path: .agents/skills/rplan/batch_plan_details.md
domain: rflow_independent_batch_planning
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
7. Run `independence_gate.py <proof-path> --require-batch` (use `-` for stdin in preview).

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

After saving child plans, delegate batch-index composition to `rcreatebatch`.
Validate the resulting index using the configured recommendation.

## Dry run

For a proposed proof, feed both router commands a JSON object with
`assessment` (draft for derive, then derived assessment for validation)
and `proof` (the proposed independence assessment object). Retain the
intended repository-relative proof path in the assessment. Use
`python -B .agents/skills/rplan/scripts/routing_validator.py - --mode dry-run`
with `--derive <index-path>`, then `--json`. Only existing repository
evidence counts. Preview composition using the same proof, proposed child
Markdown and index under the batch index contract. Saved validation and
execution always read the actual files.

Report:

- selected mode;
- direct repository evidence;
- proposed child ids and ownership;
- pairwise and whole-set proof status;
- proposed artifact paths;
- safe maximum concurrency; and
- the retained base route and batch-rejection reason if the gate does not pass.

Write no files and invoke no execution role.
