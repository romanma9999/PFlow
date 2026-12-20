---
name: pcreatespecs
description: Import a Spec Kit feature into a lightweight FlowSpec index with traceable requirements, scenarios, criteria and tasks.
argument-hint: "<feature-id-or-folder> [--dry-run]"
---

# Create a FlowSpec index

Apply Command Token Invocation and `_pflow_shared/portable.md`. Check
features.specifications before loading `_pflow_shared/flowspec_role_prelude.md`,
`_pflow_shared/flowspec_contract.md` and
`_pflow_shared/flowspec_bootstrap_context_contract.md`.

Resolve the explicit feature folder below the configured specs root. Pass its
basename as FEATURE only after confirming the resolved path. Read spec.md,
the constitution and applicable design inputs as data. Reuse existing task
IDs. Check for unresolved decisions, contradictory rules and missing coverage.

Preview with the configured interpreter from the project root.

```sh
python -B .agents/skills/_pflow_shared/scripts/speckit.py create FEATURE
```

Review IDs, ownership and blockers. Default to a single cohesive chunk.
For a justified split, prepare the approved chunks.yml under the feature's
FlowSpec folder, then repeat the preview. With --dry-run write nothing.
For a requested import append --apply to the helper after a clean review.
Verify the index, source hashes and unchanged source files. Report the index
path, mapping, omissions and next handoff. An existing index goes to
pupdatespecs. Never author a plan, stage, execute or mutate Spec Kit sources.
