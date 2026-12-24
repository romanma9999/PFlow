---
name: rconfigrepo
description: Inspect, explain or change RFlow workflow defaults, models, storage and lessons learned (pain files) during setup or later. Use for explicit rconfigrepo and setup delegation.
argument-hint: "[menu | show [category] | explain <flag or invocation> | set <key> <value> ... | reset [key] | validate | request] [--local | --project] [--dry-run]"
---

# Configure RFlow

For a bare invocation or exact `menu` request use the interactive settings
browser in `_rflow_shared/settings_menu.md`. Prefer the host's native picker
when available. Keep direct requests and read-only operations separate.

Use the existing trusted setup interpreter from the project root. For example:

```sh
python -B .agents/scripts/rconfigrepo.py show
python -B .agents/scripts/rconfigrepo.py explain rfinalize --exec
python -B .agents/scripts/rconfigrepo.py --dry-run set defaults.skills.rfinalize.route direct
python -B .agents/scripts/rconfigrepo.py set lessons.recording false paths.prompts engineering/prompts
```

Start the browser with current environment, roles, workflow, storage, lessons and optional features.
During setup offer one choice to keep recommended/current settings, customize selected
categories or review all. Ask only about unresolved decisions. Keeping defaults writes nothing.
Never initialize, change project requirements, start execution or migrate historical files here.

- For ordinary requests translate all related keys into one set operation. Accept “pain files”
  as lessons learned. Use lowercase true/false, decimal integers, JSON arrays or plain strings.
  Use defaults.global.FLAG or defaults.skills.SKILL.FLAG with snake_case keys. See
  `_rflow_shared/flag_contract.md`. Model and effort defaults apply to workers only.
- Personal preferences use ignored rflow.local.yml. Paths, limits, checks and capabilities
  belong to shared rflow.yml. Show the exact scope. Use --project for shared preferences.
  Only enable automatic execution or refinement on the owner's explicit personal opt-in.
  Never infer permission to publish, modify policy, or trust a command from a settings file.
- For environment/profile changes use the existing list, use and models operations in
  `.agents/scripts/rinitrepo.py` and its catalog transaction. Use the host selection guidance
  below. Never persist a credential. Separate host switches from unrelated preferences.
- Preview the whole request with --dry-run. Show changed keys, affected scope, blockers and
  effects on future runs. Stop after any preview-only request. Apply only the authorized
  changes with the same arguments without --dry-run. Review a bare reset before applying.
  It clears only the selected layer's flag defaults. A keyed reset removes the override.
- Validate and re-read affected settings. On failure report rollback or unresolved files.
  Retain runs and artifacts in place. Finish or recover active runs before structural changes.
  Without Python, explain the proposed YAML only and do not claim validation.

## Host selection

- Setup delegation starts a conversation. Use `show --json` to inspect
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
  Never stage rflow.local.yml or personal agents. Do not switch host profiles
  during unfinished work. Report exact native agent names from validation.
