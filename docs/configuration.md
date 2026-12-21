# Configuring PFlow

## First run

Use the `pinitrepo` skill or run `python -B .agents/scripts/pinitrepo.py` in the
project. The helper inspects root and source files, Git, existing instructions,
tool manifests and environment hints. It suggests commands without running them.
Review inferred frameworks and tool availability with the host.

| Option | Behavior |
| --- | --- |
| No flags | Create missing settings and reconcile managed sections |
| `--dry-run` | Preview changed paths and capability decisions without writing |
| `--update` | Reconcile configuration after changes, including native role settings |
| `--validate` | Read-only check of configuration, selected runtime and reported capabilities |
| `--show-config` | Read effective settings. Add `--section roles`, `paths`, `verification` or `settings` for focused output |
| `--local-copilot` | Preview, generate or validate ignored machine-specific agents with `--dry-run`, `--update` or `--validate` |
| `--root PATH` | Target another project with this installation's helper |
| `--patch JSON` | Merge requested shared values with dry run or update. Lists replace. Edit commented YAML directly to preserve comments |

Example for a POSIX shell in a reviewed project:

```sh
python -B .agents/scripts/pinitrepo.py --dry-run --patch '{"models":{"default":"sol","judge":{"effort":"xhigh"}}}'
python -B .agents/scripts/pinitrepo.py --update --patch '{"models":{"default":"sol","judge":{"effort":"xhigh"}}}'
python -B .agents/scripts/pinitrepo.py --show-config --section roles
```

The skill can translate a request such as “pinitrepo use a single agent and
put prompts under docs/tasks” into a patch. A second dry run should show no
changes. The helper edits bounded sections in the first available instruction
file and .gitignore. It leaves unrelated role files alone. Keep credentials
out of both configuration files. The output can contain paths and command arguments.

## Files and precedence

Copy one of the following to `pflow.yml`, or start with the small generated file.
Each file requires integer `version: 1`. Settings follow the
[JSON Schema](../.agents/skills/_pflow_shared/config.schema.json).

- [Spec Kit](examples/speckit.yml) enables feature import with a required project constitution.
- [Minimal](examples/minimal.yml) uses compatibility defaults.
- [GitHub Copilot](examples/copilot.yml) uses Opus for planning and review and Sol for execution.
- [Codex](examples/codex.yml) limits execution to standard.
- [Generic single agent](examples/generic.yml) leaves model choice to the host.
- [Advanced](examples/advanced.yml) blocks without verified independent and parallel capacity.
- [Custom directories and checks](examples/custom.yml) assumes an existing AGENTS.md.

Precedence from highest to lowest is supported invocation flags, personal
`pflow.local.yml`, shared `pflow.yml`, host defaults and built-ins. Nested
maps merge by key. Lists replace. Shared required review, full checks,
existing named commands, rules, capability restrictions and execution limits
cannot be weakened locally. Artifact paths are shared. Host permissions and
workflow safety checks always apply. Local files are ignored after setup.
Keep local preferences in the invoking workspace. Do not copy them into
assignments or publish private settings to isolated reviewers.

| Section | Meaning |
| --- | --- |
| environment | `platform` is auto, generic, copilot or codex. Auto consults PFLOW_PLATFORM and otherwise detects installed Codex profiles. This is a layout hint. Set generic explicitly when using another host in a checkout containing profiles. |
| models | Use a default ID, an installed alias or inherit. Customize planner, orchestrator, plan_orchestrator, batch_orchestrator, executor and judge. Each role inherits the default model and its own effort. Specific orchestrators override shared orchestrator settings. |
| capabilities | Multi-agent dispatch, parallel execution, independent context, persistence, Git worktrees and model selection accept auto, enabled (required) or disabled. |
| execution | Choose auto, basic, standard or advanced, allow_fallback, max_concurrency and max_repairs. The existing strict protocol allows at most two repairs. |
| paths | Prompts include plans, batches, run evidence and .pflow/wt. Runtime holds scratch, sockets' endpoint metadata and benchmark runs. Reports and lessons are distinct. Use relative paths without traversal or symlinks. Prompt and lesson roots must be space-free. |
| rules | Relative files containing relevant project conventions. Existing higher-priority host instructions still apply. |
| verification | Proportional or full check selection. Commands are named argument lists. Review and authorize each applicable command before execution. Required independent review blocks a self-review fallback. |
| specifications | Shared Spec Kit source selection, constitution and task policy. See the [migration guide](speckit.md). |
| features | Specifications, benchmarks and lessons_learned. Disable activation without deleting existing records. |

