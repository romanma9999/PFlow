# RFlow

RFlow helps an AI assistant turn a request into a task, choose how to
execute it and check the result. Use it for anything from a small code fix
to work that needs independent review and a recoverable Git history.

## First task

### Nominal Task Definition Flow (TDF)

`TDF = rcreate → rclarify* → rrefine → rfinalize`

Send **one prompt at a time** in your assistant and review each reply.
TDF and NDF are shorthand for sequences of prompts. Enter the individual
skill prompts in the example below. The `*` means zero or more rounds of
clarification.

```text
rcreate Reject empty project names and add a regression test.
rclarify Treat whitespace-only names as empty too.
rclarify Keep the existing error message for empty names.
rrefine
rfinalize
```

Use `rclarify` whenever you have an answer or correction. Multiple rounds
are normal. `rrefine` reviews the draft and suggests improvements. If it
raises a question, answer with `rclarify` and review again as needed.
Once the draft is ready, `rfinalize` returns the finished prompt.

You can stop here without saving or executing anything. If the first draft
already covers the task, the short form is `rcreate → rfinalize`. The
readiness review is part of the nominal flow and optional in RFlow.

Task definition requires no installation, Python or specification files.
If your host cannot discover the [22 skills](.agents/skill_discovery_manifest.json),
give it [rcreate](.agents/skills/rcreate/SKILL.md) and access to the referenced contracts.

### Nominal Development Flow (NDF)

`NDF = TDF → rplan --exec`

