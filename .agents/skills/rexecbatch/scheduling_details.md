# Capacity-Aware Scheduling

Compute safe effective capacity as `min(user cap, independence-safe cap,
platform capacity)`. For planned concurrency apply `concurrency_limit` from
`rflow_config.py` to that value, the configured project maximum and observed
live slots. Unknown slots add no cap. Apply
platform backpressure without persisting role-phase capacity bookkeeping. Each
child owns isolated mutable state and has at most one active resident role turn.
Parked worker/judge roles do not poll or consume active capacity. The batch
worker owns only batch JSON; each child owns only its cohesive run JSON.
Persist requested, safe, platform, available, planned, and achieved capacity
with slot-wait milliseconds, degradation, deterministic wave count,
serialization, reaping support/use, wall-time impact, eligibility impact, and
a structured reason. Reap completed nodes when supported; otherwise use
deterministic source-order waves and report serialization honestly. A zero-slot observation records
`spawn_capacity_blocked` and waits outside role timing.
At each scheduling boundary, fill the remaining effective capacity in declared
source order from nonterminal children that have no active role turn. Reactivate
their resident role instead of creating an ordinary repair replacement. This
selection is ephemeral scheduler input, not another persisted execution-state
dimension. Propagate the parent's exact `strict_judge` boolean at every child
creation and resume boundary. Pass the parent's durable `worker_model` and
`worker_effort` as explicit `--model` and `--effort` flags at every child
`rexecplan` creation or resume boundary; do not use them for non-worker roles.
