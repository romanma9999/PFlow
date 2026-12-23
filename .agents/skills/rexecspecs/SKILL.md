---
name: rexecspecs
description: Execute a staged SpecExec plan wave by wave, delegating each independent multi-child wave through rcreatebatch and rexecbatch.
argument-hint: "<prompts/specexec-folder> [--dry-run] | resume <run-folder-or-prompts/specexec-folder> | wave <wave-id> <prompts/specexec-folder> [--dry-run] | chunk <chunk-id> <prompts/specexec-folder> [--dry-run]"
---

# rexecspecs

In managed mode apply `_rflow_shared/library_contract.md` within this role’s existing authority.

Apply `_rflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below. Check features.specifications before loading spec contracts.

`rexecspecs` uniquely owns ordered SpecExec wave execution. Its inputs are a
staged SpecExec plan and wave artifacts; its outputs are wave/run evidence,
coverage, and archive-readiness status. It writes SpecExec run artifacts, but
must not restage chunks, execute child implementation directly, create
dependencies inside a batch, or weaken wave independence.

Load `_rflow_shared/flowspec_role_prelude.md`,
`_rflow_shared/flowspec_contract.md`, `_rflow_shared/specexec_contract.md`,
`_rflow_shared/independence_contract.md`, and
`_rflow_shared/pain_store_contract.md`.

## Procedure

1. Run `python -B .agents/skills/_rflow_shared/scripts/speckit.py verify STAGE`
   using the staged directory name. Bind stage_sha256 to the run manifest.
   Before each wave, resume and final publication, run the same helper with
   `resume STAGE --expected-sha256 DIGEST` using the original run digest.
   Stop on missing evidence, changed sources, plans or proof. Never substitute
   a newly computed digest. Return stale features to planning for review.
   Never refresh an index during execution or resume. Validate the staged SpecExec plan, source hashes, ordered wave dependencies,
   copied cohesive plans, source order, and independence evidence.
2. Execute waves sequentially. A wave starts only after every predecessor wave
   passes.
3. For a multi-child wave use the verified wave's `max_concurrency` as
   `<wave-safe-max>`. Keep its independence proof unchanged if capacity
   forces serialization. In one fresh isolated wave worker invoke:

```text
!! rcreatebatch <wave-folder>
!! rexecbatch --max-concurrency <wave-safe-max> <wave-folder>/batch-index.md
```

4. For a one-child wave, invoke `rexecplan <copied-plan-path>`.
5. Never execute child plans directly from the SpecExec orchestrator.
6. Preserve the same explicit canonical pain-store path across wave handoffs
   outside runtime JSON.
7. Ingest only structured terminal evidence, update coverage, and stop later
   dependent waves after failure/blocking/independence invalidation.
8. Produce archive-readiness only after all selected waves pass.

`--dry-run` validates and reports the exact wave order and would-run commands
without writing execution artifacts.

Command Token Invocation: invoke skills through prompt routing, not shell
commands or local rflow CLI shims.
