---
name: pexec
description: Trust and execute a finalized pfinalize prompt, direct handoff, or cohesive plan with bounded fresh review cycles and optional terminal verification.
argument-hint: "[--fix-cycles N] [--verify] <finalized-prompt-or-direct-handoff-or-cohesive-plan>"
---

# Direct Execution

Apply `_pflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

Use this skill only when explicitly invoked. It is a lightweight, non-durable
implementation surface: implement the task, run development checks, perform
bounded fresh-agent review/fix cycles, and return direct evidence. Plain
`pexec` never launches a judge. Explicit `--verify` permits exactly one fresh
terminal `pverify` audit, but `pexec` never authors, paraphrases, upgrades, or
durably accepts its semantic verdict.

Parse the invocation before resolving the source:

```text
pexec [--fix-cycles N] [--verify] <finalized-prompt-or-direct-handoff-or-cohesive-plan>
```

An explicit `--fix-cycles N` accepts a non-negative integer and runs exactly
that many additional sequential review/fix agents after the main pass; even a
clean cycle does not shorten the request. When the option is omitted, use
implicit auto mode: after a successful main pass and its development checks,
the implementing agent records a `run` or `skip` decision and may select at
most one cycle. Do not accept `auto` as a value or add another flag. `--verify`
is boolean and defaults off. Reject missing, negative, fractional, duplicated,
or otherwise invalid explicit values. The deterministic option,
decision-evidence, and sequence checks live in
`scripts/direct_execution_runtime.py`.

Load the applicable repository rules,
`../_pflow_shared/role_ownership_contract.md`, and
`../_pflow_shared/execution_evidence_contract.md`,
`../_pflow_shared/pain_store_contract.md`, then
`source_resolution_details.md`, `execution_loop_details.md`, and
`evidence_reporting_details.md`. Treat the
finalized task-definition projection in the selected source as authoritative.
Do not review its readiness, reinterpret it, reconstruct it from repository
state or conversation history, renumber criteria, or add acceptance
conditions. Resolve only execution-local repository facts, implementation
choices, and development-check mechanics. When the source is a
`direct_execution_handoff`, load
`../_pflow_shared/direct_route_contract.md` and require
`python .agents/skills/pplan/scripts/validate_direct_handoff.py <handoff>` to pass before
using its immutable prompt, scope, or criterion/check projection. This is
transport, digest, repository-base, and routing validation, not semantic
task-definition validation. Check the bound recommendation before editing.
If the recommendation or project policy requires verification and the
invocation lacks `--verify`, stop and show the required command. Use the
planned workflow for durable acceptance. When
an isolated exact-candidate worktree is already available, use and validate the
common `worker_assignment` and `worker_result` contracts. For a normal shared
workspace review cycle, use the direct zero-history assignment/result
projection in `execution_loop_details.md`; the resident worker schemas are not
weakened or repurposed for a dirty shared workspace. Direct execution remains
the owner of task decisions and all review cycles remain non-semantic.

Before the main pass, resolve the invoking workspace's absolute canonical
`PAIN_STORE_PATH` once and keep it only in transient launch context. The direct
owner records its own qualifying friction under the shared contract and passes
the same path out of band to every fresh review/fix worker. Never serialize the
path in an assignment/result or pass it to terminal `pverify`. A pain
observation never changes cycle selection, retries, candidate
materialization, or verification routing.

When directly executing a code task, also load
`../_pflow_shared/lean_code_defaults.md` and apply its task-relevant guidance
during implementation. The selected source's finalized task definition,
explicit `pexec` options, repository rules, and existing user changes take
precedence. Do not use the defaults to broaden scope, remove required
validation, rewrite the finalized task definition, or invoke `psimplify`.

For repeated JSON operations, one direct execution owner may reuse a resident
`peditjson` worker for atomic full-document replacements inside its bound
worktree namespace. Supply an explicitly configured Python executable, keep the
owner token inside the orchestrator boundary, and shut the worker down
explicitly. One-shot generic JSON reads and edits may use the `peditjson` CLI.

Return changed files, commands/checks, direct observations, blockers, and any
remaining risk. For a direct handoff, include its digest and label the result
`direct development evidence`. When `--verify` succeeds, append the exact
immutable `pverify` verdict under a separate `terminal pverify verdict` label.
Development evidence is never semantic acceptance, and a terminal verdict does
not create durable `pexecplan` run state or acceptance.

Every final response, including failed or blocked execution and terminal
verification, ends with the exact sorted, unique current-invocation section
`Pain files created: None` or `Pain files created:` followed by one
repository-relative path per line. Build it only from owner-created paths and
validated review-result `material_events`; never scan the store. A required
canonical write failure blocks further direct review or verification. If an
immutable terminal verdict already exists, preserve it exactly and report the
separate operational write failure without changing the verdict.

For a top-level `pbench_role_dispatch`, also load
`../_pflow_shared/pbench_dispatch_contract.md`. Commit a clean exact direct
development candidate descended from the assigned base, recompute its commit
and tree from Git, and atomically write the execution handback before the
controller deadline. Plain benchmark routing uses the same implicit auto
decision and does not opt into `--verify`. If the decision selects a cycle and
the work deadline cannot accommodate it, stop with the controller's blocked or
terminal deadline result; never omit a selected cycle. Populate the
handback's required `direct_execution` projection from actual cycle evidence.
This exact-candidate claim is development identity only and never grants
semantic PASS authority.
