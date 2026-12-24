# Verify a change

[Documentation](../README.md) · [Evidence locations](../reference/artifacts.md) · [Recovery](recovery.md)

Start with the requirement and the exact result you intend to use. For “reject blank names”, check an empty input, whitespace-only input and a valid name. A green test that only checks the empty string leaves the whitespace condition open.

| Evidence | What it establishes | What still needs checking |
| --- | --- | --- |
| `rreview` findings | Advisory issues and proposed criteria | Whether any change was implemented |
| Direct development checks | What the implementer tested | Independence and any missing cases |
| `rexec --assurance verify prompts/task.md` | One independent verdict for the reviewed result | No durable acceptance or orchestrated repairs |
| Accepted cohesive run | The owning orchestrator validated the exact candidate and verdict | Whether the commit you are using still matches |
| Accepted batch | Child acceptance plus the integrated audit | Whether the integrated commit and scope match your release |

## Read a report

1. Match the reported task and criterion IDs to the approved requirement. Check the commit or candidate digest.
2. For each check, inspect the command, inputs, exit status and observed result. Distinguish failed, skipped, unavailable and unexecuted checks. Confirm required artifacts exist and are usable.
3. For independent review, verify reviewer isolation, assignment and candidate identity. A worker's claim or a review of an earlier commit cannot establish acceptance.
4. Record remaining limitations. For project readiness, use `rstate project` and inspect the separate assessment and approval records. A passing change does not award a readiness level.

## If review fails

Return actionable failures to the execution owner. A planned run may have a bounded repair left. For a direct run, decide whether to authorize further work. For a changed requirement, return to [specification review](specification-management.md). See [verification settings](../reference/settings.md#repository-settings) before changing project policy.
