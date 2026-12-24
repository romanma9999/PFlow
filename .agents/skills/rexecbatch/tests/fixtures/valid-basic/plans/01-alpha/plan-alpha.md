# Alpha Fixture Plan

## Context Profile

- context_profile: auto

## Batch Child Metadata

```yaml
plan_kind: single
plan_id: alpha
semantic_write_scopes: [src/alpha]
artifact_outputs: [artifacts/alpha.json]
mutable_resources: [resource-alpha]
verification_scope: Alpha fixture check
```

## Scope Boundaries

- In scope: fixture-only readable child plan path.

## Definition of Done

- Child plan can be referenced by batch validator fixtures.

## Task Prompt

Validate this fixture child.

## Criteria Ledger

```json
{
  "criteria": [
    {
      "criterion_id": "criterion-alpha",
      "source": "Definition of Done",
      "condition": "The alpha child is a valid cohesive plan.",
      "verification_horizon": "regression",
      "check_ids": ["check-alpha"],
      "failure_action": "Reject the batch child."
    }
  ],
  "checks": [
    {
      "check_id": "check-alpha",
      "kind": "inspection",
      "procedure": "Validate the alpha child plan shape.",
      "expected_observation": "The plan validator reports success.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "none",
      "failure_action": "Reject the batch child."
    }
  ]
}
```

## Execution Steps

- [ ] **Step 1: Fixture step**
  - Objective: provide a cohesive non-batch plan for validator checks.

## Verification

- Working directory: repository root.
  - Exact command/check: `echo fixture`
  - Expected pass condition: command is not executed by batch shape validation.
  - Fallback/skip condition: not applicable.
