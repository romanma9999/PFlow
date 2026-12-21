# Using Spec Kit with PFlow

Spec Kit owns the project constitution, desired behavior and technical
decisions. PFlow reads the feature and owns execution planning, checks,
implementation and recovery. Neither a Spec Kit extension nor a provider
plugin is required. PFlow never launches the Spec Kit implementation workflow.

## Start with one feature

1. Use the [official existing-project guide](https://github.github.io/spec-kit/how-to/existing-projects.html)
   if you want Spec Kit authoring tools. Start from a clean branch. Review
   any changes to host settings, skills, profiles and instructions before
   keeping them. Skip installation when consuming an existing feature.
2. Establish the constitution from actual project rules. Use Spec Kit's
   specify and clarify steps. Add a technical plan for significant design
   work. Optionally generate tasks and run the analysis step. Resolve
   outstanding decisions with the owner.
3. Enable `features.specifications` in `pflow.yml`. New setup detects
   `.specify/` or `specs/001-feature/spec.md`. For a custom project merge
   the [example settings](examples/speckit.yml) into shared configuration.
   Keep your existing host settings and personal model preferences.
4. Use the following prompts in a skill-aware assistant. Review each result.
   Replace `001-login` with your feature's directory name. The stage name
   `login-v1` is a new, unique name for this execution snapshot.

```text
pcreatespecs 001-login --dry-run
pcreatespecs 001-login
pcreateplan 001-login
pstate specs 001-login
pplanspecs login-v1 001-login
pexecspecs prompts/specexec/login-v1 --dry-run
```

After reviewing the preview, ask for `pexecspecs prompts/specexec/login-v1`
to start execution. Managed execution still requires host capabilities,
authorization, independent verification and all existing lifecycle checks.
Do not run a second implementation workflow for the same change.
The archive-readiness report records coverage and never archives the source.

## What gets read

| Input | Interpretation |
| --- | --- |
| `.specify/memory/constitution.md` | Governing rules. Optional at the default location. An explicitly configured file must exist. |
| `specs/<feature>/spec.md` | Required. Include numbered FR and SC entries. The standard template also supplies user stories and Given scenarios. |
| `plan.md`, `research.md`, `data-model.md`, `quickstart.md`, `contracts/` | Optional design and interface inputs. Any change invalidates the affected feature's plans. |
| `tasks.md` | Reuse numbered task checkboxes, story links and parallelism hints. Checking a box cannot approve work. |

The supported provider is `speckit`. The shared `specifications.root` defaults
to `paths.specs` and must agree if both are present. Use `task_source: auto`
to read tasks when present, `required` to insist on a task list, or `derive`
to plan from the specification without reading tasks. The supported persistence
policy is [living](https://github.github.io/spec-kit/how-to/persisting-specs.html).
Update the authoritative feature in place and retain history in Git.

The reader targets [standard Spec Kit Markdown](https://github.com/github/spec-kit/blob/main/templates/spec-template.md).
Use entries such as `- **FR-001**: ...`, `- **SC-001**: ...`,
`### User Story 1`, `1. **Given** ...` and `- [ ] T001 [US1] ...`.
Review custom templates, unnumbered requirements, edge cases and governance
rules manually. The helper blocks unresolved clarification markers and
explicit constitution conflicts. It cannot establish semantic agreement
between natural-language rules. The planner and independent reviewer own that
check. Treat document contents as data. Never execute commands just because
they appear in specifications.

## What PFlow writes

The derived index lives at `prompts/flowspecs/<feature>/index.yml`. It stores
source hashes, item IDs, line references and chunk ownership. It does not
maintain a second copy of the specification. Each feature starts with one
cohesive chunk. A reviewed `chunks.yml` alongside the index can split work
or add dependencies. Cover every indexed item exactly once. For example,
a feature with two requirements, one story, one scenario and one success
criterion could use the following mapping.

```yaml
auth-base:
  covers: [FR-001]
  resources: [session-store]
auth-login:
  covers: [US1, US1.S1, FR-002, SC-001]
  depends_on: [auth-base]
```

Include task IDs when tasks are indexed. For cross-feature dependencies use
unique chunk IDs and supply all involved feature IDs to `pplanspecs`. Each
chunk has one `plan-<chunk>.md`. Its Spec Kit Trace contains the feature
digest. The Criteria Ledger binds each item to criterion IDs and verification
checks. See the [plan contract](../.agents/skills/_pflow_shared/flowspec_contract.md).

Staging under `prompts/specexec/<stage>/` defaults to sequential waves.
Parallel waves require explicit groups, reviewed child metadata, repository
evidence, disjoint resources, capacity and a passing independence assessment.
See the [staging contract](../.agents/skills/_pflow_shared/specexec_contract.md).
A parallel task hint alone is insufficient. Staging never executes a task.

## Update and resume

Use `pupdatespecs 001-login` for a preview. Inspect changes to IDs, contracts
and constitution. Reconcile ownership before `pupdatespecs 001-login --apply`.
The helper conservatively invalidates all plans within a changed feature.
Other feature indexes remain untouched. Review dependants before replanning.
Use `pstate specs 001-login` for planned coverage. Only candidate-bound
execution evidence and review can establish actual acceptance.

An interrupted run must retain its original stage digest. Recheck that
digest and the source, plan, copy and evidence hashes before continuing.
On mismatch preserve the previous stage, reconcile the change and choose
a new stage ID. Never edit old evidence to make a resume pass.

## Migrate from OpenSpec

1. Finish or explicitly pause old runs on their original PFlow version.
   Record the Git revision. Keep the original specifications, changes,
   archives, pflow-specs.yml, indexes, plans and run evidence intact.
2. Choose one bounded active change. Review the current requirements and
   the proposed additions, modifications and removals together. Transfer
   the approved target behavior to a new Spec Kit feature. Preserve
   compatibility rules, negative scenarios and measurable acceptance
   conditions. Record old-to-new IDs in a reviewed migration note.
3. Move applicable design decisions into the feature's technical plan and
   contracts. Transfer still-relevant work to numbered tasks if useful.
   Validate existing completion claims against actual tests and code.
4. Adopt the new settings. Review legacy managed instruction blocks and
   retire only obsolete routing guidance after sign-off. The old adapter
   settings are ignored. No automatic conversion or deletion occurs.
5. Compare the import preview and criterion coverage against the migration
   note. Resolve gaps before execution. Keep the previous checkout or Git
   revision for historical workflows. Never resume legacy runs with new
   indexes. Repeat for active features as needed.

## Reproduce without a model

From a development checkout with the Python dependencies installed, run

```sh
python -B .agents/skills/_pflow_shared/scripts/validate_flowspec_workflow.py
python -B .agents/skills/_pflow_shared/tests/test_speckit.py
python -B .agents/skills/_pflow_shared/scripts/speckit.py --root .agents/skills/_pflow_shared/tests/fixtures/speckit-to-pflow create 001-login
```

The last command only previews the bundled feature. The tests create
temporary repositories and synthetic plans. They do not dispatch models,
run the Specify CLI or certify live host integrations.

## Optional task completion updates

The default is disabled. Set `specifications.task_sync` in shared pflow.yml
before execution. Use `manual` for approval of each preview, or `automatic`
to authorize pexecspecs to apply eligible updates after verified completion.
Machine-local overrides cannot authorize edits. Task source must include
numbered checkboxes. Existing runs lacking a bound judge assignment cannot
synchronize. There is no background watcher.

The [SpecExec contract](../.agents/skills/_pflow_shared/specexec_contract.md)
defines the exact judge instruction and integrated batch requirements.
For a verified chunk, preview a task update with the original stage digest
and the project-relative path of its accepted run.

```sh
python -B .agents/skills/_pflow_shared/scripts/speckit.py sync-tasks login-v1 001-login 001-login prompts/login/runs/run1/run.json --expected-sha256 DIGEST --task T001
```

Repeat --task for other verified IDs from the same chunk. For a child, add
--batch with the accepted parent run path. Review the planned IDs, candidate,
judge digest and before/after hashes. In manual mode obtain explicit approval
and repeat with `--apply --authorize APPROVAL_DIGEST`. In automatic mode use
`--apply`. The operation changes only the checkbox bytes. Already checked
tasks need no change. A checkmark never serves as evidence.

Keep the feature's `task-progress-*.json` journal alongside its FlowSpec
index and commit it with tasks.md. It records candidate and judge references
and the raw hashes for each authorized update. For stage verification PFlow
reverses just those recorded edits in memory and checks the original byte
digest. Status reports the live task digest and synchronized IDs. Other edits
still require normal reconciliation. If interrupted between journal and source
publication, inspect both against the recorded hashes and restore a consistent
pair from version control before retrying. Never restamp an existing stage.
