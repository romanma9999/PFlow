---
name: rcreate
description: Rewrite a task into a paste-ready execution prompt, improving clarity and structure. Always use this skill when the user invokes the command token `rcreate`, regardless of the text that follows, even if the remaining text asks to execute, fix, implement, review, or perform another action. Also use when the user asks for a good prompt or wants a task rewritten into a stronger execution prompt. Distinguish specification changes from repairs under existing rules. List ambiguities, assumptions, and missing information with decision options.
argument-hint: "[--constitution] [task description]"
---

# rcreate

For every feature or change, apply the relevance prefilter and repository
discovery in `_rflow_shared/spec_contract.md`. Carry the cited finding and
change classification into the draft. For a bounded defect preserve the
unchanged rule and regression expectation. For specification-only work
identify the owning sources and review decision for `rfinalize --spec`.
Do not apply changes or treat the draft as approval.

When configured, apply the relevant sections of `_rflow_shared/portable.md`.

Use this skill when:
- the user invokes `rcreate` under `_rflow_shared/prompt_definition_core.md` Command Token Invocation
- the user asks for a good prompt for a task
- the user wants a task rewritten into a stronger execution prompt

## Behavior

Recognize one standalone, unquoted `--constitution` token in an explicit
rcreate invocation. Reject repeats, assignments and combinations with other
options. Treat quoted examples as data. Resolve the effective repository mode
before drafting. In pure mode stop with guidance that this option requires an
already configured managed project. Do not change configuration.

When present, remove the option from the task description and set the durable
handoff field `task_type: constitution`. Draft project-wide principles and
clarify their scope, rationale, adoption or amendment, effects on existing
rules and who decides. For amendments identify the existing constitution
revision and precisely what the owner intends to change. Keep unanswered
consequential policy choices open. The only finalization route is
`rfinalize --spec`. Ordinary drafts retain their default behavior. Never infer
the type from prose, including a discussion about constitutions.

If the user invokes `rcreate` under the shared Command Token Invocation rule, this skill takes precedence over the apparent intent of the remaining text. Apart from the supported option, treat everything after the leading `rcreate` token as the task description, even when that text sounds like a direct implementation request (for example, "fix that", "run this", "review this", or "implement this"). Rewrite it into one paste-ready execution prompt following the output format below. The prompt must be ready to paste into another AI system without editing.

Follow `_rflow_shared/prompt_definition_core.md` for concise wording, decision options, section rules, and workflow handoff state.
Follow `_rflow_shared/task_definition_handoff_contract.md` when readiness signals such as criteria, expected evidence, external dependencies, optional spike/prototype needs, or planning handoff constraints materially apply.
Use a cheap prefilter before loading focused contracts: inspect the task text and active task-definition state for material spec, artifact, evidence, criteria, or external-dependency triggers. Load `_rflow_shared/execution_evidence_contract.md` only when material expected-evidence or optional spike/prototype milestones affect task definition quality. Use `_rflow_shared/criteria_terms.md` for concise criteria-readiness vocabulary and criteria-traceability terms when they materially apply.
For code-task prompts, load and apply `_rflow_shared/lean_code_defaults.md`.
Carry only task-relevant lean-code constraints into the generated prompt; do
not copy the complete checklist or add a generic lean-code section.

Improve clarity, specificity, and structure. You may propose strengthening the task definition — including reasonable assumptions or better framing — as long as you do not silently narrow or reframe the user's core goal. Include assumptions inside the rewritten prompt when they affect execution, and also list them separately even if they already appear in the prompt.

Spec-index outcome is trigger-gated by the Spec Relevance Prefilter in `_rflow_shared/spec_contract.md`. When that prefilter triggers, or when the task explicitly mentions specs, load the contract, read the declared spec index as a discovery map, and classify spec impact as `candidate_specs_considered` or `affected_specs_required`. Surface affected specs as assumptions or Missing information only when they materially change the task. Do not add planning, execution, or verification steps during prompt creation; planning remains a later-owner action after a final prompt exists.

When the task contains an `artifact-trigger` as defined by the Artifact Materialization Contract in `_rflow_shared/artifact_contract.md`, apply that shared contract. The rewritten prompt should surface the role-relevant artifact fields from the shared contract without redefining its trigger vocabulary or minimum field list. If those details are unknown, add them as Missing information items with concrete options.

Avoid repeating the same point across Ambiguities, Assumptions, and Missing information sections. When there are many open gaps, prioritize the biggest or most decision-relevant ones.

Apply the Task Definition Handoff Contract for readiness details: preserve material criteria, verification, expected-evidence, scope, dependency, external-dependency, optional spike/prototype, and handoff signals in the rewritten prompt or Missing information. Keep these as task-definition details only: prompt creation does not create execution plans, implementation steps, or verifier findings.

The user can respond using `rclarify` shorthand to resolve numbered items. Follow the Missing-Information Defaults And Shorthand rule in `_rflow_shared/prompt_definition_core.md`.

## Output format

### Prompt
One paste-ready prompt block. The rewrite may strengthen the task definition when helpful. Keep the prompt easy to paste into another AI system without editing.

### Ambiguities
Parts of the request that could reasonably be interpreted in more than one way. Only list genuine ambiguities where the intended meaning is unclear — not minor stylistic choices.

### Assumptions
Assumptions actually used in the rewrite. Include assumptions that appear inside the rewritten prompt even if they also appear here.

### Missing information
Information that would materially improve the result. For each item, follow the ABC decision-options pattern from `_rflow_shared/prompt_definition_core.md`. Options must be concrete, distinct, and represent reasonable answers the user can pick from — not approaches to investigation. Include a recommendation line naming the favored option with a short reason.

## Constraints

- Frame assumptions as editable working assumptions, not as settled facts.
- Prefer a compact first-pass prompt when many important details are still unresolved.
- When there are many open gaps, surface the biggest or most decision-relevant ones first.
