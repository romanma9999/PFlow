# Manual configuration and version 1 compatibility

[Documentation](../README.md)

## Legacy setup and common flags

Use the `rinitrepo` skill or run `python -B .agents/scripts/rinitrepo.py` in the
project. The helper inspects root and source files, Git, existing instructions,
tool manifests and environment hints. It suggests commands without running them.
Review inferred frameworks and tool availability with the host.

| Option | Behavior |
| --- | --- |
| No flags | Wizard in a terminal, legacy setup for noninteractive scripts |
| `--dry-run` | Preview changed paths and capability decisions without writing |
| `--update` | Reconcile configuration after changes, including native role settings |
| `--validate` | Read-only check of configuration, selected runtime and reported capabilities |
| `--show-config` | Read effective settings. Add `--section roles`, `paths`, `verification` or `settings` for focused output |
| `--local-copilot` | Preview, generate or validate ignored machine-specific agents with `--dry-run`, `--update` or `--validate` |
| `--root PATH` | Target another project with this installation's helper |
| `--patch JSON` | Merge requested shared values with dry run or update. Lists replace. Edit commented YAML directly to preserve comments |

Setup and validation reports list `configuration_sources` in increasing
precedence over defaults. Compare `execution.requested_level` with `level`
and check `blockers` before dispatch. A capability marked false under
`available` can be disabled by policy, observed unavailable, or unknown.
Check `disabled`, `unavailable` and `unknown` to distinguish these cases.
Supply only verified observations with `--observed`. Use `--show-config` to
inspect the merged values.

Example for a POSIX shell in a reviewed project:

```sh
python -B .agents/scripts/rinitrepo.py --dry-run --patch '{"models":{"default":"sol","judge":{"effort":"xhigh"}}}'
python -B .agents/scripts/rinitrepo.py --update --patch '{"models":{"default":"sol","judge":{"effort":"xhigh"}}}'
python -B .agents/scripts/rinitrepo.py --show-config --section roles
```

The skill can translate a request such as “rinitrepo use a single agent and
put prompts under docs/tasks” into a patch. A second dry run should show no
changes. The helper edits bounded sections in the first available instruction
file and .gitignore. It leaves unrelated role files alone. Keep credentials
out of both configuration files. The output can contain paths and command arguments.

## Files and precedence

Copy one of the following to `rflow.yml`, or start with the small generated file.
These legacy examples use `version: 1`. Catalog settings use `version: 2`. Settings follow the
[JSON Schema](../../.agents/skills/_rflow_shared/config.schema.json).

- [Spec Kit](../examples/speckit.yml) enables feature import with a required project constitution.
- [Minimal](../examples/minimal.yml) uses compatibility defaults.
- [GitHub Copilot](../examples/copilot.yml) uses Opus for planning and review and Sol for execution.
- [Codex](../examples/codex.yml) limits execution to standard.
- [Generic single agent](../examples/generic.yml) leaves model choice to the host.
- [Advanced](../examples/advanced.yml) blocks without verified independent and parallel capacity.
- [Custom directories and checks](../examples/custom.yml) assumes an existing AGENTS.md.

Precedence from highest to lowest is supported invocation flags, personal
`rflow.local.yml`, shared `rflow.yml`, host defaults and built-ins. Nested
maps merge by key. Lists replace. Shared required review, full checks,
existing named commands, rules, capability restrictions and execution limits
cannot be weakened locally. An explicit shared execution level sets the maximum.
Personal and invocation-level `auto` respect that ceiling. A lower level is allowed
only when the project permits fallback. Artifact paths are shared. Host permissions and
workflow safety checks always apply. Local files are ignored after setup.
Keep local preferences in the invoking workspace. Do not copy them into
assignments or publish private settings to isolated reviewers.

