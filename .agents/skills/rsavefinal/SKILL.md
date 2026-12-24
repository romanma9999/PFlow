---
name: rsavefinal
description: Save the finalized prompt from rfinalize as a standalone file under the configured prompt root. No metadata or headers.
argument-hint: "[optional notes]"
---

For an incoming `task_type: project_definition` or legacy `task_type: constitution`
draft, stop before side effects. Follow `_rflow_shared/prompt_definition_core.md`.
Only a current project draft can proceed to `rfinalize --spec` for owner review.

# rsavefinal

When configured, apply the relevant sections of `_rflow_shared/portable.md`.

Use this skill when:
- the user invokes `rsavefinal` under `_rflow_shared/prompt_definition_core.md` Command Token Invocation
- the user asks to save the finalized prompt to a file
- the user wants to export the last finalized prompt
- `rfinalize --save`, `--plan`, or `--direct` delegates the save step here after successful finalization

## Precondition

A finalized prompt from `rfinalize` must exist in the current conversation context. If none exists, refuse and recommend running `rfinalize` first. Do not proceed without a finalized prompt.

## Behavior

Resolve `paths.prompts` through `_rflow_shared/portable.md` before saving.
All prompts/ examples mean that directory. Never relocate previous files.
Follow conventions in `_rflow_shared/prompt_definition_core.md` and `_rflow_shared/file_save_conventions.md`.
Preserve any Artifact Materialization Contract wording from `_rflow_shared/artifact_contract.md` or Spec Index Contract wording from `_rflow_shared/spec_contract.md` already produced by `rfinalize`; this save role writes the finalized prompt verbatim and does not reinterpret the shared contracts.

Do not check for or link to existing files in `prompts/` beyond collision-avoidance.

### Step 1 — Extract the prompt

Extract the finalized prompt text from the `### Prompt` section of the last `rfinalize` output in the current conversation. Save only the raw prompt text — no metadata, no headers, no resolved assumptions, no remaining gaps, and no wrapper text.

### Step 2 — Save the file

- Create the resolved prompt directory if it does not exist.
- Derive the filename from the prompt's purpose or topic — lowercase, hyphens instead of spaces, max ~40 characters, `.md` extension (e.g., `add-auth-middleware.md`, `refactor-state-store.md`).
- Save the finalized prompt verbatim as the file content. Nothing else.

### Step 3 — Report

After saving the file, confirm the saved file path.

## Output format

### Saved file
The path to the saved prompt file.

## Constraints

- The saved file must be maximally paste-ready — the user can copy the entire file content into another AI system without editing.
- Do not include metadata, headers, resolved assumptions, remaining gaps, or any wrapper text in the saved file.
- Do not iterate or revise — this is a one-shot skill.
