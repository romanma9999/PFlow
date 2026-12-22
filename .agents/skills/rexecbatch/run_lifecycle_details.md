# Batch Run Lifecycle

Publish current `batch_run` state with explicit `strict_judge`, `worker_model`,
and `worker_effort`, validate independence/source order, and schedule child
`rexecplan` owners up to safe capacity. Every child assignment, compact
summary, and child run persists the same strict-judge flag. Every child
`rexecplan` invocation receives the parent's exact `--model` and `--effort`,
and each child run persists matching worker settings. Each child independently
executes the resident worker/judge lifecycle and exposes only terminal summary
evidence to the batch owner.

When all children are accepted, integrate exact commits into `int/` in declared
order. Materialize/hash/stage one fresh `integrated_full` assignment whose
`strict_judge` value is `false` because child strictness does not govern the
separate integrated audit. Accept only its canonical immutable
`judge_result`. Persist terminal outcome before cleanup.
