# PFlow

PFlow helps an AI assistant turn a request into a task, choose how to
execute it and check the result. Use it for anything from a small code fix
to work that needs independent review and a recoverable Git history.

## First task

In the assistant, send one prompt at a time. These are skill prompts, not
shell commands. If your host cannot discover the [22 skills](.agents/skill_discovery_manifest.json),
give it [pcreate](.agents/skills/pcreate/SKILL.md) and access to the referenced contracts.

```text
pcreate Reject empty project names and add a regression test.
```

Review the draft. If it already describes what you want, send `pfinalize`.
These steps require no installation, Python or specification files.
The assistant can return a finished prompt without editing the repository.

## Common workflows

Choose the next step that matches your intent. Replace paths in angle
brackets with the actual paths reported by the assistant.

| Goal | Next prompt |
| --- | --- |
| Resolve a question about empty names | `pclarify Treat whitespace-only names as empty too.` |
| Get an optional readiness review | `prefine` |
| Save the final prompt without starting work | `pfinalize --save` |
| Make a small change directly after saving | `pfinalize --exec` |
| Save and let PFlow choose a route | `pfinalize --plan` |
| Preview the route after finalization | `pplan --dry-run` |
| Choose a route and run it after finalization | `pplan --exec` |
| Get one independent verdict on a saved task | `pexec --verify <saved-prompt.md>` |
| Require a durable run with an independent judge | `pplan --single` followed by `pexecplan <plan.md>` |
| Inspect a run without changing it | `pstate summarize <run.json>` or `pstate resume-point <run.json>` |

**`pfinalize --exec` always takes the direct path.** Use `pplan --exec`
when you want automatic routing. For a preview before execution, finalize
with `--save`, preview with `pplan --dry-run`, then use `pplan` to create the
artifact and follow its exact recommendation.

## Install

Use this checkout directly, or copy the complete `.agents/skills/` tree including
both underscore-prefixed directories, `.agents/scripts/` and `.agents/config/`
to the root of your Git project. For a new project run `git init`. In an existing project, review
collisions, preserve unrelated files and merge the applicable guidance from
[AGENTS.md](AGENTS.md). Keep LF line endings for fixtures. Exclude caches, local
settings and runtime data from the copy. For Codex, include the [profiles](.codex/agents)
and merge [.codex/config.toml](.codex/config.toml) with your host settings.
Copilot and generic hosts can omit Codex files. Exclude all generated
`pflow-local-*` profiles when copying an installation.

**Choose your environment and models**

| Assistant prompt | Purpose |
| --- | --- |
| `pinitrepo` | Choose where you run PFlow and which models to use |
| `pinitrepo show` | See the active environment and role assignments |
| `pinitrepo doctor` | Check the installation and reported capabilities |

One environment is active per checkout. PFlow remembers your previous choices
in ignored `pflow.local.yml`. For Gemma, Laguna or Nemotron, choose VS Code
with GitHub Copilot and then Open-weight models. See the
[configuration guide](docs/configuration.md#choose-one-configuration).

For setup, validation and execution tools, use Python 3.11+ and the
[dependencies](requirements.txt) in a trusted environment. Merge them into
existing dependency management or install from this checkout.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B .agents/scripts/pinitrepo.py wizard
python -B .agents/scripts/pinitrepo.py --validate
python -B .agents/scripts/refresh_skill_discovery.py refresh
python .agents/scripts/check_standalone.py
```

On Windows use `py -3 -m venv .venv` then substitute `.venv/Scripts/python.exe`
for `python`. Keep the virtual environment out of Git. Commit the installation
and create an initial project commit before Git-based execution. Review
configuration files and project commands before trusting them.

The wizard previews changes before applying them. Ordinary setup creates no specification tree.

## Execution and verification

Editing and checking require the relevant host tools and permissions.
Git-based execution needs an initial commit. Independent verdicts require
an isolated reviewer. Durable execution also needs worktrees, resident
roles and local worker transport. Check [host capabilities and fallback](docs/configuration.md)
before relying on a specific guarantee.

| Route | Command | Result |
| --- | --- | --- |
| Direct | `pexec <source>` | Development checks with no judge |
| Direct with review | `pexec --verify <source>` | One independent terminal verdict without durable acceptance |
| Cohesive | `pexecplan <plan.md>` | Durable worker and judge run with bounded repairs |
| Independent batch | `pexecbatch --max-concurrency <limit> <batch-index.md>` | Independent child runs followed by integrated review |

Use `pexecplan resume <run.json>` or `pexecbatch resume <run.json>` with the
matching run type. Check the resume point first. A terminal run may only
need cleanup.

For advanced workflows see the [configuration guide](docs/configuration.md),
[optional Spec Kit walkthrough](docs/speckit.md), [benchmark instructions](.agents/skills/pbench/SKILL.md)
and [verification coverage](docs/verification.md).

## Maintain the framework

Skill scripts import the shared [execution API](.agents/skills/_pflow_shared/scripts/execution_runtime.py).
Its [runtime package](.agents/skills/_pflow_shared/scripts/pflow_runtime/) ships
inside the skills tree. Keep each rule in its owning module. For example,
`evidence.py` validates check records, `verdicts.py` validates judge results
and `runs.py` validates saved execution state. Import sibling modules directly
inside the package to keep dependencies one-way.

After changing skill entry points, run the first command below. Run the rest
from a clean development checkout with the reference defaults, including
Codex profiles. The regression suite creates temporary Git repositories,
spawns local processes and uses loopback sockets. No live model calls are needed.

```sh
python .agents/scripts/refresh_skill_discovery.py refresh
python .agents/scripts/check_standalone.py
python -B .agents/skills/_pflow_shared/scripts/validate_flowspec_workflow.py
python .agents/skills/_pflow_bench/scripts/controller.py validate
python .agents/skills/_pflow_shared/scripts/run_pflow_tests.py
```

For a focused test append `--test .agents/skills/_pflow_shared/tests/test_portability.py`
to the final command. See [verification coverage](docs/verification.md).
