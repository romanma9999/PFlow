# PFlow

PFlow provides 22 repository-local AI skills for defining tasks, planning changes,
executing work and reviewing results. Use them from a skill-aware host or load
a [skill instruction file](.agents/skills/) manually in a compatible assistant.

## Start without setup

Open the repository and ask the assistant to run this prompt.

```text
pcreate Add a validation check for empty project names and cover it with a test.
```

If the host does not discover skills, give it [pcreate](.agents/skills/pcreate/SKILL.md)
and access to the referenced contracts. Use `pclarify`, `prefine` and `pfinalize`
to settle the task. `psimplify` can review code with the applicable project rules.
These instruction-only uses need no configuration, Python or spec setup.
Editing, running tests and saving files depend on the host's tools and permissions.

After finalization, use `pplan --dry-run` to preview a route. With the required
tools installed, follow the generated command for the chosen artifact.

| Route | Command | Evidence |
| --- | --- | --- |
| Direct | `pexec` | Task-specific checks |
| Cohesive | `pexecplan` | Dedicated worker and independent judge |
| Independent batch | `pexecbatch` | Child checks and an integrated review |

Use `pstate` to inspect durable state. See the [skill manifest](.agents/skill_discovery_manifest.json)
and [configuration guide](docs/configuration.md) for supported roles, fallback and migration.

## Install

Use this checkout directly, or copy the complete `.agents/skills/` tree including
both underscore-prefixed directories and `.agents/scripts/` to the root of your
Git project. For a new project run `git init`. In an existing project, review
collisions, preserve unrelated files and merge the applicable guidance from
[AGENTS.md](AGENTS.md). Keep LF line endings for fixtures. Exclude caches, local
settings and runtime data from the copy. For Codex, include the [profiles](.codex/agents)
and merge [.codex/config.toml](.codex/config.toml) with your host settings.
For [GitHub Copilot](docs/configuration.md#github-copilot), use the
[Copilot preset](docs/examples/copilot.yml) or ask `pinitrepo configure this
project for GitHub Copilot`. Setup generates five role profiles with Claude
Opus for planning and review and GPT Sol for coordination and implementation.
Both Copilot and generic installations can omit Codex files.

For VS Code users with [different models on each computer](docs/configuration.md#different-models-on-each-computer),
use the [Laguna and Gemma](docs/examples/copilot-laguna-gemma.yml) or
[Opus and Sol](docs/examples/copilot-opus-sol.yml) personal preset. Confirm
your provider's model IDs and run
`python .agents/scripts/pinitrepo.py --local-copilot --update` from the project root. A host may require manually
registering the skill entry points.

For setup, validation and execution tools, use Python 3.11+ and the
[dependencies](requirements.txt) in a trusted environment. Merge them into
existing dependency management or install from this checkout.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B .agents/scripts/pinitrepo.py --dry-run
python -B .agents/scripts/pinitrepo.py
python -B .agents/scripts/pinitrepo.py --validate
python -B .agents/scripts/refresh_skill_discovery.py refresh
python .agents/scripts/check_standalone.py
```

On Windows use `py -3 -m venv .venv` then substitute `.venv/Scripts/python.exe`
for `python`. Keep the virtual environment out of Git. Commit the installation
and create an initial project commit before Git-based execution. Review
configuration files and project commands before trusting them.

The `pinitrepo` skill can guide setup and apply natural-language preferences.
Run `pinitrepo --dry-run` first. Ordinary setup creates no specification tree.

## Optional Spec Kit workflow

Use [Spec Kit](https://github.com/github/spec-kit) to define the feature,
constitution and technical design. PFlow reads these files directly. It owns
execution planning, staging, verification and recovery. Using the integration
requires no extension or additional CLI. Ordinary tasks can skip this workflow.

For an existing feature in `specs/001-login/`, enable specifications and use
these prompts one at a time, reviewing each result before continuing.

```text
pcreatespecs 001-login --dry-run
pcreatespecs 001-login
pplanspecs login-v1 001-login --autoplan
pexecspecs prompts/specexec/login-v1 --dry-run
```

See the [walkthrough and migration guide](docs/speckit.md) for execution,
change handling and adoption in existing projects.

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
