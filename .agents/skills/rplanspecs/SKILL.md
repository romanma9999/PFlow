---
name: rplanspecs
description: Plan approved managed features, prepare a verified execution stage and optionally delegate it to rexecspecs.
argument-hint: "[--dry-run|--no-dry-run] [--exec|--no-exec] <feature-id>..."
---

Resolve workflow options through `_rflow_shared/flag_contract.md` before acting.

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

# Plan managed features

Apply Command Token Invocation and `_rflow_shared/portable.md`. Require
features.specifications. Load the shared FlowSpec role prelude,
`_rflow_shared/flowspec_contract.md`, `_rflow_shared/library_contract.md`,
`_rflow_shared/specexec_contract.md` and the independence contract.

## Preflight

Run the configured interpreter from the root with the exact skill arguments.

```sh
python -B .agents/skills/_rflow_shared/scripts/speckit.py plan FEATURE [FEATURE ...] [--dry-run | --exec]
```

Each positional token identifies a selected feature. Never infer a stage name.
Reject legacy stage prefixes, unknown flags, duplicates and conflicting modes
before writes. If an old stage name could also be a feature, confirm the
intended feature list before proceeding. Stop on ambiguity or blockers.
Review the source decision, governance, IDs and cross-feature prerequisites.
Never use planning as approval to change product requirements.

## Preparation

1. Follow **Index synchronization** in dependency order. Review dependencies
   against tasks, design inputs, contracts and actual consumers. Resolve
   missing relationships and exclusive resources before continuing.
2. Reuse current plans. For missing or stale plans follow
   **Internal chunk planning** in the FlowSpec contract after impact review. Require every
   selected chunk to pass `validate_plan_shape.py` and have current coverage.
3. Order dependencies across waves. Use sequential waves by default. Group
   independent chunks only with reviewed `batch-source-order.yml` and
   `independence-assessment.yml` per the SpecExec contract. Never infer
   independence from task flags, available models or capacity.
4. Preview the shared stage helper with the same features and reviewed grouping.
   In `--dry-run` perform only read-only checks throughout. Report proposed
   synchronization, plans, dependencies, waves and missing inputs. Stop before
   any writing invocation, plan generation, evidence creation or execution.
5. Follow **Semantic consistency analysis** in the SpecExec contract.
   For analysis_required, review every RFlow plan and run pinned Spec Kit
   Analyze for eligible native features. Report findings and decisions even
   on reuse. Stop on blockers, including incomplete review.
6. Publish or reuse the cleared preview per the SpecExec contract.
   Report the verified stage path, stage_sha256, coverage and next command.
   Without `--exec` stop here.

## Execution handoff

Only in execute mode, require the returned handoff and delegate once to
`rexecspecs <verified-stage-path>` with the exact returned digest. Require matching resolution and all execution
preflights. Preserve the executor's blocked, interrupted or completed outcome.
Do not run `rcreatebatch` or `rexecbatch` directly, implement, or start another
execution when a handoff fails.