| Section | Meaning |
| --- | --- |
| environment | `platform` is auto, generic, copilot or codex. Auto consults RFLOW_PLATFORM and otherwise detects installed Codex profiles. This is a layout hint. Set generic explicitly when using another host in a checkout containing profiles. |
| models | Use a default ID, an installed alias or inherit. Customize planner, orchestrator, plan_orchestrator, batch_orchestrator, executor and judge. Each role inherits the default model and its own effort. Specific orchestrators override shared orchestrator settings. |
| capabilities | Multi-agent dispatch, parallel execution, independent context, persistence, Git worktrees and model selection accept auto, enabled (required) or disabled. |
| execution | Choose auto, basic, standard or advanced, allow_fallback, max_concurrency and max_repairs. The existing strict protocol allows at most two repairs. |
| paths | Prompts include plans, batches, run evidence and .rflow/wt. Runtime holds scratch, sockets' endpoint metadata and benchmark runs. Reports and lessons are distinct. Use relative paths without traversal or symlinks. Prompt and lesson roots must be space-free. |
| rules | Relative files containing relevant project conventions. Existing higher-priority host instructions still apply. |
| verification | Proportional or full check selection. Commands are named argument lists. Review and authorize each applicable command before execution. Required independent review blocks a self-review fallback. |
| specifications | Shared Spec Kit source selection, constitution and task policy. See the [migration guide](../integrations/speckit.md). |
| features | Specifications, benchmarks and lessons_learned. Lessons default to false. Set features.lessons_learned to true for optional owner recording. Write failures only produce warnings. Existing records and mandatory benchmark diaries are preserved. |

## Version 1 models and integrations

The reference Codex aliases are defined in [one resolver](../../.agents/skills/_rflow_shared/scripts/rflow_config.py).
Use a shared default ID and run `--update` to refresh the three pinned profiles.
The executor receives its model dynamically. A planner effort override replaces
the standard complexity recommendation. `inherit` omits the parameter. The CLI
accepts existing sol and terra worker overrides. Model selection disabled means
use inherited settings. Host inventory and actual role creation determine availability.
A local override never rewrites tracked profiles. Hosts unable to override pins
need compatible shared profiles before dispatch.

Codex uses native profiles. The generic integration uses [portable operations](../../.agents/skills/_rflow_shared/portable.md)
and skill text, with no vendor SDK. To add a host, map fresh creation,
messaging, parking, reactivation and closing to its authorized tools. Preserve
immutable assignment hashes, ownership, checkout isolation and role separation.
Report only capabilities actually observed. Test mismatches before enabling a new host.
No other vendor's native integration is certified.

## GitHub Copilot

