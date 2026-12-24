# Recover interrupted work

[Documentation](../README.md) · [How state is protected](../architecture/state-and-recovery.md)

Keep the original checkout, worktrees, plan, run evidence and settings intact. Locate the exact path from the last response. Replace `<run.json>` below with the reported path, including its filename.

## Inspect before acting

```text
rstate validate <run.json>
rstate summarize <run.json>
rstate resume-point <run.json>
```

These queries are read-only. Identify the owner, current candidate, last published action, blockers and outstanding cleanup. If a dispatch may have completed, reconcile the actual result and Git state with the owner before another attempt. A lost response alone does not establish that the operation failed.

| Observation | Next action |
| --- | --- |
| Valid, resumable cohesive run | `rexecplan resume <run.json>` |
| Valid, resumable parent batch | `rexecbatch resume <run.json>`. Let the parent reconcile children. |
| Interrupted managed stage | Check `rstate specs 001-login`, then use `rexecspecs resume 001-login` for the matching feature or the exact run folder. |
| Already terminal | Review the recorded outcome and any remaining cleanup. Do not start a duplicate run. |
| Changed plan, invalid evidence or structural drift | Stop. Recover the verified inputs or authorize a fresh plan and run. Preserve the original evidence. |
| Direct task without durable state | Inspect the actual diff and checks. Decide what remains before requesting another pass. |

## Example interruption

A worker committed its change, but the client closed before showing the review. Use the saved run path. If the resume point identifies an outstanding judge assignment, resume through the owning executor. Do not ask the worker to implement the change again. A newer model preference applies to future runs. Resume retains the existing run's worker settings.
