# Configuring RFlow

## Choose one configuration

Enter **`rinitrepo`** in your assistant. Choose where you run RFlow and
which models to use. Review the assignments and confirm. Later,
`rinitrepo` defaults to keeping the current selection.

- **`rinitrepo show`** displays the active selection and requested roles.
- **`rinitrepo doctor`** checks core files, native profiles and the host
  capabilities reported to RFlow.

In a terminal use `python -B .agents/scripts/rinitrepo.py menu`, `show`
or `doctor`. On Windows you can use `.venv/Scripts/python.exe` as the interpreter.

| Environment | Default for a new selection | Other choices |
| --- | --- | --- |
| Codex | OpenAI | Current model, custom |
| VS Code + Codex | OpenAI | Current model, custom |
| GitHub Copilot Desktop (Windows) | Anthropic + OpenAI | OpenAI, Anthropic, current model, custom |
| VS Code + GitHub Copilot | Current model | OpenAI, Anthropic, mixed, open-weight, custom |
| Generic assistant | Current model | Custom |

In the mixed profile Anthropic plans and reviews. OpenAI coordinates and
implements. The current model option (`inherit`) lets the client choose.
For custom assignments supply a default model ID and optional overrides by
role. Check the model actually selected in your client and each delegated
turn. The bundled cloud IDs are starting values. Keep credentials in the
client. RFlow never needs API keys in its YAML files.

## Keyboard menus

Install the repository's [Python dependencies](../requirements.txt) in your
trusted environment. The full-screen menus use prompt_toolkit. Run one command
from the project root in a terminal where you control the keyboard.

| Command | What you can change |
| --- | --- |
| `python -B .agents/scripts/rinitrepo.py menu` | Environment, profile, model IDs and initial specification mode. Review setup, then continue to preferences. |
| `python -B .agents/scripts/rconfigrepo.py menu` | Workflow defaults, pain files, artifact paths, checks, limits and capabilities. Environment and models opens setup separately. |
| `python -B .agents/scripts/rinitproject.py menu` | Draft project scope, disciplines, technology readiness targets, environments, deliverables and review obligations. |

Use ↑/↓ to move, Enter to open a group or choose a value, and Esc to go back.
Home, End and Page Up/Down work on long lists. Ctrl-U clears a text field.
An asterisk marks an edit. Press **S** to review and select **Apply changes**
to save. Review starts on **Back to settings**. Ctrl-C discards pending edits.
An already confirmed setup remains in place when you close preferences.

For example, in `rconfigrepo` select **rfinalize → --route → direct**, press
**S**, check the destination and select **Apply changes**. Reopen the same
setting to reset it to the inherited value. **Preference scope** selects personal
or project defaults. Paths and policy always belong to the project. Finish
pending edits before switching scopes. Trusted verification commands and
existing library migrations stay in their dedicated review procedures.

For `rinitproject`, review the existing definition first. Choose **Propose
amendment** to edit it. **Print draft answers** outputs a source-bound
interview summary to your terminal. Give it to `rinitproject` in the same
checkout to continue the interview. Existing Markdown outside the structured
block still governs. No file is written or policy approved by this menu.

The Codex chat skill can show native choices when the client provides them
and numbered choices otherwise. Its tool session cannot take over your
terminal. For read-only inspection use `menu --json`, optionally with
`--group '*'` for a compact index or `--group rfinalize` for a specific group.
The older `rinitrepo.py wizard` and direct commands remain available.

## Environment options

### Open-weight models

In VS Code use **Chat: Manage Language Models** to configure your provider
and verify tool calling. Pick **VS Code + GitHub Copilot**, then
**Open-weight models**. Supply the exact [runtime IDs for your harness](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference).

| Profile | Planning and coordination | Implementation | Review |
| --- | --- | --- | --- |
| Laguna + Gemma | Laguna | Laguna | Gemma |
| Laguna + Nemotron + Gemma | Laguna | Nemotron | Gemma |
| Laguna, Gemma or Nemotron | Selected model | Same model | Same model in a fresh context |

These are example assignments. The presets request compact instructions,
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

The two built-in catalogs are [environments.yml](../.agents/config/environments.yml)
and [profiles.yml](../.agents/config/profiles.yml). Add a profile under
`profiles`, for example `team: {default: main, judge: reviewer}`, and include
`team` in the appropriate environment's `profiles` list. The first entry
is the default. Supply IDs with `--model main=provider/main --model reviewer=provider/review`.
A new environment can reuse any existing adapter. A new agent API requires
implementation. Keep IDs unique.

Separate custom files under `.agents/configurations/NAME.yml` and
`.agents/model-profiles/NAME.yml` remain supported in the previous catalog
record format. Use a fresh ID and match the filename stem. Run `list` to
validate all entries. Ordinary resolution checks only the selected definitions.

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
[JSON Schema](../.agents/skills/_rflow_shared/config.schema.json).

