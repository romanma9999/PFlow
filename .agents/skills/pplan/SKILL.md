---
name: pplan
description: Consume a successful pfinalize task definition, then select direct execution, one cohesive plan, or a validator-backed independent batch from repository evidence without redefining the task.
argument-hint: "[optional notes] [--single] [--dry-run] [--exec] [--plan-group <subpath>] [--plan-prefix <slug>]"
---

# pplan

Apply `_pflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

`pplan` is the sole implementation-routing and decomposition owner. It always
runs after a successful `pfinalize` and takes that exact finalized
task-definition projection plus direct repository evidence. If no successful
`pfinalize` prompt is available, stop and request `pfinalize`; never create or
repair the task definition locally. Output exactly one direct-execution
handoff, one saved cohesive plan, or one flat independent batch. Write only
planning artifacts under `prompts/`; do not execute implementation work,
create dependent multi-plan chains, or use complexity as a direct route
selector or independence evidence.

Derived reminder from `_pflow_shared/task_definition_handoff_contract.md`:
reuse the finalized objective, scope boundaries, stable criterion IDs and
conditions, verification expectations, and task obligations unchanged. Add
only repository-backed routing, write scope, concrete verification mechanics,
execution structure, and plan-local metadata. If repository evidence exposes
a semantic conflict or missing acceptance condition, return it to
`pclarify`/`pfinalize` instead of silently revising the task.

For a Spec Kit handoff from pcreateplan, use the feature constitution,
relevant spec.md, plan.md and contracts as governing inputs. Preserve task
IDs and acceptance scenarios. Follow `_pflow_shared/flowspec_contract.md`
for the exact plan location, Spec Kit Trace and Criteria Ledger source tags.
For a planned parallel wave include Batch Child Metadata using the chunk
ID as plan_id. Respect the forced single route. Raise design conflicts to the specification
owner before writing the execution plan. Treat [P] only as a parallelism hint.

Apply mandatory safety and authorization policy before pflow route selection.
Refuse or preserve required safeguards when policy requires them, but do not
translate safety attributes into a `single` route after execution is permitted.

When verification design is affected, apply
`../_pflow_shared/testing_design_principles.md` as the metadesign compass.
`pplan` owns the one authoritative verification design and validates it at the
plan-creation boundary. Build that design from the finalized Verification
expectations without re-evaluating their task semantics; downstream execution
consumes the resulting projection without reconstructing verification policy.

When the top-level assignment is a `pbench_role_dispatch`, also load
`../_pflow_shared/pbench_dispatch_contract.md`. Reserve the controller-declared
finalization interval and atomically write the planning handback to the exact
assigned evidence path. Do not ask the dispatcher to construct or normalize
the evidence envelope. When the assignment phase is `planning`, treat test and
validation requirements in the finalized task as future execution obligations.
Preserve them in the handoff or plan, but do not execute them while selecting
the route or producing planning artifacts.

## Progressive loading

At entry load only:

- `_pflow_shared/prompt_definition_core.md`;
- `_pflow_shared/task_definition_handoff_contract.md`;
- `_pflow_shared/context_profile_contract.md`; and
- `_pflow_shared/phase_gate_contract.md`.

After classifying the finalized task, load
`../_pflow_shared/lean_code_defaults.md` only for a code task. Use it to avoid
unnecessary abstractions, validation layers, repeated operations, and
disproportionate tests in implementation and verification content. Carry only
task-relevant constraints into the selected handoff or plan. This guidance must
not affect routing, decomposition, independence, complexity, context-profile
selection, verification-design ownership, schemas, or acceptance authority.

Use the shared selector against `phase_gates.json` for each exact active phase
and lifecycle. Do not load the complete manifest into model context.

At entry, stamp a carried FlowSpec profile or default to `auto`, then follow
metadata-first loading and record only the `context_profile` selector in every
saved plan. Keep selection and trigger explanations in current planning gate
evidence rather than copying them into the plan. Before mode selection and
artifact handoff, run the matching local phase gates and record their outcomes
in planning evidence.

Parse flags before loading planning branches. Load
`_pflow_shared/direct_route_contract.md` and
`_pflow_shared/complexity_rating.md`, then construct the current-format
context-continuity routing assessment for every permitted invocation. Keep this
assessment distinct from the loading `context_profile`. Validate it with:

```text
python .agents/skills/pplan/scripts/routing_validator.py <routing-assessment.json>
```

First retain the context-selected `base_route`. `--single` records
`explicit_override: single`, selects one cohesive plan, and stops before
independence or batch contracts are loaded. Otherwise the same assessment may
screen batch plausibility using this derived loading trigger (semantic owner:
`_pflow_shared/independence_contract.md`):

- at least two apparently cohesive, independently meaningful outcomes exist;
- their apparent semantic write scopes, artifact outputs, and mutable resources
  are disjoint;
- no visible cross-child input, interface, schema, protocol, migration,
  lifecycle, algorithmic, or other correctness coupling exists; and
- concurrent execution appears materially beneficial.

This screen may only rule a batch out; it never proves independence or
authorizes decomposition. If any condition is absent or uncertain, return to
the retained base route without loading the independence bundle.

Only while every plausibility condition remains supported, record the
trigger-specific escalation in current gate evidence, then load
`_pflow_shared/independence_contract.md` and `batch_plan_details.md` and perform
the complete repository-backed proof. Load remaining material only at its first
active boundary:

| Active boundary                            | Additional contracts/details                                                                        |
| ------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| Direct handoff selected                    | `_pflow_shared/criteria_terms.md` and `scripts/validate_direct_handoff.py`                            |
| Standalone plan or batch-child generation  | `generation_details.md`, `_pflow_shared/criteria_terms.md`, and `_pflow_shared/plan_path_contract.md` |
| Independent batch selected after gate PASS | `_pflow_shared/batch_index_contract.md` and `_pflow_shared/batch_child_metadata_contract.md`         |

If the complete independence gate does not pass, return to the retained base
route; do not load the selected-batch row. Reuse already loaded active
material, but do not preload a later branch.

## Routing

Normal invocation automatically selects:

- context-selected base route `direct` for `low` risk supported with `medium`
  or `high` confidence;
- context-selected base route `single` for `moderate`, `high`, or
  conservatively uncertain context-continuity risk; or
- `independent_batch` only when `routing_validator.py` composes the canonical
  `independence_gate.py` and a complete repository-backed proof passes.

`--single` prohibits decomposition. `--dry-run` reports the selected context
profile, context-continuity assessment, retained base route, ephemeral
selection/escalation evidence, proposed mode, repository evidence, child
boundaries, recommendation, and validation result without writing. There is no
explicit batch-selection flag.

Context-continuity risk alone determines the automatic base route.
File count, task size, complexity, cross-component invariants, external or
destructive state, verification breadth, and semantic-acceptance needs are not
independent route vetoes. They may support the context-risk assessment only
when they increase the working set, exploration, verification load, debugging
duration, or likelihood or consequence of losing material context. Context
pressure never creates multiple plans or child workstreams. If plausibility or
complete batch proof fails, preserve the context-selected base route.

Apply the assurance rules in `_pflow_shared/direct_route_contract.md` next.
Preserve the base route. Durable acceptance needs a proven batch or a single
plan. Resolve unclear assurance requests before producing the recommendation.

Retain `selected_route` and the complete recommendation in the validated
assessment. Normal output, `--dry-run`, `--exec`, and pbench planning handbacks
must expose the same projection. `--exec` follows the retained command without
reconstructing or changing it.

## Direct output

Save a non-plan `direct_execution_handoff` JSON document containing the exact
finalized prompt path and SHA-256, repository base identity, semantic write
scope, required-present and required-absent artifacts, the canonical
criterion/check projection, routing-assessment digest, and canonical handoff
digest. Write `handoff_sha256` as 64 zeros, seal once, then validate it with:

```text
python .agents/skills/pplan/scripts/seal_direct_handoff.py <handoff-path>
python .agents/skills/pplan/scripts/validate_direct_handoff.py <handoff-path>
```

Copy every finalized criterion ID and condition unchanged into the direct
projection. Add only pplan-owned check IDs and concrete verification fields.

Finish with the complete validated recommendation projection:

```text
Implementation plans: 0
Recommended execution: pexec <handoff-path>
Recommended model: <resolved planner model>
Recommended reasoning effort: <configured planner effort or complexity default>
Task complexity: <medium | hard | extra hard>
Context-continuity risk: low
Assessment confidence: <low | medium | high>
Assurance level: direct development evidence
Reason: <concise repository-backed explanation>
Decomposition: none
```

For required terminal review, use `pexec --verify <handoff-path>` and
`terminal verification` in the projection above. Never represent direct
development evidence or a terminal verdict as durable acceptance.

## Single output

Save one self-sufficient plan with one lossless finalized task-definition
projection/reference, repository-only task context, executable checkbox steps,
concrete verification design, artifact obligations, the canonical criteria
ledger, and lifecycle proof obligations when triggered. Validate it and derive
assignment IDs with:

```text
python .agents/skills/pplan/scripts/validate_plan_shape.py <plan-path> --check-lifecycle-proof --emit-assignment-projection
```

Include the finalized task-definition projection exactly once, either verbatim
or through its lossless prompt path and SHA-256 reference. Reuse its stable
criterion IDs and conditions in the ledger; do not restate or paraphrase the
same objective, scope, criteria, assumptions, or expected evidence elsewhere
in the plan.

Finish with the complete validated recommendation projection:

```text
Implementation plans: 1
Recommended execution: pexecplan <plan-path>
Recommended model: <resolved planner model>
Recommended reasoning effort: <configured planner effort or complexity default>
Task complexity: <medium | hard | extra hard>
Context-continuity risk: <low | moderate | high>
Assessment confidence: <low | medium | high>
Assurance level: judge-backed acceptance
Reason: <concise repository-backed explanation>
Decomposition: none
```

When context pressure selected this route, state explicitly that the task
remains one cohesive implementation unit and no decomposition was selected.

## Independent-batch output

Inspect direct repository state before defining children. Create at least two
cohesive child plans with disjoint semantic write scopes, artifact outputs, and
mutable resources. Save:

```text
prompts/<group>/batch-<topic>/
  batch-index.md
  batch-source-order.yml
  independence-assessment.yml
  plans/
    01-<child>/plan-<child>.md
    02-<child>/plan-<child>.md
