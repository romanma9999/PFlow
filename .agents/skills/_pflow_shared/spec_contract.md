---
canonical_path: .agents/skills/_pflow_shared/spec_contract.md
---

# Spec Contract

This file owns shared spec-index and spec-trace requirements for pflow skills. Load it when indexed specs, spec obligations, spec edits, governance files, or spec-governed behavior materially affect task definition, planning, execution, or verification.

## Spec Index Contract
Apply this contract when a repository declares a spec discovery map through an agent or governance file line with the exact form `Spec index: <repo-relative-path>`. The declaration identifies a discovery map only; each referenced spec remains authoritative for its own domain.

## Spec Relevance Prefilter
Before loading a declared spec index body for routine prompt-workflow work, run a cheap prefilter over the user task, active task-definition state, source prompt or plan, and already-loaded metadata.

Trigger spec handling when the task materially touches specs or governance, public or spec-governed interfaces or behaviors, artifact materialization, data or metadata, plotting or UI, evaluation or reporting, runtime or HPC, deployment or external-service behavior, explicitly named spec files or domains, or another indexed domain already surfaced by loaded metadata.

If no trigger applies, use `not_applicable` when a handoff note is useful and keep routine unrelated prompt rewrites, plans, and reports free of spec-index noise. When the prefilter triggers, load this contract, read the declared spec index as a discovery map, and classify the outcome below.

When the declaration is present, prompt-workflow skills should discover candidate specs by reading the declared index path, then matching the task against index rows by path/glob, domain, `applies_when`, `update_when`, and verification hints. Do not hardcode a particular repository's index path in generic skill instructions.

Spec-index outcomes:
- `not_applicable` - no indexed spec materially affects the task.
- `candidate_specs_considered` - indexed specs were reviewed for relevance, but no spec needs to be edited or carried as a requirement.
- `affected_specs_required` - one or more specs govern the task and must be carried into assumptions, prompts, plans, or verification.

Spec hygiene:
- Treat the index as a discovery map, not as a rule source.
- Preserve spec precedence from the repository's governing instructions.
- Do not duplicate authoritative spec rules into prompts or plans unless a short requirement is needed for execution.
- Keep generated wording path-agnostic except when carrying the repository's declared index path or a specific affected spec path from the user's workspace.
- Avoid spec handling noise when the outcome is `not_applicable`.

Fallback behavior:
- If no declaration exists, use `not_applicable` unless the user's task explicitly names spec files.
- If the declaration exists but the index cannot be read, surface that as missing information for task-definition skills and as a blocker for planning or verification when spec compliance affects correctness.
- If an indexed row is ambiguous, carry it as a candidate rather than inventing authority.

Role matrix:

| Role           | Artifact responsibility                                                                                         | Spec-index responsibility                                                      |
| -------------- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `pcreate`      | Detect artifact-trigger wording and surface missing required-present, required-absent, validation, or tracking. | Identify spec relevance and surface material gaps or assumptions.              |
| `pclarify`     | Preserve or revise artifact obligations as clarifications change task state.                                    | Preserve or revise spec relevance as clarifications change task state.         |
| `prefine`      | Check artifact obligations only when they affect readiness, scope, or quality.                                  | Check spec handling only when it affects readiness, scope, or quality.         |
| `pfinalize`    | Carry artifact obligations into final prompts when materialization affects correctness.                         | Carry affected spec requirements into final prompts only when relevant.        |
| `pplan`        | Convert artifact obligations into materialization, validation, absent-state, and tracking checks.               | Turn affected specs into exploration, implementation, and verification.        |
| `psimplify`    | Keep changes inside the explicit target and carry only governed companion artifacts required by an authorized semantic delta. | Discover affected specs before changing governed behavior; make no repository edits on conflict, then carry approved spec and discovery updates with implementation, tests, and verification. |
| `pcreatebatch` | Compose and lint batch artifact obligations from child plans without executing them.                            | Preserve carried child spec obligations and surface cross-plan spec conflicts. |
| `pexec`        | Materialize or validate carried artifacts in the real workspace and record direct evidence.                     | Follow carried spec requirements; do not rediscover by default.                |
| `pexecplan`    | Orchestrate one cohesive plan's exact-candidate artifact evidence.                                              | Preserve plan-level affected-spec context through blind verification.          |
| `pexecbatch`   | Orchestrate independent-batch artifact evidence and exact integrated verification.                              | Preserve global spec context and invalidate independence on conflicts.         |
| `pverify`      | Verify required-present, required-absent, validation, tracking/ignore, and PASS-blocking artifact evidence.     | Use this contract and carried requirements as a consistency backstop.          |

