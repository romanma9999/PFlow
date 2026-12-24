# Try a task without editing files

[Documentation](../README.md) · [Install the tools](installation.md)

Use an assistant with access to the RFlow skills. Enter each line as a separate chat message. If the client needs a skill picker, use it to select the named skill first. These are prompts, not terminal commands.

## 1. Describe the change

```text
rcreate Reject empty project names and add a regression test.
```

Look for an objective, boundaries, missing information and testable outcomes. If the assistant asks whether whitespace counts, answer in the same conversation.

```text
rclarify Reject whitespace-only names too. Preserve the current message for empty names.
```

## 2. Check the draft

```text
rrefine --no-auto
```

Check for one valid name, a blank name and a name containing only spaces. Resolve any important gaps with `rclarify`. You can stop here and keep the draft in chat.

## 3. Finish without running

```text
rfinalize --no-exec --no-plan --no-save
```

This explicitly turns off automatic execution, planning and saving even if you configured them earlier. Expect a finalized prompt or a specific unresolved decision. A finished prompt does not show that tests passed.

## 4. Preview the next step

After [installing the tools](installation.md), send `rplan --dry-run` with the finalized prompt still in context. Review the proposed route, write scope and checks. Stop at this preview or continue to [execution](../guides/execution.md).

If skill discovery fails, supply the [rcreate instructions](../../.agents/skills/rcreate/SKILL.md) and their referenced contracts to your assistant. Basic prompt preparation needs no Python or specification tree.
