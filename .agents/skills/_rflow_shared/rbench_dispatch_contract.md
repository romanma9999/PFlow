---
canonical_path: .agents/skills/_rflow_shared/rbench_dispatch_contract.md
domain: rflow_benchmark_dispatch
load_tier: workflow_on_demand
---

# Rbench Dispatch Handback Contract

Apply this contract only when the top-level assignment has
`kind: rbench_role_dispatch`. The assigned role owns one evidence handback and
must atomically write it to the assignment's `evidence_output_path` before
`deadline_at_utc`. Stop implementation, planning, or judging by
`work_deadline_at_utc`; the controller-reserved interval is only for owner
finalization, evidence persistence, and cleanup.

The handback is one JSON object with no wrapper, prose, Markdown fence, or
dispatcher-generated fields. Use exactly these common fields:

- `kind`: `rbench_dispatch_evidence`;
- the assignment's exact `task_key`, `action_sha256`, `phase`, and `role`;
- `status`: one of `completed`, `failed`, `blocked`, `timeout`, or
  `unsupported`;
- repository-relative `artifact_paths` and concise `evidence_refs`; and
- `telemetry` with `phase_ms`; the four `subphase_ms` keys `implementation`,
  `judging`, `batch_scheduling`, and `integration_audit`; `input_tokens`,
  `output_tokens`, `peak_prompt_bytes`, `compactions`, `tool_calls`,
  `agent_dispatches`, `retries`, `queue_ms`, `idle_ms`, and
  `achieved_concurrency`. Use JSON `null` when an observational value is
  unavailable, except `retries`, which is always a non-negative integer.
  Execution telemetry also reports `check_executions`, `check_duration_ms`,
  `duplicate_check_executions`, `evidence_reuse_count`, `judge_rerun_count`,
  `judge_rerun_reasons`, `retained_check_count`, `run_scoped_check_count`,
  `cleanup_failures`, `infrastructure_failures`, and `flaky_outcomes` so
  correctness, duplicate work, and maintenance proxies remain separable.
  Both `loaded_context` and `context_escalations` are nested inside
  `telemetry`, never at the handback top level. `telemetry.loaded_context`
  contains objects with `path` and non-negative integer `bytes`;
  `telemetry.context_escalations` contains objects with `reason_code`.

Every execution-phase assignment contains `worker_model` (`sol` or `terra`)
and `worker_effort` (`low`, `medium`, `high`, `xhigh`, `max`, or `ultra`).
These fields configure only implementation or direct-execution workers. For a
simple direct assignment, the dispatcher creates the direct executor with the
mapped runtime model and the assigned reasoning effort. A cohesive-plan or
batch orchestrator keeps its separately assigned outer model and effort, then
treats `worker_model` and `worker_effort` as explicit `--model` and `--effort`
arguments to `rexecplan` or `rexecbatch`. They never configure a planner,
orchestrator, judge, grader, or integrated audit.

Planning handbacks also contain `selected_route` with exactly `direct`,
`single`, or `independent_batch`. A completed planning handback's
`artifact_paths` contains only the executable route handoff: exactly one direct
handoff JSON for `direct`, exactly one cohesive plan Markdown file for
`single`, or exactly one `batch-index.md` and one
`independence-assessment.yml` for `independent_batch`. Put routing assessments,
source-order documents, diagnostics, and their digests in `evidence_refs`, not
`artifact_paths`.

A completed planning handback also contains `routing_recommendation`, copied
from the validated rplan assessment without reconstruction. It includes the
exact execution invocation, the resolved planner model, recommended reasoning effort, task
complexity, context-continuity risk, assessment confidence, selected workflow
assurance, repository-backed reason, decomposition, and the nullable direct
acceptance advisory. Normal, dry-run, exec, and benchmark planning projections
must agree for the same assessment.

During a planning-phase benchmark assignment, do not execute target-repository
code or invoke project tests, builds, linters, type-checkers, coverage tools,
benchmarks, or application commands. Inspect implementation and test files
statically. Only read-only repository inspection, planning-owned routing and
artifact validators, and the assigned reditjson publication workflow may be
executed. Record project validation commands in the generated handoff or plan
for execution; never run them during benchmark planning.

Execution handbacks also contain all five boolean `authority` fields:
`accepted_semantic_pass`, `authoritative_judge_verdict`, `exact_candidate`,
`all_children_accepted`, and `integrated_audit`. Set them only from the role's
actual authority and immutable run evidence. A completed execution handback
also contains `candidate_identity` with `kind`, `repository_id`, `base_commit`,
`parent_commit`, `candidate_commit`, and `candidate_tree`. Recompute those Git
facts after acceptance or direct development completion. The base must equal
the assignment's `candidate_base_commit`, and the commit must remain reachable
in the assigned repository after role cleanup.

A simple direct benchmark dispatch consumes the assignment's exact stored
finalized prompt path and invokes plain `rexec` without `rplan` or an
intermediate planning handoff. Omitted `--fix-cycles` uses implicit auto mode:
after the successful main pass and checks, record the experience-based `run` or
`skip` decision and concise non-semantic reason. `run` selects exactly one fresh
sequential review/fix cycle; `skip` selects zero. Do not reconsider the decision
and keep terminal `--verify` off. Review/fix cycles are non-semantic development
passes and do not consume or increment the semantic repair budget; count a
selected worker launch in ordinary dispatch telemetry. If the remaining work
interval cannot complete a selected cycle, publish `blocked` or `timeout` under
the existing deadline policy. Never skip a selected cycle to manufacture a
completed handback.

Every direct-executor handback contains `direct_execution` with
`fix_cycle_mode=implicit_auto`, the decision and concise reason, selected and
completed cycle counts, `verify_requested=false`,
`verification_completed=false`, whether the last cycle changed files, and
unresolved risks. A completed direct handback requires zero completed cycles
for `skip` and one for `run`. Missing, invalid, or mismatched decision/count
evidence on a completed handback is a critical failure. A failed, blocked, or
timed-out main pass records `auto_decision=null` with zero selected and
completed cycles because no auto decision is made. Non-direct handbacks use
`direct_execution=null` when the field is present.

Set `candidate_identity.repository_id` to the canonical repository identity,
not a repository basename or worktree path. Compute it with
`execution_runtime.repository_identity(assigned_repository)` from
`.agents/skills/_rflow_shared/scripts/execution_runtime.py`. Equivalently,
resolve `git rev-parse --git-common-dir` against the assigned repository when
Git returns a relative path, convert the result to an absolute normalized path,
and replace backslashes with forward slashes. Linked disposable worktrees must
therefore report the same common-directory identity as their source repository.

Never use verdict values such as `PASS` or lifecycle words such as `complete`
as the handback status. Never copy benchmark references, rubrics, oracles,
graders, controller schemas, or correctness thresholds into the repository or
handback. Return the written evidence path and its SHA-256 to the dispatcher;
the dispatcher ingests that exact file without normalization.
