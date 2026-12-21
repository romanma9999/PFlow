---
name: pinitrepo
description: Inspect, initialize or validate PFlow settings, host integrations and optional Spec Kit feature discovery.
argument-hint: "[--update | --validate | --show-config | --dry-run] [--local-copilot] [configuration request]"
---

# pinitrepo

Use this skill to inspect, initialize or update PFlow and its optional spec integration.
Read `_pflow_shared/portable.md` for the host boundary.

## Project setup

Use a trusted project interpreter and `.agents/scripts/pinitrepo.py` at the project root.
Start with `--dry-run`. Review project structure, instruction files, Git state,
language and framework indicators, shell, Python, available hosts, models and
tool capabilities. Inspect referenced manifests as data. Do not run discovered
commands. Explain relevant suggestions and ask only about unresolved material choices.

- Plain `pinitrepo` applies the basic setup. Use `--update` to reconcile managed
  settings. Preserve unrelated files, user comments and customizations.
- For a natural-language request, translate only the requested preferences
  into a small JSON mapping matching `_pflow_shared/config.schema.json`. Preview
  with `--dry-run --patch '<mapping>'`, then use `--update --patch '<mapping>'`.
  The patch rewrites YAML formatting. If the file has comments or custom
  formatting, edit only the requested keys directly and validate instead.
  Keep personal preferences in ignored pflow.local.yml. Never stage it.
- For project setup with GitHub Copilot, set `environment.platform` to
  `copilot` and preview the five managed profiles in `.github/agents/`.
  Use the preset defaults unless the user requests overrides. Surface
  existing model or execution overrides. For personal use set the platform
  in pflow.local.yml only. Keep the existing skill tree.
- For requests like “configure this computer for Copilot with Laguna S 2.1
  and Gemma 4 31B”, use personal agents. Verify Git ignores pflow.local.yml
  and .github/agents/pflow-local-*.agent.md before writing. Preserve existing
  personal settings. Set environment.platform to copilot in pflow.local.yml,
  use Laguna for planner, plan_orchestrator, batch_orchestrator and executor,
  and Gemma for judge. Use standard sequential execution, disable parallel
  execution and inherit effort. For Opus and Sol use the usual Copilot role
  split. Resolve exact provider IDs from the active inventory, or request
  missing IDs. Never assume model availability from a display name.
  Use `--local-copilot` with `--dry-run`, then `--update` and `--validate`.
  Do not run shared setup or `--patch` for a personal request. Tell the user
  which pflow-local-* agent to select and flag unverified model selections.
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

## Personal requests

Translate "on this computer" into `--personal-patch`, never a shared patch.
For "disable parallel execution" use `{"capabilities":{"parallel_execution":"disabled"}}`.
For "use Opus and Sol" or "Laguna and Gemma" on this computer, select
`--personal-preset copilot-opus-sol` or `--personal-preset copilot-laguna-gemma`
with --local-copilot. Add --personal-patch for exact provider IDs or other
explicit preferences. Confirm the preview before applying. Always use --dry-run
first, then --update with identical inputs, then --validate without edit flags.
Use --show-config --section origins with the relevant resolved section to
explain inherited values, explicit overrides and any policy limits. Keep
custom directories in shared paths. Only read the selected preset.
