---
canonical_path: .agents/skills/_pflow_shared/specexec_contract.md
domain: specexec
load_tier: workflow_on_demand
---

# SpecExec Contract

`pplanspecs` writes `spec-execution-plan.yml`; `pexecspecs` executes it.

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

`pexecspecs` writes a run manifest with selected waves/chunks, current wave,
structured child/wave evidence refs, coverage, blockers, resume state, and
archive-readiness path.

Execute predecessor waves first. For a multi-child wave, a fresh isolated wave
worker routes through `pcreatebatch` then `pexecbatch`; for a single child, route
through `pexecplan`. The canonical pain-store path is passed unchanged as
explicit context and is not registered in run JSON.

Later waves stop after predecessor failure, blocking, or independence
invalidation.

`archive-readiness.md` may report ready only after selected waves pass, source
coverage is complete, structured evidence is valid, and blockers are empty.

## Spec Kit staging and resume

Use `scripts/speckit.py stage STAGE FEATURE [FEATURE ...]`. Stage every
chunk in the selected features. Include prerequisite features. With no
explicit groups, the helper orders individual waves by dependencies.
For independent work, pass a JSON list of ordered groups with --waves.
For example, use `--waves '[["setup"],["alpha","beta"]]'` in a POSIX shell.

A parallel wave requires prior reviewed batch-source-order.yml and
independence-assessment.yml under prompts/specexec/STAGE/waves/wave-002
for the example above. Use plans/01-alpha and plans/02-beta as its child
folders. Cite existing repository files, including the original plans.
Require the exact Batch Child Metadata section from
`_pflow_shared/batch_child_metadata_contract.md` in each child. Check that
the proof matches the actual work, acceptance criteria, checks and current
repository. An invalid proof blocks staging. Use a new stage with sequential
waves if necessary. An existing batch index is never staging input.

The helper records source bindings and item-to-check coverage in each
copies/<chunk>/plan-copy.yml. The ordered manifest hashes the copies and
metadata, source order, assessment and referenced evidence. Every verification
rebuilds from the original inputs, including the constitution when present.
Keep the original stage_sha256 in the run manifest. Verify it with resume
before continuing or publishing results. Missing or changed inputs block the
run. Preserve evidence and stage afresh after review. Do not reuse a stage ID.

Report actual coverage separately from planned coverage. For each item cite
the candidate, criterion, check, evidence and judge decision. Only the execution
owners may publish verdicts. Archive readiness is a report and never moves or
edits Spec Kit artifacts.

## Optional completion sync

Keep Spec Kit sources read-only by default. Only pexecspecs may request
the sync-tasks operation, only for accepted work and only under shared
specifications.task_sync authorization. Before execution, pass the immutable
stage digest, chunk ID and copied plan SHA-256 to each plan orchestrator.
Include exactly one literal instruction in every applicable judge assignment,
substituting these three values in `PFlow stage DIGEST chunk CHUNK plan SHA256`.
Preserve the validator's complete assignment_projection of the criteria ledger.

After verified terminal acceptance, run the following from the project root.

```text
python -B .agents/skills/_pflow_shared/scripts/speckit.py sync-tasks STAGE FEATURE CHUNK RUN --expected-sha256 DIGEST --task T001
```

RUN is the canonical project-relative run.json. Repeat --task for verified
tasks only. For independent waves wait for integrated acceptance and supply
--batch with the parent run.json. Include the batch ID mapping unchanged.
Missing, ambiguous or incomplete evidence blocks synchronization. Never
infer task completion from a checkbox or plan. Never synchronize a preview
of execution. Review the proposed changes. For manual mode obtain explicit
user approval of the specific proposal and append --apply --authorize with
the returned approval digest. Automatic mode permits --apply after the same
verification. Disabled or absent means never write. Preserve the progress
journal with tasks.md. Report any sync failure separately from execution.
