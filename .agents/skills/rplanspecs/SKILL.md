---
name: rplanspecs
description: Audit FlowSpec chunk plans and stage dependency-ordered waves whose members are mutually independent cohesive plans.
argument-hint: "<stage-id> <feature-id>... [--autoplan] [--dry-run]"
---

# rplanspecs

Apply `_rflow_shared/library_contract.md` for managed impact review and context-sized chunk suggestions. Preserve confirmed decisions.

When configured, apply the relevant sections of `_rflow_shared/portable.md`. Check features.specifications before loading spec contracts.

`rplanspecs` uniquely owns SpecExec staging. Its inputs are a FlowSpec index,
context/dependency metadata, validated plans and selected features; its outputs are
a validated SpecExec plan, sequential waves, and copied cohesive plans. It
writes staging artifacts only and must not compose batch indexes or execute
waves.

Load `_rflow_shared/flowspec_role_prelude.md`,
`_rflow_shared/flowspec_contract.md`, `_rflow_shared/specexec_contract.md`, and
`_rflow_shared/independence_contract.md`.

## Procedure

1. Follow **Index synchronization** in the FlowSpec contract for selected
   features in dependency order. In a dry run report missing or stale inputs
   without writing. Require current indexes before planning or staging.
   Validate selected chunks, source freshness, plan metadata, criteria,
   verification hooks, dependencies, exclusive resources, and artifacts.
2. With `--autoplan` outside a dry run, call `rcreateplan` for eligible missing/stale chunks.
3. Require every selected chunk to have one cohesive plan that passes
   `validate_plan_shape.py`.
4. Place dependency predecessors in earlier waves. Cross-wave dependencies are
   explicit and sequential.
5. Within each wave, group only mutually independent chunks. Produce structured
   repository-backed independence evidence for that wave. If independence
   cannot be proven, use a one-child sequential wave or restage the coupled
   chunks as a cohesive FlowSpec chunk; never create dependent batch children.
6. Review dependencies against tasks.md, plan.md, contracts and the repository.
   Require the index to declare all cross-chunk prerequisites and exclusive
   resources. Resolve missing relationships with the owner and repeat index synchronization first.
7. For each approved parallel wave prepare `batch-source-order.yml` and
   `independence-assessment.yml` per the SpecExec contract. Never assume a
   task flag or model availability proves safety.
8. Preview the following helper with the ordered feature IDs. Add --waves
   only when using the reviewed explicit groups. Append --apply to stage
   `plan-copy.yml`, copied plans and `spec-execution-plan.yml` only after
   successful preflight. Run verify on the result. With --dry-run neither
   invoke writing roles nor create evidence. Report missing inputs.

```sh
python -B .agents/skills/_rflow_shared/scripts/speckit.py stage STAGE FEATURE
```

Do not run `rcreatebatch` or `rexecbatch`.

Command Token Invocation: invoke skills through prompt routing, not shell
commands or local rflow CLI shims.
