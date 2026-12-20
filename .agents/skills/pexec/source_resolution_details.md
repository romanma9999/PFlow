# Source Resolution

Resolve the finalized prompt, validated `direct_execution_handoff`, or cohesive
plan from the one explicit invocation and repository-local files. Do not search
conversation history or alternate files for another task definition. Trust the
selected source's finalized task-definition semantics unchanged. For a direct
handoff, validate only its canonical digest, prompt digest, repository base,
scope, criterion/check transport projection, and routing bindings before use;
do not reopen or semantically validate the task definition. Do not reinterpret
run records from another execution owner.
