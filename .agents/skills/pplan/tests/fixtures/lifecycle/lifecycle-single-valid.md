# Execution Plan: Cut over the supported command

## Context Profile

- context_profile: auto

## Task Prompt

Replace the legacy executor reached by the supported CLI entrypoint, and ensure the CLI no longer reaches the former behavior through aliases or fallback configuration.

## Criteria Ledger

```json
{
  "criteria": [
    {
      "criterion_id": "criterion-new-route",
      "source": "Task Prompt replacement behavior",
      "condition": "The supported command reaches new_executor.",
      "verification_horizon": "regression",
      "check_ids": ["check-new-route"],
      "failure_action": "Fail the candidate and repair the supported route."
    },
    {
      "criterion_id": "criterion-old-route-absent",
      "source": "Task Prompt former-behavior removal",
      "condition": "No supported alias or fallback reaches legacy behavior.",
      "verification_horizon": "regression",
      "check_ids": ["check-old-route-absent"],
      "failure_action": "Fail the candidate while any supported legacy route remains."
    }
  ],
  "checks": [
    {
      "check_id": "check-new-route",
      "kind": "command",
      "procedure": "Invoke tool run and trace the terminal dispatch.",
      "expected_observation": "The supported entrypoint reaches new_executor.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "retained",
      "failure_action": "Record the observed terminal and block acceptance."
    },
    {
      "check_id": "check-old-route-absent",
      "kind": "inspection",
      "procedure": "Exercise supported aliases, fallbacks, and configurations.",
      "expected_observation": "No supported route reaches legacy execution semantics.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "none",
      "failure_action": "Record the residual route and block acceptance."
    }
  ]
}
```

## Lifecycle Proof Obligations

- Criterion/source: Task Prompt supported CLI cutover criterion.
- Public entrypoint: `tool run`.
- Current terminal path or behavior: `tool run` dispatches to `legacy_executor`.
- Intended replacement path or behavior: `tool run` dispatches to `new_executor`.
- Supported callers, aliases, fallbacks, compatibility routes, and configurations: `tool run`, `tool execute`, default dispatch, and compatibility-mode fallback.
- Positive reachability check: Invoke the supported public entrypoint `tool run`, trace dispatch, and observe arrival at `new_executor`.
- Negative removal check: Exercise supported entrypoints, aliases, fallback routes, and configurations and confirm legacy or equivalent former behavior is unreachable.
- Forbidden residual behavior: Any supported route that retains legacy semantics, including an equivalent implementation under a different symbol.
- Evidence classification: Public-entrypoint runtime traces are direct evidence; isolated executor tests and symbol scans are supporting evidence.

## Execution Steps

- [ ] Trace the existing public lifecycle, implement the cutover, and run both proof checks.
