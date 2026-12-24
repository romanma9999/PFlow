# Define a project and its milestones

[Documentation](../README.md)

## Purpose and boundaries

Use `rinitrepo` for tools, models and repository configuration. Use
`rinitproject [project description or review request]` for project-wide
engineering decisions. Use `rcreate` for individual tasks. Existing projects
can continue without adopting a project definition. If you used the retired
`rcreate --constitution` command, start with `rinitproject` instead.

For a new project, send the following in your assistant.

```text
rinitproject Design an embedded cargo alarm for a TRL 6 demonstration on target hardware.
```

For a keyboard walkthrough use the [project menu](../configuration/interactive-menus.md).
Return the draft answers to your assistant with `rinitproject`. For an existing
definition, use `rstate project` to inspect evidence before proposing a change
such as `rinitproject Amend the next milestone to TRL 7`.

## Project Initialization Flow (PIF)

`rinitproject → rclarify* → rrefine → rfinalize --spec`

Clarification can repeat and refinement is optional.
With no existing definition, draft one from the repository and user input.
With an existing one, default to a read-only review. For a requested amendment,
show the affected rules, deliverables and work, preserve unrelated decisions
and bind the proposal to the original revision. Never silently overwrite it.

Preserve a typed project draft, its scope, source identity, answers and open
decisions across handoffs and compacted conversations. Block ordinary prompt
saving, planning and execution of this draft. Only `rfinalize --spec` may
publish after review of the exact diff and explicit owner approval. Changed
inputs invalidate approval. Stop at a receipt. Create no product code,
implementation plans or full suite of deliverables during initialization.

## Adaptive interview

Inspect existing rules, artifacts, evidence and dependencies first. Propose
answers with sources and ask only questions that change decisions.

1. Identify scope and disciplines, allowing software, embedded, electronics,
   mechanical, multidisciplinary, research and other combinations.
2. Determine what has been demonstrated for each relevant technology and
   integrated system. Accept unknown readiness. Ask about laboratory,
   relevant and operational environments and success criteria.
3. Select the next milestone and ultimate target on NASA's TRL 1–9 scale.
4. Recommend deliverables by discipline and target. Confirm applicability,
   owners, timing, templates, verification methods and evidence.
5. Establish safety, regulatory and contractual obligations, required
   independence, approval authorities and handling of failures or deferrals.

## Readiness and deliverables

Use [NASA NPR 7123.1D Appendix E](https://nodis3.gsfc.nasa.gov/displayDir.cfm?Internal_ID=N_PR_7123_001D_&page_name=AppendixE)
for technology maturity. The following are editable RFlow recommendations.
NASA does not prescribe this document matrix. Safety and contractual
requirements apply at every level.

| TRL | Demonstration | Suggested software deliverables |
| --- | --- | --- |
| 1 | Observed principles | Research evidence, assumptions |
| 2 | Formulated concept | Concept and feasibility, preliminary requirements |
| 3 | Critical proof of concept | Experimental design, predictions and measured results |
| 4 | Laboratory validation | SRS, STPD, lab STR, preliminary design and traceability |
| 5 | Relevant environment validation | Baselined requirements, SDD, STPD, STR, RTM, risk register |
| 6 | Representative prototype | Integration evidence and applicable interface control documents |
| 7 | Operational prototype | Operational tests, deployment and qualification procedures |
| 8 | Completed and qualified system | Completed verification and validation, user, training and maintenance documentation |
| 9 | Successful actual operations | Operational performance, maintenance history and sustaining support |

Carry forward applicable obligations. Keep assessed and approved levels,
evidence references and gaps in a separate status record. Never average
subsystems, infer readiness from documents or a passing agent verdict, or
advance a level without demonstrated results and designated approval.

## Authority and integration

Pure RFlow uses a project definition in governed Markdown. Managed RFlow
maps the same decisions into the configured Spec Kit constitution through
its existing adapter and approval process. Keep a single authoritative
definition per project. Preserve existing managed documents and revisions.

Use the Software Requirements Specification (SRS) for behavior and the Software
Test Plan and Design (STPD) for verification intent, stable case IDs,
preconditions, stimuli, expected outcomes, tolerances and evidence. The
Software Design Description (SDD) owns design. Planning translates approved
cases into checks. Implementation cannot weaken expected outcomes.
Derive the Software Test Report (STR) from actual evidence and the
Requirements Traceability Matrix (RTM) from validated links. Distinguish
planned, executed, passed, failed, blocked, deferred and unexecuted cases.

Task definition, planning, direct and durable execution, verification and
status inspection consume applicable policy by impact. Report missing or stale
obligations, evidence and gaps without rewriting policy or certifying readiness.
Unrelated edits do not trigger blanket regeneration.

## Acceptance

Before approving, check the exact destination, diff, scope, target levels,
deliverables and authorities. If the source has changed, request a fresh
preview. After publication, compare the receipt with the [governing source](../reference/artifacts.md)
and inspect readiness again. A published target is a planning decision.
Evidence and separate approval establish actual readiness.

For changes to the framework itself, [test both library modes](../architecture/maintenance.md),
new and existing projects, review and amendment, handoffs, invalid levels,
source drift and readiness evidence.
