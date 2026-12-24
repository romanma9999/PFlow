# Execute a change

[Documentation](../README.md) · [Routing](planning.md) · [Check the result](verification.md)

Start with an approved scope and a finalized task. Check `rinitrepo doctor` for the requested host capabilities and inspect pending changes. Git-based work needs a base commit. Examples use built-in defaults and sample paths. Substitute the exact files reported for your task. Choose **one** entry point.

## Which input do you have?

| Starting point | Assistant prompt | Outcome |
| --- | --- | --- |
| Draft ready for finalization | `rfinalize --exec` | Final QA, then delegation according to the resolved route |
| Successfully finalized task | `rplan --exec` | Evaluate repository evidence, choose a route and delegate |
| Saved prompt for a bounded fix | `rexec prompts/reject-blank-names.md` | Direct implementation with development checks |
| Reviewed cohesive plan | `rexecplan prompts/plan-import.md` | Durable run for a specific plan |
| Validated batch | `rexecbatch --max-concurrency 2 prompts/batch-export/batch-index.md` | Isolated children and integrated audit |
| Staged managed feature | `rexecspecs 001-login` | Ordered waves from a verified [stage](../integrations/speckit.md) |

## Bounded change

For a blank-name bug, inspect the approved rule and affected validation entry points. If the behavior is settled, a direct fix can cover the validator and regression tests. Ask for one fresh independent verdict with `rexec --assurance verify prompts/reject-blank-names.md`. A direct verdict ends that review. It cannot start a durable judge-directed repair cycle.

## Coupled change

A CSV import that changes parsing, validation and persistence shares a data contract. After finalization use `rplan --route single --no-exec` to inspect one plan. Check the migration and rollback conditions, affected files, acceptance criteria and validation commands before sending the reported `rexecplan` invocation. Record the run path for [recovery](recovery.md).

## Independent work

Two independent exporters might qualify for a batch. If both edit a shared registry or depend on a common migration, resolve the coupling first. The planner needs evidence of independence. A concurrency limit only caps scheduling. Each child needs acceptance and the exact integrated result needs its own audit.

If the route is blocked, inspect the reason and revisit scope, prerequisites or host support. Requiring a route does not waive verification.
