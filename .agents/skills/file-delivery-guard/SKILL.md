---
name: file-delivery-guard
description: Use this skill when the user asks to create, generate, package, export, save, zip, or prepare a file for download. Save the final artifact in a predictable final location, verify it exists and is non-empty before replying, and tell the user the exact path or download link. In VS Code workspace environments, save inside the workspace and report the exact relative path.
argument-hint: [file request]
---

# File Delivery Guard

Use this skill whenever the user asks to create a file, archive, document, code file, prompt pack, zip, or other deliverable artifact.

## Core rule

Never claim a file is ready until you have verified the final artifact exists in its intended final location.

## Environment-aware behavior

### In VS Code / Codex / Copilot workspace environments
- Save the final artifact inside the current workspace, preferably in a predictable folder such as `deliverables/` unless the user requested another path.
- Create the folder if needed.
- Verify the file exists at the reported path.
- Verify the file is non-empty.
- If the file is an archive, verify it opens and contains the expected files.
- Reply with the exact relative path from the workspace root.
- Do not say “download” unless the host environment actually provides a download link. Instead say where the file was saved.

## Required reply contract

Whenever you create a file, your reply must include:
1. the final filename
2. the final path
3. confirmation that the file was verified
4. if archive: confirmation that archive contents were checked
5. any important limitation about how the user can access it in the current environment

## When to activate

Activate this skill when the user says things like:
- create a file
- make me a zip
- export this as markdown/docx/pdf/json/csv/xlsx
- save it so I can download it
- package these prompts/files
- give me a downloadable file

## Output discipline

- Be precise about file access.
- Do not confuse a workspace file path with a browser download link.
- Do not claim success based on intention alone.
- Verification happens before the final answer, not after.

## Example behavior

If the user says:
`create a zip with the promptify files and make sure I can download it`

Then:
- in VS Code: save to `deliverables/promptify.zip`, verify it, and report that path
