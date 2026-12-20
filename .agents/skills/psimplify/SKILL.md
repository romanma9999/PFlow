---
name: psimplify
description: Apply shared lean-code defaults to an explicit existing-code target only when invoked by the `psimplify` command token.
argument-hint: "<explicit target/scope> [simplification notes]"
---

# psimplify

When configured, apply the relevant sections of `_pflow_shared/portable.md`.

## Overview

Audit and remediate existing code against the applicable defaults in
`_pflow_shared/lean_code_defaults.md`. The goal is the smallest clear
implementation consistent with the user's scope and higher-precedence
repository authority, not merely fewer lines.

This is a direct-command pskill. Use it only when the user invokes `psimplify`
under `_pflow_shared/prompt_definition_core.md` Command Token Invocation.
Everything after the command token is the requested target and scope. A
finalized prompt or saved plan may include an exact `psimplify <target/scope>`
step, but that remains explicit invocation rather than automatic cleanup.

Load `_pflow_shared/role_ownership_contract.md` and
`_pflow_shared/lean_code_defaults.md` for every valid code target. Load
`_pflow_shared/spec_contract.md` when public, specified, or otherwise governed
behavior may change, and discover the affected authoritative specs before
mutation. Load `_pflow_shared/testing_design_principles.md` when tests or
verification must evolve. Load `details.md` only when its pattern catalog,
examples, or deeper review heuristics materially help the requested scope.

## Trigger Rules

Use this skill only when:

- The user invokes `psimplify` under the shared Command Token Invocation rule and names an explicit file, function, module, diff range, or other concrete target/scope.
- A finalized prompt or saved plan explicitly invokes `psimplify <target/scope>` as a lean-conformance phase.

Do not use this skill when:

- The user asks in natural language to simplify or clean up code without starting the message with `psimplify`.
- The current turn is an unrelated plan, implementation run, verification run, or post-implementation cleanup pass and neither the user nor the executable plan explicitly invoked `psimplify`.
- The `psimplify` command is invoked without an explicit target or scope.

Do not automatically inject or delegate to `psimplify` from other pskills. Do
not use it as a generic post-implementation cleanup step.

## Scope and Authority

- Require an explicit target or scope argument. If missing or unclear, ask for clarification and do not edit.
- Treat repository-wide scope as authorized only when the user explicitly names the repository as the target.
- Before editing, check the current worktree diff/status and preserve unrelated user changes.
- Keep edits limited to the requested target/scope. Avoid broad drive-by refactors.
- Apply explicit user requirements and repository rules, specifications, and public contracts before lean defaults.
- Treat explicit invocation as authority for lean-driven changes inside the named scope when they remain consistent with higher-precedence authority.
- Apply only task-relevant lean defaults and explain why each material change applies. Do not rewrite mechanically or optimize for line count.
- Preserve behavior outside the authorized lean-conformance delta.
- Never remove validation required at genuine user, external, security, filesystem, destructive-operation, or other trust boundaries.
- When behavior changes, update directly affected tests and any governed companion artifacts required to keep the authorized contract coherent. Preserve unrelated coverage and do not weaken assertions merely to obtain a pass.
- Stop before all repository edits and use the approval gate when a proposed change conflicts with or requires changing higher-precedence authority.

## Clarification Gate

`psimplify` is an execution skill, not a prompt-definition workflow. Preserve
direct execution when the target and authority are clear enough to identify
and verify the authorized lean delta.

Pause before editing when ambiguity materially affects safe execution,
especially when any of these are unclear:

- target or scope;
- applicable repository authority or the permitted semantic delta;
- verification level;
- lean-conformance aggressiveness.

When clarification is needed, do not edit files. Respond with exactly these
sections, in this order:

### Ambiguities

List genuine ambiguity about what the user means. Write `None` if there are no
meaningful ambiguities.

### Assumptions

List safe working assumptions already implied by the request. Write `None` if
there are no safe assumptions.

### Missing information

For each item that must be resolved before editing, use the shared ABC
decision-options pattern:

```text
1. <decision needed>
   A. <concrete option>
   B. <concrete option>
   C. <concrete option>
   Recommendation: <A/B/C> - <short reason>
```

Number each item, provide exactly three concrete options (`A`, `B`, `C`), and
include a recommendation line naming the favored option with a short reason.
Recommendations may be used as defaults only when they are safe and do not
approve an authority change.

