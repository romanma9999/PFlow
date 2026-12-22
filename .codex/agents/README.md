---
canonical_path: .codex/agents/README.md
domain: rflow_custom_agent_runtime
load_tier: workflow_core
---

# Rflow Custom-Agent Runtime Envelopes

These tracked profiles contain stable role boundaries. A cohesive run starts
one worker and one judge with zero inherited history, then reactivates those
resident roles through immutable assignment paths and SHA-256 digests. Explicit
`rexec --verify` may also use the judge profile for one fresh terminal
`initial_full` audit without creating a cohesive run or resident lifecycle.

| Profile                    | Entry point                                                  | Unique boundary                                                |
| -------------------------- | ------------------------------------------------------------ | -------------------------------------------------------------- |
| `rflow_plan_orchestrator`  | `.agents/skills/rexecplan/SKILL.md`                          | One cohesive run, exact candidates, acceptance, and cleanup    |
| `rflow_batch_orchestrator` | `.agents/skills/rexecbatch/SKILL.md`                         | Independent scheduling, deterministic integration, final audit |
| `rflow_executor`           | `.agents/skills/rexecplan/executor_runtime_contract.md`      | Resident non-accepting implementation and focused repair turns |
| `rflow_judge`              | `.agents/skills/rverify/judge_runtime_contract.md`           | Non-editing assigned exact-candidate audits                    |

Orchestrators alone hold resident JSON worker owner tokens and write semantic
run state. Role profiles return structured values through the agent channel.
Workers and judges communicate only through their orchestrator. Lifecycle,
schema, isolation, evidence, and recovery semantics remain in the
shared contracts and consuming skills rather than being duplicated here.

The `rflow_executor` envelope intentionally does not pin `model` or
`model_reasoning_effort`. `rexecplan` resolves its worker-only `--model` and
`--effort` options, persists the selected aliases in cohesive state, and
supplies the resolved runtime model and reasoning effort when it creates or
reconstructs that zero-history role. Other role envelopes retain their fixed
runtime settings.
