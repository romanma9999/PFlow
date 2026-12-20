# PFlow

PFlow is a collection of repository-local Codex skills for turning a task into a prompt, choosing an execution plan, and verifying changes. The commands below are prompts for a skill-aware agent. Run the setup and test commands in a shell.

## First task

Open this checkout in Codex and start with a small request.

```text
pcreate Add a validation check for empty project names and cover it with a test.
```

Use `pclarify` or `prefine` to resolve questions, then `pfinalize` to settle the task. Ask `pplan --dry-run` to review the recommended route. A saved plan can take one of three paths.

| Route | Command | Use |
| --- | --- | --- |
| Direct | `pexec` | Focused work with direct evidence |
| Cohesive | `pexecplan` | One plan with a separate worker and judge |
| Independent | `pexecbatch` | Independent plans with integration and review |

Follow the generated recommendation for the artifact path and arguments. Use `pstate` for status. The [skill manifest](.agents/skill_discovery_manifest.json) lists all commands. For optional specification workflows, start with `pinitrepo --dry-run` to preview the proposed files. Existing projects can supply their own specification index and validator.

## Setup

Use a Git checkout with an initial commit and Python 3.11 or newer. Execution uses Git worktrees, local worker sockets and a configured Python interpreter. From the checkout root on Linux or macOS, run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export CODEX_WORKSPACE_PYTHON="$(python -c 'import sys; print(sys.executable)')"
python .agents/scripts/check_standalone.py
```

On Windows, use PowerShell

```powershell
py -3 -m venv .venv
$env:CODEX_WORKSPACE_PYTHON = (Resolve-Path .venv/Scripts/python.exe).Path
& $env:CODEX_WORKSPACE_PYTHON -m pip install -r requirements.txt
& $env:CODEX_WORKSPACE_PYTHON .agents/scripts/check_standalone.py
```

Launch Codex from the configured shell so it inherits the variable. Alternatively, set `python_executable` to an absolute interpreter path in a local `.codex/python-runtime.json`. Keep that file untracked. Use the virtual environment's interpreter for all Python commands below.

- PowerShell 7 is recommended for the JSON client and benchmark preflight. Without a PowerShell executable the integration test skips. Use `--require-powershell` with the standalone check to require it.
- Delegated execution needs a Codex host with multi-agent support and the [role profiles](.codex/agents/README.md). Review [project settings](.codex/config.toml) before trusting a checkout. The orchestrators and judge use `gpt-6.2-sol`. Worker and benchmark options also include `gpt-5.6-terra`. Availability depends on your host. Passing local tests does not establish model access.
- OpenSpec is optional. The Python tools validate artifacts and run tests. Live dispatch runs in the agent host.

## Use in another project

Copy the complete `.agents/skills/` tree including both underscore-prefixed support directories, the scripts in `.agents/scripts/` and the four profiles and README in `.codex/agents/`. Merge the relevant settings, dependencies, ignore patterns, line-ending rules and [agent guidance](AGENTS.md) with the host project's files. Preserve its existing policies and review any name collisions. Keep local runtime data out of Git. Refresh the manifest in the destination and commit the source files before running execution workflows.

## Maintenance

```sh
python .agents/scripts/refresh_skill_discovery.py refresh
python .agents/scripts/check_standalone.py
python .agents/skills/_pflow_shared/scripts/run_pflow_tests.py
```

Refresh only after entry point changes. The check verifies the manifest, role and skill references, runtime requirements and Git ignore rules. The suite uses disposable repositories and local processes. For a focused run, append `--test .agents/skills/pplan/tests/test_direct_routing.py`.
