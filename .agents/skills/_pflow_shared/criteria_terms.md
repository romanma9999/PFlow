---
canonical_path: .agents/skills/_pflow_shared/criteria_terms.md
domain: pflow_criteria
load_tier: workflow_on_demand
---

# Criteria and Traceability Terms

- `objective`: the outcome to achieve.
- `acceptance criterion`: a countable condition that must hold.
- `verification`: a direct check and pass condition.
- `expected evidence`: the observation or artifact needed to support a
  criterion.
- `handoff`: explicit inputs, outputs, interfaces, and prerequisites for the
  next owner.
- `blocker`: a condition preventing safe progress or verdict.
- `criteria traceability`: finalized task-definition criterion ID -> cohesive
  plan ledger -> exact candidate evidence -> verifier result -> orchestrator
  acceptance.

For executable finalized prompts, `pfinalize` assigns or preserves the stable
criterion IDs and their semantic conditions. `pplan` copies those IDs and
conditions unchanged into the plan ledger and adds only plan-owned check IDs,
verification horizons, procedures, stages, lifecycles, and failure actions.
Discovery of a missing or conflicting acceptance condition returns to the
task-definition workflow; it is not repaired by planning or execution.

Plans keep criteria concise, independently countable, and linked to concrete
checks. Independent batch children each have meaningful local criteria, while
the batch task retains global criteria for the integrated audit.

## Canonical plan criteria ledger

Every cohesive plan contains exactly one `## Criteria Ledger` section with one
fenced JSON object that validates against
`schemas/criteria_ledger.schema.json`. The ledger is the sole machine authority
for plan criterion and required-check IDs.

Each criterion records:

- the stable finalized-task `criterion_id`;
- authoritative `source`;
- countable `condition`;
- `verification_horizon` as `regression` or `task_only`;
- one or more `check_ids`; and
- explicit `failure_action`.

Each check records:

- stable `check_id`;
- `kind` as `command` or `inspection`;
- exact `procedure`;
- `expected_observation`;
- `evidence_class` as `direct` or `supporting`; and
- `stage` as `fast`, `candidate`, or `ci`;
- `lifecycle` as `retained`, `run_scoped`, or `none`; and
- explicit `failure_action`.

IDs are unique. Every referenced check exists, every check belongs to at least
one criterion, and every criterion has at least one direct check. Supporting
checks may supplement but never replace direct evidence.
One direct check may support multiple criteria when each expected outcome stays
separately identifiable. A regression criterion requires direct evidence that
survives run-scoped cleanup. Task-only criteria may rely on run-scoped checks.
Inspections that create no verification asset use lifecycle `none`; CI checks
must name a retained execution/reporting gate.

Canonical shape:

```json
{
  "criteria": [
    {
      "criterion_id": "criterion-example",
      "source": "Definition of Done item 1",
      "condition": "The requested behavior is observable.",
      "verification_horizon": "regression",
      "check_ids": [
        "check-example"
      ],
      "failure_action": "Fail the candidate and repair before another audit."
    }
  ],
  "checks": [
    {
      "check_id": "check-example",
      "kind": "command",
      "procedure": "Run the task-specific validation command.",
      "expected_observation": "The command exits successfully and reports the expected behavior.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "retained",
      "failure_action": "Record the failure and block acceptance."
    }
  ]
}
```

During plan creation, `pplan` makes one validation invocation with
`pplan/scripts/validate_plan_shape.py <plan> --check-lifecycle-proof --emit-assignment-projection`
to validate the saved plan and derive `acceptance_criteria`, `required_checks`,
`run_scoped_check_ids`, and the canonical ledger digest. `pexecplan` does not
invoke that validator; it copies the role-relevant projections and stable IDs
from the already validated saved ledger into assignments without reconstructing
them from prose.

`run.json`, worker results, judge results, and compact batch child summaries
carry the ledger's stable IDs and evidence refs. Optional Markdown details and
logs are supporting observations. If sources conflict, prefer direct candidate
evidence and the conservative interpretation.

Use:

- `GOAL_STATUS=PASS`, `FAIL`, `BLOCKED`, or `IN_PROGRESS` for non-authoritative
  workflow summaries;
- `GOAL_CRITERIA_MET=<met>/<total>` only when backed by direct evidence.

These markers never replace structured accepted-execution evidence.