This section describes the older version 1 preset. For new installations use [the wizard](environments.md#choose-one-configuration).

For a new installation, copy [the Copilot example](../examples/copilot.yml)
to `rflow.yml` and run `python -B .agents/scripts/rinitrepo.py --update`.
For an existing project, set only `environment.platform` to `copilot`.
Keep existing rules, checks, paths and any deliberate model overrides.
For example, in a POSIX shell with an uncommented settings file, run

```sh
python -B .agents/scripts/rinitrepo.py --dry-run --patch '{"environment":{"platform":"copilot"}}'
python -B .agents/scripts/rinitrepo.py --update --patch '{"environment":{"platform":"copilot"}}'
python -B .agents/scripts/rinitrepo.py --show-config --section roles
python -B .agents/scripts/rinitrepo.py --validate
```

Copilot can load [project skills](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)
directly from `.agents/skills/`. No Codex installation or duplicate skill tree
is required. Shared setup writes five [custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration)
under `.github/agents/`. Review and commit these files with the shared settings.

| Copilot agent | Default model | Use |
| --- | --- | --- |
| rflow-planner | Claude Opus 5.5 | Plan a finalized task |
| rflow-plan-orchestrator | GPT-6.2 Sol | Coordinate a cohesive plan |
| rflow-batch-orchestrator | GPT-6.2 Sol | Coordinate an independent batch |
| rflow-executor | GPT-6.2 Sol | Implement and test changes |
| rflow-judge | Claude Opus 5.5 | Independently inspect the candidate and evidence |

Select the matching agent in the Copilot picker or use `/agent` in Copilot CLI.
The aliases `opus` and `sol` request `claude-opus-5.5` and `gpt-6.2-sol`.
Reasoning effort stays with the host. Verify the actual selections in your
client. If its [model identifiers](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference)
differ, set the appropriate role IDs under `models` and run `--update`.
An explicit `models.default` replaces both family defaults unless overridden
per role. For clients with no model selection, remove explicit model choices
and set `capabilities.model_selection` to `disabled` to omit model pins.

The preset defaults to standard, sequential operation. With no verified fresh
review context, it falls back to basic if policy permits. Switching agents
inside a conversation does not establish independent review. The judge gets
read and search tools only. Supply test evidence and report missing checks.
The profiles alone cannot enable persistent agents, parallel work or strict
acceptance. Check host capabilities before running managed workflows.

For **personal use in a shared project**, put only the following in the ignored
`rflow.local.yml`. This changes RFlow's requested roles without writing shared
Copilot profiles. Select the matching models in the client. For a single
session with platform set to auto, use `RFLOW_PLATFORM=copilot`.

```yaml
version: 1
environment:
  platform: copilot
```

Use `--dry-run` before changes. Setup rejects conflicting custom profiles.
Changing platforms leaves existing agent files in place. Review them
separately if you retire Copilot support.

### Different models on each computer

Keep the shared project configuration. Use one personal preset per checkout
when the computers have separate model catalogs. The first computer can
continue using the shared Copilot defaults if they already match.

| Personal preset | Planner | Plan and batch coordinators | Executor | Judge |
| --- | --- | --- | --- | --- |
| [Opus and Sol](../examples/copilot-opus-sol.yml) | Opus | Sol | Sol | Opus |
| [Laguna and Gemma](../examples/copilot-laguna-gemma.yml) | Laguna S 2.1 | Laguna S 2.1 | Laguna S 2.1 | Gemma 4 31B |

Both use sequential execution with host-controlled effort and respect project
review requirements. The Laguna preset also disables parallel execution.
These are starting assignments. No live model comparison was performed.

1. In a Git checkout with RFlow installed, confirm Git ignores
   `/rflow.local.yml` and `/.github/agents/rflow-local-*.agent.md`. New
   installations include both patterns. For older installations, add missing
   patterns to your local Git exclude file (`git rev-parse --git-path info/exclude`)
   if you want to avoid a shared change.
2. Copy the appropriate preset to `rflow.local.yml` in the project root.
   If you already have personal settings, merge the relevant fields.
   The Laguna and Gemma identifiers are **examples**. In VS Code, use
   completion on the `model` field of a scratch agent file to find the
   [exact runtime IDs](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#_model-preferences)
   for your provider. Replace the two example IDs before generating profiles.
   The YAML aliases reuse the Laguna setting across four roles.
3. Run these commands from the project root.

```sh
python -B .agents/scripts/rinitrepo.py --local-copilot --dry-run
python -B .agents/scripts/rinitrepo.py --local-copilot --update
python -B .agents/scripts/rinitrepo.py --local-copilot --validate
```

4. Select `rflow-local-planner`, `rflow-local-plan-orchestrator`,
   `rflow-local-batch-orchestrator`, `rflow-local-executor` or
   `rflow-local-judge` in the VS Code Copilot picker. Confirm the model shown
   for the selected agent. The shared `rflow-*` agents remain available.
   The local profiles request `model-policy: required`. Clients may enforce
   this only on the selected chat agent. Verify delegated models separately.

The local command writes only the five ignored agents. It refuses tracked,
unignored or conflicting files. Plain `--validate` recognizes installed
personal profiles. Without a supplied inventory, validation checks the files
and reports unconfirmed model requests when checking a role. It cannot
establish provider access. Use `--role judge --available-model ID` with the
actual provider ID to check a specific request.

After changing models, repeat the local commands. To revert, remove only the
five generated personal profiles after review and restore your previous
personal settings. Git does not transfer ignored files to new clones or
worktrees. Do not copy private configuration to reviewers.
