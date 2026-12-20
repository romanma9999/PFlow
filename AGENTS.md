# Working on PFlow

## Routing

- Discover commands in `.agents/skill_discovery_manifest.json`. When a skill is invoked, read its `SKILL.md` and the shared contracts it calls for. Paths starting with `_pflow_shared/` are relative to `.agents/skills/`.
- Follow the command token rules in `.agents/skills/_pflow_shared/prompt_definition_core.md`. Preserve the distinction between preparing a task, planning it, and executing it. Only dispatch agents when authorized.
- Use the host project's own conventions and declared spec index where applicable. Ordinary skill use requires no spec tree. Initialize optional spec workflows through `pinitrepo`.
- Keep role responsibilities in their owning contracts and the matching profiles under `.codex/agents/`. Resolve project paths from the repository root. Put scratch files under `.runtime/tmp/`.

## Code and validation

- Follow the project's naming, formatting and error conventions. Write concise comments for intent or constraints. Apply `.agents/skills/_pflow_shared/lean_code_defaults.md` when changing code.
- Validate external input, configuration, paths and destructive actions at their boundaries. Preserve existing checks for identity, authority, isolation and evidence. Report failures with enough context to correct them.
- Prefer local, reproducible checks. Keep secrets and personal data out of source, logs and fixtures. Respect licenses and attribution. Obtain authorization before transmitting private material.
- Keep tests independent of machine paths, personal settings and existing Git history. Use temporary repositories for commit-dependent cases. Add regression coverage for behavior changes.
- After changing a skill entry point, run `python .agents/scripts/refresh_skill_discovery.py refresh`. Run `python .agents/scripts/check_standalone.py` and the affected tests. Run the full suite for shared runtime, discovery or cross-role changes. Report any skipped checks and remaining limitations.
