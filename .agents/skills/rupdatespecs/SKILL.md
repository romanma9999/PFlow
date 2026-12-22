---
name: rupdatespecs
description: Preview and reconcile Spec Kit source changes, trace coverage and affected RFlow plans without changing authoritative documents.
argument-hint: "<feature-id-or-folder> [--dry-run | --apply]"
---

# Update a FlowSpec index

Apply `_rflow_shared/library_contract.md` for managed impact review and context-sized chunk suggestions. Preserve confirmed decisions.

Apply Command Token Invocation and `_rflow_shared/portable.md`. Check
features.specifications before loading `_rflow_shared/flowspec_role_prelude.md`,
`_rflow_shared/flowspec_contract.md` and
`_rflow_shared/flowspec_bootstrap_context_contract.md`.

Resolve the repository-local feature folder against the configured root.
Use its basename as FEATURE. Preview is the default.

```sh
python -B .agents/skills/_rflow_shared/scripts/speckit.py update FEATURE
python -B .agents/skills/_rflow_shared/scripts/speckit.py status FEATURE
```

Review added, removed and changed IDs, file hashes, reordered scenarios,
technical decisions and constitution changes. Reconcile custom chunks.yml
ownership when IDs change. Never silently transfer ownership or drop
obligations. For deleted or renamed sources retain the last good index,
report the missing inputs and ask for the successor or retirement decision.

Treat a changed feature as stale, including plans marked needs_review.
Review transitive dependants and all affected staged runs before continuing.
Unrelated features are not rewritten. Return blockers to the specification
owner. Preserve existing plans, stages and immutable evidence. Only with
--apply and a resolved review, append --apply to the update helper, then
inspect status again. Report impact, unresolved items and required replanning.
Never restamp a plan to evade review, rewrite a source, stage or execute.
