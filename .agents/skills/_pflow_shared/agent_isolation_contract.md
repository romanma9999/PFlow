---
canonical_path: .agents/skills/_pflow_shared/agent_isolation_contract.md
domain: pflow_agent_isolation
load_tier: workflow_on_demand
---

# Resident Role Isolation Contract

Each cohesive run initially creates one zero-history worker and one zero-history
judge. Subsequent ordinary turns reactivate those same resident roles. The
schema-valid immutable assignment is authoritative on every turn; conversational
memory is never recovery authority.

Initial creation uses `fork_turns=none`; ordinary reactivation is recorded as
`fork_turns=resident` and never creates a new logical role. Initial worker
creation and the one permitted reconstruction receive the cohesive run's
durable mapped model and reasoning effort as runtime spawn arguments. They are
not assignment or carrier content, and no judge receives them.

All worker-judge communication passes through the orchestrator. The roles never
message each other, delegate, read run state, or receive the resident JSON
worker owner token. Parking uses the runtime's idle/park mechanism without
polling.

The immutable assignment carrier contains exactly the stable profile plus
normalized relative Workspace path, relative staged Assignment path, and
authoritative Assignment SHA-256. Absolute, rooted, drive-qualified, empty,
non-normalized, and parent-traversing assignment coordinates are invalid. The
worker-only pain-store launch extension below is out of band and is the sole
absolute locator exception.

The worker receives the task, criteria, applicable rules, required checks,
implementation worktree, expected parent, and, for repair, the rejected
candidate plus exact verdict artifact reference/digest. It never receives an
orchestrator paraphrase.

Every initial, repair, reactivated, or reconstructed worker receives the same
canonical absolute `PAIN_STORE_PATH` only as transient out-of-band launch
context. This is one narrow isolation exception: the worker may create new
Markdown files directly inside that directory with exclusive create-new
semantics, but may not list, read, overwrite, revise, or delete store contents.
The path never enters assignment/result/run JSON.

The judge receives the task, criteria, rules, checks, artifact obligations,
frozen base, exact candidate, and detached checkout. Delta turns additionally
receive the previous candidate, prior exact verdict reference, active finding
state, and exact diff edge. A strict fresh full-audit judge receives no prior
verdict, findings, delta rationale, repair history, process discussion, or
previous conclusions.

Terminal `pverify`, resident judges, delta judges, required-full judges, strict
replacements, and reconstructed judges never receive `PAIN_STORE_PATH`, pain
context, material events, or store access.

One reconstruction may recreate a failed resident role from durable canonical
state. Each strict required-full rotation creates a new zero-history judge; a
judge that finds defects becomes resident for the next repair cycle.
