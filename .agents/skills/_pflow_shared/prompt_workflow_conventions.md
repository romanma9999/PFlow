---
canonical_path: .agents/skills/_pflow_shared/prompt_workflow_conventions.md
domain: pflow_workflow_contract_routing
load_tier: workflow_on_demand
---

# Pflow Workflow Contract Router

This file routes shared prompt-workflow rules without co-loading unrelated
ownership and maintenance material. Load only the owner needed by the active
boundary:

| Active concern                                       | Canonical owner                                |
| ---------------------------------------------------- | ---------------------------------------------- |
| Command-token routing and prompt-definition behavior | `_pflow_shared/prompt_definition_core.md`      |
| Selected auto-application safety                     | `_pflow_shared/auto_application_contract.md`   |
| Role authority and pflow maintenance                 | `_pflow_shared/role_ownership_contract.md`     |

Role-local skills should reference the specific owner directly. Use this router
only when the active concern is not yet known; do not load both owners by
default.
