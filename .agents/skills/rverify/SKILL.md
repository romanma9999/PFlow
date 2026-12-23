---
name: rverify
description: Perform one assigned full or delta exact-candidate audit and return the canonical immutable verdict without editing or accepting.
argument-hint: "<judge_assignment.json> | <task-and-exact-candidate>"
---

# Exact-Candidate Verification

In managed mode apply `_rflow_shared/library_contract.md` within this role’s existing authority.

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

Apply `../_rflow_shared/testing_design_principles.md`: preserve independent
semantic review while reusing valid mechanically bound deterministic evidence.

Check assigned project obligations against approved cases, actual results,
environment and tolerances. Report missing, deferred or stale evidence.
A verdict never advances technology readiness.

For managed assignments follow `_rflow_shared/flowspec_contract.md`.
Check candidate-bound evidence against each assigned requirement, story,
scenario, success criterion, contract and constitution obligation. Confirm
the source digest and trace links supplied by the owner. Report missing,
stale or contradictory evidence using the existing verdict rules. Task
checkboxes, structural coverage and prior approvals cannot prove acceptance.

Validate the immutable `judge_assignment` and follow
`judge_runtime_contract.md`. The assignment selects `initial_full`, `delta`,
`required_full`, or the batch-only `integrated_full` audit.

An explicit `rexec --verify` supplies one fresh zero-history `initial_full`
assignment after all implementation and review/fix work. Audit it exactly like
any other complete exact-candidate assignment, return the immutable result, and
do not repair or continue into a resident loop.

Use `procedure_details.md` for full and delta coverage. Follow
`judge_runtime_contract.md` for receipt reuse and rerun rules. Verify command
arguments against their digest. Require evidence of a matching environment
before reuse. Request `FULL_AUDIT_REQUIRED` when delta evidence is insufficient.
Use `reporting_details.md` for criterion, check and CI deferral reporting.

Return one schema-valid `judge_result` containing the one canonical
`judge_verdict` payload. Findings must include stable finding/criterion IDs,
problem, optional location, expected behavior, direct observation, and optional
advisory suggestion. Confirm the checkout stayed clean and unchanged.

Return only to the orchestrator. Never message a worker, edit or repair a
candidate, integrate, accept, orchestrate, mutate state/artifacts, access the
JSON worker token, or delegate.
