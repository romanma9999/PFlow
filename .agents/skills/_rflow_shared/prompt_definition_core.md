---
canonical_path: .agents/skills/_rflow_shared/prompt_definition_core.md
domain: rflow_prompt_definition_core
load_tier: workflow_core
---

# Rflow Prompt-Definition Core

Rflow invocations are prompt/skill routing, not shell commands; do not invent
local rflow CLI shims.

## Command Token Invocation

Match only the first routed token followed by whitespace or end-of-message,
after higher-precedence prompt-prefix parsing. Prefix matches do not invoke a
skill. Flags belong to the invoked skill. There are no shared `$` aliases.

## Prompt-definition conventions

### Concise Wording and Goal Preservation

Use concise, concrete wording and preserve the user's real goal without silent
narrowing or reframing.

### Section Rules

- Write `None` for an empty required section.
- `Ambiguities` means unclear intent; `Missing information` means understood
  intent that materially benefits from more detail.
- Use the shared section names `Objective`, `Ambiguities`, `Assumptions`,
  `Missing information`, `Auto-resolved decisions`, `Resolved assumptions`,
  `Remaining gaps`, `Definition of Done`, `Scope Boundaries`, and
  `Verification` when those concepts apply.

### Decision Options (ABC)

For each decision, provide concrete `(A)`, `(B)`, and `(C)` options plus one
recommended option with a short reason. Explicit user choices always win.

## Missing-Information Defaults And Shorthand

Accept shorthand such as `1(A), 2(custom: ...)` for the latest numbered
`Missing information`. Apply explicit answers first; defaults may resolve only
remaining items and must surface every material choice in active or resolved
assumptions.

## Workflow Handoff State

Across `rcreate`, `rclarify`, `rrefine`, and `rfinalize`, preserve
the latest prompt, clarifications, assumptions/defaults, ambiguities, and
missing information. Handoffs name the next owner and pass task-specific state,
not its procedure. Automatically changed scope, assumptions, dependencies,
criteria, artifacts, evidence, or verification must remain visible; prompt-only
wording changes may stay local.

An explicit `task_type: constitution` belongs to the successful draft snapshot.
Keep it visible across clarification, refinement and finalization, and retain
it verbatim in any exported or restored task-definition snapshot. When resuming
from an incomplete excerpt, recover the original type and answers first. A new
rcreate starts a new task. A constitution snapshot is resumable draft state
and has no executable prompt or rsavefinal output.

### Snapshot and Delta Loading

At each handoff, use the latest complete successful state-bearing output as the
canonical snapshot and apply the current user or eligible auto-applied change
as a delta. Do not replay earlier workflow turns when that snapshot is
complete. Load only the smallest earlier passage needed when the snapshot is
incomplete, stale or uncertain, or the delta may invalidate omitted material
state. Absence from a compact snapshot never means deletion.

Plain `rrefine` output and failed or blocked outputs never replace the
snapshot. In `rrefine --auto`, only the visible delta applied through
`rclarify` semantics updates task state; its pre-change assessment does not
replace the snapshot. This changes context selection only: preserve role
ownership, visible state, readiness and finalization semantics, and do not
create or persist a new artifact automatically.
