---
canonical_path: .agents/skills/_pflow_shared/artifact_contract.md
---

# Artifact Contract

This file owns artifact materialization requirements for pflow skills. Load it when artifact state affects task definition, planning, execution, verification, recovery, or handoff correctness.

## Artifact Materialization Contract
Apply this contract whenever an artifact-trigger appears: a task creates, generates, migrates, deletes, replaces, deprecates, exports, converts, writes, indexes, validates, or intentionally leaves absent local artifacts. Artifact examples include metadata, configs, manifests, indexes, caches, ledgers, schemas, migration outputs, converted files, generated reports, and deleted legacy files.

Use this shared vocabulary instead of redefining it in each role file:
- `artifact-trigger` - wording or scope that makes real workspace artifact state relevant to correctness.
- `required-present` - exact paths or globs that must exist at final locations and be non-empty when meaningful.
- `required-absent` - exact legacy, obsolete, generated, or forbidden paths or globs that must be absent, including ignored or untracked files.
- `canonical validation source` - the prompt, plan, schema, spec, index, manifest, or upstream artifact used to validate artifact contents and location.
- `tracking/ignore policy` - whether each artifact is tracked source, tracked generated output, intentionally ignored output, or intentionally untracked scratch state.
- `real-workspace materialization` - direct final-state evidence from the repository workspace, not just code that could generate the artifact.

Artifact-heavy task definitions and plans must distinguish:
- code/API support for generation;
- generation or migration actually run in the real workspace;
- required artifacts present at final paths/globs;
- required obsolete or legacy artifacts absent at final paths/globs, including ignored or untracked files;
- artifact contents validated against the canonical source of truth;
- tracking/ignore state intentional and recorded.
- cross-plan produced/consumed artifact ownership recorded once, or explicitly marked as a safe overlap.

For batch-capable saved plans, compact `## Batch Child Metadata` is artifact metadata for composition and scheduling, not a duplicate schema owner. Batch runners and validators should use produced/consumed artifact metadata to detect duplicate ownership, unsafe overlaps, and missing handoffs; duplicate claims are PASS-blocking unless the batch explicitly marks the overlap safe.

Required artifact sections should include these minimum fields: exact `required-present` paths or globs, exact `required-absent` paths or globs, materialization command/procedure, validation command/check, canonical validation source, tracking/ignore policy, real-workspace materialization requirement, and whether missing required-present or present required-absent artifacts are PASS-blocking.

Standard generated PASS-blocking wording for artifact-heavy code prompts and plans: "Missing required materialized artifacts, or present forbidden legacy artifacts, are critical verification failures even if all unit tests pass."

Implemented generation logic is not evidence of materialized artifacts. Unit tests using temp fixtures are not evidence of real-workspace artifact state. Git status is not sufficient for ignored files; direct filesystem checks are required when ignored artifacts are in scope.

PASS-blocking severity guidance:
- Critical: missing or stale correctness artifacts such as metadata, configs, manifests, indexes, ledgers, schemas, migration outputs, and deleted legacy files.
- Warning: optional large exports, previews, reports, and scratch outputs when the task allows deferred materialization.
- Info: explicitly deferred artifacts only when the task states materialization is out of scope and correctness does not depend on final artifact state.

Example checks:
- For every required generated manifest, verify the exact final file exists and is non-empty when meaningful.
- Validate generated artifact contents against the canonical source file, schema, or index that owns the artifact.
- Verify obsolete artifact paths are absent, including ignored or untracked state when those paths are in scope.
- Do not treat generator implementation code or temp-fixture tests as proof that real workspace artifacts were materialized.
