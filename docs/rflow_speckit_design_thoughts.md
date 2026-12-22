# RFlow and Spec Kit design notes

**Status** — Proposal for discussion, based on PFlow `9a14011`. This note does not change the skills or configuration.

**Recommendation** — Keep RFlow's directory-wide discovery for every feature request. Use Spec Kit to organize and maintain the documents that describe the product. RFlow's Task Definition Flow (TDF) should consult those documents before deciding whether a request needs a new specification, an amendment, or an implementation fix.

## One mode per repository

**Pure RFlow** works with or without Markdown specifications and has no Spec Kit dependency. **RFlow + Spec Kit** uses Spec Kit across the repository through the same RFlow prompts. Each repository uses exactly one mode at a time. All features, components, developers and automation follow the same selection. The presence of a specs directory does not select a mode.

### Thin abstraction layer for specification frameworks

RFlow owns a small interface for working with specifications. Spec Kit supplies the first managed implementation. An adapter translates between that interface and Spec Kit. Pure RFlow continues to work with ordinary documents and no external provider. A managed repository selects one provider for the whole project.

```text
RFlow commands, TDF, planning, execution and verification
                         │
             Thin abstraction layer
                         │
           One selected implementation
```

Keep the interface small. Start by testing whether these operations are enough.

| Operation | What RFlow needs | What the provider handles |
| --- | --- | --- |
| Discover and read | Stable references, revisions, source locations, obligations and links | Layout, parsing and mapping native identifiers |
| Preview a change | Reviewable changes against an identified revision, conflicts and unsupported operations | Native templates, authoring conventions and validation |
| Apply an authorized change | Changed references, validation results or an explicit failure if the source changed | Native writes and consistency checks |

RFlow decides scope, authorization, dependencies, scheduling and acceptance. The provider handles representation. Keep the documents authoritative and derive only the data needed for each operation. Preview must leave authoritative sources untouched.

**Replacement test.** Compare Spec Kit's feature folders with a hypothetical provider that keeps several features in one document. A password-reset change should use the same TDF prompts, review and acceptance rules in both cases. Only the provider, its registration, configuration, conversion tools and provider tests should need to change. If a provider can read but cannot author, report the missing operation before writing. Do not silently route through another framework.

Replacing a framework in a live repository also requires a reviewed conversion. Map source revisions, IDs and links, flag anything that cannot be represented, and validate before switching the repository as a whole. Retain earlier evidence against its original sources. This is a future design constraint. The first delivery targets Spec Kit alone in managed mode.

### Required migration from pure RFlow to RFlow + Spec Kit

1. **Preview.** Record the starting revision and inventory documents, links, active plans and evidence. If there are no existing specs, preview initialization alone. Otherwise propose a mapping from old sections to target documents and IDs. Resolve conflicts before switching.
2. **Prepare.** Build the proposed Spec Kit library in an isolated workspace. Pure RFlow remains authoritative during preparation. Batches can simplify conversion, but no feature adopts a different operating mode.
3. **Validate.** Account for each source obligation, preserve links and history, review unchanged behavior and detect intervening edits. Identify any active work that must finish or be replanned. Keep historical evidence intact.
4. **Switch once.** Publish the validated documents and shared mode selection together in a reviewed repository revision. Verify discovery, planning and evidence links from a fresh checkout. Repeating the migration should detect that the repository is already managed.
5. **Recover safely.** On failure, preserve work and restore the last consistent state before retrying. After a successful migration, missing Spec Kit capabilities should be reported without falling back to pure RFlow. Routine reverse migration is outside the requested scope.

## Start with the existing specification library

In the earlier workflow, RFlow looked through all documents in the project's specification directory when a new feature was proposed. Preserve that behavior as the library grows. A new request can describe behavior already covered under another name, change a shared rule, or conflict with a contract maintained by another team.

**What exists today.** PFlow can consult a declared `Spec index: <repo-relative-path>` during TDF. Its Spec Kit importer works on explicitly selected feature folders. The generated FlowSpec index tracks an individual feature for execution. None of these steps automatically organizes a directory of mixed documents or guarantees that every feature request searches it. The library workflow below is proposed.

### Bring order to the directory without losing history

