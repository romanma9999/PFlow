# Choose a route for a finalized task

[Documentation](../README.md) · [Execution](execution.md)

## Read the route recommendation

After finalizing, preview a name validation change with `rplan --dry-run`.
Check the route, the evidence behind it, the proposed checks and anything
that would block the next step. One local validator might qualify for direct
work. A change shared by importing, storage and validation may need a single
plan. Separate exports qualify for a batch only with verified independence.

If you want a written plan and a chance to review it before implementation,
send `rplan --route single --no-exec`. For execution with automatic routing,
send `rplan --exec` instead. If your saved settings enable previews,
explicitly choose `rplan --no-dry-run --exec` to proceed. See the
[routing diagram](../architecture/execution.md).

## Common workflows

Start with the [task definition flow](task-definition.md) (TDF) using built-in defaults. Each arrow
means to continue after the preceding step succeeds. Replace placeholders
such as `<plan.md>` with the paths RFlow reports. For `<finalized-prompt>`,
use the prompt returned by `rfinalize`.

| Goal | Flow |
| --- | --- |
| Finish with a prompt | `TDF` |
| Save the prompt for later | `TDF → rsavefinal` |
| Run directly | `TDF → rexec <finalized-prompt>` |
| Get one independent verdict on a direct run | `TDF → rsavefinal → rexec --assurance verify <saved-prompt.md>` |
| Preview the route | `TDF → rplan --dry-run` |
| Prepare the handoff, plan or batch and stop | `TDF → rplan` |
| Choose a route and run it (NDF) | `TDF → rplan --exec` |
| Require one durable plan with an independent judge | `TDF → rplan --route single → rexecplan <plan.md>` |
| Run an independent batch when `rplan` selects it | `TDF → rplan → rexecbatch --max-concurrency <limit> <batch-index.md>` |

When you pause after `rplan`, follow its recommended execution command.
For a batch, use the concurrency limit it reports.

### Finalization shortcuts

Replace the **last** prompt in TDF with one of these shortcuts. Send it
once, in place of plain `rfinalize`.

| Last prompt | Equivalent flow |
| --- | --- |
| `rfinalize --spec` | Review an exact specification change, publish only after approval and stop |
| `rfinalize --save` | `TDF → rsavefinal` |
| `rfinalize --plan` | `TDF → rsavefinal → rplan` |
| `rfinalize --exec --route direct` | `TDF → rsavefinal → rexec <saved-prompt.md>` |
| `rfinalize --exec` | `TDF → rplan --exec` with the selected preferences |

**Migration.** The previously retired `rfinalize --exec` now uses automatic routing by
default. For the original direct behavior use `rfinalize --exec --route direct`.
The compatibility aliases `--direct` and `--plan-exec` select direct and auto respectively.
Use `--route single` for one plan or `--route batch` to require proven independence.
Use `--assurance verify` for independent review or `--assurance accept` for durable
acceptance. Strict assurance additionally rotates the judge on required full re-audit.
