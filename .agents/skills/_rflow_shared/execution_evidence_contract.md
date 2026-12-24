---
canonical_path: .agents/skills/_rflow_shared/execution_evidence_contract.md
domain: rflow_execution_evidence
load_tier: workflow_on_demand
---

# Resident Execution Evidence Contract

Apply `testing_design_principles.md` when evolving verification evidence.
Deterministic check evidence may be reused, but semantic acceptance remains an
independent judge responsibility.

The execution exchange uses `worker_assignment`, `worker_result`,
`judge_assignment`, and `judge_result`. `judge_result` contains the only
semantic verdict payload, defined by `judge_verdict.schema.json`.

Lightweight direct `rexec` review/fix cycles are sequential non-semantic
development review. In an isolated exact-candidate worktree they use the common
worker schemas. In a normal shared workspace, the resident worktree and commit
bindings do not apply, so `rexec` uses its ephemeral direct-review projection
without weakening or imitating the resident format. That projection still
carries the authoritative finalized task definition and its unchanged stable
criteria, applicable rules, the execution-local check projection, fresh
zero-history role identity, current workspace state, changed files,
criterion-level evidence, every required check outcome, blockers, and residual
risks. `rexec` trusts the finalized task semantics and does not revalidate or
reconstruct them. The projection contains no semantic verdict or prior-worker
prose.

Assignments are canonical-JSON digest-bound after omitting their own
`assignment_digest`. Results and verdicts bind run, dispatch, assignment
digest, resident identity, repository/worktree or checkout, audit type, and
exact candidate as applicable. Criteria, checks, findings, instances, and
transition IDs are unique and stable.

Workers never emit semantic PASS. Initial completion may report one candidate
identity. Repair completion reports only `previous_commit` and
`current_commit` as its repair-specific payload; the orchestrator recomputes
the candidate and verifies a clean direct-parent transition.

A repair assignment supplies the rejected candidate and the exact immutable
judge-result reference plus SHA-256. It contains no orchestrator-created
finding summary. A delta judge assignment supplies the prior exact verdict
reference, active finding/criterion IDs, both candidates, and the exact Git diff
edge. A strict fresh full-audit assignment contains none of that prior context.

A `PASS`/`ACCEPT` verdict has direct satisfying evidence for every criterion,
passing evidence for every required check, no actionable finding, and a clean
unchanged checkout. A `FAIL`/`REPAIR_REQUIRED` verdict contains canonical
actionable findings. `FULL_AUDIT_REQUIRED` is valid only for a delta audit.
Every semantic initial, required, or integrated complete audit contains exactly
one known evidence/result entry for every assigned criterion/check even when it
does not pass. Delta repair findings and evidence may remain locally scoped.

Every authoritative artifact is completely written and SHA-256 hashed before
its reference enters state. The staged inbox remains a byte-identical,
digest-verified transport copy only. Mutable partial artifacts, paraphrased
verdicts, and stale or contradictory bindings are invalid.
The run-folder assignment is the sole assignment authority; the inbox copy is
never durable evidence.

Candidate-stage deterministic checks use schema-valid `check_evidence`
records bound to the exact candidate tree, normalized procedure digest, exact
executed-argument digest, and environment fingerprint. The record, stdout,
stderr, and produced artifacts
are complete and digest-addressed before the judge assignment references them.
The judge reuses valid evidence and records a rerun reason only for missing,
stale, corrupt, nondeterministic, insufficient, or disputed evidence. Reuse
never substitutes worker prose for mechanical evidence or removes the judge's
semantic review obligation.

Run-scoped verification sources and outputs live in the run's durable evidence
area, remain available through the relevant verdict, and are removed by the
existing cleanup owner only after all references are durable. They never alter
the tracked accepted candidate.

For explicit `rexec --verify`, the existing `judge_assignment` and
`judge_result` schemas apply unchanged. The assignment is one fresh
`initial_full` audit over the exact safely materialized direct candidate and
contains no worker history or prior conclusions. `rexec` validates and surfaces
the canonical result unchanged. It does not record acceptance, repair after the
verdict, or turn direct evidence into accepted execution evidence. Candidate or
source-workspace mutation after materialization invalidates the result.

## Reuse binding

Before inspecting a receipt the execution owner calls
`execution_runtime.reuse_expectations(argv, tags, artifacts)` in the intended
check environment. Supply the approved argument vector, current environment
tags (including relevant toolchain and dependency versions) and complete
repository-relative output paths, excluding stdout and stderr. Put the returned
object in the judge assignment's `check_evidence_refs[].expected` before
sealing the assignment. Never infer expectations from a receipt. Missing
bindings require a fresh run. The assignment preserves the original expectations
for historical validation. A changed request requires a new assignment.
