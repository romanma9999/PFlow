# Configure a checkout

[Documentation](../README.md) · [Settings reference](../reference/settings.md)

## Change preferences at any time

In Codex CLI, enter `rinitrepo`, `rconfigrepo` or `rinitproject` to browse settings.
The skill uses the client's choice picker when available. For a full screen with
arrow keys and Enter, run one of these commands in your terminal from the repository root.

```sh
python -B .agents/scripts/rinitrepo.py menu
python -B .agents/scripts/rconfigrepo.py menu
python -B .agents/scripts/rinitproject.py menu
```

Use **S** to review, **Enter** to select and **Esc** to go back.
Project answers are draft-only. See the [keyboard guide](interactive-menus.md).

Initialization includes `rconfigrepo`. You can use it again without reinstalling.
For example, to make `rfinalize --exec` direct while keeping `rplan` automatic:

```text
rconfigrepo set defaults.skills.rfinalize.route direct
rconfigrepo explain rfinalize --exec
rconfigrepo set lessons.recording false
rconfigrepo --dry-run set paths.prompts engineering/prompts
```

The route and recording changes are personal. The path preview changes nothing. See
[workflow defaults and scopes](preferences.md).

## Choose a guide

- [Select a client](environments.md) and check [bundled model assignments](../reference/models.md).
- [Customize workflow defaults](preferences.md) or [use an example](examples/README.md).
- [Automate setup](catalog.md) or [maintain version 1 settings](compatibility.md).
- Check [runtime support and migration](runtime.md) before changing an active checkout.

## Where a change belongs

| Intent | Setting |
| --- | --- |
| Use direct execution for one command | Explicit `--route direct` on that invocation |
| Change routing for future finalizations | Personal `defaults.skills.rfinalize.route` |
| Limit parallel work across the project | Shared `execution.max_concurrency` |
| Keep pain files off for everyone | Shared `features.lessons_learned` set to false |
| Change who can approve a release | [Project definition](../guides/project-initialization.md) |
