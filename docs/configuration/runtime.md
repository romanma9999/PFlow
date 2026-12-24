# Host capabilities and upgrades

[Documentation](../README.md)

## Capability and fallback matrix

The [Nominal Task Definition Flow (TDF)](../../README.md#nominal-task-definition-flow-tdf)
needs only access to the skill instructions and their referenced contracts.
Before starting the [Nominal Development Flow (NDF)](../../README.md#nominal-development-flow-ndf),
run `rinitrepo doctor` to check which execution and review capabilities
your host supports.

| Level | Needs | If unavailable |
| --- | --- | --- |
| Basic | Instruction access. File changes need write access. | Return a manual handoff. Label self-review and automated checks separately. |
| Standard | Separate fresh contexts and agents for independent review. | Use basic only if permitted. An external review can be requested. |
| Advanced | Standard plus persistence, parallel capacity and Git worktrees. Strict execution needs Python, Git commits, local processes, sockets and validated evidence. | Schedule sequentially if possible. Block strict runs missing residency or isolation. |

Auto chooses the highest supported level bounded by policy. A hosting tool
must verify capacity, active model access and isolation before dispatch.
No tool inventory means unknown. A configured capability cannot create support.
The following example supplies **simulated** facts for a decision check only.

```sh
python -B .agents/scripts/rinitrepo.py --validate --role executor --observed '{"multi_agent":true,"independent_context":true,"parallel_execution":false}'
```

Repeat `--available-model ID` and `--available-effort LEVEL` for actual advertised
choices. Unsupported model requests block dispatch. Unsupported effort can be
omitted with a warning when allowed. A standard reviewer can produce independent
evidence. Only the strict contracts can produce formal acceptance.

## Runtime and migration

Prefer an explicitly invoked virtual-environment interpreter. Worker selection
uses an explicit path, RFLOW_PYTHON, environment.python, CODEX_WORKSPACE_PYTHON,
the legacy .codex/python-runtime.json or the active interpreter, in that order.
For worker preflight use the configured interpreter with this example.

```sh
python .agents/skills/reditjson/scripts/reditjson_client.py preflight --execution-kind rbench --full-run-id probe --run-folder .rbench --worktree-namespace .rbench
```

The same client accepts `start` with the actual owner coordinates. Capture the
returned token privately in the owner process. Pass it only to the request
client as REDITJSON_OWNER_TOKEN. Use `request --full-run-id ID` with JSON on
stdin and explicitly request shutdown at termination. Never log start output.
The legacy PowerShell client remains for existing default layouts. Use Python
for customized paths. An unavailable socket transport blocks resident writes.

Unconfigured repositories use pure RFlow. Detection of .specify or numbered
feature folders only informs setup. New setup disables benchmarks. Select
library.mode and, in managed repositories, library.provider only in shared
rflow.yml. Keep personal models and client selection in rflow.local.yml.
Use the [library migration procedure](../library.md) for an existing project.
Neither `rfinalize --spec` nor a direct repair changes the selected mode.
Pure discovery starts at the host's optional `Spec index: <repo-relative-path>`
declaration and includes a targeted search of unindexed Markdown under
`paths.specs` (default `specs`). The map may live elsewhere in the repository.
No new setting is needed. See [discovery and review](../library.md#pure-discovery)
for fallback behavior, helper options and the approval boundary.
New installations keep lessons below ignored runtime storage. Only promote a
reviewed, sanitized lesson by explicit request into a project rule. Moving
roots does not move existing files. Finish active runs first, preserve old
ignored directories and migrate records deliberately.

New configured runs include a settings digest and role projection. Restore
the original settings on mismatch. Never rewrite evidence to resume. Keep
legacy runs on their original layout and role aliases. Review dry-run changes
before upgrading. If settings are rejected, fix the indicated key, duplicate
mapping, conflicting root or unavailable capability. Recreate missing Codex
profiles from a full source checkout with `--root PATH --update`.
