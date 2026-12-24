# Capacity and child ownership

Freeze the validated index, assessment byte digest, Git base, deadline and
ordered child summaries. Use each plan_id as child_id, its exact file digest
as plan_sha256, and a unique canonical run_ref under the configured prompts
root. Reserve a distinct run ID for each child. Set scheduled to an empty
list. Before reservation publish current platform and slot observations.
For zero slots record planned=0, one wave per child and reason
spawn_capacity_blocked. Recheck capacity before scheduling. Use only the eligible source-order prefix from resume-point.
Append those IDs to scheduled and start children on fresh authorization only.

Each child uses execution_kind child_plan and parent_batch with the parent
run_ref and child_id. Propagate strict_judge, model and effort. A reservation
survives interruption. Reconcile existing runs before filling slots. Ingest
terminal outcomes, candidates and cleanup from validated child runs. Preserve
failed or blocked evidence. Capacity never changes independence or eligibility.
Report achieved concurrency, serialization, degradation and waiting time.
