# Using Spec Kit with RFlow

RFlow resolves the draft and hands it with settled answers to the
[installed native skills](library.md#native-authoring-setup). Spec Kit
creates or amends the formal specification and performs quality checks.
RFlow reviews and publishes approved sources, then owns planning, execution,
verification and recovery. Do not launch Spec Kit implementation.

Start with the [managed library guide](library.md). For normal work use the
usual RFlow prompts. The specialist path below is for explicit staged work.

## Plan and implement an approved feature

Send `rplanspecs 001-login --exec` to plan and implement an approved feature.
RFlow checks the index, reuses current plans, generates eligible missing
plans and reviews stale plans before regeneration. Internally each chunk uses
`rcreate → rfinalize → rplan --single`. RFlow stages the result and passes
the verified snapshot to `rexecspecs`. Resolve open specification decisions
before planning. Use only one implementation path for the same work.

| Goal | Assistant prompt |
| --- | --- |
| Preview planning without writes | `rplanspecs 001-login --dry-run` |
| Prepare or reuse a stage and stop | `rplanspecs 001-login` |
| Plan and execute multiple features | `rplanspecs 001-login 002-profile --exec` |
| Preview a prepared stage | `rexecspecs 001-login --dry-run` |
| Execute the exact prepared feature set | `rexecspecs 001-login 002-profile` |
| Select a reviewed stage explicitly | `rexecspecs prompts/specexec/001-login-a83f27c91d42` |
| Resume a single-feature run | `rexecspecs resume 001-login` |
| Resume by exact run folder | `rexecspecs resume <run-path>` |
| Preview one wave | `rexecspecs wave wave-001 001-login --dry-run` |
| Execute one chunk after prerequisites pass | `rexecspecs chunk auth-base 001-login` |

Use the reported path for explicit selection. A wave or chunk can also take
a stage path. When upgrading, omit the former positional stage name and
`--autoplan`. Every planning argument other than flags is a feature ID.
Existing named stages remain available by their exact paths after validation.

## Start with one feature

1. Use the [official existing-project guide](https://github.github.io/spec-kit/how-to/existing-projects.html)
   if you want Spec Kit authoring tools. Start from a clean branch. Review
   any changes to host settings, skills, profiles and instructions before
   keeping them. Skip installation when consuming an existing feature.
2. Establish the constitution from actual project rules. Use the pinned
   Specify and Clarify skills, then generate and review
   [domain checklists](library.md#domain-checklist-review) for new work or
   material amendments. Existing approved features need no repeat authoring.
   Preserve decisions from RFlow. Add design and analysis where useful.
3. Declare `library: {mode: managed, provider: speckit}` in shared
   `rflow.yml`. Detection does not enable this integration. For custom roots merge
   the [example settings](examples/speckit.yml) into shared configuration.
   Keep your existing host settings and personal model preferences.
4. Use the following prompts in a skill-aware assistant. Review each result.
   Replace `001-login` with your feature's directory name.

```text
rstate specs 001-login
rplanspecs 001-login
rstate specs 001-login
rexecspecs 001-login --dry-run
```

After reviewing the preview, ask for `rexecspecs 001-login`
to start execution. Managed execution still requires host capabilities,
authorization, independent verification and all existing lifecycle checks.
The archive-readiness report records coverage and never archives the source.

## What gets read

| Input | Interpretation |
| --- | --- |
| `.specify/memory/constitution.md` | Governing rules. Optional at the default location. An explicitly configured file must exist. |
| `specs/<feature>/spec.md` | Required. Use numbered FR and SC entries, managed engineering tables or linked adoption sources. The standard template also supplies user stories and Given scenarios. |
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

## What RFlow writes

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
unique chunk IDs and supply all involved feature IDs to `rplanspecs`. Each
chunk has one `plan-<chunk>.md`. Its Spec Kit Trace contains the feature
digest. New plans can use Library Trace. The Criteria Ledger binds each item to criterion IDs and verification
checks. See the [plan contract](../.agents/skills/_rflow_shared/flowspec_contract.md).

RFlow generates the stage folder under `prompts/specexec/` from the feature
and a digest of validated inputs. Identical inputs reuse the same verified
stage. Changed inputs produce a separate snapshot. Execution always checks
freshness and requires exactly one matching current stage. If several are
eligible, choose the reported path explicitly. Each run has its own identity.
An active run prompts for resume. Completed work requires explicit authorization
to repeat.

Staging defaults to sequential waves.
Parallel waves require explicit groups, reviewed child metadata, repository
evidence, disjoint resources, capacity and a passing independence assessment.
See the [staging contract](../.agents/skills/_rflow_shared/specexec_contract.md).
A parallel task hint alone is insufficient. Staging never executes a task.

## Update and resume

Use `rstate specs 001-login` for a read-only preview, including when the index
is missing. During managed setup, `rinitrepo` can offer to import a selected
feature. After managed publication, `rfinalize --spec` reconciles affected
indexes and required new imports within the approved scope.

For existing features or external changes, `rplanspecs` checks
the index before planning. It creates a missing index or refreshes a
stale one after review and authorization. Current indexes stay untouched.
Use `rplanspecs 001-login --dry-run` for a preview without writes.
Resolve changes to ownership, IDs, contracts and governance before continuing.
The helper conservatively invalidates all plans within a changed feature.
Other indexes remain untouched. Reconcile upstream indexes first. Consumer
plans pin cross-feature prerequisites and cannot stage against a changed
provider until reviewed and reconciled, in dependency order.
Use `rstate specs 001-login` for planned coverage. Only candidate-bound
execution evidence and review can establish actual acceptance.

An interrupted run must retain its original stage digest. Recheck that
digest and the source, plan, copy and evidence hashes before continuing.
On mismatch preserve the previous stage, reconcile the change and run
`rplanspecs` again. Never edit old evidence to make a resume pass.

## Migrate from OpenSpec

1. Finish or explicitly pause old runs on their original RFlow version.
   Record the Git revision. Keep the original specifications, changes,
   archives, rflow-specs.yml, indexes, plans and run evidence intact.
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
python -B .agents/skills/_rflow_shared/scripts/validate_flowspec_workflow.py
python -B .agents/skills/_rflow_shared/tests/test_speckit.py
python -B .agents/skills/_rflow_shared/scripts/speckit.py --root .agents/skills/_rflow_shared/tests/fixtures/speckit-to-rflow sync 001-login
```

The last command only previews the bundled feature. The tests create
temporary repositories and synthetic plans. They do not dispatch models,
run the Specify CLI or certify live host integrations.
