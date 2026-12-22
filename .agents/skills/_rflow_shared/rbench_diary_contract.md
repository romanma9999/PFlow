---
canonical_path: .agents/skills/_rflow_shared/rbench_diary_contract.md
domain: rbench_diary
load_tier: workflow_on_demand
---

# Rbench Run Diary Contract

Every controller run owns exactly one ignored Markdown diary at
`.agents/skills/_rflow_env/<run-id>-rbench-diary.md`. Creation precedes the
first timed dispatch. Resume appends to the same file. Benchmark diaries are
not pain records and do not change the pain store's one-final-create rule.

The controller is the mechanical owner. It publishes logically append-only
entries through a lock and atomic full-file replacement. Existing entries are
never removed or edited; corrections are new timestamped entries whose
previous-diary digest binds the history.

Entries record safe run/action identity, envelope, observed and expected
behavior, evidence digests, reasoned decisions, validation, timing and retry
state, qualification, risks, and the next gate. They never contain raw
prompts, transcripts, credentials, patient data, evaluator references,
rubrics, oracle details, graders, thresholds, schemas, or bulky logs.

A terminal run adds one post-mortem covering escaped design weaknesses,
attempts and measured effectiveness, systemic patterns, recommendations,
tradeoffs, residual risks, and external isolation/service/capacity blockers.
Terminal validation cross-checks the run ID and repository-relative path plus
SHA-256 for every referenced action, receipt, evidence handback, result, grade
output, telemetry file, log, and report. It also verifies the required
post-mortem sections, ignored direct-file location, final byte size, and diary
SHA-256.
