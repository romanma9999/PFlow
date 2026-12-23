---
canonical_path: .agents/skills/_rflow_shared/specexec_contract.md
domain: specexec
load_tier: workflow_on_demand
---

# SpecExec Contract

`rplanspecs` writes `spec-execution-plan.yml`; `rexecspecs` executes it.

## Staged plan

Record:

- source FlowSpec identity/hashes;
- selected and skipped chunks;
- ordered waves;
- cross-wave dependency ids;
- copied plan and metadata paths;
- source-order and independence-assessment paths for multi-child waves;
- coverage and validation summaries;
- status and Staging Blockers.

A wave is either one cohesive chunk plan or a set of mutually independent
cohesive chunk plans. Dependencies occur only between waves.

## SpecExec Execution Run Contract

`rexecspecs` writes a run manifest with selected waves/chunks, current wave,
structured child/wave evidence refs, coverage, blockers, resume state, and
archive-readiness path.

Execute predecessor waves first. For a multi-child wave, a fresh isolated wave
worker routes through `rcreatebatch` then `rexecbatch`; for a single child, route
through `rexecplan`. The canonical pain-store path is passed unchanged as
explicit context and is not registered in run JSON.

Later waves stop after predecessor failure, blocking, or independence
invalidation.

`archive-readiness.md` may report ready only after selected waves pass, source
coverage is complete, structured evidence is valid, and blockers are empty.

## Spec Kit staging and resume

Use the configured interpreter with `-B .agents/skills/_rflow_shared/scripts/speckit.py`
from the repository root for these internal operations.

### Stage

Preview `stage FEATURE [FEATURE ...]` for all selected features including
prerequisites. With no grouping, dependencies determine sequential waves.
For parallel work supply reviewed groups, for example
`--waves '[["setup"],["alpha","beta"]]' --proofs prompts/flowspecs/alpha/proofs`.
Use configured roots. Each parallel group needs a reviewed
`wave-002/batch-source-order.yml` and `wave-002/independence-assessment.yml`
under that proof directory, using its actual wave number. Use
`plans/01-alpha` and `plans/02-beta` for the child folders. Cite stable
repository files, including the original plans. Reuse unchanged proofs.
Require matching Batch Child Metadata, disjoint ownership, complete checks
and independent acceptance. Invalid proof blocks staging. Resolve or
explicitly revise the grouping. Never use a batch index as staging input.

After review repeat the identical helper arguments with `--apply DIGEST`
using the preview's stage_sha256. Only in execute mode also pass `--exec`
on that apply call to return the executor handoff. Accept only prepared or reused. The
generated folder uses a readable feature prefix and a short input digest.
The full input identity and exact manifest digest bind plans, source hashes,
wave order, evidence and planning policy. Dispatch capacity is checked live.
Never overwrite history, repair staged files in place or select by timestamp.
A dry run may report a proposed stage but must never apply or delegate.

### Resolve and reserve

Pass the original execution arguments to `resolve`. Feature selection requires
one verified exact feature set. Otherwise report the blocker and candidate
paths. For no valid stage return to `rplanspecs`. An explicit stage path must
also verify. For wave or chunk selection require accepted evidence for every
predecessor before dispatch. A selected chunk runs only its copied plan via
`rexecplan`. Never expand its scope to siblings or claim integrated acceptance.
A partial run cannot declare the full specification complete.

For a new authorized execution, after capability checks, call
`begin DIGEST <same execution arguments>` using the resolved stage_sha256.
Require action started before dispatch. Bind to the returned run folder.
An existing active run requires resume. A completion record prevents implicit
repetition but does not prove acceptance. Verify its evidence before reporting
success. Only an explicit request to repeat completed work (including a reviewed partial overlap) authorizes the
internal `begin --repeat DIGEST <arguments>`. Stop on unresolved partial work.
Each attempt gets a distinct `runs/<run-id>/spec-run.yml` within the stage.

The SpecExec owner updates that manifest atomically at wave boundaries and
before terminal reporting. Preserve run_id, stage_sha256, selection and scope_sha256.
Record current_wave, evidence references, coverage, blockers and resume state.
Use running or interrupted for resumable progress, failed or blocked for
terminal failures and completed only after the selected scope passes.
On `resume` require a unique resumable record or an explicit run path.
Recover the original selection and validate evidence before continuing.
Never redispatch a completed wave or create a second run on resume.

Use `resume STAGE --expected-sha256 DIGEST` with the original directory
basename and manifest digest before each wave and final publication. Verify
the original inputs, copies, proof and source hashes. On drift stop, retain
evidence and replan. Never substitute a new digest.

Report actual coverage separately from planned coverage. For each item cite
the candidate, criterion, check, evidence and judge decision. Only execution
owners may publish verdicts. Archive readiness never moves or edits Spec Kit
artifacts.
