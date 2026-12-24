---
name: rexecspecs
description: Execute a staged SpecExec plan wave by wave, delegating each independent multi-child wave through rcreatebatch and rexecbatch.
argument-hint: "<feature-id>... [--dry-run|--no-dry-run] | <stage-path> [--dry-run|--no-dry-run] | resume <feature-id-or-run-path> | wave <wave-id> <feature-id-or-stage-path> [--dry-run|--no-dry-run] | chunk <chunk-id> <feature-id-or-stage-path> [--dry-run|--no-dry-run]"
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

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
and `_rflow_shared/independence_contract.md`.

## Procedure

1. Resolve exact arguments with
   `python -B .agents/skills/_rflow_shared/scripts/speckit.py resolve <arguments>`
   before any writes. For an internal handoff require the supplied stage
   path and digest to match. Follow the SpecExec contract for selection,
   run reservation and recovery. On offer_resume, already_completed or
   review_overlap report existing runs and stop for explicit user direction. On preview show the selected scope,
   predecessor checks, order and would-run commands, then stop.
   On resume recover the exact recorded selection, evidence and digest.
   For a new authorized run use the begin helper and require started.
   Before each wave, resume and final publication, run the same helper with
   `resume STAGE --expected-sha256 DIGEST` using the original run digest.
   Stop on missing evidence, changed sources, plans or proof. Never substitute
   a newly computed digest. Return stale features to planning for review.
   Never refresh an index during execution or resume. Validate the staged
   SpecExec plan, source hashes, ordered wave dependencies,
   copied cohesive plans, semantic analysis report and copy, source order,
   and independence evidence.
2. Execute only the selected scope. Process waves sequentially. A wave starts only after every predecessor wave
   passes.
3. For a single selected chunk use step 4 only for that chunk. For a full
   multi-child wave use the verified wave's `max_concurrency` as
   `<wave-safe-max>`. Keep its independence proof unchanged if capacity
   forces serialization. In one fresh isolated wave worker invoke:

```text
!! rcreatebatch <wave-folder>
!! rexecbatch --max-concurrency <wave-safe-max> <wave-folder>/batch-index.md
```

4. For a one-child wave, invoke `rexecplan <copied-plan-path>`.
5. Never execute child plans directly from the SpecExec orchestrator.
6. Preserve source feature and case IDs in the wave ledger and execution evidence.
7. Ingest only structured terminal evidence, update coverage, and stop later
   dependent waves after failure/blocking/independence invalidation.
8. Produce archive-readiness only after all selected waves pass.

`--dry-run` validates and reports the exact wave order and would-run commands
without writing execution artifacts.

Command Token Invocation: invoke skills through prompt routing, not shell
commands or local rflow CLI shims.
