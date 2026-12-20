# Direct Execution Loop

Consume the finalized task-definition projection as authoritative, inspect the
repository, implement, run proportionate development checks, and audit the
requested scope in the main pass. Do not perform task-readiness review or
reconstruct acceptance intent. Stop on ambiguous dirty state or an authority
boundary.

Before implementation, load the shared pain-store contract and resolve the
invoking workspace's canonical absolute store path once. Keep qualifying owner
observations transient until their solved/unresolved disposition is known,
then perform one exclusive final create-new write. Aggregate only the returned
path-only event; do not scan the store. A canonical write failure is a blocker
and prevents later review or terminal verification.

## Review/fix cycles

After a successful main pass and its development checks, handle review cycles
according to the parsed mode. An explicit `--fix-cycles N` runs exactly `N`
cycles in strict sequence and is not shortened by a clean result. If the option
was omitted, the implementing agent first makes the following judgment:

```text
At the end of the main implementation pass, decide whether one fresh
review/fix cycle would have meaningful expected value.

Ask yourself:

Based on what I actually encountered while implementing and checking this
task—not on theoretical risks—is there a realistic chance that a fresh capable
agent would find and fix a material correctness, scope, integration,
maintainability, or verification issue? Would I be surprised if it did?

Consider the task as you now understand it, the reasoning difficulty you
actually experienced, assumptions or tradeoffs you made, surprising behavior,
areas where your confidence is based more on judgment than direct evidence,
and whether a fresh perspective is realistically likely to change the result.

Request one additional cycle when you have a concrete material doubt or when
you are genuinely unsure whether another pass is unlikely to improve the
candidate.

Stop after the main pass when the implementation became clear, the resulting
behavior and scope are well supported by the available evidence, and you would
be genuinely surprised if a fresh capable reviewer found a material issue.

Do not request a cycle solely because review is normally beneficial, because
the task is complex in the abstract, or because perfect certainty is
impossible. Complex tasks may stop when their implementation resolved cleanly;
simple tasks may require another cycle when something remains uncertain.
```

Return exactly one compact decision object with `additional_cycle` set to
`run` or `skip` and a concise reason grounded in the actual implementation
experience. The reason is direct development evidence and must not claim or
imply semantic acceptance. Genuine uncertainty selects `run`; generic caution
and theoretical risk do not. A failed or blocked main pass makes no decision.
`run` selects exactly one cycle, `skip` selects zero, and the choice is never
reconsidered after the selected cycle.

Each selected cycle launches a distinct generic worker with zero history
(`history_inherited=false`, `fork_turns=none`). Give it the
authoritative finalized task projection, current workspace state, applicable
rules, the unchanged stable criteria plus the execution-local check projection,
and direct instructions to review every criterion, fix gaps without broadening
scope, and rerun applicable checks. Do not include prior-agent prose,
conclusions, worker results, conversation history, or a semantic verdict.

Pass `PAIN_STORE_PATH` to each fresh review/fix worker only as out-of-band
launch context, separate from the assignment. Require the worker to load the
shared pain-store contract, finalize any qualifying observation before return,
and include `material_events` in `pexec_review_cycle_result` (`[]` when none).
Each event is the canonical path-only `pain_file_created` shape. The absolute
store path, pain content, status, and evidence never enter the result.

The normal shared-workspace carrier uses the ephemeral
`pexec_review_cycle_assignment` projection validated by
`scripts/direct_execution_runtime.py`. Its result is
`pexec_review_cycle_result` with cycle and role identity, status, changed files,
criterion-level direct evidence, every required check outcome, blockers, and
residual risks. Where an existing isolated exact-candidate worktree makes the
common `worker_assignment` and `worker_result` schemas applicable, validate
those contracts and project the same direct evidence. Neither result can emit a
semantic verdict.

Never recursively invoke normal `pexec` from a cycle. Prefer the direct worker
assignment. If the carrier requires a nested skill invocation, it must be
`pexec --fix-cycles 0 <source>` without `--verify`.

Stop immediately after a failed, blocked, invalid, or unsafe cycle. Do not
launch later cycles or verification. Explicit `N` is exact. Auto mode selects
at most one cycle, so neither mode uses clean-cycle early stopping. Cycles are
non-semantic development review, even when clean.

## Terminal verification

Only explicit `--verify` authorizes verification, after all explicit or
auto-selected cycles complete. Materialize the exact final
candidate with a repository-local temporary index and detached checkout so the
user's HEAD, branch history, index, unrelated dirty files, and pre-existing work
remain unchanged. `scripts/direct_execution_runtime.py` owns the safe
materialization and source-workspace fingerprint checks. If task-owned changes
cannot be separated from pre-existing changes, block instead of constructing an
ambiguous candidate.

Write immutable verification artifacts under ignored repository-local runtime
or run paths and outside the candidate tree. Create one complete schema-valid
`judge_assignment` with `audit_type=initial_full`, the authoritative task,
the unchanged stable criteria plus complete available check projection,
applicable rules, exact candidate identity, and a detached clean read-only
checkout. Launch exactly one distinct
fresh zero-history `pverify` agent. Supply no worker history, prior conclusions,
repair context, `PAIN_STORE_PATH`, pain context, or material events. Validate
the assignment, `judge_result`, contained canonical
verdict, checkout cleanliness, and candidate/workspace fingerprints.

Any implementation mutation after materialization invalidates the verdict. A
candidate mismatch, incomplete result, invalid evidence, or infrastructure
failure is blocked verification, never PASS. Surface `PASS`/`ACCEPT` or
`FAIL`/`REPAIR_REQUIRED` exactly as returned. Do not repair after terminal
verification. Retain artifacts until the result reference is durable, then use
the existing safe cleanup policy without modifying the candidate;
`cleanup_exact_candidate` rejects cleanup before durability and retains a dirty
or mismatched checkout for recovery.

Direct execution never creates accepted run state, durable recovery, resident
judge-directed repair loops, or `pexecplan` dependencies.
