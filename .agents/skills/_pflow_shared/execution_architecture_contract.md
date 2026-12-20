---
canonical_path: .agents/skills/_pflow_shared/execution_architecture_contract.md
domain: pflow_execution_architecture
load_tier: workflow_on_demand
---

# Resident Exact-Candidate Execution Contract

This file is the semantic owner for cohesive execution and for the child loops
inside independent-batch execution.

## Authority and routing

The orchestrator is the sole team manager, semantic state writer, and message
router. Workers and judges never communicate directly. They return structured
results only to the orchestrator and receive every subsequent assignment only
from it. The orchestrator never implements a repair, manufactures evidence or
PASS, or reinterprets, summarizes, sanitizes, selectively omits, or repairs a
judge verdict.

The owner-scoped resident `peditjson` process is mechanical only. It validates
and atomically publishes complete documents but never chooses a transition.
Workers and judges never receive its owner token or run-state write authority.

`run.json` is authoritative. Every referenced assignment, result, verdict,
and log is fully written and SHA-256 hashed before its durable reference is
published by expected-digest complete-document replacement. The existing
per-dispatch staged-inbox transport remains byte-identical, digest-verified,
non-authoritative, never an `artifact_ref`, and outside `artifact_refs`.
Result ingestion does not rehash the staged transport copy; it validates the
authoritative assignment instead.

## Resident role lifecycle

One cohesive run creates one logical worker and one logical judge. Both remain
resident, parked, or closed until acceptance or terminal publication. The
orchestrator reactivates the same role for its next turn; parked roles do not
poll, consume active work, or cause speculative role creation.

The run fixes one worker model alias and reasoning effort before initial role
creation. Initial creation and the permitted worker reconstruction resolve and
apply those durable settings with zero inherited history. Ordinary reactivation
does not replace or reconfigure the resident worker. Worker runtime settings do
not alter any judge profile or dispatch.

Ordinary semantic repair rounds under default behavior create exactly one
worker instance and one judge instance. Extra instances are permitted only for:

- one durable-state reconstruction after a failure of that resident role; or
- one fresh judge for each required complete audit when `strict_judge=true`.

Worker and judge reconstruction are independently limited to one attempt. A
failure of the reconstructed logical role terminates the cohesive run. Strict
judge replacement is normal rotation, not recovery, and never replaces the
worker.

## Initial candidate and audit

The resident worker starts from the frozen base in the persistent `impl/`
worktree, creates one clean immutable candidate commit, and returns a
non-accepting `worker_result`. The orchestrator recomputes its exact repository,
base, parent, commit, and tree identity from Git.

Before publishing the judge assignment, the orchestrator mechanically runs
the plan's applicable deterministic `candidate` checks on that exact clean
candidate. Each execution produces a schema-valid immutable `check_evidence`
record. An existing record may be reused only when its candidate tree,
procedure digest, executed-command digest, environment fingerprint,
determinism, status, and artifact digests remain valid. `fast` worker
observations are feedback, not a substitute
for candidate evidence. `ci` checks remain explicitly deferred to their named
gate unless the plan's risk decision promotes them.

The initial judge assignment uses `audit_type=initial_full` and a detached,
clean, source-read-only `judge/` checkout at that exact candidate. The resident
judge performs a complete audit of the canonical task, stable criteria ledger,
required checks, applicable instructions, and artifact obligations. Every
complete-audit semantic verdict carries one known evidence entry for every
criterion and one known result for every required check, including a failing or
terminal verdict; delta-only verdicts may remain focused.
The judge consumes valid assigned check-evidence records and always performs
independent semantic review. It reruns a deterministic check only for a
machine-recorded reason: missing, stale candidate, stale procedure, stale
environment, corrupt, nondeterministic, insufficient, or disputed evidence.
Only CI-stage checks may be reported as explicitly deferred rather than passed.

## Canonical verdict authority

`judge_verdict.schema.json` defines the one semantic verdict payload. A
schema-valid `judge_result` contains that payload and maps its decision exactly:

- `ACCEPT` to result status `PASS`;
- `REPAIR_REQUIRED` to result status `FAIL`;
- `FULL_AUDIT_REQUIRED` to the same-named result status; and
- `TERMINAL_FAIL` to result status `BLOCKED`.

`INFRA_FAILURE` contains no semantic payload. Every semantic payload is bound
to the exact run, dispatch, assignment digest, judge identity, role instance,
audit type, and candidate identity. Each actionable finding has a stable
finding ID, criterion ID, problem, optional location, expected behavior, direct
observation, and optional advisory repair suggestion. Only the problem,
expected behavior, and direct observation are authoritative repair obligations.

The orchestrator validates all bindings and status/decision consistency,
materializes the complete `judge_result`, verifies its SHA-256, records that
exact result as the verdict artifact, and publishes its immutable reference.
Malformed, stale, contradictory, candidate-mismatched, or mutated verdicts are
rejected. There is no sanitized or paraphrased findings contract.

## Focused repair transition

For `REPAIR_REQUIRED`, the orchestrator parks the judge and reactivates the
resident worker with the rejected candidate plus the exact verdict artifact
reference and digest. The worker makes only the focused repair, preserves
already-correct behavior, and commits a new immutable candidate. Its repair
payload contains exactly:

```json
{
  "previous_commit": "C1",
  "current_commit": "C2"
}
```

