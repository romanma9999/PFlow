---
canonical_path: .agents/skills/_pflow_shared/testing_design_principles.md
domain: pflow_testing_metadesign
load_tier: workflow_on_demand
---

# Testing Metadesign Principles

## Purpose

This document is a durable compass for designing and evolving testing,
verification, evaluation, and agent-execution systems. It intentionally does
not prescribe a particular pflow architecture, role model, schema, test
framework, or repository layout. Those are replaceable implementations.

The governing objective is to maximize justified confidence that a change is
correct while minimizing total cost: feedback wall time, compute, agent
context, human attention, flakiness, and future maintenance. Tests and graders
are means of obtaining evidence, not ends in themselves.

Future pflow designs SHOULD be judged against these principles. A deliberate
departure is allowed when repository evidence supports it, but the change
SHOULD name the tradeoff, measure the result, and avoid presenting a local
implementation choice as a universal rule.

## 1. Verify outcomes, not implementation paths

- Acceptance evidence SHOULD establish externally meaningful behavior,
  invariants, contracts, or artifacts.
- Verification SHOULD avoid requiring a particular internal algorithm, file
  decomposition, call sequence, or test structure unless that constraint is
  itself part of the requirement.
- A criterion needs direct evidence, but it does not necessarily need a unique
  test. One coherent check may cover several criteria when the evidence makes
  each outcome separately observable.
- Structural checks are appropriate when structure is the contract, such as a
  schema, dependency boundary, security invariant, or workflow state machine.
- Model-based or subjective grading SHOULD be reserved for qualities that
  deterministic checks cannot assess reliably.

This keeps implementations evolvable and prevents a test suite from encoding
accidental details as product requirements.

## 2. Optimize confidence per unit cost

Verification design is an economic decision. The relevant cost includes more
than test runtime:

- time to receive a useful failure;
- cost of reproducing and diagnosing failures;
- agent tokens and tool calls;
- CI and infrastructure consumption;
- flake-induced reruns and false alarms;
- maintenance burden when behavior or architecture changes; and
- opportunity cost from checks that obscure stronger signals.

Prefer the least expensive evidence that can decisively falsify the relevant
risk. Add slower or broader evidence only when it covers a distinct failure
mode or materially increases confidence.

## 3. Make verification proportional to risk

The amount and breadth of evidence SHOULD follow the possible impact and the
uncertainty of the change, not a fixed ritual.

Risk grows with factors such as public API impact, data loss potential,
security boundaries, concurrency, cross-component behavior, migration scope,
novelty, weak observability, and costly rollback. Higher risk justifies broader
integration checks, end-to-end smoke tests, fault injection, platform coverage,
or repeated agent evaluations. A narrow and reversible change may need only a
targeted deterministic check plus review.

The design SHOULD make escalation conditions explicit. It SHOULD NOT require
the most expensive suite after every edit merely because that suite exists.

## 4. Build staged, short feedback loops

Order checks so that cheap, high-signal failures appear early and expensive
confidence is purchased later:

1. During implementation, run focused checks for the behavior being changed.
2. On a stable candidate, run affected integration checks and critical smoke
   coverage.
3. Use CI, scheduled evaluation, or release gates for expensive full-suite,
   cross-platform, load, or repeated nondeterministic checks unless risk makes
   them necessary earlier.

This is a confidence funnel, not a mandatory three-stage architecture. A
repository may collapse or rename stages when the cost model supports it.

Failure-first ordering SHOULD consider historical failure frequency, runtime,
and diagnostic value. Independent checks may run concurrently when isolation
and resource contention are understood.

## 5. Design verification once; do not reconstruct intent repeatedly

The owner that translates requirements into executable work SHOULD also make
the verification strategy explicit and validate that it can prove completion.
Downstream executors SHOULD consume that verified contract instead of
re-deriving criteria, inventing parallel policy, or adding duplicate planning
gates.

This principle does not require blind trust in results. It separates two
concerns:

- trust the authoritative definition of what must be demonstrated; and
- independently assess whether the candidate and its evidence actually
  demonstrate it.

