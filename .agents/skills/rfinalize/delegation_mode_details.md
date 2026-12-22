---
canonical_path: .agents/skills/rfinalize/delegation_mode_details.md
domain: rfinalize_delegation_modes
load_tier: workflow_on_demand
---

# rfinalize Delegation Modes

Load this file only after `rfinalize` recognizes `--save`, `--plan`, or
`--exec`.

Flag precedence is `--exec` > `--plan` > `--save`; `--save --plan` is
`--plan`, while `--exec --save` and `--exec --plan` are `--exec`. Remove
recognized flags before interpreting remaining text. If final QA produces no
prompt, stop before saving, planning, or execution.

| Mode     | Route after successful finalization                            | Main user-facing result                                      |
| -------- | -------------------------------------------------------------- | ------------------------------------------------------------ |
| `--save` | Delegate the raw prompt to `rsavefinal`, then stop             | Save result                                                  |
| `--plan` | Delegate to `rsavefinal`, then `rplan`                         | Saved path plus plan output; do not re-dump                  |
| `--exec` | Delegate to `rsavefinal`, verify the save, then invoke `rexec` | Saved path plus normal direct `rexec` development evidence   |

For `--plan`, load `_rflow_shared/plan_path_contract.md`, consume and forward
only `--plan-group <safe-subpath>` and `--plan-prefix <slug>`, and fail closed
on invalid or missing values. Planning-only options, including `--plan-group`
and `--plan-prefix`, are invalid when `--exec` selects the branch; reject them
instead of forwarding or ignoring them.

## Planning branch

After successful final QA, delegate the raw prompt to `rsavefinal` and require
its Post-save verification (R10). Invoke `rplan` with the exact saved prompt
path returned by `rsavefinal`. Do not reconstruct task state from conversation
history or send an alternate summary. `rplan` consumes the finalized
task-definition projection in that file as its sole semantic task input.

## Direct execution branch

After successful final QA, delegate the raw prompt to `rsavefinal` first. Use
its existing naming, location, persistence, and verification behavior. Require
both a successful save result and its existing Post-save verification (R10)
evidence that the exact saved path exists and is non-empty. If either is
missing or failed, stop and do not invoke `rexec` or `rplan`.

Invoke plain `rexec <saved-prompt-path>` with the exact path returned by the
successful save. Do not reconstruct the prompt, forward an in-memory copy,
invoke `rplan`, add `--verify`, or override the normal implicit-auto
review-cycle decision. Do not fall back to planning when direct execution
cannot proceed.

`rexec` consumes the finalized task-definition projection in the saved prompt
as authoritative. It does not rerun finalization or task-readiness review.

If `rexec` fails or blocks, preserve and report the saved prompt path. On every
`--exec` outcome after a successful save, return that path plus the normal
direct `rexec` development evidence or failure/blocking evidence without
reprinting the complete finalized prompt.

Delegated skills own their save, planning, execution, naming, verification,
and dispatch behavior within the selected branch.