1. **Inventory before moving anything.** Read the existing directory recursively, including nested documents and files outside the Spec Kit template. Record path, purpose, owner if known, status, relevant capabilities and linked interfaces. Flag unreadable documents, duplicates, incompatible rules and uncertain authority. Preserve the originals while those questions are open.
2. **Decide where each rule belongs.** Put project-wide principles in the constitution, observable feature behavior in `spec.md`, technical decisions in `plan.md` and interface definitions in the owning `contracts/` directory. Keep reference material and historical decisions linked. One old document can cover several features, and several documents can describe one feature.
3. **Prepare a repository-wide conversion.** Map old sections to new requirements and scenarios, review omissions and contradictions, and preserve source history in Git. At cutover, link superseded sections to their replacements and keep retained reference documents discoverable under the same repository mode.
4. **Keep a small catalog current.** Declare the catalog in the project's agent guidance. Generate file paths, headings, IDs and revision information where possible. Review ownership, status, aliases and dependencies. Check for added, removed or changed documents and broken links whenever the library changes. Keep requirement text in its owning document.

Example layout in the migration preview. The catalog and legacy folder are project conventions. Spec Kit supplies the feature document structure. The directory names are illustrative.

```text
.specify/memory/constitution.md
specs/
  INDEX.md
  001-sessions/
    spec.md
    plan.md
    contracts/session-api.md
  002-password-reset/
    spec.md
    plan.md
  legacy/
    mobile-offline-behavior.md
```

A catalog row for `001-sessions` could list “sign out”, “token revocation” and “device access” as search terms, name the identity team as owner and link the mobile and web consumers. An agent guidance entry of `Spec index: specs/INDEX.md` makes that map discoverable to existing RFlow skills. Configure the actual project directory if it differs.

### How every new feature enters TDF

| Step | Use of the existing library |
| --- | --- |
| `rcreate` | Check the catalog against the directory. Search across all current documents, including unindexed files, for related behavior, alternate names, affected components and interfaces. Read the governing sections and cite their paths and IDs. Summarize what already exists and what would change. |
| `rclarify*` | Ask about missing decisions and conflicts. Recheck the affected documents when an answer expands scope. Avoid asking for facts already settled by the specifications. |
| `rrefine` | Look for duplicate features, conflicting requirements, overlooked consumers and missing acceptance scenarios. Flag any limitation in the search. |
| `rfinalize` | Hand Spec Kit the proposed change, source references, unchanged constraints, affected documents, acceptance examples and decisions that still require owner review. |
| Spec Kit authoring | Revise the owning documents or create a new feature for a distinct outcome. Review the diff, refresh the catalog and recheck links before RFlow imports the selected features. |

For a small project, reading every document can be practical. At larger scale, search the full collection and read the relevant sources in depth. If the catalog is absent or stale, scan the directory directly. Report missing or inaccessible material. An incomplete search cannot establish that no prior rule exists.

### Example decision before creating a feature

A user requests “Sign out every other device after a password reset.” RFlow finds a session-revocation contract, a password reset specification and an older document on offline access. Compare the request against all three.

| Finding | Recommended action |
| --- | --- |
| The reset specification already requires it, but the mobile client retains access. | Open a defect against the existing requirement and add a regression case. |
| Session revocation exists, but reset is missing as a trigger. | Amend the reset scenario and link the existing session contract. Review affected clients. |
| The user also wants an independently usable device-management screen. | Create a feature for that outcome and reference the shared revocation contract. |
| An older policy promises continued device access after reset. | Cite both sources and resolve the policy conflict with the owner before finalizing. |

The first output the user should see is a short explanation of what RFlow found, which documents would change and why. Creating a feature directory is a consequence of that decision.

## 1. Integration improvements

These nine changes preserve the existing worker, judge, recovery and parallel execution safeguards. The priorities reflect the likely cost of discovering a mistake late. Effort estimates are qualitative.

