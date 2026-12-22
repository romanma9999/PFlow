# Independent architecture review of RFlow and Spec Kit

Conduct the review now and recommend the best integration for my project. I want an engineering decision grounded in the current implementations. Before evaluating alternatives, read this entire prompt and the [design notes](rflow_speckit_design_thoughts.md) at the same PFlow revision. Use the notes as evidence and hypotheses to challenge. The requirements in this prompt take precedence. Do not run the example feature requests in the notes. Produce the review only. Leave product code, specifications, configuration and remote repositories unchanged.

## My non-negotiable requirements

**Support both modes across projects. Each repository uses exactly one mode at a time, either pure RFlow or RFlow + Spec Kit. A supported migration from pure RFlow to RFlow + Spec Kit is mandatory.** Reject designs that require mixed operation, per-feature mode selection or manual reconstruction of the specification library.

- **Pure RFlow** must work without installing, initializing, loading or calling Spec Kit. It must support projects with no specs and projects that already have a growing directory of ordinary Markdown specifications. Preserve existing RFlow workflows and the ability to identify which existing documents a change affects. A folder named `specs/` alone must never opt a project into Spec Kit.
- **RFlow + Spec Kit** should let me use the same RFlow prompts while Spec Kit helps organize and evolve the specification library. I want to configure it once and work through RFlow. Keep consequential changes and unresolved decisions visible. Avoid a second clarification interview, parallel sources of truth or a second implementation workflow.

Treat the mode as a shared repository decision. Explain how all contributors and automation resolve the same setting, including existing repositories with no explicit setting. Conflicting local settings, detected folders or missing dependencies must never switch modes silently. Identify what is supported today.

## Required thin abstraction layer

**RFlow must depend on a small, framework-neutral interface.** Spec Kit is the first implementation behind that interface. A future repository-wide replacement must preserve RFlow commands, task definition, planning, execution and verification. Pure RFlow must remain independent of external frameworks. Keep one active mode and at most one active provider per repository.

- Identify where framework assumptions leak into current code, skills, settings, artifacts and tests. Propose the smallest interface justified by actual workflows. Show example inputs, results and failure handling. Keep framework-specific filenames, templates, command syntax and ID conventions inside the provider.
- Keep policy and orchestration in RFlow. Justify every operation crossing the boundary. Avoid a general plugin platform, duplicate specification store or a second execution engine.
- Demonstrate replaceability on paper with a second provider that uses a different document structure and lacks one capability. Trace the same request through both designs. Identify exactly which files would change, how unsupported operations surface and how to test that core workflows remain unchanged. A second production implementation is outside this review.
- Distinguish replacing the integration code from converting existing documents. Describe a controlled repository-wide transition that preserves traceability and reports information loss before switching providers.

## Required migration design

Provide a concrete migration runbook for an established pure RFlow repository with an existing Markdown library. Also cover a repository with no specifications. The required direction is **pure RFlow → RFlow + Spec Kit**. Routine mode switching and reverse migration to pure RFlow are outside the requirement. Future framework replacement occurs within managed mode. Include recovery from an unsuccessful migration.

1. Inventory existing sources, IDs, cross-references, active work and historical evidence. Show a dry run and a sample mapping from existing documents to Spec Kit artifacts. Flag ambiguous ownership, conflicts and omissions for review.
2. Explain how to prepare and validate converted documents while pure RFlow remains authoritative. Show how to handle edits made during preparation. No live feature or component may move ahead of the repository.
3. Specify the single repository-wide cutover, including configuration, authority, history preservation and post-migration checks. Explain how to handle incomplete conversions, interrupted execution and repeat attempts without lost work or duplicate requirements.
4. Demonstrate acceptance with a successful migration, a failed migration and retry, and an already migrated repository where Spec Kit is temporarily unavailable. Document the observable result, recovery boundary and safeguards in each case.

## My workflow

In a real project, RFlow used to look through my existing `specs/` directory and tell me what had to change before implementation. Preserve that experience for **every new feature and change request**. The collection can include older, unindexed documents and conflicting rules. A new request may already be specified, extend an existing feature, require a new feature, or expose a defect.

The nominal task definition flow (TDF) is `rcreate → rclarify* → rrefine → rfinalize`. Multiple clarification rounds are normal. The nominal development flow (NDF) is `TDF → rplan --exec`. I also use shorter flows, planning without execution, and previews. Keep their established meanings. Evaluate the idea of using RFlow to explore a feature, Spec Kit to manage agreed behavior and design, then RFlow to implement and verify it. Decide where that sequence adds value and where to skip work.

## Investigate the sources

