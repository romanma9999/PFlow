---
canonical_path: .agents/skills/_pflow_shared/flowspec_bootstrap_context_contract.md
domain: flowspec_bootstrap_context
load_tier: workflow_on_demand
---

# Spec Kit sources and FlowSpec context

## Ownership and discovery

Use the resolved pflow.yml. Respect features.specifications. Shared
specifications.provider is speckit. The root defaults to paths.specs (specs).
Select an explicit feature directory directly under that root. Use the
directory name as a stable feature ID. Never infer it from the current
branch or import every sibling. Check the selected directory against the
user's intent. Feature, chunk and stage IDs use letters, digits, hyphens and
underscores starting with a letter or digit.

The Spec Kit constitution defaults to .specify/memory/constitution.md.
An explicitly configured constitution is required. Report a missing default.
Read it and reconcile governing rules before import, planning or verification.
A contradictory instruction, unresolved constitution exception, unclear
acceptance condition, duplicate identity or ambiguous ownership blocks the
affected work. Explain conflicts with source locations. Outside authorized SpecExec task synchronization, never edit the source
or infer approval. Return specification questions to the Spec Kit owner.

- spec.md owns feature behavior. Index numbered FR, NFR and SC entries,
  numbered user stories and their numbered or bulleted Given scenarios.
  Use feature-scoped IDs. US1.S2 means scenario two under User Story 1.
  Check the index against the actual document, including edge cases and
  nonstandard headings. Stop if meaningful requirements are unrepresented.
- plan.md owns technical decisions. Read relevant research.md, quickstart.md,
  data-model.md and contracts/ on demand. Missing design is allowed for a
  simple spec-only feature. Escalate unresolved design decisions to Spec Kit.
- task_source auto reuses tasks.md if present. required blocks if absent.
  derive explicitly ignores tasks.md and derives work from the specification.
  Preserve IDs such as T001, dependencies and story references. A checked
  box is not evidence of acceptance. A [P] flag alone never proves independence.
- Living persistence keeps the feature specification authoritative. Retain
  history in Git and run evidence. When a story moves, compare meaning before
  reusing an ordinal or accepting a remapped requirement.

## Derived context

Read prompts/flowspecs/<feature>/index.yml first. It records file hashes,
item line references, chunk ownership, dependencies and spec_sha256. Expand
only the selected feature, affected contracts and relevant dependencies.
Use the normal context profile policy. Escalate for cross-domain risks.
Keep product-specific verification hooks in the plan's checks.

The default is one cohesive chunk named after the feature. When decomposition
is justified, the creation or update skill may supply chunks.yml beside the
index before deriving it. Use a mapping from globally unique chunk IDs to
covers (all owned IDs exactly once), optional depends_on (other chunk IDs,
including other features) and resources (exclusive names). Treat setup,
foundation, user stories and final checks as ordered unless evidence proves
otherwise. Do not infer relationships solely from proximity. Review proposed
mappings before writing. Preview proposed mappings in memory during dry runs.

Derived indexes and plans live under the configured prompts root. Never
duplicate requirement text into a second maintained specification. Protect
private runtime data and track reviewed stable inputs and plans. Never
publish local settings, credentials or raw internal context.
