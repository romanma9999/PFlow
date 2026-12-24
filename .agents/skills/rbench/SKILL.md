---
name: rbench
description: Explicitly run the isolated rflow correctness/performance benchmark controller and dispatch its requested roles.
argument-hint: "simple|hard|extra-hard|all|compare|tune [options] [--model <worker-alias>] [--effort <low|medium|high|xhigh|max|ultra>]"
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

# rbench

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below. Check features.benchmarks first.

Benchmark design follows
`../_rflow_shared/testing_design_principles.md`: grade outcomes rather than
implementation paths, separate deterministic and semantic evidence, preserve
raw trials, and require repeated comparable observations before making
reliability or wall-time claims.

Use this skill only when the first routed command token is explicitly
`rbench`. Never invoke it from normal tests, CI, discovery, planning,
execution, verification, or another implicit workflow.

Load `../_rflow_bench/README.md`, then validate the frozen definitions with:

```text
python .agents/skills/_rflow_bench/scripts/controller.py validate
```

Supported user forms are:

```text
rbench simple|hard|extra-hard|all [--candidate <git-ref>] [--repetitions <n>] [--timeout-seconds <n>] [--max-concurrency <n>] [--model <worker-alias>] [--effort <low|medium|high|xhigh|max|ultra>]
rbench compare --matrix <file> [--baseline-result <result>] [--model <worker-alias>] [--effort <low|medium|high|xhigh|max|ultra>]
rbench tune --search-space <file> [--baseline-result <result>] [--model <worker-alias>] [--effort <low|medium|high|xhigh|max|ultra>]
```

Parse `--model` and `--effort` before controller state creation or role
dispatch. Each is optional and may appear once; reject missing, duplicate, or
unsupported values. They accept the same aliases and efforts as `rexecplan`.
When omitted, retain the selected benchmark configuration's execution-worker
settings. When supplied, override only `direct_executor` and
`implementation_worker`; never change planner, orchestrator, judge, grader, or
controller envelopes. Forward the selected values to the corresponding
controller `start`, `compare`, or `tune` invocation.

Start the controller, request exactly one `next-action`, and perform
the requested role dispatch through the authorized host adapter. Controller scripts never dispatch
agents. Pass only the emitted assignment to a fresh role; never add evaluator
references, expected routes, graders, or thresholds. Ingest the structured
evidence file exactly as written by the assigned role; never wrap, repair, or
normalize its fields in the dispatcher. On the controller's single bounded
recovery response, request a corrected handback from the same role without
rerunning task work. Then continue until the controller reports a terminal
result or requests another action.

Immediately before each role dispatch, start the controller's
`watch-evidence <run> --ingest-on-receipt` command in the terminal and keep it
active through handback. Watch-only plus explicit `ingest` remains a supported
compatibility path. In event-driven mode, use the structured ingestion outcome
and do not ingest the same receipt again.
The role must use the emitted `reditjson_publication` scope and configured
runtime to start and request the resident worker through the declared
`reditjson_client.py`; `reditjson_worker.py` remains the sole protected JSON
writer. Direct writes to `evidence_output_path` are invalid. Ingest only bytes
whose controller-owned receipt matches; a pre-deadline receipt remains valid
when dispatcher ingestion is delayed, while unreceived or replaced bytes are
late or invalid.

Every new controller run creates exactly one ignored diary at
`.agents/skills/_rflow_env/<run-id>-rbench-diary.md`. Later controller actions
reuse it. Do not create, move, summarize, or normalize a diary in the
dispatcher. Before final reporting, require `validate-diary --terminal` and
report its path, size, and SHA-256.

Use the exact model, effort, and role envelope emitted by the controller. The
execution assignment's `worker_model` and `worker_effort` are distinct from
the outer orchestration envelope. If a declared combination or platform
capacity is unavailable, record it as `unsupported`; never substitute. Simple
mode dispatches plain `rexec` directly on the exact stored finalized prompt,
using the emitted worker model as the direct agent's model and the emitted
worker effort as its reasoning effort; it never invokes `rplan` or creates a
planning handoff. Hard and extra-hard modes send the stored finalized prompt
to `rplan`; their subsequent dispatch is determined only by its validated
route. Invoke `rexecplan` or `rexecbatch` with the assignment's exact
`--model <worker_model>` and `--effort <worker_effort>` values. Do not apply
those settings to the cohesive-plan or batch orchestrator, any judge, or the
integrated audit.

The simple direct benchmark route invokes plain `rexec`; it does not add
`--verify` or `--fix-cycles`. Omission of `--fix-cycles` uses the normal
implicit-auto decision after the main pass and checks: `run` selects one fresh
sequential review/fix cycle and `skip` selects none. A selected cycle is
non-semantic and does not consume the semantic-repair budget. If the controller
work deadline cannot accommodate a selected cycle, return the existing blocked
or timeout result instead of silently omitting it.

When the controller reports `capacity_wait`, do not start action timing or
substitute an envelope. Reap completed nodes when supported; otherwise wait or
use the controller-declared deterministic capacity. Preserve requested,
planned, achieved, available-slot, and slot-wait telemetry.
Also report deterministic wave count, honest serialization, completed-node
reaping when supported, and whether capacity affected wall time or eligibility.
Infrastructure retry and semantic-repair counters must stay within their
separate assignment budgets; neither counter may consume the other's budget.
Emit one structured `lifecycle_events` item for every reported infrastructure
retry or semantic repair and for any nonzero capacity wait; the controller
records each as its own diary entry.

Controller-owned grading occurs after timed rflow work. Execute the emitted
`command_argv` directly when supported; the accompanying command string is the
paste-ready equivalent. Never expose or copy
`cases/*/reference`, `rubric.json`, oracle scripts, graders, schemas, or
correctness thresholds into a disposable case repository or role assignment.
Only controller results may qualify timing. Candidate telemetry is diagnostic
and cannot authorize correctness or primary timing.

Official status requires the controller's reference-isolation preflight and
fresh full-repetition confirmation. Otherwise report `provisional`, `bounded`,
`unsupported`, or `invalid` exactly as emitted. Never call a search result
optimal unless the controller proves exhaustive coverage.