1. Inspect [romanma9999/PFlow](https://github.com/romanma9999/PFlow) and [github/spec-kit](https://github.com/github/spec-kit) at their current default branches. Record the source revisions separately from the revision of these review instructions. If the instructions are on a review branch, evaluate the implementation on the current default branch. Check supported upstream releases and integration mechanisms where they affect feasibility. Use connected GitHub access or an available checkout. If something is inaccessible, report the specific gap and distinguish verified findings from provisional ones.
2. Trace actual skills, contracts, settings, setup and detection logic, scripts, test fixtures and documentation. Separate what code enforces, what agents are instructed to do, and what is only proposed. Check whether suggested commands exist and whether upstream authoring supports editing an existing feature in place. Identify what would require custom work.
3. Reproduce the important claims from the design notes where feasible in isolated fixtures. Run focused existing tests. Report exact checks, outcomes and limitations. Cite repository paths and pinned source links for consequential findings. Do not infer end-to-end acceptance from structural validation.

## Compare designs fairly

Include at least the following alternatives and add a better one if warranted.

- Keep pure RFlow and the current optional file-based Spec Kit import as the control.
- Reuse Spec Kit formats, templates and conventions with RFlow managing the documents.
- Have RFlow invoke supported Spec Kit operations through an optional integration.
- Within RFlow + Spec Kit, delegate selected authoring operations and keep discovery, impact assessment and execution in RFlow.

Screen every design for single-mode operation per repository, a viable forward migration and a thin abstraction layer first. Then compare correctness, library discovery, maintenance burden, UX, dependency isolation, migration effort and failure recovery, upstream compatibility, portability, context and latency cost, and independent verification. Distinguish full Spec Kit use from format compatibility. Explain the strongest argument against your preferred design and what evidence would change your recommendation.

## Test the recommendation against real work

Compare two separate repositories, one in each mode, using the same requests. For each case give the prompts I type, documents read or changed, decisions surfaced, checks required and failure behavior.

| Case | What to demonstrate |
| --- | --- |
| Small project and routine fix | Zero Spec Kit dependency in standalone use. Avoid unnecessary authoring or planning overhead. |
| New feature in a legacy library | Discover a relevant rule in an unindexed document. Explain how to distinguish a duplicate, amendment, genuinely new feature and conflicting policies. |
| Password reset across identity, API gateway, web and mobile | Require other sessions to lose access within 60 seconds. Compare fixing a violation with changing the target to 15 seconds. Trace one rule through affected components, checks and integrated acceptance. |
| Shared contract changes after planning | Show how an unchanged consumer is found and reviewed, including transitive dependencies, older clients and rollback. |
| Interrupted work or changed documents | Compare a checkbox edit, a substantive requirement change and a stale execution stage. Preserve historical evidence. |
| Migrate an established repository | Walk through the required migration runbook. Verify that exactly one mode governs each revision and that a provider outage cannot reactivate pure RFlow. |

## Required equipment documentation use case

Read the [coffee machine review guide](use-cases/coffee-machine/README.md) and [complete evaluator source](use-cases/coffee-machine/Coffee_Machine_Benchmark_Requirements.md) at the same PFlow revision as these instructions. Evaluate whether both modes can create and maintain the multidisciplinary equipment documents required by §6. Include the document map, IF-04 and V-09 excerpts, staged change records and migration checks described in the guide. Use the original requirements as authoritative. Identify gaps in native support and the smallest changes needed to close them.

This is an architecture walkthrough. Do not run a scored benchmark, disclose future change packets to participants or claim implementation or physical verification.

## Deliver a decision I can act on

Save a Markdown report named `rflow_speckit_integration_review.md` and give me a concise recommendation in chat. Include the following.

1. A verdict, the most consequential findings and a pass/fail matrix covering each mode, repository-wide exclusivity, forward migration and framework replaceability. Identify which prior proposals to keep, modify or drop.
2. Current and proposed workflow diagrams. Show where each RFlow prompt stops and where specification edits, planning and execution are authorized. Identify the owner and authoritative artifact for every decision.
3. A concrete design for project configuration, library discovery at scale, cross-feature impact, change propagation, acceptance and recovery. Show the smallest viable example for each mode. Clearly label any invented commands or settings.
4. A phased implementation plan with affected PFlow files, rough effort, compatibility risks, tests, acceptance criteria and rollback. Prioritize the smallest reversible experiment that could disprove the recommendation. Include a regression test for pure RFlow with Spec Kit entirely absent.
5. The migration runbook with before-and-after examples, validation criteria and recovery tests.
6. The minimal abstraction contract, a Spec Kit mapping, a contrasting provider example and a test that would expose unwanted coupling.
7. An equipment documentation walkthrough for both modes, including a capability verdict and any gaps that would prevent faithful use of the coffee machine benchmark.
8. Outstanding decisions that genuinely need my input. Give a recommended default and its trade-offs for each.

End the review with one recommended architecture and first experiment. Do not begin implementation.
