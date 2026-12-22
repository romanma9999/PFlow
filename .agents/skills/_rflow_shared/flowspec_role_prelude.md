---
canonical_path: .agents/skills/_rflow_shared/flowspec_role_prelude.md
domain: flowspec_role_prelude
load_tier: workflow_on_demand
---

# FlowSpec Role Prelude

Before action:

1. Apply the repository prompt-prefix guard.
2. Load `_rflow_shared/prompt_definition_core.md` for Command Token Invocation;
   treat that invocation as skill routing, not shell execution.
3. Load the root instructions, FlowSpec contract, bootstrap contract, and the
   active role.
4. Resolve paths inside the repository and inspect direct file state.
5. Run `git status --short` only as supporting context. Git status alone is not
   artifact evidence.
6. Reject local rflow CLI shims and use skill owners directly.
7. Bound folder traversal to the selected FlowSpec/SpecExec roots.
8. Preserve source hashes, owner boundaries, and dry-run no-write behavior.
