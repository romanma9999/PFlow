# How RFlow fits together

[Documentation](../README.md) · [Design decision](decisions/0001-documentation.md) · [Maintenance](maintenance.md)

Follow one request through four boundaries. A prompt to reject blank names has different owners at each step.

| Boundary | Owner | What crosses the boundary |
| --- | --- | --- |
| Discovery and definition | [Manifest](../../.agents/skill_discovery_manifest.json), then the invoked skill | User intent, constraints, decisions and a finalized task |
| Planning | [rplan](../../.agents/skills/rplan/SKILL.md) and its routing validator | A direct handoff, one plan or a validated independent batch with checkable criteria |
| Execution | [Route owner](agents.md) and [shared runtime](../../.agents/skills/_rflow_shared/scripts/rflow_runtime/) | Implementation evidence, exact candidates and, for durable work, owner-controlled state |
| Verification | [rverify](../../.agents/skills/rverify/SKILL.md) and the execution owner | A verdict for the assigned candidate and a separate acceptance or recovery decision |

A blank-name task might require tests for empty, whitespace-only and valid names. The planner can identify test files and commands. Changing whether whitespace is allowed changes the task itself and goes back to definition.

## Where to investigate

- Unexpected delegation → [workflow and option resolution](workflows.md).
- Ownership or isolation → [roles](agents.md) and the [operational contracts](../../.agents/skills/_rflow_shared/README.md).
- A route, worker or integration problem → [execution](execution.md).
- A stale candidate or interrupted dispatch → [state and recovery](state-and-recovery.md).

Skills describe what the assistant should do. Validators check specific data and transition invariants. A valid file alone cannot establish that an agent followed its instructions, the host isolated a reviewer or the implementation satisfies an unstated requirement.
