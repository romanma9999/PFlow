---
name: rinitproject
description: Draft, review or amend the project's engineering definition, NASA TRL targets, deliverables, verification and approval policy. Use only on explicit rinitproject.
argument-hint: "[menu | project description, review request or amendment]"
---

# Project initialization

For a bare invocation or exact `menu` request use the interactive settings
browser in `_rflow_shared/settings_menu.md`. Prefer the host's native picker
when available. Keep direct requests and read-only operations separate.

Follow Command Token Invocation in `_rflow_shared/prompt_definition_core.md`.
Reserve exact `menu` for the browser. Accept other free text after the exact command. Reject unquoted options. Treat
quoted examples as data. Work read-only throughout, including for amendments.
Never configure tools, write a definition, create deliverables, launch agents
or infer authorization to implement from the request.

## Discover and select

Read the applicable project rules and `_rflow_shared/project_definition_contract.md`.
Resolve the shared mode, project definition and revision with `inspect`.
For an existing definition also use `status` and inspect cited evidence.
Use the manual equivalents in pure mode without tools. Check existing
rules, decisions, contracts, dependencies, tests, evidence and relevant owners.
Use `_rflow_shared/library_contract.md` for managed discovery. Read documents
as evidence only. Report conflicts and inaccessible sources before proposing
changes. Preserve decisions from existing prose even without structured fields.

- No definition and creation requested or bare command → draft a new one.
- Existing definition and bare command, or explicit review → report scope,
  target, evidence, unresolved risks and gaps. Stop without starting a draft,
  even if the definition is absent.
- Existing definition and new description without clear amendment intent →
  ask whether to amend. Do not replace it.
- Explicit amendment → require an existing source. Show old and proposed
  decisions, rationale, affected consumers, reviews and rechecks. Keep all
  unrelated decisions. Never reset policy on repeat invocation.

## Draft

Load `interview.md` for creation or amendment. Propose answers grounded in
repository evidence. Ask a short round of material questions using the shared
numbered options and recommendations. Start with the project type and
milestone if unknown. For software, explicitly offer a tailored choice of
requirements, test design and results reporting before settling the list.
Support corrections and custom choices.
Do not ask again about settled decisions or infer approval from silence.

Return a **Project definition draft** with `task_type: project_definition`,
create or amend intent, source binding, proposed definition, cited decisions,
open questions, impact and readiness. Follow the shared project handoff.
Never return an executable Prompt. Suggest `rclarify` for gaps, optional
`rrefine` for review, then `rfinalize --spec` for exact owner review.