| Priority | Change | How to know it works | Effort |
| --- | --- | --- | --- |
| P0 | Review specification readiness before planning. Check source coverage, unresolved decisions, edge cases, checklists, contract consistency, testability and constitution compliance. | A login plan citing all the right IDs but testing only telemetry is flagged before execution. | Medium |
| P0 | Separate task progress from changes to behavior. Retain raw hashes and compare a second, narrowly normalized representation. | A checkbox-only edit is recognized as progress. A change to task text or dependencies triggers review. Neither edit rewrites accepted evidence. | Medium |
| P0 | Stop asking the model to re-author approved requirements for each chunk. Derive RFlow's finalized task format from source references, preserving final QA and stable criterion IDs. | Each obligation maps to a source and check. Missing decisions return to the owner. No later prompt silently changes scope. | Medium |
| P0 | Make the feedback loop explicit. Send product questions to clarification, design conflicts to technical planning and execution issues to RFlow. | Each blocker names its source, consequence, decision owner and next action. The next review checks the resolution. | Low to medium |
| P1 | Offer one owner for decomposition. Preserve an existing task list or derive work directly from the specification and design. | Both paths retain obligations and dependencies. Before making derivation the default, cover the useful checks lost by skipping Spec Kit analysis. | Medium |
| P1 | Simplify user-facing orchestration. Reuse `rplanspecs --autoplan` and let users inspect the proposed plan before execution. | The common case needs no manual per-chunk invocation. Advanced controls and dry runs remain available. | Low to medium |
| P1 | Add independent feature acceptance across completed waves. | A regression introduced by a later wave fails the final integrated scenario even when each wave passed its local checks. | Medium to high |
| P1 | Propose chunk boundaries from user journeys, shared resources, dependencies, context limits and test boundaries. | Owners can review a proposed split without writing YAML. Parallel execution still requires evidence of independence. | High |
| P1 | Replan incrementally using requirement, contract and dependency changes. | A local correction revalidates its dependants. Unknown or global impact falls back to a full review. Old stages remain reproducible. | High |

### Why these changes matter

In isolated tests using PFlow's login fixture, the structural validator reported all eight indexed items as planned when their IDs appeared on a single unrelated telemetry criterion. It also accepted the stage after an unchecked requirements checklist was added. An unnumbered locked-account edge case received no separate trace ID. Changing one task checkbox made the index stale and blocked verification of the saved stage.

These results describe the file-based helper. The planning and independent review instructions already require semantic checks. A structurally valid stage grants no acceptance. Make omissions visible before implementation and keep the independent judge afterward.

### Proposed delivery order

1. **Correctness** — Readiness review, explicit remediation, meaningful trace checks and progress reconciliation.
2. **Usability** — Direct conversion from approved sources, fewer handoffs and optional task generation with equivalent review.
3. **Scale** — Feature-wide acceptance, assisted decomposition and incremental replanning.

### One RFlow workflow with optional Spec Kit support

**Design target** — The user follows the same nominal development flow in either project. Configure Spec Kit once per project. RFlow coordinates the relevant operations and keeps direct access to the underlying documents and specialist commands available.

```text
rcreate → rclarify* → rrefine → rfinalize → rplan --exec
```

The asterisk means zero or more rounds. The user can still stop at any step. The [existing project settings](examples/speckit.yml) select a provider. Automatic authoring and routing through these ordinary prompts would require new integration work.

| User action | Expected behavior with Spec Kit enabled |
| --- | --- |
| Define a change through TDF | Search existing specifications. Report the relevant rules, proposed change and any conflicts. Reuse accepted answers across tools. |
| `rfinalize` | Show the intended change and affected documents. Plain finalization leaves specifications and code untouched. |
| `rplan --dry-run` | Preview proposed edits, impact and verification without writing files. |
| `rplan` | Prepare a reviewable plan, including any proposed specification changes. Keep authoritative sources unchanged during planning. |
| `rplan --exec` | Apply authorized changes to the owning documents, validate them against the agreed outcome, then plan and execute against that exact revision. Report documentation, code and verification results together. |

For example, if a session must expire after 15 minutes and the product already promises 15 minutes, repair the defect and preserve the rule. If the approved rule says 30 minutes, show the change from 30 to 15 and its effect on clients. If two sources disagree, return the unresolved decision to the user through RFlow. Routine decisions already made in TDF should carry through without a second interview.

### Reservations and safeguards

