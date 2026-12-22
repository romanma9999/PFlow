# Resident Role Dispatch

Create `rflow_executor` and `rflow_judge` with zero inherited history once per
cohesive run, then reactivate the same role for ordinary turns. The role receives
only normalized relative Workspace and staged Assignment paths, the
authoritative assignment SHA-256, and its stable profile. Never pass the JSON
worker token, absolute coordinates, or another role's channel.

For initial worker creation and worker reconstruction only, read the validated
`worker_model` and `worker_effort` from cohesive state and invoke
`rflow_executor` with `fork_turns=none`, the mapped runtime `model`, and
`reasoning_effort`. The supported mappings and legacy/default behavior are
owned by `SKILL.md` and the shared execution runtime. These spawn arguments are
runtime configuration, not carrier or assignment content. Ordinary resident
reactivation preserves the existing worker and supplies no replacement model
or effort. Judge runtime settings are unchanged.

Before every role turn, atomically materialize/hash the authoritative run-folder
assignment and use `scripts/worktree_lifecycle.py stage-assignment`. Publish the
dispatch only after the exact transport digest verifies. The staged copy never
enters `artifact_refs` and is removed after ingestion or failure classification.

All role communication returns to the orchestrator. It forwards the exact
immutable judge verdict reference to the worker and builds the judge assignment
from canonical state; worker and judge never message each other.

Resolve `PAIN_STORE_PATH` once from the main workspace before state creation or
resume. Every worker carrier appends that same absolute path as executor-only
out-of-band context, separate from the immutable assignment. This applies to
initial work, repair, ordinary resident reactivation, and the permitted worker
reconstruction. Never serialize it in an assignment, result, `run.json`,
handoff, staged transport, or artifact reference.

Every judge carrier omits `PAIN_STORE_PATH`, pain context, and material events
entirely. This includes the resident initial judge, delta and required-full
turns, strict replacements, reconstructed judges, and terminal `rverify`.
Judge assignments and schemas remain pain-free.

Parking uses the agent runtime's idle state, not active polling. Reconstruct a
failed resident role once from durable state with a recorded new instance ID.
Create a new judge without prior context only for strict required-full rotation
or that one independent failure recovery.
