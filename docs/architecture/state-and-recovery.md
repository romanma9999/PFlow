# Durable state and recovery

[Architecture](overview.md) · [Recovery procedure](../guides/recovery.md)

## Decision points in a cohesive run

```mermaid
flowchart TD
    A[Freeze plan and settings] --> B[Publish assignment]
    B --> C[Worker candidate]
    C --> D[Independent audit]
    D -->|Accept| E[Validate candidate and evidence]
    E -->|Valid| F[Publish acceptance]
    D -->|Repair allowed| B
    D -->|Full audit required| G[Select eligible judge]
    G --> D
    D -->|Terminal failure| H[Record failure]
    B -. Interrupted .-> I[Inspect saved state and reconcile]
    I -->|Existing result| C
    I -->|Uncertain side effects| J[Stop for resolution]
```

This is a decision diagram. The [workflow state contract](../../.agents/skills/_rflow_shared/workflow_state_contract.md) defines the actual records and legal transitions. A direct run lacks this durable lifecycle.

## Invariants during recovery

- An owner freezes source identity and execution settings. A changed plan or incompatible policy blocks continuation. New workflow defaults do not rewrite a previous assignment.
- Publication binds the complete successor to the expected current digest. Replaying the same recorded transition is idempotent. Reusing its identity for different content is invalid.
- An interruption can leave a published intent with an unknown external outcome. Reconcile host identity, Git and immutable results before attempting more work. Never infer nonexecution from missing transport output.
- A verdict is tied to a candidate and assignment. Acceptance and terminal publication cannot be duplicated. Cleanup and evidence collection do not change a failed verdict into acceptance.

Use [rstate](../reference/skills.md#rstate) for inspection. The parent retains compact child summaries and owns reconciliation of reservations and integration.