- **Accidental changes to product intent.** Keep a visible summary of the old and proposed behavior. Escalate unresolved policy decisions. Never rewrite a requirement merely to make failing code pass.
- **Missing context.** Search the wider library and check affected consumers. If required sources are unavailable, identify the gap before claiming a managed change is ready.
- **Changes to established command behavior.** Preserve the meaning of preview, planning and direct execution. In particular, `rfinalize --exec` remains direct. Surface any unmet prerequisite instead of silently switching routes or skipping a required review.
- **Extra cost and coupling.** Keep standalone RFlow usable without Spec Kit. Reuse current sources for ordinary fixes and avoid regenerating feature documents unnecessarily. If a configured provider is unavailable, keep the configured mode and clearly identify which operations are blocked.

Start with read-only discovery and proposed diffs. Test the same requests with Spec Kit disabled, enabled and unavailable. Add automated authoring once tests show that a defect leaves specifications unchanged, an authorized behavior change updates only its owning sources, and a conflict stops dependent work.

### Internal phases for managed changes

The proposed internal sequence is `TDF → SDF → SPF → SEF`. These phases do not require a second user workflow.

| Phase | Internal responsibility |
| --- | --- |
| Specification definition (SDF) | Create or revise the relevant Spec Kit documents only when needed. Check readiness and return material conflicts to RFlow. |
| Specification planning (SPF) | Import or reconcile approved sources, select chunks, check coverage and stage the work. |
| Specification execution (SEF) | Execute waves, check evidence and assess the integrated feature. |

Today `rplanspecs` needs an imported feature. The proposed readiness review (`rreviewspecs`) and final feature assessment (`rverifyspecs`) could remain internal operations.

## 2. When to use RFlow before Spec Kit

**RFlow's Task Definition Flow (TDF) is stronger for exploring a messy request and deciding what would count as success. Spec Kit is stronger for maintaining agreed behavior over several releases and across teams.** Use the two in sequence when both problems exist. RFlow's execution and judge capabilities are separate from TDF.

| Decision | Better fit | Reason |
| --- | --- | --- |
| What problem are we solving, for whom, and what is outside scope? | RFlow TDF for an early idea | `rcreate` separates ambiguities, assumptions and missing information. Repeated `rclarify` turns apply corrections while preserving earlier decisions. |
| What might we have missed? | Depends on the uncertainty | `rrefine` builds a task-specific rubric, ranks important gaps and suggests changes. Spec Kit's `clarify` systematically checks categories such as data, UX, integration and failure modes, then writes accepted answers into the feature. |
| What evidence should demonstrate success? | RFlow TDF for a bounded task | `rfinalize` links stable completion criteria to observable evidence. A task-local ID needs an explicit link to a persistent feature requirement. |
| Which rules still apply six months later? | Spec Kit with living specifications | A maintained feature file, scenarios, contracts, constitution and Git history give future changes a baseline. A saved RFlow prompt captures a particular decision in time. |
| Are design, tasks and requirements consistent? | Spec Kit with `tasks.md` | `speckit.analyze` compares artifacts. It requires a specification, plan and task list. `rrefine` assesses the current task definition and cannot replace that comparison. |
| Which components must change, and which deployed combinations still work? | Shared responsibility | Spec Kit describes behavior and interfaces. RFlow schedules and verifies implementation. Neither alone maintains a complete map from changing interfaces to all consumers. |

### Choose the shortest path that resolves the uncertainty

- **Vague idea or disputed change** — Use TDF for discovery. For an existing feature, start with the current specification and ask for the *difference* from today's behavior.
- **Clear new feature** — Use a short TDF to check related specifications and confirm the proposed scope. Pass the result straight to Spec Kit when no unresolved decisions remain.
- **Localized fix under an unchanged contract** — Reference the existing requirement, reproduce the defect and use the ordinary RFlow development path if the project's verification policy allows it.
- **New behavior discovered during implementation** — Bring the decision back to the feature owner. A failing test or unexpected code path is evidence for a discussion, never automatic authorization to change the requirement.

### How to use TDF for discovery today

Define the task as **preparing a feature brief for Spec Kit**. This matters because plain `rfinalize` produces a task prompt. Review the product decisions inside it before using them as input to Spec Kit. There is no automatic handoff.

Example prompts for a feature owner to send one at a time, adapting the answers to actual decisions.

