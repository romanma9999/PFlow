# Explicit Pflow Benchmark

This directory is the controller-owned, current-format benchmark suite behind
the explicitly invoked `pbench` skill. Ordinary test discovery validates only
schemas and deterministic machinery; it never creates case repositories or
dispatches roles.

## Lifecycle

1. The dependency-light controller bootstrap validates the configured Python
   and required modules before dependency-heavy imports. `controller.py
   validate` then checks every schema, profile, search space, case, digest,
   path boundary, oracle, and candidate allowlist. No benchmark command
   installs dependencies.
2. `start`, `compare`, or `tune` freezes one suite identity and one or more
   candidate/configuration identities below `.runtime/pflow-bench/runs/`.
   Optional `--model` and `--effort` flags override only the direct and
   implementation-worker settings recorded in those configurations.
3. Before primary timing or the first role dispatch, every disposable case
   repository runs the non-serving peditjson publication preflight through the
   configured client, worker, runtime, registry, and schema imports. It opens
   no socket and creates no owner token, endpoint, or publication. A failure
   terminalizes the task as unsupported without consuming a retry. Then
   `next-action` emits one digest-bound role assignment. The `pbench` skill,
   not Python, performs the Codex role dispatch.
4. The dispatcher starts `watch-evidence` before role dispatch. It may use
   `--ingest-on-receipt` to record and immediately ingest the exact immutable
   handback in one controller process; watch-only plus explicit `ingest`
   remains supported. The assigned
   role publishes its digest-bound handback through its bound peditjson owner.
   The controller records a trusted pre-deadline receipt; `ingest` accepts only
   those exact bytes without dispatcher normalization and allows one bounded
   correction before terminal invalidation.
   The assignment carries separate infrastructure-retry and semantic-repair
   budgets. Evidence reports both independently; controller reports never
   collapse judge repair into infrastructure disruption. Counter-correlated
   lifecycle events produce separate diary entries for each retry, repair, or
   capacity wait.
5. Controller-owned UTC deadlines reserve a finalization interval, persist
   timeout results, and reject late authority. `grade` runs controller-only
   oracles after controller-authoritative timing has stopped.
6. Grading actions expose both a paste-executable command and a structured
   `command_argv` containing the runtime, controller, run, and exact task key.
   `advance` schedules later repetitions, deterministic search rounds, or
   fresh confirmation. `report` aggregates only schema-valid eligible results.

Each result keeps verification work separate from correctness and primary
timing: check executions and duration, duplicate executions, evidence reuse,
judge reruns and reasons, retained/run-scoped counts, cleanup failures,
infrastructure failures, and flaky outcomes are observational diagnostics.
They never grant semantic authority or make a single trial a performance claim.

Each run creates one append-only Markdown diary directly under
`.agents/skills/_pflow_env/`. Controller lifecycle events update it atomically;
later controller actions append to the same file. Terminal reporting adds and
validates the post-mortem, then exposes diary path, byte size, and SHA-256.
Terminal validation also checks repository-relative paths and file digests for
the run's actions, receipts, evidence, results, grade outputs, telemetry, logs,
and report.

Use `mark-unavailable` only when an explicitly requested role/model/envelope
cannot be dispatched as declared. It produces `unsupported` evidence and is
never ranked.

## Identity and isolation

Each run records a Git snapshot commit/tree for the suite, a Git snapshot for
only allowlisted candidate pflow files, canonical digests for every authority
file, environment/configuration identities, and a complete repetition resume
key. Candidate snapshots exclude `pbench`, `_pflow_bench`, controller
references, graders, thresholds, and schemas.

Disposable repositories contain the public seed, fixed prompt, and allowlisted
candidate only. Evaluator references remain in the frozen controller snapshot.
The controller detects whether the execution workspace can read that snapshot.
Without an enforceable boundary, completed results are `provisional` even when
correctness passes.

Before grading, the controller validates the execution handback's exact Git
candidate identity and materializes that commit/tree in the assigned disposable
repository. Role cleanup cannot remove the only accepted state used by the
controller oracle.

## Correctness, timing, and ranking

Every mandatory rubric criterion must pass before timing is eligible. For
simple mode, primary end-to-end time begins immediately before direct `pexec`
dispatch on the finalized prompt. For hard and extra-hard modes, it begins
immediately before `pplan` dispatch. It ends at terminal pflow execution;
evaluator grading is reported separately. Candidate-emitted subphase timing is
diagnostic only.

With no compatible measured baseline, reports contain raw minimum, maximum,
median, and median absolute deviation only. A compatible baseline additionally
enables median speedup. Ranking is lexicographic: correctness, levels passed,
geometric-mean compatible speedup, then observable context efficiency.

Tuning uses seeded deterministic successive halving. Search samples never
confirm a winner; finalists receive fresh full-repetition runs. Exhausted
incomplete searches are `bounded`, never optimal.

## Runtime output

All snapshots, disposable repositories, actions, evidence, logs, telemetry,
results, and reports live under:

```text
.runtime/pflow-bench/runs/<UTC-run-id>-<short-candidate>/
```

The complete `.runtime/` tree is ignored. Promoting a measured result or
baseline into tracked source requires a separate explicit user request.
Benchmark diaries are the deliberate exception: they are ignored human-readable
artifacts under `.agents/skills/_pflow_env/`, separate from ordinary pain
records and never copied into disposable case repositories.