## Models and integrations

The reference Codex aliases are defined in [one resolver](../.agents/skills/_pflow_shared/scripts/pflow_config.py).
Use a shared default ID and run `--update` to refresh the three pinned profiles.
The executor receives its model dynamically. A planner effort override replaces
the standard complexity recommendation. `inherit` omits the parameter. The CLI
accepts existing sol and terra worker overrides. Model selection disabled means
use inherited settings. Host inventory and actual role creation determine availability.
A local override never rewrites tracked profiles. Hosts unable to override pins
need compatible shared profiles before dispatch.

Codex uses native profiles. The generic integration uses [portable operations](../.agents/skills/_pflow_shared/portable.md)
and skill text, with no vendor SDK. To add a host, map fresh creation,
messaging, parking, reactivation and closing to its authorized tools. Preserve
immutable assignment hashes, ownership, checkout isolation and role separation.
Report only capabilities actually observed. Test mismatches before enabling a new host.
No other vendor's native integration is certified.

## GitHub Copilot

For a new installation, copy [the Copilot example](examples/copilot.yml)
to `pflow.yml` and run `python -B .agents/scripts/pinitrepo.py --update`.
For an existing project, set only `environment.platform` to `copilot`.
Keep existing rules, checks, paths and any deliberate model overrides.
For example, in a POSIX shell with an uncommented settings file, run

```sh
python -B .agents/scripts/pinitrepo.py --dry-run --patch '{"environment":{"platform":"copilot"}}'
python -B .agents/scripts/pinitrepo.py --update --patch '{"environment":{"platform":"copilot"}}'
python -B .agents/scripts/pinitrepo.py --show-config --section roles
python -B .agents/scripts/pinitrepo.py --validate
```

Copilot can load [project skills](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)
directly from `.agents/skills/`. No Codex installation or duplicate skill tree
is required. Shared setup writes five [custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration)
under `.github/agents/`. Review and commit these files with the shared settings.

| Copilot agent | Default model | Use |
| --- | --- | --- |
| pflow-planner | Claude Opus 5.5 | Plan a finalized task |
| pflow-plan-orchestrator | GPT-6.2 Sol | Coordinate a cohesive plan |
| pflow-batch-orchestrator | GPT-6.2 Sol | Coordinate an independent batch |
| pflow-executor | GPT-6.2 Sol | Implement and test changes |
| pflow-judge | Claude Opus 5.5 | Independently inspect the candidate and evidence |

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
`pflow.local.yml`. This changes PFlow's requested roles without writing shared
Copilot profiles. Select the matching models in the client. For a single
session with platform set to auto, use `PFLOW_PLATFORM=copilot`.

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

1. In a Git checkout with PFlow installed, confirm Git ignores
   `/pflow.local.yml` and `/.github/agents/pflow-local-*.agent.md`. New
   installations include both patterns. For older installations, add missing
   patterns to your local Git exclude file (`git rev-parse --git-path info/exclude`)
   if you want to avoid a shared change.
