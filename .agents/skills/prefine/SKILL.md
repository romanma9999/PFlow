---
name: prefine
description: Assess and refine the current task definition or prompt with a full readiness rubric and high-value improvement analysis. Default mode is interactive and suggestion-only; explicit --auto safely applies eligible recommended changes.
argument-hint: "[--auto] [task definition, prompt text, or review focus]"
---

# prefine

When configured, apply the relevant sections of `_pflow_shared/portable.md`.

Use this skill only when the first routed command token is `prefine` under
`_pflow_shared/prompt_definition_core.md` Command Token Invocation.

Do not invoke this skill from a `$` alias, generic review wording, or an
implicit natural-language improvement request. The explicit command token is
the only activation surface.

## Behavior

Treat everything after the leading `prefine` token as the review focus. Accept
`--auto` in any position after the command token, remove it before interpreting
the remaining focus, and load `auto_mode_details.md` only when the flag is
present.

Follow `_pflow_shared/prompt_definition_core.md` for goal preservation,
decision options, section rules, and workflow handoff state. Follow
`_pflow_shared/task_definition_handoff_contract.md` when readiness signals for
finalization, planning, execution, or verification materially apply. Follow
`_pflow_shared/criteria_terms.md` for criteria-ready language when the reviewed
task may later be planned, executed, or verified.

Apply `_pflow_shared/spec_contract.md` only when specification handling affects
readiness, scope, or verification quality. Treat spec handling as a gap only
for `candidate_specs_considered` or `affected_specs_required`; avoid spec noise
when the outcome is `not_applicable`.

### Candidate resolution

Prefer the freshest understandable candidate in this order:

1. Prompt or task-definition text supplied directly in the invocation.
2. The latest complete successful active prompt-workflow snapshot, whether
   pre-finalization or finalized.
3. A clearly identified saved finalized prompt supplied by the user.

The candidate need only be complete enough to understand and evaluate; it
does not need to be execution-ready. Preserve the latest complete snapshot and
apply the current request as a delta. An evaluative output never replaces that
snapshot. If no understandable candidate exists, do not fabricate one. Report
the missing state and recommend `pcreate`, `pclarify`, or `pfinalize` as
appropriate.

### Integrated analysis

Perform one integrated, full-depth analysis. Keep overlapping findings in one
place rather than shortening either analysis or repeating equivalent issues.

Create a task-specific rubric of 4–6 criteria that target standards materially
affecting execution quality. Evaluate every criterion as `Strong`, `Adequate`,
or `Weak` with concise reasoning. Identify the 1–3 most consequential gaps and
provide targeted recommendations matched to them. Avoid generic filler,
exhaustive low-value critique, numeric scoring without a task-specific reason,
and fake precision.

When the task may later be planned or executed, assess only the readiness
lenses that materially apply: measurable completion, verification specificity,
expected evidence, artifact or specification obligations, external
dependencies, scope and dependency clarity, and planning-handoff constraints.
If artifacts affect correctness and real-workspace materialization or cleanup
verification is missing, include the gap: "Missing real-workspace artifact
materialization/cleanup verification." Unit-test coverage alone is
insufficient evidence for that gap.

Also scan for high-value prompt refinements that materially improve the
candidate or downstream execution quality. Separate optional refinements from
true readiness gaps. Preserve the user's objective, constraints, scope,
priorities, assumptions, dependencies, acceptance criteria, artifact
obligations, expected evidence, and verification obligations. Distinguish
task-definition changes from prompt-only refinements and surface missing
context instead of inventing it.

For directly supplied prompt text without visible workflow history, analyze
only what that text supports. If the candidate is already clear and
execution-ready, report the full assessment and write `None` for material
improvements or gaps. Exclude low-value stylistic polish, generic advice, scope
creep, implementation decomposition, independence claims, implementation
steps, and workstreams.

Classify findings consistently:

- `Top gaps` and `Recommendations` address execution-readiness weaknesses.
- `High-value improvements` contains optional prompt refinements.
- `Readiness gaps` contains blockers that materially affect readiness.
- `Missing information` contains only user decisions.

### Interactive default

Plain `prefine` is suggestion-only. Do not apply a recommendation, refinement,
assumption, default, or task-state change automatically.

For every genuine user decision, emit one numbered item under
`### Missing information` with concrete `(A)`, `(B)`, and `(C)` options plus one
recommended option and a short reason. The user may answer through established
`pclarify` shorthand. State straightforward fixes without artificial options,
but leave them unapplied until the user authorizes them through `pclarify`
semantics.

Stop after one analysis pass. Task-definition changes return to `pclarify`;
prompt-only refinements proceed through the next `pfinalize` pass. If no
material gap remains, recommend `pfinalize`, `pplan` after finalization, or use
of the candidate as-is, according to its current stage.

### Ownership boundaries

`pclarify` semantics own task-state changes and user-choice application.
`pfinalize` remains the sole final prompt QA and normalization authority.
`pplan` owns repository-derived routing, implementation planning,
decomposition, and independence decisions. `prefine` must not silently mutate
workflow state, finalize, plan, execute, prescribe child workstreams, or emit
verifier findings.

## Output format

### Rubric

Four to six task-specific criteria that materially affect execution quality.

### Assessment

One reasoned `Strong`, `Adequate`, or `Weak` assessment for every rubric
criterion.

### Top gaps

The one to three most consequential weaknesses. Write `None` when none exist.

### Recommendations

Targeted gap-closing recommendations. Use ABC options only for genuine
decisions. Write `None` when none exist.

### High-value improvements

Optional prompt refinements with material value. Write `None` when none exist.

### Readiness gaps

True finalization or execution-readiness blockers. Write `None` when none
exist.

### Missing information

Numbered user decisions using concrete ABC options with one recommendation.
Write `None` when no user decision remains.

### Recommended next step

State whether to use `pclarify`, rerun `pfinalize`, proceed to `pplan` after
finalization, or use the candidate as-is.

## Constraints

- Preserve explicit user choices over every recommendation or default.
- Do not duplicate a finding across output sections.
- Do not apply plain-mode suggestions or replace the canonical workflow
  snapshot.
- Do not create or persist prompt artifacts.
- Do not prescribe planning structure or execution steps.
