# GitHub Copilot

[Documentation](../README.md) · [Environment choices](../reference/models.md) · [Profile automation](../configuration/catalog.md)

Use **GitHub Copilot Desktop** for the Windows desktop client and **VS Code + GitHub Copilot** for the editor. Each has its own allowed profiles. Select the relevant environment in `rinitrepo`. Keep secrets in the client.

## Verify the selection

- In VS Code, use **Chat → Manage Language Models** to confirm provider IDs and tool support. For compact profiles, supply the exact provider IDs for each requested alias.
- Inspect the proposed role assignments and generated personal agents before applying. Keep checkout-specific files ignored. RFlow leaves Copilot reasoning effort to the client.
- Compare `rinitrepo show` with the current picker. If the executor is pinned, change the profile in **Environment and models**. A workflow override cannot bypass that assignment.
- Check `rinitrepo doctor`. Compact profiles request sequential execution. Verify that a reviewer actually receives an independent context before relying on an independent verdict.

For an older installation with manually assigned agents, follow the [version 1 compatibility guide](../configuration/compatibility.md#github-copilot).