Repeated parsing or validation is justified only at a trust boundary, after
mutation, or when it checks a different invariant. Check-on-check duplication
without a distinct failure model adds latency and maintenance without adding
confidence.

## 6. Separate evidence production from acceptance authority

An implementer may run checks and produce evidence, but should not be the sole
authority that its own work is acceptable. Independent acceptance remains
valuable for semantic review, requirement coverage, hidden interactions, and
evidence sufficiency.

Independence does not require wasteful duplication. Deterministic evidence can
be captured mechanically and reused when its provenance is trustworthy. An
independent reviewer SHOULD rerun a check only when its evidence is missing,
stale, nondeterministic, corrupted, environment-sensitive, insufficient, or
materially disputed.

The reviewer still assesses meaning: whether the right things were checked,
whether observations satisfy the requirement, and whether important risks
were omitted.

## 7. Bind evidence to the thing that was tested

Reusable evidence SHOULD identify enough immutable state to answer, “What
exactly produced this observation?” Depending on the system, that normally
includes:

- candidate or source-tree identity;
- check definition or command digest;
- relevant environment and dependency identity;
- start time, end time, duration, and exit status;
- output, log, and produced-artifact digests; and
- explicit nondeterministic or external dependencies.

Evidence SHOULD be completely written before it is referenced. A changed
candidate, command, environment, or required artifact invalidates reuse unless
the verifier can prove the difference irrelevant. Human summaries are useful
for navigation but do not replace the underlying evidence.

## 8. Treat test level, execution stage, and lifecycle as independent axes

“Unit,” “integration,” and “end-to-end” describe scope. “Early,” “candidate,”
and “CI” describe when evidence is collected. “Retained” and “temporary”
describe lifecycle. These axes must not be conflated.

A unit test may protect durable public behavior and deserve permanent
retention. An integration test may be a one-time migration probe. A temporary
test can directly prove the current task. A retained lint or schema check may
be cheaper and more durable than a new behavioral test.

Machine-readable metadata SHOULD contain only distinctions that drive a real
workflow decision. Explanatory choices such as whether an existing test was
extended or a new one was added are usually better kept in plan prose unless
automation genuinely needs them.

## 9. Retain tests by marginal future value

A test SHOULD remain in the durable suite when it provides distinct,
repeatable protection for behavior likely to matter after the current change,
at an acceptable runtime and maintenance cost.

Retention is favored when a test:

- protects a public contract, important invariant, regression, boundary, or
  previously observed failure;
- covers behavior not cheaply protected elsewhere;
- is deterministic and gives actionable diagnostics; or
- is cheaper to maintain than the likely cost of rediscovering the defect.

Temporary verification is favored when a test:

- probes a private implementation detail already protected by durable
  behavior-level coverage;
- is diagnostic, exploratory, migration-specific, or useful only during the
  current change;
- duplicates stronger retained coverage; or
- is disproportionately slow, flaky, or costly to maintain.

A temporary test that reveals a real defect or exposes previously unprotected
durable behavior SHOULD trigger a retention decision. If it is removed, the
reason and the remaining durable protection SHOULD be clear. Temporary tests
must be executed against the final candidate or otherwise have a provable
binding to it; running them against an obsolete intermediate state is not
completion evidence.

## 10. Prefer coherent reuse over test-count growth

When existing tests already own the relevant behavior, extend them if doing so
preserves clarity, isolation, diagnostics, and runtime. Shared fixtures and
helpers SHOULD be reused when they express the same setup contract.

Create a separate test when the new behavior has a different owner, failure
mode, setup, lifecycle, or diagnostic need. Avoid both extremes: one giant
integration test that hides failures and a proliferation of nearly identical
tests that magnifies maintenance.

The useful unit of design is distinct evidence, not number of test files or
assertions.

## 11. Keep the test portfolio complementary

Different forms of verification should cover different risks:

- small deterministic checks localize logic and boundary failures;
- integration checks establish contracts between real components;
- end-to-end smoke checks prove that critical user-visible flows connect;
- static, schema, and structural checks cheaply enforce machine-verifiable
  invariants;
- review identifies semantic omissions and maintainability risks; and
- agent evaluations measure the behavior of the whole execution system under
  realistic tasks.