The common `worker_result` envelope retains run, dispatch, assignment-digest,
repository, worker identity, role instance, worktree, mode, and expected-parent
bindings. Before judge dispatch the orchestrator verifies that both commits
exist, `C1` is exactly the rejected candidate, and `C2` is a new strict linear
descendant of `C1`. The non-empty `C1..C2` repair range may contain one or more
ordinary commits, but no merge commit; the rejected anchor must remain in the
published history. Intermediate repair commits are implementation checkpoints,
not separately judged candidates. The implementation worktree must be clean at
the immutable published `C2`; the semantic-repair budget and deadline must
permit continuation; and all durable artifacts must be complete and hashed.
Invalid transitions never reach a judge. The complete range counts as one
semantic repair attempt regardless of its commit count.

## Delta and required complete audits

After a valid repair the orchestrator reactivates the resident judge with
`audit_type=delta`, the previous and current candidates, the prior exact verdict
reference, active finding and criterion IDs, stable criteria/check context, and
the exact cumulative `git diff C1..C2` command. The judge assesses resolution of
prior findings and relevant local regressions against the final `C2` candidate;
individual commits in the repair range do not receive separate verdicts.

Delta decisions are `ACCEPT`, `REPAIR_REQUIRED`, `FULL_AUDIT_REQUIRED`, or
`TERMINAL_FAIL`. Initial and required complete audits permit only `ACCEPT`,
`REPAIR_REQUIRED`, or `TERMINAL_FAIL`. A local, bounded repair may be accepted
from sufficient delta evidence without an automatic complete re-audit.

When a delta returns `FULL_AUDIT_REQUIRED`:

- default behavior reactivates the same resident judge for
  `audit_type=required_full`; or
- `strict_judge=true` closes the resident judge and creates a fresh judge for
  an independent `required_full` audit.

A strict fresh judge receives the canonical task, stable criteria/checks,
instructions, artifact obligations, frozen base, exact candidate, and detached
checkout. It receives no prior verdict, findings, delta rationale, repair
history, or prior conclusions. A failing strict judge publishes the canonical
verdict and becomes resident for the next repair. Each later
`FULL_AUDIT_REQUIRED` rotates again under the same rule.

## Acceptance and exact identity

The orchestrator accepts only when the current Git commit/tree still matches
the candidate, the immutable assignment/result pair and all bindings validate,
the status is `PASS` with decision `ACCEPT`, every criterion and required check
has direct satisfying evidence, there is no actionable finding, and the
detached checkout is unchanged. Worker claims, summaries, logs, timing, cleanup,
or orchestrator prose never authorize acceptance.

## Durable state, recovery, and idempotency

Current writes use `state_version=2` and explicitly persist `strict_judge`,
`worker_model`, and `worker_effort`. Readers interpret their absence in legacy
state as `false`, `sol`, and `medium`, respectively. State records resident
logical and instance identities, role states, reconstruction/rotation counts,
candidate transition, verdict reference/digest, findings, audit type/decision,
separate retry counters, timings, deadline, lifecycle events, and terminal
reason.

Lifecycle transition IDs are content-stable and unique. Replaying the same
durable transition is a no-op; reusing its ID with different content is invalid.
This applies to role creation/reconstruction/replacement, dispatch, artifact
publication, repair, audit, acceptance, and terminal publication. Recovery
uses only durable state, Git, and immutable artifacts, never conversational
memory. Dirty, divergent, or ambiguous worktrees are retained and terminate or
block according to the existing safety policy. A clean interrupted repair may
be recovered when its HEAD is a merge-free linear descendant of the rejected
candidate; a clean interrupted initial attempt remains recoverable only as one
direct child of its assigned base.

Every role instance has exactly one durable creation, reconstruction, or strict
replacement transition. Active dispatch and role-history records reference the
exact content-stable dispatch transition. The current verdict records its
dispatch and judge-instance bindings and follows that dispatch in the event
order. Acceptance and terminal publication occur once, and terminal publication
is the final event. A running state whose update timestamp is past its deadline
is invalid and resumes by publishing deadline termination, not by dispatching a
role.

Infrastructure retries and semantic repairs retain separate counters and
budgets. Role reconstruction does not consume semantic-repair authority;
judge-requested repair does not consume infrastructure retry authority.
Dispatch, routing, parked, waiting, repair, delta-audit, full-audit,
artifact-publication, and validation timing remain distinguishable.

## Independent batches

Each child is a separate cohesive owner governed by this resident lifecycle.
`pexecbatch` persists the effective `strict_judge`, `worker_model`, and
`worker_effort` in parent state. It passes the worker settings as explicit
flags to every child `pexecplan`; child runs must persist matching values.
`--strict-judge` also propagates through every child assignment/summary and
child `execution_run`; mismatches fail validation. Worker settings affect only
implementation-worker creation and reconstruction, while strict judging
changes only child required-full judge replacement.

After all children pass, the batch still integrates exact child commits in
declared order and performs its separate fresh `integrated_full` audit. Batch
strictness never changes that integrated-audit contract. The integrated
`judge_result` remains the sole semantic verdict authority for batch acceptance.

## Runtime roots

```text
prompts/<group>/runs/<run-id>/
  run.json
  assignments/
  results/
  logs/

prompts/.pflow/wt/<short-run-id>/
  inbox/<dispatch-id>/assignment.json
  impl/
  judge/
```

The judge checkout exists only during an audit. Runtime roots remain ignored
and absent from candidate trees; durable execution authority lives in files and
Git, not resident conversational memory.
