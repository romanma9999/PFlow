---
name: pclarify
description: Refine a task definition using clarifications, corrections, or rubric recommendations. Update assumptions, surface remaining gaps, and prepare for finalization.
argument-hint: "[clarifications]"
---

# pclarify

When configured, apply the relevant sections of `_pflow_shared/portable.md`.

Use this skill when:
- the user invokes `pclarify` under `_pflow_shared/prompt_definition_core.md` Command Token Invocation
- the user asks to clarify a previously suggested prompt or task definition using clarifications for the task
- the user wants to apply selected recommendations or decisions from a prior `prefine` run
- the user wants to revise assumptions, fill missing information, or refine the task definition before generating the final prompt
- `prefine --auto` delegates an internal auto-application clarification pass

## Behavior

Treat everything after the leading `pclarify` token as clarifications about the task and the previously suggested prompt or task definition.

Follow conventions in `_pflow_shared/prompt_definition_core.md` for concise wording, decision options, section rules, and workflow handoff state.
Follow `_pflow_shared/task_definition_handoff_contract.md` when clarifications affect readiness signals such as criteria, expected evidence, external dependencies, optional spike/prototype needs, or planning handoff constraints.
Load `_pflow_shared/execution_evidence_contract.md` only when material expected-evidence or optional spike/prototype milestones affect task definition quality. Use `_pflow_shared/criteria_terms.md` for concise criteria-readiness vocabulary and criteria-traceability terms when they materially apply.

Treat selected `prefine` recommendations, defaults, and decisions as normal
task-definition clarifications. Recommendation application must preserve
pclarify ownership: no hidden mutation, no independent task-state writes
outside the updated assumptions/missing-information handoff, and no
finalization or planning behavior.

Use the clarifications to fill missing information, revise assumptions, or improve framing. Keep unchanged assumptions in force unless the user explicitly revises them. If better framing is appropriate, apply it without silently changing the user's core goal. Prefer updating the existing assumption set over restating everything from scratch when only a few assumptions changed. Avoid repeating the same point across sections.

Apply the Task Definition Handoff Contract across clarification turns: preserve or revise material criteria, verification, expected-evidence, scope, dependency, external-dependency, optional spike/prototype, and handoff signals. Add Missing information options when a decision would materially improve readiness; do not finalize, plan, or execute. Do not prescribe implementation decomposition or independence; `pplan` owns that decision.

Apply the Spec Index Contract from `_pflow_shared/spec_contract.md` when prior task-definition state or new clarifications make specs relevant. Preserve or revise the spec outcome (`not_applicable`, `candidate_specs_considered`, or `affected_specs_required`) as part of the task definition, and ask only targeted clarification questions when spec relevance would materially change scope or requirements. Do not turn spec handling into planning or execution behavior.

For artifact-heavy tasks, apply the Artifact Materialization Contract from `_pflow_shared/artifact_contract.md`. Ask targeted clarification questions only when shared-contract artifact fields materially affect scope or correctness. Prefer concrete assumptions when safe, but treat missing artifact materialization or cleanup requirements as a task-definition gap.

Do not generate the full updated prompt unless the user explicitly asks for it in this clarification turn and the task is ready for finalization. Treat prompt generation inside `pclarify` as an exception path. Default to handing off to `pfinalize` once the task is ready.

### Shorthand input

The user may use shorthand to respond to numbered items from the most recent `Missing information` output (from `pcreate`, `prefine`, or a prior `pclarify` turn):

- `1(A), 2(B)` — for item 1 choose option A, for item 2 choose option B
- `1(custom: my own answer)` — override item 1 with a free-form answer
- Shorthand and prose can be mixed freely in a single message — e.g., `1(A), 2(B), also I want the API to use REST not GraphQL`

Apply explicit choices from shorthand or clearly identifiable prose first. Then follow the Missing-Information Defaults And Shorthand rule in `_pflow_shared/prompt_definition_core.md`. Shorthand references item numbers from the most recent `Missing information` output. Do not echo or confirm the choices in a separate subsection — the updated assumptions are the confirmation.

When invoked internally by an auto workflow, load or reuse
`_pflow_shared/auto_application_contract.md` and apply it within normal
`pclarify` ownership. Do not load it for an ordinary user-directed
clarification turn.

## Output format

### Ambiguities
Parts of the clarification that could reasonably be interpreted in more than one way.

### Assumptions
Active assumptions after applying the user's clarifications. State which assumptions were updated when relevant; unchanged assumptions remain in force.

### Missing information
Information that would materially improve the result. For each item, follow the ABC decision-options pattern from `_pflow_shared/prompt_definition_core.md`. Options must be concrete, distinct, and represent reasonable answers the user can pick from. Include the recommendation line required by the shared convention.

The user can respond in the next `pclarify` turn using shorthand like `1(A), 2(B)` or `1(custom: my own answer)`. Follow the shared Missing-Information Defaults And Shorthand rule for omitted items.

### Ready for finalize
Whether the gaps are closed enough to move to `pfinalize`. Mark as Yes only when remaining gaps are minor enough that they would not materially change the final prompt. The accumulated task definition (assumptions + clarifications) in this conversation is the handoff artifact for pfinalize.

If the task is not ready, do not generate the updated prompt.

### Prompt
Exception path only. Include only when the user explicitly asks for the updated prompt in this turn AND Ready for finalize is Yes. If Ready for finalize is No, omit this section even if the user asks.

## Constraints

- Update the working task-definition state across turns rather than treating each turn in isolation.
- Apply recommendation-based defaults only through the shared Missing-Information Defaults And Shorthand rule.
- Treat pclarify -> prefine -> pclarify and pclarify -> prefine --auto -> pclarify as normal refinement loops.
- Recommendation-based defaults must never override an explicit user answer, including `custom` answers.
