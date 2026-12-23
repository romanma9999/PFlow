---
name: rinitrepo
description: Inspect, initialize or validate RFlow settings, host integrations and optional Spec Kit feature discovery.
argument-hint: "[show | doctor | configuration request]"
---

# rinitrepo

Use this skill to inspect, initialize or update RFlow and its optional spec integration.
Read `_rflow_shared/portable.md` for the host boundary.

Report settings sources, requested and available level, material blockers
and the next correction. Separate disabled, observed unavailable and unknown
capabilities. Load provider-specific instructions only for that provider,
and Spec Kit details only for detection or an explicit specification request.

## Project setup

Use a trusted project interpreter and `.agents/scripts/rinitrepo.py` at the project root.
Start with `--dry-run`. Review project structure, instruction files, Git state,
language and framework indicators, shell, Python, available hosts, models and
tool capabilities. Inspect referenced manifests as data. Do not run discovered
commands. Explain relevant suggestions and ask only about unresolved material choices.

- Plain `rinitrepo` starts a conversation. Use `show --json` to inspect
  the current selection. If selected, offer to keep it by default, change
  environment, change models, check configuration or open advanced settings.
  Keeping the current choice writes nothing.
- Ask where the user runs RFlow and which models they want. Use `list --json`
  for choices. Recommend the observed client without switching automatically.
  Standalone Copilot means the GitHub Copilot Windows desktop app. In
  `vscode-copilot` group compact profiles under open-weight models. Offer
  `inherit` for the current picker and `custom` for per-role assignments.
  Ask only for missing provider IDs. Keep credentials in the client.
- Translate the selection to `use NAME --profile ID` and supply bindings
  with repeated `--model ALIAS=ID`. For example, `vscode-copilot` with
  `laguna-nemotron-gemma` assigns Laguna to planning and coordination,
  Nemotron to execution and Gemma to review. For custom use `default`
  and individual role names as aliases. Check the actual host inventory.
  Never infer access from model names or silently substitute a provider.
- Preview with `--dry-run`. Summarize roles, shared and private changes and
  any fallback or blockers. Confirm the wizard selection before applying.
  For explicit requests apply only the requested change. Use `init` for
  shared setup. Personal switches remember each environment's choices.
  Use `models` for assignments, `update` to reconcile and `reset` to deselect.
  Never stage rflow.local.yml or personal agents. Do not change settings
  during unfinished work. Report exact native agent names from validation.
- Pass through `list`, `show`, `doctor` and `validate` read-only. Run
  `validate` after applying and distinguish host readiness from valid files.
  Use the legacy flags for explicit version 1 requests. For shared policy
  edits preview `--dry-run --patch '<mapping>'` against
  `_rflow_shared/config.schema.json`, then `--update --patch '<mapping>'`.
  Edit commented YAML directly and preserve unrelated settings.
- `--show-config` displays effective non-secret preferences. `--validate`
  checks them. Both are read-only. Never echo credentials or raw private
  command arguments. Pass only verified host observations as described in portable.md.
- Review changed files, verify ignores and role availability, report unresolved
  dependencies, unavailable features and the actual level. Use a second dry run
  to confirm idempotence. With no Python, give manual setup guidance only.

## Optional Spec Kit integration

Follow Command Token Invocation in `_rflow_shared/prompt_definition_core.md`.
Ordinary setup needs no specification tree. Detection is informational.
For existing pure projects use the explicit migration procedure in
`_rflow_shared/library_contract.md`. For a new managed project preview
the following shared patch with --dry-run. Never select a mode locally.

```json
{"library":{"mode":"managed","provider":"speckit"}}
```

After shared managed setup, preserve the existing reviewed constitution.
If there is no verified approval, guide the user through
`rinitproject` (explicitly request an amendment for an existing scaffold),
`rclarify` and `rfinalize --spec` before feature specification.
Do not author or invoke a native constitution during init.
Skip this entirely for pure mode, read-only
inspection, personal settings and consumption of existing artifacts.

Consult `_rflow_shared/flowspec_bootstrap_context_contract.md` for optional
root and constitution settings. Report detected metadata, missing features,
legacy settings and governance conflicts. Preserve legacy files and history.
Keep managed setup sections bounded and idempotent. Never automatically
install software, overwrite existing host instructions, create branches,
generate product requirements or start execution. If new Spec Kit authoring
is requested, use the official Specify CLI for the chosen host in a reviewed
checkout, then inspect its diff and reconcile shared instructions. Consuming
existing artifacts requires no Spec Kit installation. After validating managed setup,
offer to import a selected existing feature. Only on request follow
**Index synchronization** in `_rflow_shared/flowspec_contract.md`. Detection,
personal setup and read-only commands never import or refresh features.
