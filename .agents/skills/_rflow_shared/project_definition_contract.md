# Project definition contract

## Source and handoff

Resolve mode and paths per `portable.md`. Pure uses `project.md` under
`paths.specs` (default `specs/project.md`). Managed uses the configured
Spec Kit constitution alone. Respect existing governed prose. If project
rules name another authority, reconcile it with the owner before adoption.
Do not maintain competing definitions or duplicate policy in local settings.
Absent definitions add no setup, TRL, document or runtime requirements.

Use the configured interpreter from the repository root when available.

```sh
python -B .agents/skills/_rflow_shared/scripts/project_definition.py inspect
python -B .agents/skills/_rflow_shared/scripts/project_definition.py preview BINDING < proposed.md
python -B .agents/skills/_rflow_shared/scripts/project_definition.py status
```

These helpers only read. Inspect binds mode, path and exact source bytes or
absence. For preview pass the original binding and complete proposed Markdown
on standard input. Repeat before approval and publication. Also recheck all
cited inputs. In pure workflows without Python compare exact snapshots and
apply the same checks manually. Missing tools never excuse missing evidence.

Keep `task_type: project_definition`, intent, source binding, scope, answers,
obligations, open decisions and impact together in every updated snapshot.
On incomplete restoration recover the original type, inputs and answers.
Never turn an old managed constitution draft into an executable task.
An assessment or failed turn cannot replace the snapshot. Only explicit
`rfinalize --spec` may publish. A review alone creates no publishable draft.

## Definition format

Write the purpose, agreed principles, tradeoffs, exclusions and amendment
rules in the governing Markdown. Include exactly one fenced `rflow-project`
YAML block for new or explicitly adopted definitions. Preserve legacy prose
outside the block. Use the following example structure with project values.

```rflow-project
scope: Refrigerated cargo alarm
disciplines: [embedded, electronics]
target_trl: 6
ultimate_target_trl: 9
environments:
  laboratory: Sensor emulator
  relevant: Target controller on a hardware-in-the-loop bench
  operational: Installed in a refrigerated vehicle
success: Alarm within 5 seconds under the agreed operational load
deliverables:
  SRS: Systems lead reviews thresholds before design
  STPD: QA approves boundary cases before implementation
  STR: QA records measured bench results at the milestone
verification: Independent QA checks timing against calibrated samples
governance: Product approves changes and TRL claims. Failed or deferred mandatory tests block release.
constraints: Customer cold-chain contract revision 3
```

Use nonempty strings, distinct disciplines and integer TRLs 1–9 with next
target no higher than ultimate. Document inapplicable environments and an
explicit absence of external constraints with rationale. Give each selected
deliverable a unique name and its agreed obligations. Keep current readiness
out of the definition. Never modify an approved source merely to add metadata.

## Apply by impact

- Check approval under the host rules and managed receipt procedure.
  A file or scaffold alone does not establish project approval. Existing
  prose still governs under its own authority. Report conflicting sources.
- Definition and planning carry the source path, revision and applicable
  rules in existing trace, instructions, obligations and checks. Recheck
  after scope changes. Preserve mandatory reviews even for a small fix.
  Unrelated changes require no blanket document regeneration.
- The Software Requirements Specification (SRS) owns behavior. The Software
  Design Description (SDD) owns design. The Software Test Plan and Design
  (STPD) owns verification intent. Link stable case IDs to requirements,
  preconditions, stimuli, environment, procedure, expected observations,
  tolerances and evidence. Reuse current managed Test links where applicable.
- Planning translates approved cases into concrete checks and stages.
  Direct and planned execution must recheck applicable policy before edits,
  dispatch and resume. Stop affected work if policy drift, missing inputs or
  unavailable independent review would weaken a gate. Never change approved
  outcomes to pass tests. Return policy changes to `rinitproject`.
- At a due gate, identify the responsible owner and required evidence.
  Only create a report within an authorized task. Derive a Requirements
  Traceability Matrix (RTM) from validated
  requirement → case → implementation → evidence links. Derive a Software
  Test Report (STR) from the actual candidate, environment and observations.
  Distinguish planned and executed counts. List passed, failed, blocked,
  deferred and unexecuted cases. Identify uncovered requirements.
  Judges check assigned obligations against independent evidence.
  A link, generated report or PASS cannot confer a TRL.

## Readiness status

`rstate project` is read-only. Report policy, required deliverables, targets,
assessed and approved levels, evidence and gaps by scope. Inspect actual
artifacts and compare with deadlines and approved test intent. Missing status
means unknown. Never compute integrated readiness from subsystem values.

An owner may maintain a separate `project-readiness.yml` under `paths.reports`.
Bind it to the exact definition SHA-256. Record the integrated scope as
`system` and optional technologies separately. Use repository-relative paths
and SHA-256 of immutable evidence and approval records as shown below.

```yaml
definition_sha256: "<digest from inspect>"
scopes:
  system:
    assessed: 4
    approved: null
    evidence:
      evidence/lab.md: "<digest>"
    approval: {}
    gaps: [Representative controller testing pending]
```

Use null for unknown levels. An assessment needs evidence. An approved
level also needs a separate approval record and cannot exceed the assessment.
Use distinct evidence and approval files. The project definition itself
cannot demonstrate readiness. Missing or changed files and definition drift
block the affected claims.
The helper checks references and structure only. Read the evidence and verify
scope, environment, results and authority before reporting an approved level.
Never issue certifications, promote readiness or write records from inspection.
