# Codex CLI and VS Code with Codex

[Documentation](../README.md) · [Installation](../getting-started/installation.md) · [Model choices](../reference/models.md)

1. Include the tracked [.codex profiles](../../.codex/agents/README.md) and merge configuration with existing host settings. Preserve local customization.
2. In `rinitrepo` select **Codex** or **VS Code + Codex**. Choose the current model, bundled profile or custom provider IDs. Review the generated private roles.
3. Compare `rinitrepo show` with your client. Planning uses the current session. Inspect the executor and judge assignments separately. Verify available reasoning levels before requesting a worker override.
4. Run `rinitrepo doctor` and check actual capabilities. A successful installation alone cannot prove that resident agents, worktrees or local sockets are available.

## Which menu opens?

The skill requests native choices if your Codex session offers them. Otherwise it can present numbered options. For arrow keys and Enter, run the following directly from the project root in a terminal you control.

```sh
python -B .agents/scripts/rconfigrepo.py menu
```

Select **rfinalize → --route → direct** to change the route used by that skill. Review and confirm, then use `rconfigrepo explain rfinalize --exec`. This does not switch on automatic execution. See [keyboard controls](../configuration/interactive-menus.md).
