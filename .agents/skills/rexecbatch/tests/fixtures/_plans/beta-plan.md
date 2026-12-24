# Beta Fixture Plan

## Context Profile

- context_profile: auto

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
      "criterion_id": "criterion-beta",
      "source": "Definition of Done",
      "condition": "The beta fixture remains a valid cohesive plan.",
      "verification_horizon": "regression",
      "check_ids": ["check-beta"],
      "failure_action": "Reject the fixture plan."
    }
  ],
  "checks": [
    {
      "check_id": "check-beta",
      "kind": "inspection",
      "procedure": "Validate the beta plan shape.",
      "expected_observation": "The plan validator reports success.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "none",
      "failure_action": "Reject the fixture plan."
    }
  ]
}
```

## Execution Steps

- [ ] **Step 1: Fixture step**
  - Objective: provide a second non-batch Markdown plan for dependency and conflict checks.

## Verification

- Working directory: repository root.
  - Exact command/check: `echo fixture`
  - Expected pass condition: command is not executed by batch shape validation.
  - Fallback/skip condition: not applicable.