```text
rcreate Prepare a feature brief for Spec Kit. After a password reset, users want other devices signed out. Search the whole specs directory, including legacy documents. Cite existing behavior and recommend whether to amend, create or fix. Identify affected users, apps, current behavior, exceptions and measurable outcomes. Preserve open decisions. Do not design or implement a solution.
rclarify Keep the device completing the reset signed in. Revoke every other session for the same account.
rclarify Other sessions must lose access to protected server requests within 60 seconds. Offline cached data is outside this change.
rrefine Review the boundary cases, compatibility with old clients, and how to observe the 60-second limit across devices.
rclarify The clock starts on successful reset. Include refresh tokens and test both web and mobile clients.
rfinalize
```

The handoff can be short.

> **Outcome** — After a successful password reset, the resetting device stays signed in. All other sessions for that account lose access to protected server requests within 60 seconds, including sessions using refresh tokens.
>
> **Boundaries** — Cover web and mobile. Offline cached data is outside this change.
>
> **Evidence** — Exercise two devices and a separate control account. Check the resetting device, an existing session, a refresh attempt and access at the deadline.
>
> **Open decision** — What identifies the resetting device when a reset link opens in a browser outside the app? Resolve before committing to behavior in that case.

Both tools can supply defaults. Label confirmed decisions, proposed assumptions and unresolved questions separately. Preserve material assumptions in the handoff itself. A default in a finalized prompt does not establish product approval. Avoid `rfinalize --plan` and `--exec` during discovery.

For a **distinct new outcome** confirmed by discovery, pass the brief to `speckit.specify`. For an **existing** feature, review the proposed edits against the current file and revise it in place. Run clarification only on remaining gaps. After adoption, point the brief to the accepted revision and retire it as a working document. Keep rationale in the specification or a linked decision record.

The current `rcreateplan` still runs its own internal `rcreate → rfinalize → rplan --single`. Its scope is a particular implementation chunk. A future integration should reuse confirmed decisions and preserve the existing `rfinalize` checks. It should never turn a discovery brief into the implementation contract by accident.

## 3. Managing requirements and implementation changes

### Establish a baseline

In RFlow + Spec Kit mode, PFlow uses Spec Kit's living-specification model. Keep agreed behavior in `specs/<feature>/spec.md`, review technical decisions in `plan.md` and `contracts/`, and retain meaningful decision history in Git. Keep the accepted feature revision, implementation commit and verification evidence linked. A change under discussion should be distinguishable from what the released version actually supports.

For each change, record the previous behavior, proposed behavior, reason, decision owner, affected IDs, consumers and acceptance examples in the change request or pull request. Keep unchanged IDs stable. Retire deleted IDs and link replacements. A scenario label such as `US1.S2` is positional in today's importer. Compare its meaning after reordering. A future importer should preserve explicit scenario identities across edits.

### Route the change according to what changed

| Example | First update | Implementation and checks |
| --- | --- | --- |
| Product changes the revocation limit from 60 to 15 seconds | Edit the existing requirement, measurable outcome and scenarios. Review client contracts, rollout and support for older versions. | Reconcile the feature, replan, then check both client types, boundary timing and unaffected accounts. |
| Sessions still work after the agreed 60 seconds | Keep the 60-second requirement. Add a reproducible failing case linked to the requirement. | Repair the defect, rerun that regression and affected integration checks, then obtain fresh evidence for the new commit. |
| Replace a cache while preserving observable behavior | Update the technical plan or decision record if it governs the design. Leave product behavior intact. | Check equivalence, latency, invalidation and rollback. A changed indexed design file currently invalidates the feature's plans. |
| The implementation reveals that a reset link cannot identify the original device | Record the conflict and stop dependent work. Ask the feature owner to choose an observable rule. | If intent changes, revise the source first. Otherwise change the design or implementation. Resume only against compatible inputs. |
| A task is ticked, or an editor reflows text | Inspect the actual diff. Keep progress separate from acceptance. | Today an indexed byte change can invalidate a stage. Preserve the old stage and reconcile before continuing. |

### Current procedure for a changed requirement

