---
name: rcreatebatch
description: Compose and validate one flat concurrent batch from prepared cohesive child plans and structured independence evidence.
argument-hint: "[--dry-run|--no-dry-run] <batch-folder>"
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

# rcreatebatch

When configured, apply the relevant sections of `_rflow_shared/portable.md`.

`rcreatebatch` uniquely owns batch composition. Its inputs are prepared cohesive
child-plan folders, `batch-source-order.yml`, and
`independence-assessment.yml`; its output is a validated `batch-index.md`. It
writes composition artifacts only and must not decompose tasks, execute
children, infer dependencies, or weaken independence evidence.

Load `_rflow_shared/independence_contract.md`,
`_rflow_shared/batch_index_contract.md`,
`_rflow_shared/batch_child_metadata_contract.md`, `composition_details.md`,
and `source_order_details.md`.

## Procedure

1. Resolve the batch folder inside the repository.
2. Require at least two readable child folders in source order.
3. Resolve exactly one cohesive single plan per child folder and validate it
   with `rplan/scripts/validate_plan_shape.py`.
4. Reject nested batches, dependency fields, duplicate plan ids, and ambiguous
   plan selection.
5. Validate `independence-assessment.yml` with
   `rplan/scripts/independence_gate.py --require-batch`.
6. Require child ownership metadata to match the assessment exactly.
7. Write or preview `batch-index.md` with `plan_kind: single`, the assessment
   reference, and the declared safe maximum concurrency.
8. Run:

```text
python -B .agents/skills/rexecbatch/scripts/validate_batch_shape.py <batch-index> --lint
```

`--dry-run` performs every read and validation but writes nothing. Use
`- --lint` and the batch index contract's stdin format for the proposed index.
Use `-B` for all Python preview commands. Report the returned
`recommended_max_concurrency` separately from the proof maximum.

Preserve rplan's integrated Task Prompt and Criteria Ledger in the index body.
Never derive weaker integrated criteria from child-local checks.

Success reports the batch index, source order, independence assessment, child
count, safe maximum, and the executable command:

```text
Execution command: rexecbatch --max-concurrency <recommended_max_concurrency> <batch-index>
```

When delegated by `rplan`, also echo the complete validated routing
recommendation from its assessment without reconstructing any field. A
standalone composition is not a route-selection decision and must not invent
context risk, complexity, model, effort, or assurance recommendation metadata.
