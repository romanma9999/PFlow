# Turn a request into a task

[Documentation](../README.md) · [Plan the work](planning.md)

Examples assume built-in defaults. Use `rconfigrepo explain rfinalize` to check whether your settings will cause a save, planning or execution.

## Nominal Task Definition Flow (TDF)

`TDF = rcreate → rclarify* → rrefine → rfinalize`

Send **one prompt at a time** in your assistant and review each reply.
TDF and NDF are shorthand for sequences of prompts. Enter the individual
skill prompts in the example below. The `*` means zero or more rounds of
clarification.

```text
rcreate Reject empty project names and add a regression test.
rclarify Treat whitespace-only names as empty too.
rclarify Keep the existing error message for empty names.
rrefine
rfinalize
```

Use `rclarify` whenever you have an answer or correction. Multiple rounds
are normal. `rrefine` reviews the draft and suggests improvements. If it
raises a question, answer with `rclarify` and review again as needed.
Once the draft is ready, `rfinalize` returns the finished prompt.

You can stop here without saving or executing anything. If the first draft
already covers the task, the short form is `rcreate → rfinalize`. The
readiness review is part of the nominal flow and optional in RFlow.

Task definition requires no installation, Python or specification files.
If your host cannot discover the [installed skills](../../.agents/skill_discovery_manifest.json),
give it [rcreate](../../.agents/skills/rcreate/SKILL.md) and access to the referenced contracts.

## Which prompt should I send?

| Goal | Prompt | Where it stops |
| --- | --- | --- |
| Finish a task definition | `rfinalize` | Ready-to-use prompt |
| Keep the prompt | `rfinalize --save` | Verified saved file |
| Change a rule or record a design decision | `rfinalize --spec` | Review, then authorized specification publication and checks |
| Fix a bounded defect under the existing rule | `rfinalize --exec --route direct` | Direct development evidence |
| Prepare implementation of approved behavior | `rplan` after plain finalization | Recommended handoff, plan or batch |
| Choose a route and implement | `rfinalize --exec` | Execution on the selected route |

For example, send `rcreate Change the alarm limit from above 8 °C to above 7 °C`,
then `rfinalize --spec`. Review the exact diff before approving. Use this flag
alone. Implementation needs a separate finalized task. If the approved rule
already says **above 8 °C** and the alarm trips at exactly 8, send
`rcreate Fix the false alarm at 8 °C under the existing rule`, then
`rfinalize --exec --route direct`. The [worked examples](../library.md#specification-only-review)
show both paths, including exceptions missing from an index.

## Review existing work

Use [rreview](../../.agents/skills/rreview/SKILL.md) for a read-only engineering
review at any time. It needs no task definition or plan. Send one prompt.

```text
rreview
rreview src/auth/ for error handling and test gaps
rreview main...HEAD
rreview specs/001-login/ for conflicting requirements
rreview the entire repository for architectural maturity
```

With no target, it covers staged, unstaged and untracked changes, excluding
ignored files. A clean working tree ends the review. A three-dot range reviews
changes from the merge base to the right-hand commit.

The response ranks findings with stable IDs, source references, impact and
acceptance criteria. It makes no edits and grants no acceptance. Use `rrefine`
for a draft prompt and `rverify` for an assigned exact-candidate audit.

To pursue selected findings, start a separate task in the same conversation.

```text
rcreate Address R1 and R3 from this review.
```
