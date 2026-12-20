---
name: pcreateplan
description: Create or refresh one cohesive saved plan for one FlowSpec chunk through pcreate, pfinalize, and forced-single pplan ownership.
argument-hint: "<feature-id> [<chunk-id>] [--autopilot] [--dry-run]"
---

# pcreateplan

When configured, apply the relevant sections of `_pflow_shared/portable.md`. Check features.specifications before loading spec contracts.

`pcreateplan` uniquely owns the prompt-to-plan handoff for one existing FlowSpec
chunk. It reads the derived index and applicable Spec Kit sources. Its only
planning output is one saved plan. It must not decompose the chunk, execute
implementation, compose batches, or invent a local pflow CLI.

Load `_pflow_shared/flowspec_role_prelude.md`,
`_pflow_shared/flowspec_contract.md`,
`_pflow_shared/flowspec_bootstrap_context_contract.md`, and
`_pflow_shared/plan_path_contract.md`.

## Procedure

1. Run `python -B .agents/skills/_pflow_shared/scripts/speckit.py status FEATURE`.
   Require a current index and no blockers. Select one chunk (ask if ambiguous).
   Check its owned IDs, task dependencies, applicable technical decisions,
   constitution and verification hooks. Preserve their meaning in the handoff.
2. Use the existing prompt owners in order: `pcreate`, `pfinalize`, then
   `pplan --single`. Chunk decomposition already belongs to FlowSpec.
3. When parallel staging is intended, supply reviewed ownership and check
   boundaries to pplan for the Batch Child Metadata section required by
   `_pflow_shared/batch_child_metadata_contract.md`. A child remains cohesive.
   Do not execute implementation work.
4. Require exactly one cohesive saved plan and validate it with
   `pplan/scripts/validate_plan_shape.py --check-lifecycle-proof`.
5. Require the Spec Kit Trace and criteria links in the FlowSpec contract.
   Recheck status and require planned coverage for this chunk. Report the
   validated plan path, digest and outstanding dependencies.
6. Verify direct artifact state and that no run/execution artifact was created.

`--dry-run` reports proposed owner invocations and writes. `--autopilot` may
resolve safe prompt defaults but cannot weaken forced-single planning.

Command Token Invocation: invoke pflow skills through prompt routing, not shell
commands or nonexistent local CLI shims.
