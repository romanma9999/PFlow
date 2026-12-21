# PFlow

PFlow provides 23 repository-local AI skills for defining tasks, planning changes,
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

## Quick start in another project

Use a trusted Git checkout of PFlow with Python 3.11+ and Git. Start at
the PFlow checkout root. Replace `../my-project` with a separate Git root.
For a new project run `git init ../my-project` first.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python install.py --target ../my-project --dry-run
python install.py --target ../my-project
python install.py --target ../my-project --check
cd ../my-project
python -B .agents/scripts/check_standalone.py
python -B .agents/scripts/pinitrepo.py --validate
python -B .agents/scripts/doctor.py
```

On Windows use `py -3 -m venv .venv` and the resulting Python executable
in `.venv/Scripts`. Keep it out of Git. Add `--codex` to the install preview
and install commands for optional native Codex profiles. Generic and Copilot
hosts need no Codex files. Doctor flags an empty Git history until you review
and commit the installation. It cannot observe live agent tools on its own.

Try these prompts one at a time in your assistant. Skip the configuration
request when using another host.

```text
pinitrepo Configure this project for GitHub Copilot in VS Code.
pflow doctor
pflow Add a test for empty project names and implement the validation.
pflow Show current progress
pstate history
```

`pflow` delegates to existing skills and preserves their authorization rules.
Use `pstate active`, `pstate blocked` or `pstate last` for narrower views.
Only durable runs appear. Use `pflow resume` to inspect a recovery point first.
If discovery is unavailable, load [pflow](.agents/skills/pflow/SKILL.md)
manually. See [configuration](docs/configuration.md) for host setup and both
[personal Copilot presets](docs/configuration.md#different-models-on-each-computer).

### Upgrading and troubleshooting

From a trusted newer PFlow checkout run the preview, review the changed files
and apply the upgrade. Recheck the target with Doctor.

```sh
python install.py --target ../my-project --upgrade --dry-run
python install.py --target ../my-project --upgrade
python install.py --target ../my-project --check
```

The installer uses Git's tracked file list, excludes framework tests,
caches and personal files, and installs runtime dependencies as a list in
`.agents/pflow-requirements.txt`. Setup adds bounded sections to the project's
instructions and ignores. The version in `.agents/pflow-install.json` is a
content digest. Keep this receipt in Git. An upgrade replaces managed runtime
files only if they still match the receipt or the incoming version. Preserve
custom edits separately and reconcile conflicts before retrying. Existing
Codex profiles remain host-managed. Obsolete files are left for review.

After interruption, inspect the diff and rerun the preview from the same
checkout. Ordinary write failures roll back the changed files. After a hard
stop, review any partial edits, then rerun and verify. For older manual installs
without receipts, review conflicting files individually. A manual copy needs
both `.agents/skills/` and `.agents/scripts/`, the discovery manifest at
`.agents/skill_discovery_manifest.json`, and the required Python dependencies.
Run pinitrepo setup and verify the installation. Review host guidance in
[AGENTS.md](AGENTS.md) before incorporating any project-specific rules.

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
