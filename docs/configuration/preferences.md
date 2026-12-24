# Change workflow defaults

[Documentation](../README.md)

## Workflow preferences

Use `rconfigrepo` in the assistant or replace that token with
`python -B .agents/scripts/rconfigrepo.py` at the repository root. The skill
also understands requests such as “stop saving pain files but let me retrieve
specific previous lessons”. Bare invocation shows the current setup. Accepting
the current choices performs no writes.

```text
rconfigrepo show flags
rconfigrepo show paths
rconfigrepo show models
rconfigrepo explain route
rconfigrepo explain rfinalize --exec
rconfigrepo --dry-run set defaults.skills.rfinalize.route direct
rconfigrepo set defaults.skills.rfinalize.route direct
rconfigrepo set defaults.global.effort high defaults.skills.rexec.fix_cycles 1
rconfigrepo set paths.prompts engineering/prompts --project
rconfigrepo set lessons.recording false lessons.retrieval true
rconfigrepo reset defaults.skills.rfinalize.route
rconfigrepo validate
```

`set` accepts pairs in one transaction. Use lower-case booleans, integers or
literal strings. Omit the leading -- and replace hyphens with underscores.
A bare reset clears flag defaults in the selected scope, personal by default.
A keyed reset removes the override. The helper refuses to rewrite commented YAML.
Preserve comments in a manual edit and validate the resulting files.

| Where | Purpose |
| --- | --- |
| `rflow.yml` | Shared paths, policy, limits, features and optional team defaults |
| Ignored `rflow.local.yml` | Personal workflow choices, host selection and lesson preferences |

Project global, project skill, local global, local skill and explicit options apply
in that order. Shared policy still applies. Use --project for team preferences.
Only an ignored, untracked personal file can enable default execution or auto
refinement. Opt in deliberately. These preferences grant no additional permissions.
Specification publication requires explicit --spec and approval of the exact diff.
Without settings the built-ins work as before, including Python-free task definition.

Example personal file:

```yaml
version: 2
defaults:
  global:
    route: auto
  skills:
    rfinalize:
      route: direct
    rexec:
      fix_cycles: 1
    rexecplan:
      assurance: strict
    rexecbatch:
      max_concurrency: 2
lessons:
  recording: false
  retrieval: true
```

A default route never starts execution by itself. With the example above,
`rfinalize --exec` saves the prompt and delegates to direct execution.
`rfinalize --exec --route auto` requests routing. `rplan --dry-run` always previews.
Use --no-exec, --no-save, --no-plan, --no-auto or --no-dry-run to undo a default.
Choose one operation. Use --no-dry-run --exec to override a configured preview.
Explicit --dry-run and --exec together are invalid.

See [workflow flags](../reference/flags.md) for accepted values, aliases and the per-skill compatibility list.

Future invocations use the new preferences. Existing runs retain their worker,
assurance, concurrency and repair settings. Change a worker preference under
defaults rather than switching the installed host during execution. Structural
or policy changes may require finishing a run first. Changing paths affects
future artifacts and leaves previous files and ignore rules in place.
The legacy features.lessons_learned setting enables recording. An explicit
project false prohibits re-enabling either lesson operation locally. Retrieval
is owner-only, opt-in and limited to a named record.
