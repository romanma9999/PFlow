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