2. Copy the appropriate preset to `pflow.local.yml` in the project root.
   If you already have personal settings, merge the relevant fields.
   The Laguna and Gemma identifiers are **examples**. In VS Code, use
   completion on the `model` field of a scratch agent file to find the
   [exact runtime IDs](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#_model-preferences)
   for your provider. Replace the two example IDs before generating profiles.
   The YAML aliases reuse the Laguna setting across four roles.
3. Run these commands from the project root.

```sh
python -B .agents/scripts/pinitrepo.py --local-copilot --dry-run
python -B .agents/scripts/pinitrepo.py --local-copilot --update
python -B .agents/scripts/pinitrepo.py --local-copilot --validate
```

4. Select `pflow-local-planner`, `pflow-local-plan-orchestrator`,
   `pflow-local-batch-orchestrator`, `pflow-local-executor` or
   `pflow-local-judge` in the VS Code Copilot picker. Confirm the model shown
   for the selected agent. The shared `pflow-*` agents remain available.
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
python -B .agents/scripts/pinitrepo.py --validate --role executor --observed '{"multi_agent":true,"independent_context":true,"parallel_execution":false}'
```

Repeat `--available-model ID` and `--available-effort LEVEL` for actual advertised
choices. Unsupported model requests block dispatch. Unsupported effort can be
omitted with a warning when allowed. A standard reviewer can produce independent
evidence. Only the strict contracts can produce formal acceptance.

## Runtime and migration

Prefer an explicitly invoked virtual-environment interpreter. Worker selection
uses an explicit path, PFLOW_PYTHON, environment.python, CODEX_WORKSPACE_PYTHON,
the legacy .codex/python-runtime.json or the active interpreter, in that order.
For worker preflight use the configured interpreter with this example.

```sh
python .agents/skills/peditjson/scripts/peditjson_client.py preflight --execution-kind pbench --full-run-id probe --run-folder .pbench --worktree-namespace .pbench
```

The same client accepts `start` with the actual owner coordinates. Capture the
returned token privately in the owner process. Pass it only to the request
client as PEDITJSON_OWNER_TOKEN. Use `request --full-run-id ID` with JSON on
stdin and explicitly request shutdown at termination. Never log start output.
The legacy PowerShell client remains for existing default layouts. Use Python
for customized paths. An unavailable socket transport blocks resident writes.

Unconfigured repositories retain legacy paths and optional feature access.
New setup disables benchmarks and detects .specify or numbered feature
folders under specs. Set features.specifications explicitly to override the
initial choice. Existing config stays authoritative. Old specification
settings are left untouched. Follow the [migration steps](speckit.md)
before switching an existing project.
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

## Check host readiness

Run `python -B .agents/scripts/doctor.py --json` for automation. It inspects
files, dependencies, Git, configuration, role preferences, recorded blockers
and optional specifications without launching agents. BLOCKED returns a
nonzero status. UNKNOWN requires host confirmation. WARNING indicates something
to review and SKIPPED identifies an inactive feature. Supply repeated
`--available-model ID` to compare all roles with an inventory. A supplied
inventory can expose a mismatch but cannot prove a successful launch.

Use `pinitrepo.py --validate --route single` with fresh `--observed` JSON and
the actual model and effort inventory before dispatch. Other route names are
`direct`, `verify` and `independent_batch`. Dry-run routing can recommend a
plan even when host_eligible is false. Execution stops until the requirements
are met. A project level of basic or standard caps local settings, including
auto. Remove a conflicting override. A host default can still be changed.
A strict no-fallback project with an explicit level requires that level.
Never infer authorization, isolation or independent acceptance from these checks.

## Personal setup examples

For an initialized Git project, use the following commands from the project
root. Make sure the provider IDs in the preview match your advertised choices.
Use the exact same arguments when applying a reviewed preview.

```sh
python -B .agents/scripts/pinitrepo.py --local-copilot --personal-preset copilot-opus-sol --dry-run
python -B .agents/scripts/pinitrepo.py --local-copilot --personal-preset copilot-opus-sol --update
python -B .agents/scripts/pinitrepo.py --local-copilot --validate
python -B .agents/scripts/pinitrepo.py --show-config --section origins
python -B .agents/scripts/pinitrepo.py --show-config --section roles
```

On the other computer substitute `copilot-laguna-gemma`. These presets
merge into ignored personal settings. Keys outside the preset are retained.
Add `--personal-patch` with a JSON mapping to override model IDs or preferences,
for example `'{"capabilities":{"parallel_execution":"disabled"}}'` in a POSIX
shell. Keep project paths in shared configuration. Origins shows explicit
keys and the highest layer that set each. Effective role outputs also reflect
aliases, inherited defaults and policy constraints.

## Recovery and configuration changes

New runs use version 2 settings fingerprints. A change to paths.reports
leaves the execution identity unchanged. Batch validation checks the original
planned concurrency against the current maximum. Restoring capacity never
enlarges a recorded plan. Other effective changes, including models, checks
and isolation policy, require restoring the original settings or starting
a fresh run. Legacy fingerprints retain their exact original comparison.
Never rewrite historical settings to bypass a mismatch. Review active runs
before upgrading. Recheck host readiness even after a successful state check.
