---
canonical_path: .agents/skills/_pflow_shared/complexity_rating.md
domain: pflow_complexity
load_tier: workflow_on_demand
---

# Task Complexity Rating

Complexity scoring recommends reasoning effort and may contribute evidence to
context-continuity risk when it increases the working set, exploration,
verification load, debugging duration, or consequence of losing context. It
never directly selects a route, determines implementation-unit count, or
proves batch independence.

Score each axis from 1 to 3:

- files/components involved;
- ambiguity;
- ordered planning depth;
- hidden edge cases;
- verification/debugging loops; and
- context dependency.

When evidence is ambiguous, score conservatively and lower confidence.

| Total (6–18) | Tier       |
| ------------ | ---------- |
| 6–9          | medium     |
| 10–13        | hard       |
| 14–18        | extra hard |

Confidence is `high`, `medium`, or `low` based on how much direct evidence
supports the axes.

Use the resolved planner model. Unless the planner effort is configured, use these recommendations:

| Complexity | Reasoning effort |
| ---------- | ---------------- |
| medium     | medium           |
| hard       | high             |
| extra hard | xhigh            |

Keep model and effort recommendation separate from route selection. Any
complexity tier may use direct execution when context-continuity risk is low,
and any tier may become an independent batch only when the separate
independence contract passes.
