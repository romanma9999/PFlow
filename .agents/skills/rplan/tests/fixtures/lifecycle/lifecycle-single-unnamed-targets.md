# Execution Plan: Vague supported command cutover

## Context Profile

- context_profile: auto

## Task Prompt

Replace the legacy executor used by the supported CLI entrypoint and remove former behavior from supported routes.

## Criteria Ledger

```json
{
  "criteria": [
    {
      "criterion_id": "criterion-cutover",
      "source": "Task Prompt executor replacement",
      "condition": "The supported command cutover is complete.",
      "verification_horizon": "regression",
      "check_ids": ["check-cutover"],
      "failure_action": "Fail the candidate if the cutover is incomplete."
    }
  ],
  "checks": [
    {
      "check_id": "check-cutover",
      "kind": "inspection",
      "procedure": "Inspect supported command routing and former behavior.",
      "expected_observation": "The intended replacement is reachable and former behavior is absent.",
      "evidence_class": "direct",
      "stage": "candidate",
      "lifecycle": "none",
      "failure_action": "Record the unresolved route and block acceptance."
    }
  ]
}
```

## Lifecycle Proof Obligations

- Criterion/source: Task Prompt executor replacement criterion.
- Public entrypoint: `tool run`.
- Current terminal path or behavior: `tool run` dispatches to `legacy_executor`.
- Intended replacement path or behavior: `tool run` should dispatch to `new_executor`.
- Supported callers, aliases, fallbacks, compatibility routes, and configurations: `tool run`, aliases, and fallback configuration.
- Positive reachability check: Invoke the supported public entrypoint `tool run` and trace dispatch to an unspecified terminal.
- Negative removal check: Exercise supported callers, aliases, fallbacks, and configurations and confirm no unsupported route remains.
- Forbidden residual behavior: Any route retaining `legacy_executor` or equivalent former semantics.
- Evidence classification: Public-entrypoint runtime traces are direct evidence; isolated tests and searches are supporting evidence.

## Execution Steps

- [ ] Implement and verify the command cutover.