### Next step

Tell the user to answer the numbered items. The immediately next user reply
may use shorthand like `1A`, `1(A)`, or
`1(custom: only simplify the parser helpers)` without repeating `psimplify`.

### Authoritative-contract approval

If a proposed lean delta conflicts with or requires changing a user
requirement, repository rule, specification, or public contract, make no
repository edits. Prepend this section to the clarification output:

```text
### Lean conformance

Status: approval_required
```

Use exactly one numbered ABC decision under `### Missing information`:

- `A` approves the identified behavior and coordinated contract delta;
- `B` preserves current authority and skips the conflicting change; and
- `C` requests a user-defined narrower alternative.

Recommend `B` because lean defaults do not override authoritative contracts.
The question must identify the proposed behavior change, affected code,
governing authority, required spec/test/discovery updates, and verification.

## Clarification Continuation

After `psimplify` asks clarification questions, treat only the immediately next
related user reply as clarification state for that pending request.

When consuming that reply:

1. Apply explicit shorthand and clearly identifiable prose choices first.
2. Default omitted unresolved items to their recommended options only when the recommendation is safe and does not approve a contract change.
3. Treat only explicit selection of the approval option as authority for the named semantic and contract delta.
4. If safe execution still cannot be established, pause or refuse rather than editing.
5. Once all material choices are resolved, briefly restate the scope and authorized delta, then proceed with edits and verification.

Discard the pending `psimplify` clarification state if the next user message is
unrelated, starts another skill command, or changes the target.

Keep clarification questions focused on execution choices only. Do not
generate optimized prompts, plans, rubrics, or task-definition artifacts.

## Execution Procedure

1. Resolve the explicit target, current worktree state, governing instructions, responsibilities, callers, edge cases, error paths, tests, and authoritative contracts.
2. Apply the shared lean defaults selectively. Classify each candidate as behavior-preserving or an intentional semantic delta, including changes to validation, errors, warnings, compatibility, side effects, or ordering.
3. If any candidate triggers the authoritative-contract approval gate, make no repository edits and return `approval_required`.
4. Apply the smallest authorized changes. When behavior changes, update affected tests to the new contract and, after approval when required, update affected specs and discovery artifacts together.
5. Run proportional affected tests and checks, including standard formatting, lint, build, or static checks for the target when applicable.
6. Inspect the final diff for unrelated churn, unapproved semantic changes, weakened trust boundaries or coverage, stale governed artifacts, and needless complexity.

## Verification

After completing a conformance pass:

- All affected tests MUST pass against the resulting authorized behavior.
- Intentional behavior changes MUST have direct coverage for their meaningful boundaries; unrelated coverage and assertions remain intact.
- Build, lint, formatter, or static checks SHOULD run when they are part of the local target workflow.
- The diff MUST stay inside the requested scope plus directly affected tests and governed companion artifacts required by the authorized delta.
- Resulting behavior MUST match higher-precedence authority, including approved contract updates.
- Necessary security and trust-boundary validation MUST remain intact.
- Behavior outside the authorized delta MUST remain unchanged.
- If required verification cannot establish the result, report `blocked` instead of claiming completion.

## Output

For completed execution or a verification blocker, report the result with these
sections. Ordinary pre-execution clarification uses only the clarification
sections above; authoritative-contract approval also prepends
`### Lean conformance` as specified by that gate.

### Target

State the explicit target/scope that was assessed.

### Lean conformance

Report exactly one overall status:

- `already_conforms`: applicable code and lean defaults were assessed, but no remediation was needed.
- `remediated`: one or more authorized lean-conformance edits were completed.
- `not_applicable`: the target contains no applicable code or no lean default applies.
- `approval_required`: a proposed change conflicts with or requires changing authoritative behavior; no repository edits were made.
- `blocked`: required authority, safe execution, or successful verification is unavailable.

For `remediated`, name the applied defaults and any intentional validation,
error, warning, compatibility, or other observable behavior changes. For
`approval_required` or `blocked`, state the precise decision or blocker.

### Changes

Summarize the lean-conformance changes and distinguish behavior-preserving
cleanup from intentional semantic deltas. Write `None` when no edits were made.

### Verification

List the checks or tests run and their outcomes.

### Risks / follow-up

List remaining risks, skipped checks, or follow-up needed. Write `None` when
there are no meaningful items.
