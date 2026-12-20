---
name: pcreateplan
description: Create or refresh one cohesive saved plan for one FlowSpec chunk through pcreate, pfinalize, and forced-single pplan ownership.
argument-hint: "<flowspec-chunk-folder> [--autopilot] [--dry-run]"
---

# pcreateplan

When configured, apply the relevant sections of `_pflow_shared/portable.md`. Check features.specifications before loading spec contracts.

`pcreateplan` uniquely owns the prompt-to-plan handoff for one existing FlowSpec
chunk. Its inputs are chunk/source/handoff metadata; its outputs are one cohesive
saved plan plus chunk plan-status and registry metadata. It writes FlowSpec
plan-tracking artifacts, but must not decompose the chunk, execute
implementation, compose batches, or invent a local pflow CLI.

Load `_pflow_shared/flowspec_role_prelude.md`,
`_pflow_shared/flowspec_contract.md`,
`_pflow_shared/flowspec_bootstrap_context_contract.md`, and
`_pflow_shared/plan_path_contract.md`.

## Procedure

1. Validate the repository bootstrap, chunk folder, source hashes, handoff,
   criteria, verification hooks, context profile, and current plan status.
2. Use the existing prompt owners in order: `pcreate`, `pfinalize`, then
   `pplan --single`. Chunk decomposition already belongs to FlowSpec.
3. Do not execute implementation work.
4. Require exactly one cohesive saved plan and validate it with
   `pplan/scripts/validate_plan_shape.py --check-lifecycle-proof`.
5. Record only `plan_path`, hashes, context profile, owner statuses, validation
   evidence, lifecycle state, timestamps, and blockers in `plan-status.yml` and
   `plan-registry.yml`.
6. Verify direct artifact state and that no run/execution artifact was created.

`--dry-run` reports proposed owner invocations and writes. `--autopilot` may
resolve safe prompt defaults but cannot weaken forced-single planning.

Command Token Invocation: invoke pflow skills through prompt routing, not shell
commands or nonexistent local CLI shims.
