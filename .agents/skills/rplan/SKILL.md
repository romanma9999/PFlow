---
name: rplan
description: Consume a successful rfinalize task definition, then select direct execution, one cohesive plan, or a validator-backed independent batch from repository evidence without redefining the task.
argument-hint: "[--dry-run|--no-dry-run] [--exec|--no-exec] [--route <route>] [--assurance <level>] [--model <worker-alias>] [--effort <effort>] [--fix-cycles <N|auto>] [--max-concurrency <N>] [--plan-group <subpath>] [--plan-prefix <slug>] [notes]"
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

# rplan

For a feature or change without carried discovery, apply `_rflow_shared/spec_contract.md`. In managed mode follow `_rflow_shared/library_contract.md` without changing the selected route.

For pending managed product changes, dry runs remain read-only. Before
implementation planning or dispatch, return to the finalization owner for
`_rflow_shared/native_specification.md` and a refreshed finalized projection
bound to approved sources. Never author specifications inside planning.

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

`rplan` is the sole implementation-routing and decomposition owner. It always
runs after a successful `rfinalize` and takes that exact finalized
task-definition projection plus direct repository evidence. If no successful
`rfinalize` prompt is available, stop and request `rfinalize`; never create or
repair the task definition locally. Output exactly one direct-execution
handoff, one saved cohesive plan, or one flat independent batch. Write only
planning artifacts under `prompts/`. Only `--exec` delegates execution. Never
create dependent multi-plan chains or use complexity as a direct route
selector or independence evidence.

Derived reminder from `_rflow_shared/task_definition_handoff_contract.md`:
reuse the finalized objective, scope boundaries, stable criterion IDs and
conditions, verification expectations, and task obligations unchanged. Add
only repository-backed routing, write scope, concrete verification mechanics,
execution structure, and plan-local metadata. If repository evidence exposes
a semantic conflict or missing acceptance condition, return it to
`rclarify`/`rfinalize` instead of silently revising the task.

For an internal chunk handoff from rplanspecs, use the reviewed sources,
design decisions, governance and contracts as governing inputs. Preserve task
IDs and acceptance scenarios. Follow `_rflow_shared/flowspec_contract.md`
for the exact plan location, Library Trace and Criteria Ledger source tags.
For a planned parallel wave include Batch Child Metadata using the chunk
ID as plan_id. Respect the forced single route. Raise design conflicts to the specification
owner before writing the execution plan. Treat [P] only as a parallelism hint.

Apply mandatory safety and authorization policy before rflow route selection.
Refuse or preserve required safeguards when policy requires them, but do not
translate safety attributes into a `single` route after execution is permitted.

When verification design is affected, apply
`../_rflow_shared/testing_design_principles.md` as the metadesign compass.
When project rules apply, translate approved Software Test Plan and Design
(STPD) cases into checks, preserving case IDs, conditions, tolerances and
evidence. Stop if no eligible route satisfies required independence.
`rplan` owns the concrete verification design and validates it at the
plan-creation boundary. Build that design from the finalized Verification
expectations without re-evaluating their task semantics; downstream execution
consumes the resulting projection without reconstructing verification policy.
Preserve the finalized prompt in Task Prompt and all stable criteria in the
Criteria Ledger. For a batch provide both integrated sections to rcreatebatch
under the shared batch index contract.

When the top-level assignment is a `rbench_role_dispatch`, also load
`../_rflow_shared/rbench_dispatch_contract.md`. Reserve the controller-declared
finalization interval and atomically write the planning handback to the exact
assigned evidence path. Do not ask the dispatcher to construct or normalize
the evidence envelope. When the assignment phase is `planning`, treat test and
validation requirements in the finalized task as future execution obligations.
Preserve them in the handoff or plan, but do not execute them while selecting
the route or producing planning artifacts.

## Progressive loading

At entry load only:

- `_rflow_shared/prompt_definition_core.md`;
- `_rflow_shared/task_definition_handoff_contract.md`;
- `_rflow_shared/context_profile_contract.md`; and
- `_rflow_shared/phase_gate_contract.md`.

After classifying the finalized task, load
`../_rflow_shared/lean_code_defaults.md` only for a code task. Use it to avoid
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

Parse flags before loading planning branches. Include unquoted option tokens in
workflow_options as specified in the flag contract. Retain --route single as
explicit_override single, --route direct as direct and --route batch as batch.
Direct skips independence and requires an eligible direct base. With forced batch
stop on proof failure. Only automatic mode uses fallback after failed proof. Load
`_rflow_shared/direct_route_contract.md` and
`_rflow_shared/complexity_rating.md`, then construct the current-format
context-continuity routing assessment for every permitted invocation. Keep this
assessment distinct from the loading `context_profile`.