- [Spec Kit](examples/speckit.yml) enables feature import with a required project constitution.
- [Minimal](examples/minimal.yml) uses compatibility defaults.
- [GitHub Copilot](examples/copilot.yml) uses Opus for planning and review and Sol for execution.
- [Codex](examples/codex.yml) limits execution to standard.
- [Generic single agent](examples/generic.yml) leaves model choice to the host.
- [Advanced](examples/advanced.yml) blocks without verified independent and parallel capacity.
- [Custom directories and checks](examples/custom.yml) assumes an existing AGENTS.md.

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
| specifications | Shared Spec Kit source selection, constitution and task policy. See the [migration guide](speckit.md). |
| features | Specifications, benchmarks and lessons_learned. Lessons default to false. Set features.lessons_learned to true for optional owner recording. Write failures only produce warnings. Existing records and mandatory benchmark diaries are preserved. |

## Version 1 models and integrations

The reference Codex aliases are defined in [one resolver](../.agents/skills/_rflow_shared/scripts/rflow_config.py).
Use a shared default ID and run `--update` to refresh the three pinned profiles.
The executor receives its model dynamically. A planner effort override replaces
the standard complexity recommendation. `inherit` omits the parameter. The CLI
accepts existing sol and terra worker overrides. Model selection disabled means
use inherited settings. Host inventory and actual role creation determine availability.
A local override never rewrites tracked profiles. Hosts unable to override pins
need compatible shared profiles before dispatch.

Codex uses native profiles. The generic integration uses [portable operations](../.agents/skills/_rflow_shared/portable.md)
and skill text, with no vendor SDK. To add a host, map fresh creation,
messaging, parking, reactivation and closing to its authorized tools. Preserve
immutable assignment hashes, ownership, checkout isolation and role separation.
Report only capabilities actually observed. Test mismatches before enabling a new host.
No other vendor's native integration is certified.

## GitHub Copilot

