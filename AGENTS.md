# Working on PFlow

## Routing

- Discover commands in `.agents/skill_discovery_manifest.json`. When a skill is invoked, read its `SKILL.md` and the shared contracts it calls for. Paths starting with `_pflow_shared/` are relative to `.agents/skills/`.
- Follow the command token rules in `.agents/skills/_pflow_shared/prompt_definition_core.md`. Preserve the distinction between preparing a task, planning it, and executing it. Only dispatch agents when authorized.
- Use the host project's own conventions and declared spec index where applicable. Ordinary skill use requires no spec tree. Initialize optional spec workflows through `pinitrepo`.
- Keep role responsibilities in their owning contracts and the matching profiles under `.codex/agents/`. Resolve project paths from the repository root. Put scratch files under `.runtime/tmp/`.

## Coding defaults

- Follow the host project's language, formatting and API conventions. Where no convention exists, use `snake_case` for functions and variables, `PascalCase` for classes and `UPPER_CASE` for constants.
- Apply `.agents/skills/_pflow_shared/lean_code_defaults.md` when changing code. Make the smallest clear change that satisfies the task. Reuse existing operations and keep unrelated cleanup separate.
- Keep comments and docstrings brief. Explain intent, constraints and non-obvious decisions. Document editable settings near their definitions, including relevant units, bounds, allowed choices and special values.

## Validation and configuration

- Give each input contract one owner. Validate raw input at the first public boundary, including external files, persisted state and extension dispatch. Reject invalid input before side effects.
- Validate constructed defaults at their definition. Merge overrides in the documented order, normalize once and validate the resolved configuration. Check permitted ranges and choices near their definitions. Resolve cross-field compatibility where all relevant values are available.
- Pass normalized values through internal calls. Reuse the same internal path when public entry points call one another. Avoid repeated parsing, duplicate guards and global flags that bypass validation.
- Check new invariants where they arise, including computed bounds and derived values. Recheck paths, permissions and target identity immediately before destructive operations. Preserve required schema, authorization, isolation and evidence checks.

## Errors, warnings and diagnostics

- Follow the project's error conventions. Reuse stable identifiers and preserve messages that callers depend on. For new messages, default to concise English. Name the failing operation or field, the expected constraint and a safe correction.
- Catch errors only to recover, clean up or add useful context. Preserve the original cause and distinguish invalid input from I/O or execution failures. Report cleanup failures separately.
- Stop affected work when a required input, dependency or check fails. Use a warning or explicit skip only when the remaining result is valid. Identify what was skipped and why. Never present partial output as complete.
- Keep debug output opt-in, brief and structured. Keep secrets and personal data out of source, logs, fixtures and deliverables. Respect licenses and attribution. Obtain authorization before transmitting private material.

## Verification and delivery

- When a project declares a spec index, use it to locate relevant rules. Read the governing documents before changing affected behavior. If a required source is missing, stale or contradictory, identify the affected work and the correction needed before proceeding.
- Match verification to risk. Start with relevant static or schema checks, then run focused tests and broaden coverage when shared behavior or unresolved failures warrant it. Preserve all checks required by the task and workflow.
- Add regression tests for behavior changes. Exercise valid inputs, exact boundaries, rejected values and meaningful failure paths. For configuration changes, verify precedence and consistent values across consumers, including nested public calls.
- Keep tests independent of machine paths, personal settings and Git history. Use temporary repositories for commit-dependent cases. Prefer reproducible scripts, stable paths and explicit seeds or versions when results depend on them.
- After changing a skill entry point, run `python .agents/scripts/refresh_skill_discovery.py refresh`. Run `python .agents/scripts/check_standalone.py` and the affected tests. Run the full suite for shared runtime, discovery or cross-role changes.
- Before reporting completion, check the requested scope against the result. Verify delivered files at their final paths. Inspect archive contents and record file size and SHA-256 for integrity checks. Report skipped checks and remaining limitations.

## Installation and recovery checks

- Keep the pflow skill a thin router. Execution policy belongs to the shared
  configuration resolver. Inspect state through pstate and run Doctor read-only.
- Test install and upgrade changes in separate Git roots. Use the original
  receipt and preserve host rules, personal settings and existing profiles.
- Treat Spec Kit sources as read-only except for explicitly authorized,
  evidence-bound checkbox updates through the SpecExec contract.
