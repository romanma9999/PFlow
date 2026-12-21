---
name: pinitrepo
description: Inspect, initialize or validate PFlow settings, host integrations and optional Spec Kit feature discovery.
argument-hint: "[list | use NAME | models | show | validate | doctor | update | reset] [--profile ID] [--model ALIAS=ID] [--dry-run]"
---

# pinitrepo

Use this skill to inspect, initialize or update PFlow and its optional spec integration.
Read `_pflow_shared/portable.md` for the host boundary.

Report settings sources, requested and available level, material blockers
and the next correction. Separate disabled, observed unavailable and unknown
capabilities. Load provider-specific instructions only for that provider,
and Spec Kit details only for detection or an explicit specification request.

## Project setup

Use a trusted project interpreter and `.agents/scripts/pinitrepo.py` at the project root.
Start with `--dry-run`. Review project structure, instruction files, Git state,
language and framework indicators, shell, Python, available hosts, models and
tool capabilities. Inspect referenced manifests as data. Do not run discovered
commands. Explain relevant suggestions and ask only about unresolved material choices.

- Plain `pinitrepo` starts a conversational wizard. Run the helper's `list`,
  show the current choice from `show`, and offer the catalog names and a
  custom option. Recommend a matching host if known. Let the user choose
  one configuration and one of its model profiles. Standalone Copilot
  means the GitHub Copilot Windows desktop app. Never infer a switch from
  installed files. For a custom configuration, copy a matching catalog
  entry and profile to new IDs in .agents/configurations and
  .agents/model-profiles, review shared edits, then validate with `list`.
- Translate choices into `use NAME --profile ID` with repeated
  `--model ALIAS=ID` for provider bindings. For example, use
  `vscode-copilot-openweight` with `laguna-nemotron-gemma` to assign
  Laguna to planning and coordination, Nemotron to execution and Gemma
  to review. Resolve exact IDs from the active client's inventory or ask
  for missing IDs. Never infer access from model names or silently change
  providers. Keep keys in the host. Use `inherit` for picker selection.
- Preview the exact command with `--dry-run`. Summarize the affected
  files, effective roles, limits and unknowns. Confirm the wizard selection
  before applying. For explicit requests apply only the requested change.
  Use `models` to inspect assignments or change the profile and bindings,
  `update` to reconcile, and `reset` to clear the choice. Never stage
  pflow.local.yml or personal agents. Report the exact agent names from
  validation. Do not switch during unfinished work.
- Pass through `list`, `show`, `doctor` and `validate` read-only. Run
  `validate` after applying and distinguish host readiness from valid files.
  Use the legacy flags for explicit version 1 requests. For shared policy
  edits preview `--dry-run --patch '<mapping>'` against
  `_pflow_shared/config.schema.json`, then `--update --patch '<mapping>'`.
  Edit commented YAML directly and preserve unrelated settings.
- `--show-config` displays effective non-secret preferences. `--validate`
  checks them. Both are read-only. Never echo credentials or raw private
  command arguments. Pass only verified host observations as described in portable.md.
- Review changed files, verify ignores and role availability, report unresolved
  dependencies, unavailable features and the actual level. Use a second dry run
  to confirm idempotence. With no Python, give manual setup guidance only.

## Optional Spec Kit integration

Follow Command Token Invocation in `_pflow_shared/prompt_definition_core.md`.
Ordinary setup needs no specification tree. New setup detects .specify or
numbered specs/<feature>/spec.md. Preserve explicit feature settings.
For custom roots or a requested opt-in, enable features.specifications and
set specifications.provider to speckit in shared pflow.yml. For a first preview
use the helper's --dry-run with this patch.

```json
{"features":{"specifications":true},"specifications":{"provider":"speckit","task_source":"auto","persistence":"living"}}
```

Consult `_pflow_shared/flowspec_bootstrap_context_contract.md` for optional
root and constitution settings. Report detected metadata, missing features,
legacy settings and governance conflicts. Preserve legacy files and history.
Keep managed setup sections bounded and idempotent. Never automatically
install software, overwrite existing host instructions, create branches,
generate product requirements or start execution. If new Spec Kit authoring
is requested, use the official Specify CLI for the chosen host in a reviewed
checkout, then inspect its diff and reconcile shared instructions. Consuming
existing artifacts requires no Spec Kit installation. Hand off a selected
feature to pcreatespecs or pupdatespecs after validating settings.
