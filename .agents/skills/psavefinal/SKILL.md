---
name: psavefinal
description: Save the finalized prompt from pfinalize as a standalone file in prompts/. No metadata or headers.
argument-hint: "[optional notes]"
---

# psavefinal

When configured, apply the relevant sections of `_pflow_shared/portable.md`.

Use this skill when:
- the user invokes `psavefinal` under `_pflow_shared/prompt_definition_core.md` Command Token Invocation
- the user asks to save the finalized prompt to a file
- the user wants to export the last finalized prompt
- `pfinalize --save`, `--plan`, or `--exec` delegates the save step here after successful finalization

## Precondition

A finalized prompt from `pfinalize` must exist in the current conversation context (including one produced by `pfinalize --save`, `--plan`, or `--exec` moments earlier in the same chat). If none exists, refuse and recommend running `pfinalize` first. Do not proceed without a finalized prompt.

## Behavior

Follow conventions in `_pflow_shared/prompt_definition_core.md` and `_pflow_shared/file_save_conventions.md`.
Preserve any Artifact Materialization Contract wording from `_pflow_shared/artifact_contract.md` or Spec Index Contract wording from `_pflow_shared/spec_contract.md` already produced by `pfinalize`; this save role writes the finalized prompt verbatim and does not reinterpret the shared contracts.

Do not check for or link to existing files in `prompts/` beyond collision-avoidance.

### Step 1 — Extract the prompt

Extract the finalized prompt text from the `### Prompt` section of the last `pfinalize` output in the current conversation. Save only the raw prompt text — no metadata, no headers, no resolved assumptions, no remaining gaps, and no wrapper text.

### Step 2 — Save the file

- Create the `prompts/` directory at the repository root if it does not exist.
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
