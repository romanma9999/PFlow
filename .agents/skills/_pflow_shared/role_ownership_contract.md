---
canonical_path: .agents/skills/_pflow_shared/role_ownership_contract.md
domain: pflow_role_ownership
load_tier: workflow_on_demand
---

# Pflow Role Ownership and Maintenance

This file is the canonical role-boundary and maintenance owner. Role-local
skills describe only the consequences of these boundaries. Load it only when
role authority, cross-role routing, simplification ownership, shared-contract
routing, or pflow format maintenance is active or ambiguous.

## Optional Simplification Contract

`psimplify` requires explicit `psimplify <target-or-scope>` invocation or that
exact authorized plan step; it is never automatic cleanup. It applies
`lean_code_defaults.md` to existing code inside that scope and may write either
behavior-preserving cleanup or an authorized behavior-changing lean delta. It
cannot redefine user requirements, repository rules, specifications, or public
contracts. When a proposed delta conflicts with higher-precedence authority,
it makes no repository edits and requests targeted approval. Behavior outside
the authorized delta remains unchanged. Its handoff names the target,
applicable defaults, semantic delta, governed companion artifacts, checks, and
expected evidence.

## Current-format-only maintenance policy

Pflow supports only the artifact, plan, state, and evidence formats defined by
the currently installed skills. Users are responsible for not invoking updated
pflow skills on artifacts created by earlier skill revisions.

Every pflow update must keep producers, consumers, schemas, fixtures, tests, and
documentation aligned to one current write format. Do not add version
negotiation, deprecated aliases, or parallel legacy authorities. A design may
define a narrow canonical read migration when explicitly required. The
execution-state compatibility rules currently owned here are: readers
interpret a missing legacy `strict_judge` field as `false`, a missing legacy
`worker_model` as `sol`, and a missing legacy `worker_effort` as `medium`, while
all cohesive and batch `state_version=2` writes persist those fields
explicitly. Other state
migrations require an explicit design change and one canonical reader path.

This policy does not remove validation, hashes, digests, identities, or
correlation checks that independently protect current-format correctness,
integrity, isolation, concurrency safety, or security.

## Role boundaries

