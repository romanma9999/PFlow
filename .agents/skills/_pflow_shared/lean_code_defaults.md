---
canonical_path: .agents/skills/_pflow_shared/lean_code_defaults.md
domain: pflow_lean_code_defaults
load_tier: workflow_on_demand
---

# Lean Code Defaults

Apply these defaults to code tasks whose requested outcome creates or changes
executable source, scripts, or tests. Do not apply them to documentation-only
or task-definition-only work merely because it discusses code.

- Prefer the smallest direct implementation that satisfies observable behavior. Do not add speculative extensibility, abstraction, defensive machinery, or configuration.
- Trust values already produced and validated by canonical project boundaries. Validate only genuine user, external, security, filesystem, or destructive-operation trust boundaries.
- Reuse existing validators, safe-path helpers, and canonical operations. Preserve their native failures instead of duplicating checks or translating every error.
- Avoid repeated resolution, value round trips, and derived state that is immediately converted back. Consume authoritative values directly and perform each lookup or resolution once.
- Add helpers and temporary variables only when they remove duplication or materially clarify a non-obvious operation.
- Prefer clarity over brevity or minimizing line count. Keep explicit structure when a shorter form is harder to understand.
- Prefer established repository patterns and conventions when they remain consistent with the task and authoritative rules.
- Keep lean-code work inside the explicit target or requested outcome. Do not turn it into unrelated cleanup.
- Keep a complete, simple expression or function call on one line when readable. Use continuation syntax such as MATLAB `...` only when the unbroken line is genuinely difficult to scan or violates an enforced limit; do not wrap mechanically.
- Keep verification proportional to the implementation contract. Test supported behavior and meaningful boundary failures, not speculative corruption states already owned by upstream contracts.

These are defaults, not absolute rules. Explicit user requirements and
repository rules take precedence. Consumers apply only task-relevant guidance
and do not reproduce the complete checklist in prompts, plans, assignments, or
reports.

Necessary security, trust-boundary, destructive-operation, filesystem, and
external-input validation must not be removed in the name of simplicity.

This contract guides initial implementation, focused repairs, and explicitly
invoked `psimplify` conformance work; it never invokes `psimplify`. Within its
explicit scope, `psimplify` may implement a controlled behavior-changing lean
delta only when the delta is consistent with higher-precedence authority or the
user explicitly approves it together with any required contract updates.
Behavior outside that authorized delta remains unchanged.

Lean code is unrelated to pflow's `context_profile=lean` selector and must not
affect context selection. Its verification guidance does not replace the
existing owners of verification design, execution evidence, or semantic
acceptance.