Do not duplicate the same assertion at every layer by default. Put durable
coverage at the lowest-cost stable layer that can faithfully observe the
contract, then add higher-level checks for integration risks the lower layer
cannot see.

## 12. Make nondeterminism explicit

Agent behavior, model grading, timing, networks, and some integration systems
are nondeterministic. A single successful trial can be a smoke signal but is
weak evidence of reliability or performance.

- Prefer deterministic graders for facts they can assess.
- Isolate test environments and control fixtures, clocks, randomness, and
  external dependencies where practical.
- Track infrastructure failures and product failures separately.
- Use repeated trials for capability and performance claims.
- Report distributions, pass rates, repair rates, and uncertainty rather than
  relying only on a mean or one favorable run.
- Preserve failed cases as candidates for regression evaluation when they
  represent important behavior.

## 13. Keep the harness simpler than the problem it solves

Every planner, evaluator, retry loop, state transition, schema field, and
artifact creates runtime and maintenance cost. Add scaffolding only for an
observed failure mode or a measured improvement.

Prefer repository-local, inspectable, deterministic mechanisms. Encode stable
invariants with schemas, linters, and focused contract tests. Avoid turning
heuristics, current role boundaries, or transient workflow details into
permanent hard gates.

When changing the harness, use the smallest intervention that can test the
hypothesis. Where practical, vary one material component at a time and compare
against a pinned baseline. Remove machinery whose value is not demonstrated.

## 14. Evaluate the verification system itself

The testing system needs layered evidence too:

- deterministic contract tests for schemas, validators, state transitions,
  candidate binding, cleanup, and failure handling;
- integration scenarios for full handoffs, repair loops, evidence reuse,
  stale-evidence rejection, and fault injection; and
- realistic agent evaluations for end-to-end correctness, efficiency, and
  resilience.

Agent evaluations SHOULD include success criteria that reward outcomes rather
than prescribed implementation paths. They SHOULD use multiple trials before
supporting reliability or wall-time claims. Evaluation cases should include
both known regressions and capability-expanding tasks.

Useful system metrics include pass rate, end-to-end wall time, time by phase,
number of repair cycles, duplicate check executions, evidence reuse rate,
reviewer rerun rate, tool calls, context consumption, infrastructure errors,
and flaky outcomes. Metrics are diagnostic signals, not goals to game.

## 15. Drift-prevention questions

Any material change to pflow testing, planning, execution evidence, judging,
cleanup, or benchmarking SHOULD answer these questions before acceptance:

1. Which observable risk does this change address?
2. What is the cheapest decisive evidence for that risk?
3. Does the change duplicate an existing decision or check? If so, what new
   trust boundary or failure mode justifies it?
4. Does it test outcomes or accidentally prescribe an implementation path?
5. What are the wall-time, compute, context, flake, and maintenance costs?
6. Which evidence can be safely reused, and how is it bound to the candidate?
7. Which tests should be retained, promoted, demoted, or removed, and why?
8. How are temporary artifacts kept available long enough for audit and then
   cleaned without changing the accepted candidate?
9. How will correctness and efficiency be compared with the prior design?
10. What result would justify reverting or simplifying the new mechanism?

The implementation is aligned when these answers show increased or preserved
confidence at lower total cost, or a justified increase in cost for a material
reduction in risk.

## Official learning sources

These principles synthesize the following official guidance without making
any one vendor's current harness an architectural requirement:

- OpenAI, [Best practices for coding with Codex](https://learn.chatgpt.com/guides/best-practices.md)
- OpenAI, [Codex Exec Plans](https://developers.openai.com/cookbook/articles/codex_exec_plans)
- OpenAI, [Harness engineering](https://openai.com/index/harness-engineering/)
- OpenAI, [Separating signal from noise in coding evaluations](https://openai.com/index/separating-signal-from-noise-coding-evaluations/)
- Anthropic, [Claude Code best practices](https://code.claude.com/docs/en/best-practices)
- Anthropic, [Claude Code tutorials](https://code.claude.com/docs/en/tutorials)
- Anthropic, [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- Anthropic, [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps)
- Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
