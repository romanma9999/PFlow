# Routing and execution

[Architecture](overview.md) · [Execution guide](../guides/execution.md)

## Route selection

```mermaid
flowchart TD
    A[Finalized task and repository evidence] --> B[Assess scope and required assurance]
    B --> C{Eligible routes}
    C -->|Bounded change| D[Direct handoff]
    C -->|Coupled work| E[One cohesive plan]
    C -->|Independent children| F[Validate proof and batch index]
    F -->|Valid| G[Batch]
    F -->|Invalid| H[Revisit decomposition]
    D -->|Execution requested| I[rexec]
    E -->|Execution requested| J[rexecplan]
    G -->|Execution requested| K[rexecbatch]
    K --> L[Child runs and integration]
    L --> M[Fresh integrated audit]
```

The diagram shows the available outcomes. The [routing validator](../../.agents/skills/rplan/scripts/routing_validator.py) owns the decision rules. A complexity label alone cannot prove that two tasks are independent. Forced routes must be eligible. Failure of an explicit batch request blocks that request.

## What each route preserves

- **Direct** uses the finalized task. A bounded review and fix pass can provide development evidence. Requested terminal verification can produce one independent verdict.
- **Cohesive** keeps a resident worker and judge bound to one plan. Each review names a candidate. Repairs consume a bounded budget. A required full audit can replace the judge under strict assurance.
- **Batch** freezes child inputs, caps scheduling by evidence, policy and live resources, then integrates accepted commits in declared order. A merge conflict or required semantic reconciliation invalidates independence. Even a clean merge requires a fresh integrated review.

Managed features can have dependencies across waves. Each concurrent wave still needs the [independence contract](../../.agents/skills/_rflow_shared/independence_contract.md). A flat batch cannot schedule an arbitrary dependency graph.
