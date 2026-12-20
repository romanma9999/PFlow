---
name: pplanspecs
description: Audit FlowSpec chunk plans and stage dependency-ordered waves whose members are mutually independent cohesive plans.
argument-hint: "<flowspec-folder> [--autoplan]"
---

# pplanspecs

When configured, apply the relevant sections of `_pflow_shared/portable.md`. Check features.specifications before loading spec contracts.

`pplanspecs` uniquely owns SpecExec staging. Its inputs are a FlowSpec index,
context/dependency metadata, plan registry, and selected chunks; its outputs are
a validated SpecExec plan, sequential waves, and copied cohesive plans. It
writes staging artifacts only and must not compose batch indexes or execute
waves.

Load `_pflow_shared/flowspec_role_prelude.md`,
`_pflow_shared/flowspec_contract.md`, `_pflow_shared/specexec_contract.md`, and
`_pflow_shared/independence_contract.md`.

## Procedure

1. Validate selected chunks, source freshness, plan metadata, criteria,
   verification hooks, dependencies, exclusive resources, and artifacts.
2. With `--autoplan`, call `pcreateplan` for eligible missing/stale chunks.
3. Require every selected chunk to have one cohesive plan that passes
   `validate_plan_shape.py`.
4. Place dependency predecessors in earlier waves. Cross-wave dependencies are
   explicit and sequential.
5. Within each wave, group only mutually independent chunks. Produce structured
   repository-backed independence evidence for that wave. If independence
   cannot be proven, use a one-child sequential wave or restage the coupled
   chunks as a cohesive FlowSpec chunk; never create dependent batch children.
6. Copy one plan per chunk and write `plan-copy.yml`.
7. Write `batch-source-order.yml` and
   `independence-assessment.yml` for every multi-child wave.
8. Write `spec-execution-plan.yml` with ordered wave dependencies and staging
   blockers.

Do not run `pcreatebatch` or `pexecbatch`.

Command Token Invocation: invoke skills through prompt routing, not shell
commands or local pflow CLI shims.
