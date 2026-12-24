# RFlow documentation

[First task](getting-started/quickstart.md) · [Installation](getting-started/installation.md) · [Fix a problem](troubleshooting.md) · [Back to the repository](../README.md)

**Read offline** · Open `RFlow-Documentation.html` from the repository root. You can move this single file anywhere. Press Ctrl+K or Cmd+K to search, expand flowcharts for detail, and use the printer icon to save a page as PDF.

**New here?** Start with a [read-only walkthrough](getting-started/quickstart.md). For a team adopting RFlow, follow [your first project](getting-started/first-project.md).

## Work on a project

| Goal | Guide |
| --- | --- |
| Turn a rough request into a clear task or review existing work | [Task definition](guides/task-definition.md) |
| Choose between direct execution, a single plan and a batch | [Planning](guides/planning.md) |
| Run a task or a prepared plan | [Execution](guides/execution.md) |
| Evaluate test evidence and independent review | [Verification](guides/verification.md) |
| Resume after an interruption | [Recovery](guides/recovery.md) |
| Set engineering milestones, deliverables and approval rules | [Project initialization](guides/project-initialization.md) |
| Change a requirement or fix a defect under an existing rule | [Specification management](guides/specification-management.md) |
| Review library records, trace links and migrate existing specifications | [Library guide](library.md) |

## Configure RFlow

[Overview](configuration/overview.md) · [Keyboard menus](configuration/interactive-menus.md) · [Environment selection](configuration/environments.md) · [Workflow preferences](configuration/preferences.md) · [Profiles and automation](configuration/catalog.md) · [Example files](configuration/examples/README.md)

| Host or setup | Guide |
| --- | --- |
| Codex CLI or VS Code with Codex | [Codex](integrations/codex.md) |
| GitHub Copilot Desktop or VS Code with Copilot | [Copilot](integrations/copilot.md) |
| Approved features, staging and waves | [Spec Kit](integrations/speckit.md) |
| Host support, fallback and upgrades | [Runtime](configuration/runtime.md) |
| Version 1 settings and manual overrides | [Compatibility](configuration/compatibility.md) |

## Look up a detail

[Skills](reference/skills.md) · [Flags by skill](reference/flags.md) · [Settings and defaults](reference/settings.md) · [Models by role](reference/models.md) · [File locations](reference/artifacts.md) · [Terminology](reference/terminology.md)

## Understand or extend the framework

[Architecture](architecture/overview.md) · [Workflows](architecture/workflows.md) · [Agent responsibilities](architecture/agents.md) · [Execution](architecture/execution.md) · [State](architecture/state-and-recovery.md) · [Decisions](architecture/decisions/0001-documentation.md) · [Maintenance and tests](architecture/maintenance.md) · [Portability test history](verification.md) · [Changelog](../CHANGELOG.md)

For an agent working in this repository, start with [AGENTS.md](../AGENTS.md) and the [skill manifest](../.agents/skill_discovery_manifest.json). The [contract directory](../.agents/skills/_rflow_shared/README.md) is available for targeted lookup.