| Role           | Unique authority sentence                                                                                                                                                                                                   |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pclarify`     | Takes a task definition plus corrections, returns clarified task state, may revise prompt-state content, and must not finalize, evaluate, plan, or execute.                                                                 |
| `pcreate`      | Takes a task request, returns a paste-ready structured prompt definition, may update prompt-state artifacts when its workflow calls for them, and must not evaluate, plan, or execute.                                      |
| `pcreatebatch` | Takes prepared cohesive child folders and independence evidence, writes a validated flat batch index, and must not decompose, schedule, or execute work.                                                                    |
| `pcreateplan`  | Takes one FlowSpec chunk, writes one cohesive saved plan and tracking metadata through existing prompt/planning owners, and must not decompose the chunk or execute it.                                                     |
| `pcreatespecs` | Takes OpenSpec sources, writes initial domain-structured FlowSpec chunks and mappings, and must not perform incremental reconciliation, planning, or execution.                                                             |
| `peditjson`    | Takes a repository-local JSON operation, performs owner-scoped schema-aware mechanics, may atomically replace complete JSON, and must not decide workflow semantics or verdicts.                                           |
| `pexec`        | Takes a finalized prompt, validated direct handoff, or cohesive plan, trusts its finalized task-definition projection, owns one main pass plus bounded fresh non-semantic review/fix workers, may dispatch one fresh terminal `pverify` only with explicit `--verify`, and must not redefine the task, author semantic verdicts, accept, or own durable repair state. |
| `pexecbatch`   | Takes a validated independent batch, writes batch run/result evidence while scheduling isolated child `pexecplan` workflows and integrated verification, and must not run a dependency graph or repair cross-child defects. |
| `pexecplan`    | Takes one cohesive plan, owns its durable run state and exact-candidate acceptance, and must not implement code, define verifier semantics, or accept worker claims.                                                          |
| `pexecspecs`   | Takes a staged SpecExec plan, writes ordered wave execution and archive-readiness evidence, and must not restage chunks or execute child implementation directly.                                                           |
| `pfile2md`     | Takes files or directories, writes Markdown conversion outputs, and is a non-core utility that must not participate in pflow planning, evidence, or acceptance decisions.                                                   |
| `pfinalize`    | Takes resolved task-definition state, owns the normalized finalized task-definition projection and its final QA, may delegate raw prompt saving and a selected downstream planning or direct-execution route, and must not itself plan or execute. |
| `prefine`      | Takes current task-definition or prompt state, returns one full-depth readiness evaluation plus high-value prompt refinements, may apply only eligible changes through `pclarify` semantics in explicit auto mode, and must not finalize, plan, execute, or emit verifier findings. |
| `pinitrepo`    | Takes repository/OpenSpec configuration choices, writes initial pflow/FlowSpec configuration and managed instruction sections, and must not derive domain chunks or execute work.                                           |
| `pplan`        | Runs after `pfinalize`, preserves its semantic task projection, enriches it with direct repository evidence and one routing/verification design, writes one direct handoff, one cohesive plan, or one validator-backed independent batch, and must not redefine the task, execute implementation, or create dependent peer plans. |
| `pbench`       | Takes an explicit benchmark invocation, prepares isolated cases, dispatches existing pflow roles, grades controller-owned references, and ranks only qualified results without replacing role or acceptance authority.        |
| `pplanspecs`   | Takes planned FlowSpec chunks, writes a staged dependency-ordered SpecExec wave plan with mutually independent wave members, and must not compose runtime batch indexes or execute waves.                                   |
| `psavefinal`   | Takes the raw finalized prompt, writes that prompt alone under `prompts/`, and must not save workflow metadata, plan, or execute.                                                                                           |
| `psimplify`    | Takes an explicitly invoked existing-code scope, writes lean-conformance changes including approved semantic deltas, preserves behavior outside that delta, and must not redefine authority or participate in orchestration.   |
| `pstate`       | Takes existing workflow state, returns validation, summaries, or resume points, and must not write orchestrator-owned state or decide verdicts.                                                                             |
| `pupdatespecs` | Takes changed OpenSpec sources plus existing FlowSpec state, writes minimal incremental reconciliation and impact metadata, and must not reinitialize unaffected FlowSpecs, plan, or execute.                               |
| `pverify`      | Takes one explicit full- or delta-audit assignment, returns the canonical semantic verdict in a `judge_result`, and must not edit, orchestrate, integrate, or accept implementation.                                              |

Plain `pexec` never launches a judge. `pexec --verify` is the only direct mode
that may dispatch one fresh terminal judge, and that judge is still exclusively
`pverify`: `pexec` transports and validates the exact immutable result without
manufacturing or upgrading it. This narrow terminal dispatch does not give
`pexec` durable acceptance, resident judge ownership, or judge-directed repair
authority.

## Shared contract routing

- Prompt definition: `prompt_definition_core.md` and
  `task_definition_handoff_contract.md`.
- Auto application: `auto_application_contract.md`.
- Criteria and evidence: `criteria_terms.md` and
  `execution_evidence_contract.md`.
- Planning routing: `direct_route_contract.md` and `independence_contract.md`.
- Accepted execution: `execution_architecture_contract.md` and
  `agent_isolation_contract.md`.
- Custom-agent runtime envelopes: `.codex/agents/README.md`.
- Batch shape: `batch_index_contract.md`.
- State semantics: `workflow_state_contract.md`.
- FlowSpec/SpecExec: `flowspec_role_prelude.md`, `flowspec_contract.md`,
  `flowspec_bootstrap_context_contract.md`, and `specexec_contract.md`.
- JSON mechanics: `json_tooling_contract.md`.
- Lean code: `lean_code_defaults.md`.

## Single-owner maintenance

- Shared semantics have one canonical shared owner.
- A co-loaded bundle states each instruction once. Consumers contain only
  triggers and role-specific inputs, outputs, actions, or decision deltas.
- A reminder is labeled `Derived reminder`, names its owner, and never copies a
  foreign procedure or shared lifecycle. Keep a boundary in a standalone role
  prompt only when that prompt is dispatched without its owner context.
- `.codex/agents/*.toml` files are the canonical stable runtime envelopes for
  dispatchable pflow roles. Each profile names one concrete skill or compact
  role entrypoint. Dynamic role prompts contain only immutable assignment
  coordinates and never copy lifecycle instructions.
- Update the owner first; change consumers only when their local consequence
  changes.
