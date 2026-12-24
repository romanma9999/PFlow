# Set up your first project

[Documentation](../README.md) · [Configuration](../configuration/overview.md)

Use a small, version-controlled project with an existing test command. Start in its root and review the working tree before setup. Keep unrelated local changes separate.

1. [Install the required files](installation.md). Ask `rinitrepo` to select the host and models you actually have. Review the shared files and ignored personal choices.
2. In `rconfigrepo`, inspect **Artifact paths → Prompts** and **Lessons / pain files**. Keep the defaults or preview your team's paths. Review and commit shared installation changes only. Confirm that personal files remain ignored.
3. Run `rinitrepo doctor`. If isolated reviewers or worktrees are unavailable, decide whether direct development evidence is sufficient. A required independent review still applies.
4. Decide whether the product needs persistent [engineering decisions](../guides/project-initialization.md). An existing repository can keep its current rules. For an amendment, review the existing source and seek approval for the exact delta.
5. Follow the [first task](quickstart.md), then inspect the route. For a bounded fix under unchanged requirements, choose `rplan --exec` when ready to authorize implementation. Check the [evidence](../guides/verification.md) before accepting a result.

## Team handoff

Share the approved task, reviewed policy and exact artifact paths. A coworker should select their own host with `rinitrepo`. Their personal model choices may differ. Project paths, verification requirements and limits must remain consistent. For interrupted work, share the run identity and follow [recovery](../guides/recovery.md) in the original checkout.
