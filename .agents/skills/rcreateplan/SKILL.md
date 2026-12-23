---
name: rcreateplan
description: Create or refresh one cohesive saved plan for one FlowSpec chunk through rcreate, rfinalize, and forced-single rplan ownership.
argument-hint: "<feature-id> [<chunk-id>] [--autopilot] [--dry-run]"
---

# rcreateplan

Apply `_rflow_shared/library_contract.md` for managed impact review and context-sized chunk suggestions. Preserve confirmed decisions.

When configured, apply the relevant sections of `_rflow_shared/portable.md`. Check features.specifications before loading spec contracts.

`rcreateplan` uniquely owns the prompt-to-plan handoff for one existing FlowSpec
chunk. It reads the derived index and applicable Spec Kit sources. Its only
planning output is one saved plan. It must not decompose the chunk, execute
implementation, compose batches, or invent a local rflow CLI.

Load `_rflow_shared/flowspec_role_prelude.md`,
`_rflow_shared/flowspec_contract.md`,
`_rflow_shared/flowspec_bootstrap_context_contract.md`, and
`_rflow_shared/plan_path_contract.md`.

## Procedure

1. Follow **Index synchronization** in the FlowSpec contract before planning.
   Require a current index and no blockers. In a dry run report missing or
   stale inputs without writing. Select one chunk (ask if ambiguous).
   Check its owned IDs, task dependencies, applicable technical decisions,
   constitution and verification hooks. Preserve their meaning in the handoff.
2. Use the existing prompt owners in order: `rcreate`, `rfinalize`, then
   `rplan --single`. Chunk decomposition already belongs to FlowSpec.
3. When parallel staging is intended, supply reviewed ownership and check
   boundaries to rplan for the Batch Child Metadata section required by
   `_rflow_shared/batch_child_metadata_contract.md`. A child remains cohesive.
   Do not execute implementation work.
4. Require exactly one cohesive saved plan and validate it with
   `rplan/scripts/validate_plan_shape.py --check-lifecycle-proof`.
5. Require the Library Trace and criteria links in the FlowSpec contract.
   Recheck status and require planned coverage for this chunk. Report the
   validated plan path, digest and outstanding dependencies.
6. Verify direct artifact state and that no run/execution artifact was created.

`--dry-run` reports proposed owner invocations and writes. `--autopilot` may
resolve safe prompt defaults but cannot weaken forced-single planning.

Command Token Invocation: invoke rflow skills through prompt routing, not shell
commands or nonexistent local CLI shims.
