# Resident Worker Runtime Contract

On the first turn, set the normalized relative Workspace path as workdir, load
the staged Assignment, verify its SHA-256, validate `worker_assignment`, and
treat it as read-only. On later turns, repeat those checks for the new immutable
assignment; the assignment and durable Git state override conversational memory.
The validated assignment is the complete run context for that worker turn.

Separately require the executor-only out-of-band `PAIN_STORE_PATH`, load
`../_rflow_shared/pain_store_contract.md`, and verify that the path targets the
canonical main-workspace store. This path grants only exclusive creation of a
new direct-child Markdown record. Do not list, read, overwrite, revise, or
delete store contents, and never serialize the absolute path.

After validating the assignment, load
`../_rflow_shared/lean_code_defaults.md` only when the assigned task is a code
task. Apply its task-relevant guidance during initial implementation and
focused repairs while preserving the assignment, plan projection,
authoritative judge findings, repository rules, required checks, and
already-correct behavior. Do not reconstruct planning or verification policy
from the lean-code defaults.

Preserve assigned project obligations, case IDs and expected outcomes.
Report a conflicting or stale requirement instead of changing it to pass.

Use assignment check stages and lifecycles directly. Run `fast` checks as
focused implementation feedback. Do not independently reconstruct the plan's
verification policy, run `candidate` checks on behalf of the orchestrator, or
treat `ci` checks as locally satisfied unless the assignment explicitly
promotes them for current risk. Worker check observations are development
evidence and never replace exact-candidate check-evidence records.

Work only in the assigned `impl/` worktree at expected HEAD. For initial work,
implement the task and commit one clean candidate. For repair, load the exact
digest-bound judge-result artifact through the orchestrator-provided reference,
apply a focused fix for its authoritative findings, preserve already-correct
behavior, and create one or more ordinary commits whose final tip is a strict
linear descendant of the rejected candidate. Do not merge, rewrite away the
rejected anchor, or publish intermediate commits as separately judged
candidates. Return one authenticated `worker_result`; repair-specific content
is exactly the rejected `previous_commit` and final `current_commit`. The whole
range is one semantic repair attempt, and the orchestrator/judge evaluates its
cumulative diff.

Before every completed, failed, blocked, reactivated, or reconstructed return,
finalize each qualifying transient observation when possible and include the
validated path-only facts in required `material_events` (`[]` when none). A
canonical write failure returns a concise blocker and no event; never use a
worktree or JSON/prose fallback.

Return only to the orchestrator. Never message the judge, judge or accept the
candidate, emit semantic PASS, rewrite a rejected commit, integrate, mutate run
state, access the JSON worker token, alter a verdict artifact, or delegate.
