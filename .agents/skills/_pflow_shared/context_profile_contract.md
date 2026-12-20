---
canonical_path: .agents/skills/_pflow_shared/context_profile_contract.md
domain: pflow_context_profile
load_tier: workflow_on_demand
---

# Loading Context Profile Contract

Context profiles optimize loading only:

- `lean` starts with role-local essentials;
- `auto` starts lean and escalates on triggers; and
- `full` loads all active-phase contracts and evidence.

Selection is automatic. Use a carried FlowSpec `prompt_budget_profile` when
present; otherwise stamp `auto`. There are no user-facing profile override
flags. `lean` and `auto` both escalate when a trigger applies; `full` still
loads only material for the active phase, not every possible future branch.

Initial loading order is the invoked role, source plan/task or run entrypoint,
compact structured state/results, direct repository evidence, then triggered
shared contracts.

Escalate for independent-batch assessment, artifacts, specifications, external
dependencies, planning conflict risk, malformed evidence, or any uncertainty
affecting planning correctness.

Every saved plan records only `context_profile`, the stamped `lean`, `auto`, or
`full` selector. Execution assignments do not carry profile metadata: initial
zero-history role creation, resident-turn immutable assignments, and the
explicit minimal schema are the isolation mechanism.

Profiles never weaken independence evidence, artifact/spec requirements, or
planning role ownership. This loading `context_profile` is distinct from the
context-continuity risk assessment owned by `direct_route_contract.md`:
profiles optimize what is loaded, while routing risk chooses `pexec` or one
cohesive `pexecplan`. Neither concept establishes batch decomposition.
