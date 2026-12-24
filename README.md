# RFlow

Turn an engineering request into a task, choose how to implement it and check the result. You can stop at a reviewed prompt, run a small fix directly or require an independent verdict on a specific Git commit.

[**Documentation**](docs/README.md) · [Quickstart](docs/getting-started/quickstart.md) · [Skills](docs/reference/skills.md) · [Settings](docs/reference/settings.md) · [Troubleshooting](docs/troubleshooting.md)

**Offline manual** · Open `RFlow-Documentation.html` from the repository root in a browser. On GitHub, select the file and choose **Download raw file**. Double-click the saved file to read, search, explore diagrams and print. No installation or internet connection is needed.

## First task

### Nominal Task Definition Flow (TDF)

Send these prompts **one at a time** in an assistant with access to the skills. Examples assume built-in defaults. In a configured checkout, check `rconfigrepo explain rfinalize` before relying on the stopping point.

```text
rcreate Reject empty project names and add a regression test.
rclarify Treat whitespace-only names as empty too. Keep the current error message.
rrefine
rfinalize
```

The result is a ready-to-use prompt. You can skip clarification when there are no gaps and skip refinement when you have already reviewed the task. [Task definition guide](docs/guides/task-definition.md)

### Nominal Development Flow (NDF)

After [setup](#install) and successful finalization, send `rplan --dry-run` to preview the route. When ready, `rplan --exec` chooses a route and starts work. [Planning guide](docs/guides/planning.md)

## Common workflows

| I want to… | Start here |
| --- | --- |
| Choose a command, scope or approval boundary | [Skill reference](docs/reference/skills.md) |
| Run directly, execute a plan or integrate a batch | [Execution](docs/guides/execution.md) |
| Recover interrupted work | [Recovery](docs/guides/recovery.md) |
| Check a result | [Verification](docs/guides/verification.md) |

### Finalization shortcuts

Use `rfinalize --save` to keep the prompt or `rfinalize --plan` to prepare work and stop. `rfinalize --exec` routes automatically by default. For the previous direct behavior, use `rfinalize --exec --route direct`. [Flags and aliases](docs/reference/flags.md)

### Change preferences at any time

Open `rconfigrepo` or the [keyboard menu](docs/configuration/interactive-menus.md). Set personal defaults, team limits, prompt paths and pain file preferences. [Complete settings](docs/reference/settings.md)

### Which prompt should I send?

Use [task examples](docs/guides/task-definition.md#which-prompt-should-i-send) to distinguish a repair from a requirement change.

## Review existing work

`rreview` inspects pending changes without editing. To address selected findings, start a separate task in the same conversation.

```text
rcreate Address R1 and R3 from this review.
```

## Optional Project Initialization Flow (PIF)

`rinitproject` drafts or reviews engineering decisions. [Define milestones and deliverables](docs/guides/project-initialization.md) before seeking publication through `rfinalize --spec`.

## Choose how specifications are managed

[Pure RFlow](docs/guides/specification-management.md) uses ordinary Markdown. [Managed projects](docs/integrations/speckit.md) use Spec Kit sources and a reviewed library.

## Install

Follow the [installation guide](docs/getting-started/installation.md) to copy the required directories, prepare Python and choose your host. To finish setup in a prepared checkout, run the following in a terminal.

```sh
python -B .agents/scripts/rinitrepo.py menu
python -B .agents/scripts/refresh_skill_discovery.py refresh
python -B .agents/scripts/check_standalone.py
```

## Execution and verification

Check host capabilities with `rinitrepo doctor`. [Understand what a verdict proves](docs/guides/verification.md) and [find run evidence](docs/reference/artifacts.md).

## Maintain the framework

[Architecture](docs/architecture/overview.md) · [Working rules](AGENTS.md) · [Documentation maintenance](docs/architecture/maintenance.md) · [Change history](CHANGELOG.md)

In a trusted development checkout, refresh discovery after skill changes and regenerate references after changing their sources. Run checks from the repository root. The regression suite needs Git, local processes and loopback sockets.

```sh
python -B .agents/scripts/refresh_documentation.py check
python -B .agents/scripts/check_standalone.py
python -B .agents/skills/_rflow_shared/scripts/validate_flowspec_workflow.py
python -B .agents/skills/_rflow_shared/scripts/validate_phase_gates.py
python -B .agents/skills/_rflow_bench/scripts/controller.py validate
python -B .agents/skills/_rflow_shared/scripts/run_rflow_tests.py
```