After [setup](#install), complete TDF and send one more prompt to let
RFlow choose a route and start implementation.

```text
rplan --exec
```

RFlow can execute directly, create and run one cohesive plan, or run a
batch of plans when it can verify that the work is independent. To review
the proposed route first, use `rplan --dry-run`. It writes nothing and
starts no work.

## Common workflows

Start with the [TDF](#nominal-task-definition-flow-tdf) above. Each arrow
means to continue after the preceding step succeeds. Replace placeholders
such as `<plan.md>` with the paths RFlow reports. For `<finalized-prompt>`,
use the prompt returned by `rfinalize`.

| Goal | Flow |
| --- | --- |
| Finish with a prompt | `TDF` |
| Save the prompt for later | `TDF → rsavefinal` |
| Run directly | `TDF → rexec <finalized-prompt>` |
| Get one independent verdict on a direct run | `TDF → rsavefinal → rexec --verify <saved-prompt.md>` |
| Preview the route | `TDF → rplan --dry-run` |
| Prepare the handoff, plan or batch and stop | `TDF → rplan` |
| Choose a route and run it (NDF) | `TDF → rplan --exec` |
| Require one durable plan with an independent judge | `TDF → rplan --single → rexecplan <plan.md>` |
| Run an independent batch when `rplan` selects it | `TDF → rplan → rexecbatch --max-concurrency <limit> <batch-index.md>` |

When you pause after `rplan`, follow its recommended execution command.
For a batch, use the concurrency limit it reports.

### Finalization shortcuts

Replace the **last** prompt in TDF with one of these shortcuts. Send it
once, in place of plain `rfinalize`.

| Last prompt | Equivalent flow |
| --- | --- |
| `rfinalize --spec` | Review an exact specification change, publish only after approval and stop |
| `rfinalize --save` | `TDF → rsavefinal` |
| `rfinalize --plan` | `TDF → rsavefinal → rplan` |
| `rfinalize --exec --route direct` | `TDF → rsavefinal → rexec <saved-prompt.md>` |
| `rfinalize --exec` | `TDF → rplan --exec` with the selected preferences |

**Migration.** The previously retired `rfinalize --exec` now uses automatic routing by
default. For the original direct behavior use `rfinalize --exec --route direct`.
The compatibility aliases `--direct` and `--plan-exec` select direct and auto respectively.
Use `--route single` for one plan or `--route batch` to require proven independence.
Use `--assurance verify` for independent review or `--assurance accept` for durable
acceptance. Strict assurance additionally rotates the judge on required full re-audit.

### Change preferences at any time

In Codex CLI, enter `rinitrepo`, `rconfigrepo` or `rinitproject` to browse settings.
The skill uses the client's choice picker when available. For a full screen with
arrow keys and Enter, run one of these commands in your terminal from the repository root.

```sh
python -B .agents/scripts/rinitrepo.py menu
python -B .agents/scripts/rconfigrepo.py menu
python -B .agents/scripts/rinitproject.py menu
```

Use **S** to review, **Enter** to select and **Esc** to go back.
Project answers are draft-only. See the [keyboard guide](docs/configuration.md#keyboard-menus).

Initialization includes `rconfigrepo`. You can use it again without reinstalling.
For example, to make `rfinalize --exec` direct while keeping `rplan` automatic:

```text
rconfigrepo set defaults.skills.rfinalize.route direct
rconfigrepo explain rfinalize --exec
rconfigrepo set lessons.recording false
rconfigrepo --dry-run set paths.prompts engineering/prompts
```

The first two settings are personal. The path preview changes nothing. See
[workflow defaults and scopes](docs/configuration.md#workflow-preferences).

### Which prompt should I send?

| Goal | Prompt | Where it stops |
| --- | --- | --- |
| Finish a task definition | `rfinalize` | Ready-to-use prompt |
| Keep the prompt | `rfinalize --save` | Verified saved file |
| Change a rule or record a design decision | `rfinalize --spec` | Review, then authorized specification publication and checks |
| Fix a bounded defect under the existing rule | `rfinalize --direct` | Direct development evidence |
| Prepare implementation of approved behavior | `rplan` after plain finalization | Recommended handoff, plan or batch |
| Choose a route and implement | `rfinalize --exec` | Execution on the selected route |

For example, send `rcreate Change the alarm limit from above 8 °C to above 7 °C`,
then `rfinalize --spec`. Review the exact diff before approving. Use this flag
alone. Implementation needs a separate finalized task. If the approved rule
already says **above 8 °C** and the alarm trips at exactly 8, send
`rcreate Fix the false alarm at 8 °C under the existing rule`, then
`rfinalize --direct`. The [worked examples](docs/library.md#specification-only-review)
show both paths, including exceptions missing from an index.

## Review existing work

Use [rreview](.agents/skills/rreview/SKILL.md) for a read-only engineering
review at any time. It needs no task definition or plan. Send one prompt.

```text
rreview
rreview src/auth/ for error handling and test gaps
rreview main...HEAD
rreview specs/001-login/ for conflicting requirements
rreview the entire repository for architectural maturity
```

With no target, it covers staged, unstaged and untracked changes, excluding
ignored files. A clean working tree ends the review. A three-dot range reviews
changes from the merge base to the right-hand commit.

The response ranks findings with stable IDs, source references, impact and
acceptance criteria. It makes no edits and grants no acceptance. Use `rrefine`
for a draft prompt and `rverify` for an assigned exact-candidate audit.

To pursue selected findings, start a separate task in the same conversation.

```text
rcreate Address R1 and R3 from this review.
```

## Optional Project Initialization Flow (PIF)

`rinitproject → rclarify* → rrefine → rfinalize --spec`

Use `rinitrepo` for tools and models, `rinitproject` for engineering decisions
and `rcreate` for individual tasks. You can keep using existing projects
without adopting this flow. For example, start with this prompt.

```text
rinitproject Design an embedded cargo alarm for a TRL 6 demonstration on target hardware.
```

Review the suggested disciplines, environments, deliverables, test evidence
and approval rules. Clarify open decisions. Refinement is optional.
Only `rfinalize --spec` can publish after you approve the exact diff.
Initialization ends with a receipt. It creates no implementation plan or code.

With an existing definition, `rinitproject` reviews it. To propose a change,
try `rinitproject Amend the next milestone to TRL 7`. Use `rstate project`
to inspect targets, evidence and gaps. The [design](docs/project-initialization.md)
explains the nine NASA technology readiness levels and how RFlow tailors its
suggestions. The retired `rcreate --constitution` option now points here.

## Choose how specifications are managed

**Pure RFlow** is the default. Use a direct fix, a full plan or ordinary
Markdown with no provider, registration or required IDs. Existing spec
directories remain searchable, including documents outside the index.

**RFlow + Spec Kit** uses the same prompts with a shared managed library.
For managed authoring [install the pinned skills](docs/library.md#native-authoring-setup).
RFlow prepares the draft. Native Spec Kit specifies and clarifies it in
isolation. For new features and material amendments it generates focused
[requirements checklists](docs/library.md#domain-checklist-review). A reviewer
confirms the requirements before the owner approves publication. RFlow then
owns planning, execution and verification.
The [library guide](docs/library.md) covers stable requirement IDs, test
links, multidisciplinary tables, controlled changes and one-time migration.
For a full approved feature use `rplanspecs 001-login --exec`. To review the
plans first, use `rplanspecs 001-login`, then `rexecspecs 001-login`.
Before staging, RFlow [checks plans against the approved requirements](docs/speckit.md#consistency-review-before-staging)
and runs Spec Kit Analyze for eligible native features.
Replace `001-login` with your feature ID. Use this staged path once per task
instead of also launching NDF. See [managed development](docs/speckit.md).

The installed client and model profiles remain personal. Switching them
does not change the repository decision.

## Install

Use this checkout directly, or copy the complete `.agents/skills/` tree including
both underscore-prefixed directories, `.agents/scripts/` and `.agents/config/`
to the root of your Git project. For a new project run `git init`. In an existing project, review
collisions, preserve unrelated files and merge the applicable guidance from
[AGENTS.md](AGENTS.md). Keep LF line endings for fixtures. Exclude caches, local
settings and runtime data from the copy. For Codex, include the [profiles](.codex/agents)
and merge [.codex/config.toml](.codex/config.toml) with your host settings.
Copilot and generic hosts can omit Codex files. Exclude all generated
`rflow-local-*` profiles when copying an installation.

**Choose your environment and models**

| Assistant prompt | Purpose |
| --- | --- |
| `rinitrepo` | Set up RFlow and select initial preferences |
| `rconfigrepo` | Inspect or change settings without reinstalling |
| `rinitrepo show` | See the active environment and role assignments |
| `rinitrepo doctor` | Check the installation and reported capabilities |

One environment is active per checkout. RFlow remembers your previous choices
in ignored `rflow.local.yml`. For Gemma, Laguna or Nemotron, choose VS Code
with GitHub Copilot and then Open-weight models. See the
[configuration guide](docs/configuration.md#choose-one-configuration).

For setup, validation and execution tools, use Python 3.11+ and the
[dependencies](requirements.txt) in a trusted environment. Merge them into
existing dependency management or install from this checkout.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B .agents/scripts/rinitrepo.py menu
python -B .agents/scripts/rinitrepo.py --validate
python -B .agents/scripts/refresh_skill_discovery.py refresh
python .agents/scripts/check_standalone.py
```

On Windows use `py -3 -m venv .venv` then substitute `.venv/Scripts/python.exe`
for `python`. Keep the virtual environment out of Git. Commit the installation
and create an initial project commit before Git-based execution. Review
configuration files and project commands before trusting them.

The menu previews changes before applying them. Ordinary setup creates no specification tree.

## Execution and verification

Editing and checking require the relevant host tools and permissions.
Git-based execution needs an initial commit. Independent verdicts require
an isolated reviewer. Durable execution also needs worktrees, resident
roles and local worker transport. Check [host capabilities and fallback](docs/configuration.md)
before relying on a specific guarantee.

| Route | Command | Result |
| --- | --- | --- |
| Direct | `rexec <source>` | Development checks with no judge |
| Direct with review | `rexec --verify <source>` | One independent terminal verdict without durable acceptance |
| Cohesive | `rexecplan <plan.md>` | Durable worker and judge run with bounded repairs |
| Independent batch | `rexecbatch --max-concurrency <limit> <batch-index.md>` | Independent child runs followed by integrated review |

Before resuming, inspect the run with `rstate summarize <run.json>` or
`rstate resume-point <run.json>`.

Use `rexecplan resume <run.json>` or `rexecbatch resume <run.json>` with the
matching run type. A terminal run may only need cleanup.

For advanced workflows see the [configuration guide](docs/configuration.md),
[optional Spec Kit walkthrough](docs/speckit.md), [benchmark instructions](.agents/skills/rbench/SKILL.md)
and [verification coverage](docs/verification.md).

## Maintain the framework

Skill scripts import the shared [execution API](.agents/skills/_rflow_shared/scripts/execution_runtime.py).
Its [runtime package](.agents/skills/_rflow_shared/scripts/rflow_runtime/) ships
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
python -B .agents/skills/_rflow_shared/scripts/validate_flowspec_workflow.py
python .agents/skills/_rflow_bench/scripts/controller.py validate
python .agents/skills/_rflow_shared/scripts/run_rflow_tests.py
```

For a focused test append `--test .agents/skills/_rflow_shared/tests/test_portability.py`
to the final command. See [verification coverage](docs/verification.md).
