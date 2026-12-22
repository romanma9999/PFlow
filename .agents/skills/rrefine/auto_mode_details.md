---
canonical_path: .agents/skills/rrefine/auto_mode_details.md
domain: rrefine_auto_mode
load_tier: workflow_on_demand
---

# rrefine Auto Mode

Load this file only after `rrefine` has recognized `--auto`. Load or reuse
`_rflow_shared/auto_application_contract.md`.

Perform exactly one complete integrated analysis of the pre-change candidate
and preserve every normal assessment section. After reporting that assessment,
apply eligible recommendations, defaults, and recommended choices once through
the shared contract and `rclarify` semantics. Do not recursively reassess,
rerun `rfinalize`, or proceed to planning.

Keep user-dependent, goal-shaping, unsafe, or otherwise ineligible choices
unresolved. Present their full numbered ABC options under the normal
`### Missing information` section.

Extend the normal output with:

### Auto-applied changes

List every material eligible change applied through the shared contract. Write
`None` when no eligible change was applied.

### Unresolved blockers and choices

List the identifiers and consequences of blockers or choices that remain after
auto-application without duplicating their ABC option text. Write `None` when
none remain.

No-op behavior: when the candidate is clear and execution-ready and no eligible
material refinement exists, report `None` under `Auto-applied changes`.
