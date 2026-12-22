---
batch_id: valid-basic
title: Valid Independent Fixture Batch
created_at: "2026-07-26T12:00:00.000Z"
independence_assessment_path: .agents/skills/rexecbatch/tests/fixtures/valid-basic/independence-assessment.yml
batch_safe_max_concurrency: 2
children:
  - plan_id: alpha
    title: Alpha Fixture Plan
    plan_kind: single
    plan_path: .agents/skills/rexecbatch/tests/fixtures/valid-basic/plans/01-alpha/plan-alpha.md
    semantic_write_scopes: [src/alpha]
    artifact_outputs: [artifacts/alpha.json]
    mutable_resources: [resource-alpha]
    verification_scope: Alpha fixture check
  - plan_id: beta
    title: Beta Fixture Plan
    plan_kind: single
    plan_path: .agents/skills/rexecbatch/tests/fixtures/valid-basic/plans/02-beta/plan-beta.md
    semantic_write_scopes: [src/beta]
    artifact_outputs: [artifacts/beta.json]
    mutable_resources: [resource-beta]
    verification_scope: Beta fixture check
---

# Valid Independent Fixture Batch

Both cohesive children are proven independent by the referenced assessment.
