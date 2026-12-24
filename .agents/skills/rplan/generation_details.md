---
canonical_path: .agents/skills/rplan/generation_details.md
domain: rflow_plan_generation
load_tier: workflow_on_demand
---

# Cohesive Plan Generation

Apply `../_rflow_shared/testing_design_principles.md` when selecting checks,
stages, and lifecycles. Prefer the cheapest decisive evidence for each risk,
reuse coherent retained coverage, and keep implementation-specific test-scope
choices in prose rather than the machine ledger.

Load this file only when a cohesive standalone or batch-child plan is selected.
`SKILL.md` owns routing;
`_rflow_shared/independence_contract.md` owns decomposition safety; this file
owns the content of a cohesive child or standalone plan.

## Required content

One saved plan must be self-sufficient for a fresh execution chat and include:

- created timestamp and canonical path metadata;
- `## Context Profile` with only the stamped `context_profile` selector;
- exactly one verbatim finalized task-definition projection or one lossless
  authoritative prompt path and SHA-256 reference;
- one canonical `## Criteria Ledger` under
  `_rflow_shared/criteria_terms.md`, with stable criterion/check IDs, direct
  expected observations, evidence classes, verification horizons, execution
  stages, lifecycles, and failure actions;
- an ordered checkbox execution sequence;
- target files/interfaces and repository evidence used to select them;
- parameter, schema, artifact, lifecycle, and specification obligations when
  triggered;
- exact validation commands/checks, pass conditions, and fallback/skip rules;
- plan-owned evidence bindings that reference the finalized Verification
  expectations, plus a final self-review; and
- compact batch-child ownership metadata when the plan is inside an independent
  batch.

Place `## Task Prompt` immediately before `## Criteria Ledger`. Inside it use
one `rflow-task` Markdown fence longer than any fence in the prompt. Insert
the exact prompt bytes between the opening line and the newline preceding
the closing fence. Preserve any final newline in the prompt itself. Alternatively
use a `rflow-task-ref` fence containing only a JSON object with repository-relative
`path` and exact file `sha256`. Both forms resolve to the same task. Use the
same convention in integrated batch indexes. Child-local prompts use their own
projected criterion IDs and retain the required parent mappings in the ledger.

Reuse the finalized criterion IDs and semantic conditions unchanged in the
ledger. The plan owns concrete check IDs, procedures, stages, lifecycles,
failure actions, repository targets, and execution steps. Repository context
may explain those additions but must not restate the finalized objective,
scope, criteria, assumptions, or expected evidence. If the repository requires
a semantic task change, stop and return to `rclarify`/`rfinalize`.

Sequential prerequisites and correctness-coupled changes remain steps in this
one plan. Do not convert them into peer plans.

## Lifecycle proof

When the task replaces or removes a supported behavior, add
`## Lifecycle Proof Obligations` with:

- criterion/source;
- public entrypoint;
- current terminal path or behavior;
- intended replacement path or behavior;
- supported callers, aliases, fallbacks, compatibility routes, and
  configurations;
- positive reachability check;
- negative removal check;
- forbidden residual behavior; and
- direct versus supporting evidence classification.

The positive check must start at a supported entrypoint. The negative check must
cover behavioral reachability; a symbol search alone is supporting evidence.

## Batch-child ownership metadata

For an independent child, add the exact `## Batch Child Metadata` section
defined by `_rflow_shared/batch_child_metadata_contract.md`. Its values must
exactly match the independence assessment and batch index.

## Handoff

Run:

```text
python .agents/skills/rplan/scripts/validate_plan_shape.py <plan-path> --check-lifecycle-proof --emit-assignment-projection
```

Preserve the emitted criterion/check IDs exactly in execution handoffs. Do not
report or dispatch an invalid plan.
