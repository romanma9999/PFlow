# Source Resolution

Resolve the finalized prompt, validated `direct_execution_handoff`, or cohesive
plan from the one explicit invocation and repository-local files. Do not search
conversation history or alternate files for another task definition. Trust the
selected source's finalized task-definition semantics unchanged. For a direct
handoff, validate only its canonical digest, prompt digest, repository base,
scope, criterion/check transport projection, and routing bindings before use;
do not reopen or semantically validate the task definition. Do not reinterpret
run records from another execution owner.

Use `parse_rexec_text` on the original invocation before splitting or
normalizing the prompt. For a cohesive plan use the shared `plan_task` reader
with the validated ledger projection. Pass the returned task to workers and
judges unchanged. Only use literal task-owned paths for candidate materialization.
Expand patterns into a reviewed file inventory before calling the runtime.