This section describes the older version 1 preset. For new installations use [the wizard](#choose-one-configuration).

For a new installation, copy [the Copilot example](examples/copilot.yml)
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
| [Opus and Sol](examples/copilot-opus-sol.yml) | Opus | Sol | Sol | Opus |
| [Laguna and Gemma](examples/copilot-laguna-gemma.yml) | Laguna S 2.1 | Laguna S 2.1 | Laguna S 2.1 | Gemma 4 31B |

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

## Capability and fallback matrix

The [Nominal Task Definition Flow (TDF)](../README.md#nominal-task-definition-flow-tdf)
needs only access to the skill instructions and their referenced contracts.
Before starting the [Nominal Development Flow (NDF)](../README.md#nominal-development-flow-ndf),
run `rinitrepo doctor` to check which execution and review capabilities
your host supports.

| Level | Needs | If unavailable |
| --- | --- | --- |
| Basic | Instruction access. File changes need write access. | Return a manual handoff. Label self-review and automated checks separately. |
| Standard | Separate fresh contexts and agents for independent review. | Use basic only if permitted. An external review can be requested. |
| Advanced | Standard plus persistence, parallel capacity and Git worktrees. Strict execution needs Python, Git commits, local processes, sockets and validated evidence. | Schedule sequentially if possible. Block strict runs missing residency or isolation. |

Auto chooses the highest supported level bounded by policy. A hosting tool
must verify capacity, active model access and isolation before dispatch.
No tool inventory means unknown. A configured capability cannot create support.
The following example supplies **simulated** facts for a decision check only.

```sh
python -B .agents/scripts/rinitrepo.py --validate --role executor --observed '{"multi_agent":true,"independent_context":true,"parallel_execution":false}'
```

Repeat `--available-model ID` and `--available-effort LEVEL` for actual advertised
choices. Unsupported model requests block dispatch. Unsupported effort can be
omitted with a warning when allowed. A standard reviewer can produce independent
evidence. Only the strict contracts can produce formal acceptance.

## Runtime and migration

Prefer an explicitly invoked virtual-environment interpreter. Worker selection
uses an explicit path, RFLOW_PYTHON, environment.python, CODEX_WORKSPACE_PYTHON,
the legacy .codex/python-runtime.json or the active interpreter, in that order.
For worker preflight use the configured interpreter with this example.

```sh
python .agents/skills/reditjson/scripts/reditjson_client.py preflight --execution-kind rbench --full-run-id probe --run-folder .rbench --worktree-namespace .rbench
```

The same client accepts `start` with the actual owner coordinates. Capture the
returned token privately in the owner process. Pass it only to the request
client as REDITJSON_OWNER_TOKEN. Use `request --full-run-id ID` with JSON on
stdin and explicitly request shutdown at termination. Never log start output.
The legacy PowerShell client remains for existing default layouts. Use Python
for customized paths. An unavailable socket transport blocks resident writes.

Unconfigured repositories use pure RFlow. Detection of .specify or numbered
feature folders only informs setup. New setup disables benchmarks. Select
library.mode and, in managed repositories, library.provider only in shared
rflow.yml. Keep personal models and client selection in rflow.local.yml.
Use the [library migration procedure](library.md) for an existing project.
Neither `rfinalize --spec` nor a direct repair changes the selected mode.
Pure discovery starts at the host's optional `Spec index: <repo-relative-path>`
declaration and includes a targeted search of unindexed Markdown under
`paths.specs` (default `specs`). The map may live elsewhere in the repository.
No new setting is needed. See [discovery and review](library.md#pure-discovery)
for fallback behavior, helper options and the approval boundary.
New installations keep lessons below ignored runtime storage. Only promote a
reviewed, sanitized lesson by explicit request into a project rule. Moving
roots does not move existing files. Finish active runs first, preserve old
ignored directories and migrate records deliberately.

New configured runs include a settings digest and role projection. Restore
the original settings on mismatch. Never rewrite evidence to resume. Keep
legacy runs on their original layout and role aliases. Review dry-run changes
before upgrading. If settings are rejected, fix the indicated key, duplicate
mapping, conflicting root or unavailable capability. Recreate missing Codex
profiles from a full source checkout with `--root PATH --update`.

## Workflow preferences

Use `rconfigrepo` in the assistant or replace that token with
`python -B .agents/scripts/rconfigrepo.py` at the repository root. The skill
also understands requests such as “stop saving pain files but let me retrieve
specific previous lessons”. Bare invocation shows the current setup. Accepting
the current choices performs no writes.

```text
rconfigrepo show flags
rconfigrepo show paths
rconfigrepo show models
rconfigrepo explain route
rconfigrepo explain rfinalize --exec
rconfigrepo --dry-run set defaults.skills.rfinalize.route direct
rconfigrepo set defaults.skills.rfinalize.route direct
rconfigrepo set defaults.global.effort high defaults.skills.rexec.fix_cycles 1
rconfigrepo set paths.prompts engineering/prompts --project
rconfigrepo set lessons.recording false lessons.retrieval true
rconfigrepo reset defaults.skills.rfinalize.route
rconfigrepo validate
```

`set` accepts pairs in one transaction. Use lower-case booleans, integers or
literal strings. Omit the leading -- and replace hyphens with underscores.
A bare reset clears flag defaults in the selected scope, personal by default.
A keyed reset removes the override. The helper refuses to rewrite commented YAML.
Preserve comments in a manual edit and validate the resulting files.

| Where | Purpose |
| --- | --- |
| `rflow.yml` | Shared paths, policy, limits, features and optional team defaults |
| Ignored `rflow.local.yml` | Personal workflow choices, host selection and lesson preferences |

Project global, project skill, local global, local skill and explicit options apply
in that order. Shared policy still applies. Use --project for team preferences.
Only an ignored, untracked personal file can enable default execution or auto
refinement. Opt in deliberately. These preferences grant no additional permissions.
Specification publication requires explicit --spec and approval of the exact diff.
Without settings the built-ins work as before, including Python-free task definition.

Example personal file:

```yaml
version: 2
defaults:
  global:
    route: auto
  skills:
    rfinalize:
      route: direct
    rexec:
      fix_cycles: 1
    rexecplan:
      assurance: strict
    rexecbatch:
      max_concurrency: 2
lessons:
  recording: false
  retrieval: true
```

A default route never starts execution by itself. With the example above,
`rfinalize --exec` saves the prompt and delegates to direct execution.
`rfinalize --exec --route auto` requests routing. `rplan --dry-run` always previews.
Use --no-exec, --no-save, --no-plan, --no-auto or --no-dry-run to undo a default.
Choose one operation. Use --no-dry-run --exec to override a configured preview.
Explicit --dry-run and --exec together are invalid.

| Option | Choices and eligibility |
| --- | --- |
| --route | auto, direct, single or batch. Forced planning routes block when ineligible. |
| --assurance | auto, development, verify, accept or strict. Development is direct only. Accept and strict require durable execution. |
| --model and --effort | Worker alias and effort. Omission inherits the configured executor. Host and profile changes use the existing setup catalog. |
| --max-concurrency | Positive upper bound subject to proof, project policy and live capacity. |
| --fix-cycles | auto or a nonnegative count for direct work. |
| --plan-group and --plan-prefix | Planning paths and filename selection. |
| --auto | Apply eligible refinement suggestions. Explicit choices and project approval gates still apply. |

The [flag registry](../.agents/skills/_rflow_shared/scripts/rflow_flags.py) lists
the exact per-skill scope, including benchmark options. The old --single,
--verify and --strict-judge forms still work. Use --route single, --assurance
verify and --assurance strict in new prompts.

Future invocations use the new preferences. Existing runs retain their worker,
assurance, concurrency and repair settings. Change a worker preference under
defaults rather than switching the installed host during execution. Structural
or policy changes may require finishing a run first. Changing paths affects
future artifacts and leaves previous files and ignore rules in place.
The legacy features.lessons_learned setting enables recording. An explicit
project false prohibits re-enabling either lesson operation locally. Retrieval
is owner-only, opt-in and limited to a named record.
