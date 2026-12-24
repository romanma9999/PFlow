# Client profiles and automation

[Documentation](../README.md)

## Environment options

### Open-weight models

In VS Code use **Chat: Manage Language Models** to configure your provider
and verify tool calling. Pick **VS Code + GitHub Copilot**, then
the open-weight profile from [the model catalog](../reference/models.md). Supply the exact [runtime IDs for your harness](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference).

The presets request compact instructions,
sequential execution and client-controlled effort. Independent review
requires verified isolation. Strict execution also needs resident agents,
worktrees and local worker transport.

### Shared and personal files

First-time setup creates shared project settings, ignore rules and a bounded
instruction section. Keep team policy in `rflow.yml`. Only the current
selection in ignored `rflow.local.yml` affects execution. For example, after
using two clients your personal file might contain

```yaml
version: 2
active: vscode-copilot
preferences:
  codex:
    profile: openai
  vscode-copilot:
    profile: laguna-nemotron-gemma
    models:
      laguna: local/laguna-s2.1
      nemotron: local/nemotron
      gemma: local/gemma4:31b
```

The IDs above are placeholders. A switch reconciles private agent files and
remembers each environment's profile and bindings. Codex planning uses the
current session and four private `rflow_local_*` roles. Copilot has five
`rflow-local-*` agents. Keep personal files out of Git and isolated review
worktrees. A fresh checkout needs a fresh selection.

Finish or recover unfinished runs before changing settings. Setup checks
old and proposed prompt directories and retains previous ignore rules.
Review retired directories before manually removing old rules. Existing
execution fingerprints must still match on resume.

### Advanced commands and automation

Replace `rinitrepo` in these examples with `python -B .agents/scripts/rinitrepo.py`
in a shell. Commands print readable summaries in a terminal. Use `--json`
for machine-readable output or `--text` for a summary when piping.

```text
rinitrepo init --dry-run
rinitrepo list
rinitrepo use codex
rinitrepo use vscode-codex
rinitrepo use copilot-desktop --profile anthropic-openai
rinitrepo use vscode-copilot --profile laguna-nemotron-gemma --model laguna=local/laguna-s2.1 --model nemotron=local/nemotron --model gemma=local/gemma4:31b --dry-run
rinitrepo models --profile custom --model default=provider/main --model judge=provider/review
rinitrepo validate
rinitrepo update --dry-run
rinitrepo reset
```

- Use `init` for shared setup or to refresh the managed project guidance
  and ignore rules. Review changes with `--dry-run` before applying.
- `use NAME` restores the remembered profile. `models` shows role assignments
  or changes the current profile and bindings. After editing a commented
  file directly, use `update` to reconcile private profiles. `reset` clears
  the active selection and preserves preferences.
- `validate` checks all roles unless restricted with `--role`. Use repeated
  `--available-model ID` and `--available-effort LEVEL` for a verified inventory.
  If Codex efforts are unsupported and fallback is permitted, selecting with
  that inventory saves `inherit_effort: true` for the environment. Select with
  an updated inventory to reevaluate. Read-only validation reports conflicts.
  An external helper cannot directly query the model picker. File checks
  alone cannot establish runtime readiness.
- Old personal settings remain readable. The next explicit switch converts
  existing bindings to preferences. `codex-openai` and `vscode-codex-openai`
  remain aliases. The former `vscode-copilot-openweight` environment is now
  part of `vscode-copilot`. Keep version 1 shared policies in place.
  Legacy per-role preferences are retained under `legacy_models` when migrating.

### Adding choices

The two built-in catalogs are [environments.yml](../../.agents/config/environments.yml)
and [profiles.yml](../../.agents/config/profiles.yml). Add a profile under
`profiles`, for example `team: {default: main, judge: reviewer}`, and include
`team` in the appropriate environment's `profiles` list. The first entry
is the default. Supply IDs with `--model main=provider/main --model reviewer=provider/review`.
A new environment can reuse any existing adapter. A new agent API requires
implementation. Keep IDs unique.

Separate custom files under `.agents/configurations/NAME.yml` and
`.agents/model-profiles/NAME.yml` remain supported in the previous catalog
record format. Use a fresh ID and match the filename stem. Run `list` to
validate all entries. Ordinary resolution checks only the selected definitions.