1. **Compare with the accepted baseline.** Use TDF if scope or trade-offs are unsettled. Review the proposed behavior, exceptions, compatibility and affected components.
2. **Revise the source.** Update the existing Spec Kit feature and reconcile technical artifacts and any task list. Review outstanding checklists explicitly. If a task list exists, rerun `speckit.analyze` and resolve material findings.
3. **Preview the import.** Run `rupdatespecs <feature>`. Check additions, deletions, reordered scenarios and changed contracts. When a custom `chunks.yml` no longer covers the exact ID set, the helper can stop before producing the full diff. Review ownership, correct the mapping and preview again.
4. **Reconcile the feature.** Use `rupdatespecs <feature> --apply` after review. Check `rstate specs <feature>`. Today all plans within the changed feature need review. Review downstream consumers explicitly, even when their status is still `planned`.
5. **Replan and stage.** Use `rcreateplan` for affected chunks or `rplanspecs <new-stage> <features...> --autoplan` for eligible missing or stale plans. Explicitly refresh consumers when necessary. Include prerequisite features. Validate the proposed waves with `rexecspecs prompts/specexec/<new-stage> --dry-run`.
6. **Execute and close.** Run `rexecspecs prompts/specexec/<new-stage>`. Review candidate-specific evidence and the integrated feature scenario. Link the accepted revision and implementation commit. Leave unverified obligations open.

For a first import use `rcreatespecs <feature>` instead of `rupdatespecs`. A stage contains every chunk of each selected feature today. Selective re-execution of only changed chunks is a proposed improvement.

### Changes during or after execution

- **Interrupted, unchanged inputs** — Check the original stage, source, plan and evidence identities. If they match and the run is resumable, use `rexecspecs resume <run-folder>`.
- **Requirements or governing design changed mid-run** — Preserve the previous run and its evidence. Stop affected work, reconcile the approved change and use a new stage ID. Review completed work for reuse. Bind new claims to the actual candidate under review.
- **Defect discovered after acceptance** — Link the failure to the prior requirement and release. Use a new repair run and add a regression test. Keep the original verdict as a historical record.
- **Release rollback** — Record which implementation was restored and which agreed requirements are temporarily unmet. Rollback alone does not redefine product intent.

## 4. Managing requirements across components

### Organize behavior by feature and implementation by responsibility

Keep one feature specification when a single user outcome crosses components. Give a component its own specification when it has an independently evolving, reusable contract. Keep shared rules in one owning document and link consumers to it. Reserve the constitution for principles that genuinely apply across the project.

A useful distinction is **one owner for the meaning of a requirement, many contributors to its implementation, one integrated check of the outcome**. A component can serve several features and a feature can involve several components. A chunk is a unit of execution. It need not match a component boundary.

For a small repository, start with a reviewed table in the technical plan. For larger projects, maintain a discovery map of features, contract owners, consumers and relevant tests. PFlow already supports a `Spec index: <repo-relative-path>` declaration for this purpose. That map helps TDF find relevant specifications. It is separate from the generated FlowSpec index and does not track consumer freshness automatically.

### Example — Sign out other devices after a password reset

Suppose `042-reset/FR-001` states the 60-second rule and `042-reset/SC-001` measures it. The table below is an example of responsibility and evidence, with illustrative IDs.

| Responsibility | Obligation and owner | Verification |
| --- | --- | --- |
| Feature owner | Owns `042-reset/FR-001` and `SC-001`. Defines the clock start and the resetting-device exception. | Reset on one device. Check another session at the deadline, the original device and an unrelated account. |
| Identity service | Owns session invalidation and refresh rules in its interface contract. | Old credentials cannot refresh other sessions. The reset session retains access. |
| API gateway | Enforces the identity contract for protected requests, including cached decisions. | Check the maximum stale authorization interval on protected routes. |
| Web and mobile | Handle rejected requests and reauthentication consistently, including supported older clients. | Exercise both clients, retry behavior and reconnect after being offline. |
| Integration owner | Owns the end-to-end check on the assembled release candidate. | Capture inputs, elapsed time, observed outcomes, commit and review decision for each scenario. |

If one feature covers all of this, a single cohesive plan is a reasonable starting point. Split it only when the boundaries improve verification or execution. With separate chunks, assign each indexed source ID exactly once in `chunks.yml`. Give contributors distinct supporting obligations or task IDs. Link their evidence to the shared outcome through dependencies and the integrated check. Do not copy the same ID into several ownership lists. If the source lacks separable obligations, keep the work together.

