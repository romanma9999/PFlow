# Portability verification

This page records historical test coverage. For work in progress, see [verify a change](guides/verification.md). For current checks, see [maintainer commands](../README.md#maintain-the-framework).

The reference checkout at `f4bfa21` passed 272 tests in 26 files. The portability
branch passed 286 tests in 27 files on Linux with Python 3.12, including the
[14 portability tests](../.agents/skills/_rflow_shared/tests/test_portability.py).
The full suite ran without PowerShell on PATH in a depth-one clone whose path
contained spaces. A separate legacy client preflight passed with PowerShell 7.
No model or external agent service was called.

## GitHub Copilot preset

The subsequent [Copilot preset](configuration/compatibility.md#github-copilot) adds four
portability tests for a total of 290 passing tests in 27 files. They cover
role defaults, negotiated limits, personal overrides, repeat setup and file
conflicts. The original five examples and results below describe the first
portability release.

A separate temporary Git project with no Codex files passed setup, repeat
preview, standalone checks and benchmark validation using the
[Copilot example](examples/copilot.yml). The routing validator accepted the
Opus planner recommendation and the executor resolved to Sol with inherited
effort. Role availability was simulated. Live Copilot dispatch remains unverified.

## Reproduce

From a fresh checkout with the [development dependencies](../requirements.txt)
installed, run the following commands before initializing a project.

```sh
python .agents/scripts/check_standalone.py
python .agents/skills/_rflow_bench/scripts/controller.py validate
python .agents/skills/_rflow_shared/scripts/run_rflow_tests.py
```

The full suite needs Git, subprocesses and local loopback sockets. To exercise
only the new tests, append `--test .agents/skills/_rflow_shared/tests/test_portability.py`
to the last command. For an installation smoke test, follow the [installation
instructions](../README.md#install) in a temporary Git repository. Add a line
of existing guidance to AGENTS.md and copy one [example](examples/) to
`rflow.yml`. For the generic example, omit the entire .codex directory.

```sh
python -B .agents/scripts/rinitrepo.py --update
python -B .agents/scripts/rinitrepo.py --dry-run
python -B .agents/scripts/rinitrepo.py --show-config --section roles
python -B .agents/scripts/rinitrepo.py --validate
```

The dry run should report no changes and the guidance should survive. A
capability blocker on an advanced configuration with no reported host tools
is expected. For a decision test only, simulate full support with the following
command. Never use these simulated observations to authorize real execution.

```sh
python -B .agents/scripts/rinitrepo.py --validate --observed '{"multi_agent":true,"parallel_execution":true,"independent_context":true,"persistent_agents":true,"git_worktrees":true,"model_selection":true}'
```

## Acceptance coverage

The table distinguishes automated checks, separate installation smoke tests
and behaviors reviewed in the skill instructions. A policy test exercises a
decision with supplied inputs. It does not prove the host can perform the action.

| # | Expected behavior | Evidence |
| --- | --- | --- |
| 1 | Existing repositories can use the default layout without initialization. | Existing regression suite in the unconfigured checkout |
| 2 | Prompt work is available without a CLI or a spec tree. | Instruction review of the quick start and shared host contract |
| 3 | Basic setup works without Codex files. | Generic installation smoke test with no .codex directory |
| 4 | Preview leaves an empty repository untouched. | Dry-run test |
| 5 | Repeat setup preserves unrelated instructions and produces no further changes. | Automated setup test and all five installations |
| 6 | Discovery suggests relevant checks without executing repository commands. | Mixed-project and language detection tests |
| 7 | Users can inspect resolved settings and role defaults. | Configuration CLI and model inheritance tests |
| 8 | Invalid settings fail with diagnostics. | Configuration error cases |
| 9 | Personal overrides preserve shared requirements. | Local override and independent review tests |
| 10 | One shared model change reaches pinned Codex roles. | Generated profile test and three TOML files checked after a smoke-test update |
| 11 | Per-role model and effort choices can override defaults. | Role resolution and custom layout tests |
| 12 | Unavailable models and unsupported effort produce explicit decisions. | Simulated host inventory tests |
| 13 | Unknown capability data does not confer advanced access. | Negotiation test with empty observations |
| 14 | Different host capability sets select basic, standard or advanced operation. | Simulated capabilities and fallback tests |
| 15 | Required independent review and disabled fallback can block execution. | Policy tests with missing contexts and insufficient capacity |
| 16 | Disabling parallelism limits concurrency. | Policy test with parallel execution disabled |
| 17 | Custom prompt roots reach schema validation, worktrees and protected paths. | Custom layout test against a copied installation |
| 18 | Unsafe symlink targets are rejected before setup writes. | Temporary filesystem test |
| 19 | Feature flags and named checks resolve without replacing an existing spec index. | Feature and verification settings test |
| 20 | Portable JSON operations work under a custom runtime root. | Real Python worker preflight, startup, write, replay and shutdown |
| 21 | Unauthorized writes fail and worker endpoint metadata is cleaned up. | Real worker authentication and cleanup checks |
| 22 | A changed execution identity prevents incompatible resume. | Settings digest and existing lifecycle tests |
| 23 | Skill discovery and benchmark fixtures remain consistent. | Standalone checks and benchmark validation across the five examples |

## Scope and migration

All five examples were installed in separate temporary Git repositories.
The Codex smoke test used a placeholder model ID to check profile generation.
It established no entitlement to a model. The generic host uses a documented
[operations contract](../.agents/skills/_rflow_shared/portable.md) and can
require manual skill registration. Live host dispatch, persistent agent
reactivation, independent judge acceptance, natural-language spec creation,
Windows and macOS remain unverified. Benchmark validation checks fixtures
and contracts without running a live benchmark.

Use the Python client for customized paths. Complete active runs before changing
roots or execution settings. Setup does not relocate existing records. See
[configuration and migration](configuration.md) for the distinction between
legacy defaults and the smaller feature set enabled by new installations.
