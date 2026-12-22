# Execution Plan: Replace the supported command executor

## Context Profile

- context_profile: auto

## Task Prompt

Replace the legacy executor used by the supported CLI entrypoint and remove the former behavior.

## Criteria Ledger

```json
{
  "criteria": [
    {
      "criterion_id": "criterion-replacement",
      "source": "Task Prompt executor replacement",
      "condition": "The supported command uses the replacement behavior.",
      "verification_horizon": "regression",
      "check_ids": ["check-replacement"],
      "failure_action": "Fail the candidate if supported behavior is not replaced."
    }
  ],
  "checks": [
    {
      "check_id": "check-replacement",
      "kind": "command",
      "procedure": "Run the planned replacement verification.",
      "expected_observation": "The replacement behavior is observed.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "retained",
      "failure_action": "Record the mismatch and block acceptance."
    }
  ]
}
```

## Lifecycle Proof Obligations

- Criterion/source: Task Prompt executor replacement criterion.
- Public entrypoint: `tool run`.
- Current terminal path or behavior: `tool run` dispatches to `legacy_executor`.
- Intended replacement path or behavior: `tool run` should dispatch to `new_executor`.
- Supported callers, aliases, fallbacks, compatibility routes, and configurations: `tool run` and the default configuration.
- Positive reachability check: Directly unit test `new_executor` in isolation.
- Negative removal check: `rg legacy_executor` confirms the symbol is absent.
- Forbidden residual behavior: Legacy execution semantics.
- Evidence classification: The runtime observation is direct evidence and the unit test is supporting evidence.

## Execution Steps

- [ ] Add the replacement function and run its direct unit test.