```

Each child must pass the single-plan validator. Delegate composition to
`pcreatebatch`, then require the batch validator to pass. Newly discovered
independent children are flattened into the same batch and the entire
assessment is regenerated.

Preserve the original finalized criteria for integrated acceptance. Any
child-local criterion must identify the original finalized criterion IDs from
which it is projected.

Finish with the complete validated recommendation projection:

```text
Implementation plans: <child-count>
Recommended execution: pexecbatch --max-concurrency <effective-cap> <batch-index>
Recommended model: <resolved planner model>
Recommended reasoning effort: <configured planner effort or complexity default>
Task complexity: <medium | hard | extra hard>
Context-continuity risk: <low | moderate | high>
Assessment confidence: <low | medium | high>
Assurance level: judge-backed acceptance
Reason: <concise repository-backed explanation>
Decomposition: independent_batch
```

`--exec` follows the exact retained recommendation: `pexec` or `pexec --verify` for direct output,
`pexecplan` for single output, or `pexecbatch` for independent-batch output. Do
not reconstruct the route from task semantics.

## Prohibited

- generating or accepting a multi-part index;
- using implementation dependencies inside a batch;
- nested batches;
- delegating decomposition to `pcreatebatch`;
- treating source order as a dependency;
- redefining, renumbering, or semantically revalidating the finalized task
  definition;
- fabricating a cohesive plan for a selected direct route;
- reporting saved artifacts before validator success.
