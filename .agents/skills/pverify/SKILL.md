---
name: pverify
description: Perform one assigned full or delta exact-candidate audit and return the canonical immutable verdict without editing or accepting.
argument-hint: "<judge_assignment.json> | <task-and-exact-candidate>"
---

# Exact-Candidate Verification

Apply `_pflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below.

Apply `../_pflow_shared/testing_design_principles.md`: preserve independent
semantic review while reusing valid mechanically bound deterministic evidence.

For Spec Kit assignments follow `_pflow_shared/flowspec_contract.md`.
Check candidate-bound evidence against each assigned requirement, story,
scenario, success criterion, contract and constitution obligation. Confirm
the source digest and trace links supplied by the owner. Report missing,
stale or contradictory evidence using the existing verdict rules. Task
checkboxes, structural coverage and prior approvals cannot prove acceptance.

Validate the immutable `judge_assignment` and follow
`judge_runtime_contract.md`. The assignment selects `initial_full`, `delta`,
`required_full`, or the batch-only `integrated_full` audit.

An explicit `pexec --verify` supplies one fresh zero-history `initial_full`
assignment after all implementation and review/fix work. Audit it exactly like
any other complete exact-candidate assignment, return the immutable result, and
do not repair or continue into a resident loop.

For a full audit, assess every supplied criterion, required check, instruction,
and artifact obligation against the exact detached candidate. For a delta audit,
also validate the prior exact verdict/finding state and inspect the exact
previous-to-current cumulative Git diff for finding resolution and relevant local
regressions. A bounded repair may be accepted from sufficient delta evidence;
request `FULL_AUDIT_REQUIRED` when delta evidence is insufficient.

Consume assigned `check_evidence_refs` after validating their candidate,
procedure, environment, and artifact bindings. Rerun only for a canonical
missing, stale, corrupt, nondeterministic, insufficient, or disputed reason and
record that reason. Only `ci` checks may remain explicitly deferred; never
report a deferred check as passed.

Return one schema-valid `judge_result` containing the one canonical
`judge_verdict` payload. Findings must include stable finding/criterion IDs,
problem, optional location, expected behavior, direct observation, and optional
advisory suggestion. Confirm the checkout stayed clean and unchanged.

Return only to the orchestrator. Never message a worker, edit or repair a
candidate, integrate, accept, orchestrate, mutate state/artifacts, access the
JSON worker token, or delegate.
