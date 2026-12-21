---
name: pexecspecs
description: Execute a staged SpecExec plan wave by wave, delegating each independent multi-child wave through pcreatebatch and pexecbatch.
argument-hint: "<prompts/specexec-folder> [--dry-run] | resume <run-folder-or-prompts/specexec-folder> | wave <wave-id> <prompts/specexec-folder> [--dry-run] | chunk <chunk-id> <prompts/specexec-folder> [--dry-run]"
---

# pexecspecs

Apply `_pflow_shared/portable.md` before routing or dispatch. Its host and configuration checks govern the defaults below. Check features.specifications before loading spec contracts.

`pexecspecs` uniquely owns ordered SpecExec wave execution. Its inputs are a
staged SpecExec plan and wave artifacts; its outputs are wave/run evidence,
coverage, and archive-readiness status. It writes SpecExec run artifacts, but
must not restage chunks, execute child implementation directly, create
dependencies inside a batch, or weaken wave independence.

Load `_pflow_shared/flowspec_role_prelude.md`,
`_pflow_shared/flowspec_contract.md`, `_pflow_shared/specexec_contract.md`,
`_pflow_shared/independence_contract.md`, and
`_pflow_shared/pain_store_contract.md`.

## Procedure

1. Run `python -B .agents/skills/_pflow_shared/scripts/speckit.py verify STAGE`
   using the staged directory name. Bind stage_sha256 to the run manifest.
   Before each wave, resume and final publication, run the same helper with
   `resume STAGE --expected-sha256 DIGEST` using the original run digest.
   Stop on missing evidence, changed sources, plans or proof. Never substitute
   a newly computed digest. Validate the staged SpecExec plan, source hashes, ordered wave dependencies,
   copied cohesive plans, source order, and independence evidence.
2. Execute waves sequentially. A wave starts only after every predecessor wave
   passes.
3. For a multi-child wave, in one fresh isolated wave worker invoke:

```text
!! pcreatebatch <wave-folder>
!! pexecbatch --max-concurrency <wave-safe-max> <wave-folder>/batch-index.md
```

4. For a one-child wave, invoke `pexecplan <copied-plan-path>`.
5. Never execute child plans directly from the SpecExec orchestrator.
6. Preserve the same explicit canonical pain-store path across wave handoffs
   outside runtime JSON.
7. Ingest only structured terminal evidence, update coverage, and stop later
   dependent waves after failure/blocking/independence invalidation.
8. Produce archive-readiness only after all selected waves pass.

`--dry-run` validates and reports the exact wave order and would-run commands
without writing execution artifacts.

Command Token Invocation: invoke skills through prompt routing, not shell
commands or local pflow CLI shims.

When shared specifications.task_sync enables completion updates, follow
Optional completion sync in the SpecExec contract for judge binding before
dispatch and verified task updates after acceptance. Otherwise skip sync.
