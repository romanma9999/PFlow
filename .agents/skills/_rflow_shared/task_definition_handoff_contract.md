---
canonical_path: .agents/skills/_rflow_shared/task_definition_handoff_contract.md
domain: rflow_task_definition_handoff
load_tier: workflow_on_demand
---

# Task Definition Handoff

Prompt-definition roles preserve:

- objective and scope;
- material acceptance criteria;
- verification and expected evidence;
- artifact/specification obligations;
- dependencies and external dependencies;
- unresolved choices and assumptions;
- lifecycle replacement/removal signals; and
- readiness/blocker status.

They do not create implementation plans, child workstreams, independence
claims, execution steps, or verifier findings. `rplan` alone converts the
resolved definition and direct repository evidence into a direct handoff, one
cohesive plan, or a proven independent batch under the context-first routing
contract.

## Finalized task-definition projection

`rfinalize` is the sole producer of the semantic task definition consumed by
planning and execution. For every task intended for `rplan` or `rexec`, emit
exactly one normalized projection inside `### Prompt` with:

- `## Objective` containing one concrete outcome;
- `## Scope Boundaries` containing the material in-scope and out-of-scope
  boundaries;
- `## Definition of Done` containing independently countable conditions with
  stable criterion IDs; and
- `## Verification` mapping every criterion ID to its required observable
  evidence or pass condition.

For executable prompts write one `- ID: text` line per criterion in both
Definition of Done and Verification. Use the same IDs once in each section.
The first text is the exact condition, the second is its expected evidence.
Put supporting examples and multiline detail in other sections. Place the
closing code review instruction under `## Final review` so it cannot be
mistaken for a verification entry. Older prompts
without this projection require fresh finalization before sealing a handoff.

Carry execution-relevant assumptions, dependencies, artifact obligations, and
specification trace in the same prompt when triggered. Do not create a
parallel downstream task authority. User-facing audit sections outside
`### Prompt` may identify already-included decisions, but saved or delegated
consumers receive only the projection. The projection defines outcomes and
expected evidence, not repository-derived target files, concrete check
procedures, stages, lifecycles, implementation order, routing, decomposition,
or acceptance state.

Successful `rfinalize` QA is the task-definition trust boundary. Downstream
roles preserve the objective, boundaries, criterion IDs and conditions, and
verification expectations without rewording, renumbering, reopening,
re-deriving, or semantically revalidating them:

- `rplan` always runs after `rfinalize`. It reuses the projection once and adds
  only repository evidence, routing, semantic write scope, concrete checks,
  stages, lifecycles, implementation steps, and plan/batch structure. If
  repository evidence conflicts with the projection, stop and return the
  conflict to task-definition owners instead of silently repairing it.
- `rexec` trusts the projection supplied by a finalized prompt or carried
  unchanged through a plan or direct handoff. It may resolve execution-local
  repository facts and check mechanics, but it does not perform task-readiness
  review or alter task semantics.

For an independent batch, preserve the original finalized criteria for the
integrated result. Child-local criteria may project a subset or derived local
obligation only with an explicit source mapping to the original stable IDs.

`rrefine` evaluates readiness and generates prompt refinements only when
explicitly invoked. Plain mode is suggestion-only; auto mode applies only
eligible changes through `rclarify` semantics. `rclarify` owns task-state
changes. `rfinalize` owns final prompt QA. These boundaries must not be used to
preselect decomposition.
