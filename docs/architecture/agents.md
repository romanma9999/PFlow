# Agent responsibilities

[Architecture](overview.md) · [Canonical role boundaries](../../.agents/skills/_rflow_shared/role_ownership_contract.md)

## Who can accept a change?

```mermaid
flowchart LR
    P[Planner] -->|Plan and criteria| O[Plan orchestrator]
    O -->|Bounded assignment| W[Worker]
    W -->|Candidate and evidence| O
    O -->|Exact audit assignment| J[Independent judge]
    J -->|Verdict| O
    O -->|Validated transition| S[Run state]
    B[Batch orchestrator] -->|Child plan| O
    O -->|Accepted child commit| B
    B -->|Integrated candidate| I[Fresh integrated judge]
    I -->|Integrated verdict| B
```

A worker can change authorized files and run checks. The judge reviews the assigned candidate without editing. The plan orchestrator validates the verdict and owns the decision to accept, repair or stop. At batch scope the parent owns integration and requires its own verdict.

| Question | Authority |
| --- | --- |
| May a planner redefine an unclear requirement? | Return to the definition owner for clarification. |
| Does `rreview` grant acceptance? | It returns advisory findings. A separate task authorizes changes. |
| May `rstate` repair damaged state? | It only reads and reports. The run owner decides the next authorized transition. |
| May the JSON worker decide whether a test passes? | It performs schema-aware publication mechanics. Semantic decisions belong to assigned roles. |
| Can a file or profile prove isolation? | Verify actual host behavior and assignment context before relying on independence. |

[Codex profiles](../../.codex/agents/README.md) describe native role boundaries. Personal selections can change model bindings. They cannot transfer a role's authority.
