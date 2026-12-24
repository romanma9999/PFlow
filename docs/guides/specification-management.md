# Decide whether to change a specification

[Documentation](../README.md) · [Library operations](../library.md) · [Spec Kit](../integrations/speckit.md)

Suppose the approved rule says **alert above 8 °C**. Start with the source, exceptions and tests. If two sources disagree, reconcile them with the owner first.

| Request | Decision | Path |
| --- | --- | --- |
| The alarm incorrectly trips at exactly 8 °C | Repair under an unchanged rule | Define a fix and test 7.9, 8.0 and 8.1 °C |
| The customer now wants a 7 °C threshold | Change product intent | Draft the new rule, affected checks and consumer impact |
| The organization changes who can approve release | Project policy amendment | Review the source using [project initialization](project-initialization.md) |

## Review a new rule

```text
rcreate Change the alert threshold to above 7 °C during active monitoring. Leave calibration unchanged.
rclarify Preserve the five-second response limit. Update the planned boundary cases.
rfinalize --spec
```

Inspect the complete diff, source revision, affected consumers and intended destinations. Approval applies only to that proposal. If it changes, review again. After publication, define a separate implementation task against the approved revision.

## Pick the source workflow

In pure mode, read ordinary project Markdown and search for unindexed rules. No provider setup is required. In managed mode, use reviewed Spec Kit sources, the approved constitution and current indexes. Follow [managed planning](../integrations/speckit.md#plan-and-implement-an-approved-feature) for staged features. Do not start the ordinary implementation flow in parallel for the same work.

Finding a `.specify` folder does not switch modes. For an existing pure library use [reviewed migration](../library.md#adopt-an-existing-pure-library).