`psimplify` invocation grants implementation authority only. It does not grant
independent authority to rewrite a governing specification or public contract.
When a proposed lean delta conflicts with that authority, `psimplify` returns
`approval_required` before editing. Explicit approval authorizes the named
delta and its required specification, discovery-artifact, implementation,
test, and verification updates together.

## Spec Trace Contract
Use `## Spec Trace` as the sparse, stable handoff block for pflow tasks where indexed specs materially affect task definition, planning, execution, or verification. This contract is shared by all pflow roles; role files may reference it concisely but should not duplicate the canonical block shape.

Spec Trace is required only when a task materially touches one or more trigger domains: specs or governance files, public contracts or APIs, public entrypoints, plotting or UI behavior, evaluation or reporting behavior, datasets or metadata behavior, runtime, HPC, deployment, or external-service behavior, artifact materialization, explicitly named spec files, or explicitly named indexed spec domains.

Do not emit a `## Spec Trace` block for routine tasks where spec relevance is genuinely not applicable, unless a concise `not_applicable` note would materially improve downstream clarity. Avoid universal boilerplate and keep routine non-spec tasks clean.

Canonical block shape:

```text
## Spec Trace

Spec-index outcome:
- candidate_specs_considered | affected_specs_required

Affected specs:
- <repo-relative spec path> - <why applicable>

Spec obligations:
- <short requirement> - source: <repo-relative spec path>

Spec edits required:
- yes | no | unknown
- reason: <why>

Verification hooks:
- <check that planning, execution, or verification should carry or perform>

Spec gaps or conflicts:
- None | <gap/conflict and consequence>
```

Contract rules:
- Treat the declared spec index path as a discovery map only; each referenced spec remains authoritative for its own domain.
- Preserve precedence from `agents.md` and any repository governing files.
- Include only materially affected specs and short obligations; do not paste long spec excerpts into prompts or plans.
- Use `candidate_specs_considered` when indexed specs were reviewed for relevance but no spec obligation needs to govern execution.
- Use `affected_specs_required` when one or more specs govern implementation, execution evidence, or verification.
- Keep spec wording path-agnostic except for the repository's declared index path and specific affected spec paths.
- If `Spec edits required: yes`, planning and verification should treat that as blocking or high risk unless the task explicitly authorizes spec edits.
- If `Spec edits required: no`, execution and verification should confirm implementation behavior does not contradict the no-spec-edit decision.
- If `Spec edits required: unknown`, task-definition roles may carry it as an unresolved decision, but planning must resolve it before execution or mark it as a blocker.
- When a task requires `## Spec Trace`, missing trace is critical if
  spec-governed correctness cannot be verified without it.

## Spec Update Policy

When a task changes behavior governed by indexed specs, pflow must make a spec-update decision before execution:

- `Spec edits required: no` is valid only when the implementation remains consistent with existing affected specs and no spec, index, manifest, routing metadata, or generated discovery artifact must change.
- `Spec edits required: yes` is required when the task changes an authoritative contract, adds, removes, or renames specs, changes spec routing metadata, changes public behavior not covered by current specs, or makes an indexed discovery artifact stale.
- `Spec edits required: unknown` may be used only in task-definition roles. Planning must resolve it before execution or mark it as a blocker.

When spec edits are required, carry these obligations proportionally:

- update the authoritative spec body or routing metadata;
- update any declared discovery map, manifest, registry, or generated spec artifact required by repository governance;
- run repository-declared validation or maintenance checks from the governing instructions, spec index, affected spec front matter, `update_when`, or `verification_hint`;
- record evidence of the checks, or a bounded skip or blocker rationale.

Keep this policy repository-generic. Do not hardcode spec paths, manifest filenames, validation commands, or domain names; use the repository's declared spec index, affected spec metadata, and governance instructions.

## Spec Manifest Freshness Handoff

Before a pflow role reports or dispatches a saved plan for execution, apply this handoff when the current planning operation changed or generated repository spec discovery state, or depends on repository spec discovery state such as specs, the spec index, spec routing metadata, or a declared spec discovery manifest.

Use the repository-declared manifest validation command when available. In repositories that provide `scripts/validate_specs_manifest.py`, the default freshness sequence is:

1. Run `python scripts/validate_specs_manifest.py --check`.
2. If the check reports stale discovery state, or the current planning operation just changed spec-discovery inputs, run `python scripts/validate_specs_manifest.py --write`.
3. Run `python scripts/validate_specs_manifest.py --check` again.

If the freshness handoff fails, do not dispatch execution. Reuse successful
same-path evidence and do not repeat the same check/write/check sequence for
each independent child in one planning handoff. Generated execution steps
should still include later write/check validation when implementation will
actually edit specs or discovery artifacts.
