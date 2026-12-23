---
canonical_path: .agents/skills/rfinalize/delegation_mode_details.md
domain: rfinalize_delegation_modes
load_tier: workflow_on_demand
---

# rfinalize Delegation Modes

If final QA produces no prompt, stop before saving, planning, or execution.
Use only the new `### Prompt` projection. Never reconstruct the task from
earlier conversation or substitute a summary.

| Mode | Route after successful finalization |
| --- | --- |
| `--save` | Delegate the raw prompt to `rsavefinal`, then stop |
| `--direct` | Save through `rsavefinal`, verify, then invoke `rexec` |
| `--plan` | Save through `rsavefinal`, verify, then invoke `rplan` and stop |
| `--plan-exec` | Delegate once to `rplan --exec` with the finalized prompt |

## Planning branch

For `--plan`, require a successful `rsavefinal` result and Post-save verification (R10).
Stop if either fails. Give `rplan` the exact saved prompt path as its sole semantic task input.
Report that path and the planning result. Do not execute the recommendation.

For `--plan-exec`, invoke `rplan --exec` exactly once with the same finalized
projection as plain `rfinalize` followed by `rplan --exec`. Do not add a separate
save step. Let `rplan` own artifact creation, route selection, verification
requirements and execution delegation. Return its outcome, including any
blocker or failure. Never dispatch an executor yourself or retry another route.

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
`--direct` outcome after a successful save, return that path plus the normal
direct `rexec` development evidence or failure/blocking evidence without
reprinting the complete finalized prompt.

Delegated skills own their save, planning, execution, naming, verification,
and dispatch behavior within the selected branch.
