---
name: rexec
description: Trust and execute a finalized rfinalize prompt, direct handoff, or cohesive plan with bounded fresh review cycles and optional terminal verification. Repair bounded defects under unchanged specifications.
argument-hint: "[--fix-cycles N] [--verify] <finalized-prompt-or-direct-handoff-or-cohesive-plan>"
---

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

# Direct Execution

For a feature or change without carried discovery, apply `_rflow_shared/spec_contract.md`. In managed mode follow `_rflow_shared/library_contract.md` without changing the selected route.

Before edits recheck applicable project rules and required evidence. Stop
if this direct invocation cannot satisfy a gate such as independent review.
Never add `--verify` implicitly or weaken a required test.

Block a pending managed intent change before edits. Request publication via
`rfinalize --spec` and a current finalized projection. Execution never authors
managed product requirements.

For a defect under existing intent, apply the **Defect repair** section of
`_rflow_shared/spec_contract.md` to the main pass and its evidence. Preserve
the same boundary in any selected review cycles.

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

Use only when explicitly invoked. Implement the selected task, check it and
report direct development evidence. Plain
`rexec` never launches a judge. Explicit `--verify` permits exactly one fresh
terminal `rverify` audit. Neither mode
creates durable acceptance.

Parse options with `scripts/direct_execution_runtime.py` before resolving the source.
An explicit `--fix-cycles N` accepts a non-negative integer and runs exactly
that many additional sequential review/fix agents after the main pass; even a
clean cycle does not shorten the request. When the option is omitted, use
implicit auto mode: after a successful main pass and its development checks,
the implementing agent records a `run` or `skip` decision and may select at
most one cycle. Do not accept `auto` as a value or add another flag. `--verify`
is boolean and defaults off. Reject invalid or duplicate values.

Load applicable repository rules, `source_resolution_details.md` and the
relevant sections of `../_rflow_shared/role_ownership_contract.md` and
`../_rflow_shared/execution_evidence_contract.md`. Treat the
finalized task-definition projection in the selected source as authoritative.
Do not review its readiness, reinterpret it, reconstruct it from repository
state or conversation history, renumber criteria, or add acceptance
conditions. Resolve only execution-local repository facts, implementation
choices, and development-check mechanics. When the source is a
`direct_execution_handoff`, load
`../_rflow_shared/direct_route_contract.md` and require
`python .agents/skills/rplan/scripts/validate_direct_handoff.py <handoff>` to pass before
using its immutable prompt, scope, or criterion/check projection. This is
transport, digest, repository-base, and routing validation, not semantic
task-definition validation. Check the bound recommendation before editing.
If it or project policy requires verification and the invocation lacks
`--verify`, stop and show the required command. Durable acceptance requires
a planned workflow.

## Load as needed

- Follow the main pass in `execution_loop_details.md`. After successful
  checks use its decision rule for implicit auto. Read worker dispatch and
  result details only for selected cycles. Use the terminal verification
  section only for `--verify`, after all selected cycles succeed.
- When lessons are enabled, apply `../_rflow_shared/pain_store_contract.md`
  qualification and canonical path rules at entry. Resolve `PAIN_STORE_PATH`
  once and pass it only to eligible workers out of band. Load write details
  on qualifying friction. A required write failure blocks further dispatch.
  Disabled lessons skip store operations and use empty required event arrays.
- Before returning, follow `evidence_reporting_details.md`. Lead with changes,
  checks, blockers and residual risk. Preserve the exact separate terminal
  verdict and the final `Pain files created` section even on failure.

When directly executing a code task, also load
`../_rflow_shared/lean_code_defaults.md` and apply its task-relevant guidance
during implementation. The selected source's finalized task definition,
explicit `rexec` options, repository rules, and existing user changes take
precedence. Do not use the defaults to broaden scope, remove required
validation, rewrite the finalized task definition, or invoke `rsimplify`.

For repeated JSON operations, one direct execution owner may reuse a resident
`reditjson` worker for atomic full-document replacements inside its bound
worktree namespace. Supply an explicitly configured Python executable, keep the
owner token inside the orchestrator boundary, and shut the worker down
explicitly. One-shot generic JSON reads and edits may use the `reditjson` CLI.

For a top-level `rbench_role_dispatch`, also load
`../_rflow_shared/rbench_dispatch_contract.md`. Commit a clean exact direct
development candidate descended from the assigned base, recompute its commit
and tree from Git, and atomically write the execution handback before the
controller deadline. Plain benchmark routing uses the same implicit auto
decision and does not opt into `--verify`. If the decision selects a cycle and
the work deadline cannot accommodate it, stop with the controller's blocked or
terminal deadline result; never omit a selected cycle. Populate the
handback's required `direct_execution` projection from actual cycle evidence.
This exact-candidate claim is development identity only and never grants
semantic PASS authority.
