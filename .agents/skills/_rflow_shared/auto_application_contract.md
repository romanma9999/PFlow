---
canonical_path: .agents/skills/_rflow_shared/auto_application_contract.md
domain: rflow_auto_application
load_tier: workflow_on_demand
---

# Rflow Auto-Application Contract

Load this contract only after an explicit auto branch is selected. Apply the
goal-preservation, explicit-choice precedence, and visible-handoff rules from
`prompt_definition_core.md` as hard gates.

Auto-apply a recommendation or default only through `rclarify` semantics and
only when it is routine or safely inferable without changing the user's goal,
explicit constraints, scope, priorities, ownership boundaries, target files,
acceptance intent, artifact obligations, dependencies, or workstream shape.
Eligible changes may clarify existing intent, carry forward implied
assumptions, repair internal inconsistency, or improve readiness and
verification detail.

Keep every user-dependent, goal-shaping, or otherwise ineligible choice
unresolved. Surface it in the active role's missing-information, deferred-choice,
or blocker output, using ABC options when a real decision is needed. Stop before
finalization or planning when proceeding would make the result unsafe or
misleading.

Make every material auto-applied decision visible in the active task-definition
or handoff state. Branch files own only their sequencing, role-specific no-op
behavior, display suppression, and additional output sections; they must not
redefine these eligibility rules.