First retain the context-selected `base_route`. `--single` records
`explicit_override: single`, selects one cohesive plan, and stops before
independence or batch contracts are loaded. Otherwise the same assessment may
screen batch plausibility using this derived loading trigger (semantic owner:
`_rflow_shared/independence_contract.md`):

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
`_rflow_shared/independence_contract.md` and `batch_plan_details.md` and perform
the complete repository-backed proof. Load remaining material only at its first
active boundary:

| Active boundary                            | Additional contracts/details                                                                        |
| ------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| Direct handoff selected                    | `_rflow_shared/criteria_terms.md` and `scripts/validate_direct_handoff.py`                            |
| Standalone plan or batch-child generation  | `generation_details.md`, `_rflow_shared/criteria_terms.md`, and `_rflow_shared/plan_path_contract.md` |
| Independent batch selected after gate PASS | `_rflow_shared/batch_index_contract.md` and `_rflow_shared/batch_child_metadata_contract.md`         |

If the complete independence gate does not pass, return to the retained base
route; do not load the selected-batch row. Reuse already loaded active
material, but do not preload a later branch.

## Routing

Use `_rflow_shared/direct_route_contract.md` for continuity and assurance policy. Supply
the assessment schema's evidence, risk, confidence, override, acceptance
request, batch screen and proof path. Omit `base_route` and `selected_route`
from the draft. Supply only `task_complexity` and `reason` in `recommendation`.

```sh
python .agents/skills/rplan/scripts/routing_validator.py <draft.json> --derive <artifact-path>
python .agents/skills/rplan/scripts/routing_validator.py <routing-assessment.json> --json
```

Use the first command's complete output for the retained assessment. Validate
it with the second before handoff. Never repair an inconsistent saved assessment
by treating it as a draft. Use the exact selected command for `--exec`.
Normal, preview, execution and benchmark handbacks share this recommendation.

For `--dry-run` run Python with `-B`, pass `- --mode dry-run` instead of a
filename and supply the draft or assessment on standard input. For an
unpublished batch use the preview envelope in `batch_plan_details.md`. Report the proposed route,
context profile and risk, base route, evidence, escalation, child boundaries,
recommendation and validation outcome without writing or executing anything.

## Report

Lead with the reason, assurance and next command. Include saved paths only
after validation. Project the complete recommendation once. Direct example:

```text
Implementation plans: 0
Recommended execution: rexec <handoff-path>
Recommended model: <resolved planner model>
Recommended reasoning effort: <resolved effort>
Task complexity: <tier>
Context-continuity risk: low
Assessment confidence: <confidence>
Assurance level: direct development evidence
Reason: <repository-backed explanation>
Decomposition: none
```

For single or batch use the actual plan count, command and derived fields.
Resolve unclear review requirements first. Durable acceptance requires
a proven batch or a single plan. For terminal or project-required review
on a direct route, use `rexec --verify <handoff-path>` and `terminal verification`.
Leave `acceptance_advisory` null. Only the judge can issue a semantic verdict.
Keep the static batch recommendation within proof and project limits.
Report current dispatch capacity separately and recheck it at dispatch.

## Direct output

Save a non-plan `direct_execution_handoff` JSON document containing the exact
finalized prompt path and SHA-256, repository base identity, semantic write
scope, required-present and required-absent artifacts, the canonical
criterion/check projection, routing-assessment digest, and canonical handoff
digest. Write `handoff_sha256` as 64 zeros, seal once, then validate it with:

```text
python .agents/skills/rplan/scripts/seal_direct_handoff.py <handoff-path>
python .agents/skills/rplan/scripts/validate_direct_handoff.py <handoff-path>
```

Copy every finalized criterion ID and condition unchanged into the direct
projection. Add only rplan-owned check IDs and concrete verification fields.

## Single output

Save one self-sufficient plan with one lossless finalized task-definition
projection/reference, repository-only task context, executable checkbox steps,
concrete verification design, artifact obligations, the canonical criteria
ledger, and lifecycle proof obligations when triggered. Validate it and derive
assignment IDs with:

```text
python .agents/skills/rplan/scripts/validate_plan_shape.py <plan-path> --check-lifecycle-proof --emit-assignment-projection
```

Include the finalized task-definition projection exactly once, either verbatim
or through its lossless prompt path and SHA-256 reference. Reuse its stable
criterion IDs and conditions in the ledger; do not restate or paraphrase the
same objective, scope, criteria, assumptions, or expected evidence elsewhere
in the plan.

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
`rcreatebatch`, then require the batch validator to pass. Newly discovered
independent children are flattened into the same batch and the entire
assessment is regenerated.

Preserve the original finalized criteria for integrated acceptance. Any
child-local criterion must identify the original finalized criterion IDs from
which it is projected.

## Prohibited

- generating or accepting a multi-part index;
- using implementation dependencies inside a batch;
- nested batches;
- delegating decomposition to `rcreatebatch`;
- treating source order as a dependency;
- redefining, renumbering, or semantically revalidating the finalized task
  definition;
- fabricating a cohesive plan for a selected direct route;
- reporting saved artifacts before validator success.