If identity, web and mobile are separate features, qualify references with the feature name because IDs such as `FR-001` recur. Use unique chunk IDs across the staged features and declare dependencies explicitly. For example, review the identity contract first, then stage consumers in dependency order, then run end-to-end checks. Parallelize web and mobile only if shared resources, interfaces and test environments permit it. Keep a shared contract edit under one owner.

### What happens when a shared contract changes?

I exercised the file-based helper with a login provider and a mobile consumer that explicitly depended on it. After modifying the provider's login contract, the old stage correctly failed verification. The consumer still reported `planned`. After rebuilding only the provider plan, a new stage passed structural validation with the unchanged consumer plan.

**Implication** — A scheduling dependency ensures execution order. It does not establish that a consumer plan is compatible with a revised provider. The current review instructions place this responsibility on the planner.

**Proposed fix** — For every consumed interface, record its owner, reviewed revision, direct consumers and compatibility test. On a change, follow those links transitively and mark consumers for review. For each one, document one of three outcomes.

| Outcome | Required action |
| --- | --- |
| Compatible | Record why the existing plan still applies and run its contract check against the new provider. |
| Breaking or behaviorally different | Revise the owning requirement or design, refresh the affected consumer plan, and test the migration sequence. |
| Unknown | Keep the dependent work on hold until the owner resolves the uncertainty. Expand review when the dependency map is incomplete. |

For a breaking change across independently released components, introduce compatibility first, migrate consumers, verify supported version combinations, then remove obsolete behavior after the transition. Include rollback conditions. For multiple repositories, coordinate pinned contract versions and a release-level integration test. PFlow's repository-local staging does not provide a cross-repository transaction.

### Two changes worth making first

1. **Make library discovery part of every feature request.** Inventory the existing documents, connect the catalog to TDF and test that it finds an overlapping rule in an unindexed file. Capture agreed outcomes, rejected alternatives, open questions, evidence and affected feature references. Check the resulting Spec Kit revision for omissions. Reuse existing TDF prompts before adding another skill.
2. **Track consumed contract revisions.** Add a test where a provider changes and an unchanged consumer must show a compatibility decision before a new stage passes. Keep the existing check that rejects the old stage. This closes the most consequential gap found in the multi-component example.

## 5. Evidence and scope

The review used PFlow `9a14011` and upstream Spec Kit templates. All 18 PFlow Spec Kit and wave architecture tests passed. Additional temporary fixtures exercised structural coverage, checklists, task progress, contract changes across features and adding a requirement to a custom chunk map. These checks did not execute a live multi-agent implementation or measure cost savings.

### PFlow sources

- [Spec Kit discovery and ownership rules](../.agents/skills/_rflow_shared/flowspec_bootstrap_context_contract.md)
- [Spec Kit workflow and update procedure](speckit.md)
- [Task definition handoff](../.agents/skills/_rflow_shared/task_definition_handoff_contract.md), [refinement rubric](../.agents/skills/rrefine/SKILL.md) and [specification discovery](../.agents/skills/_rflow_shared/spec_contract.md)
- [Importer, coverage, staging and resume checks](../.agents/skills/_rflow_shared/scripts/speckit.py) and [test fixtures](../.agents/skills/_rflow_shared/tests/test_speckit.py)
- [Chunk planning](../.agents/skills/rcreateplan/SKILL.md), [stage preparation](../.agents/skills/rplanspecs/SKILL.md), [execution](../.agents/skills/rexecspecs/SKILL.md) and [independent verification](../.agents/skills/rverify/SKILL.md)

### Upstream Spec Kit sources

- [Specification persistence models](https://github.com/github/spec-kit/blob/de21c84401dca640007d5b741e054ae6fd210b4f/docs/how-to/persisting-specs.md)
- [Specification authoring](https://github.com/github/spec-kit/blob/de21c84401dca640007d5b741e054ae6fd210b4f/templates/commands/specify.md), [clarification](https://github.com/github/spec-kit/blob/de21c84401dca640007d5b741e054ae6fd210b4f/templates/commands/clarify.md) and [cross-artifact analysis](https://github.com/github/spec-kit/blob/de21c84401dca640007d5b741e054ae6fd210b4f/templates/commands/analyze.md)
- [Implementation checklist and task progress conventions](https://github.com/github/spec-kit/blob/de21c84401dca640007d5b741e054ae6fd210b4f/templates/commands/implement.md)
