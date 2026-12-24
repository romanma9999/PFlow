# RFlow library guide

## Two modes, the same user prompts

Pure RFlow needs no new setting. Keep using Markdown, direct edits and the
existing execution shortcuts. Search the configured specs directory on each
change, including unindexed documents. If Python is unavailable, read the
files directly. With no library, proceed normally. No ID, ledger, provider,
change request or mandatory planning step is added to pure work.

For optional [project initialization](guides/project-initialization.md), use
`rinitproject`. A pure project uses `project.md` under its specs root.
Managed projects use the configured Spec Kit constitution. Never create
a second policy source. An existing definition opens for review.
Request an amendment explicitly, including adoption of an existing scaffold.
See the [definition and readiness examples](../.agents/skills/_rflow_shared/project_definition_contract.md).
Use `rstate project` to inspect reported progress. Only the designated
authority can approve a demonstrated level.

For a **new managed project** preview the following change with rinitrepo,
then commit the reviewed shared settings. If the project lacks an approved
constitution, use `rinitproject` to create or explicitly amend it, answer open decisions with
`rclarify` and run `rfinalize --spec`. RFlow matures the principles and invokes
the pinned native constitution skill in isolation at finalization. Approval
covers the exact document and its receipt. Use the same route for amendments
and identify the version being amended. Feature authoring requires an approved
constitution. Existing approved bytes remain in place. Pure mode needs no
constitution.

```yaml
version: 2
library: {mode: managed, provider: speckit}
```

An explicit pure project can set `library: {mode: pure}`. One repository
has one mode. Use the existing `paths.specs` for a custom root. Legacy
`specifications` mappings select the existing adapter. A legacy enabled flag
alone needs an explicit choice. A disabled flag alone selects pure. Remove
contradictory flags. Never put these settings in local files or overrides.
Folders are hints only. The adapter and local authoring capabilities are
independent of rinitrepo model selection.

For a **small fix** in either mode, use e.g.
`rcreate Fix the false alarm at exactly 8 °C under the current rule` then
`rfinalize --direct` if direct execution is appropriate. Reproduce the fault,
repair the comparison and run a boundary regression. Keep requirements
unchanged. No new feature, migration, analysis ceremony or staging needed.
Direct work retains the existing limits on acceptance.

For a **behavior change**, use `rcreate`, as many `rclarify` rounds as needed,
optional `rrefine`, then `rfinalize`. Inspect with `rplan --dry-run` or prepare
without executing with `rplan`. Use `rplan --exec` for authorized work.
In managed mode review the source change before implementation. The existing
skills coordinate the helper behind these prompts. There is no second
interview or second implementation loop. For explicitly staged work see
[FlowSpec](integrations/speckit.md). Use one execution path per task.

## Pure discovery

Suppose AGENTS.md declares `Spec index: guide/map.md`. A row maps “alarm”
to `specs/limits.md`, which says to trip above 8 °C. An unlisted
`specs/field/calibration.md` says to suppress the alarm during service.
Start with the map, open the relevant section and look for exceptions outside
the map before interpreting the limit. Carry both citations. A request to
sound the alarm during service changes intent even if called a bug.

Use host search or this optional read-only helper from the root.

```sh
python -B .agents/skills/_rflow_shared/scripts/library.py search "alarm calibration" --progressive --index guide/map.md
```

Pass the declared path explicitly. The helper prioritizes literal root-relative
Markdown paths on matching rows. Review richer metadata, globs, aliases and
external governed roots directly. It streams all Markdown under the configured
root, skips the map as a rule source and returns one bounded passage per hit
file, with no library receipt. It still scans file contents. Page via
`--offset N`, follow references, check other matches and widen the search if
uncertain. To get every matching line or a revision use ordinary `search`.
With no declaration omit `--index`. A missing declared map or recognized
missing target returns fallback matches with blockers. Resolve material gaps
before relying on results. No library is fine when no required source is
missing. Managed mode keeps full discovery and receipts.

## Specification-only review

Send each prompt separately in either mode. Clarification and refinement
are optional when the decision is already clear.

```text
rcreate Specify a temperature alarm above 8 °C for active monitoring. No implementation.
rclarify Exclude calibration. Deliver within 5 s of the first high sample.
rrefine
rfinalize --spec
```

Expect a complete diff, baseline, affected consumers and checks. A first
specification can include planned cases for 7.9, 8.0 and 8.1 °C, calibration
and the timing boundary. Stop for approval. A rejection or cancellation leaves
sources and indexes unchanged. If the base or request changes, review the new
preview. Approval covers the exact delta and agreed destination only.
Use `--spec` alone. Every `rfinalize` mode is exclusive. With built-in defaults, plain finalization returns a prompt. Check personal defaults before relying on that stop point.

- **Pure** uses the host's ordinary Markdown edits after review. No ID scheme
  or provider is required. Optionally, on a clean Git base with Markdown edits
  under the configured root, use owner, reason and edits (path, unique old text and new text, omitting old only for creation) with
  `propose REQUEST.yml --pure`, then after approval repeat it with
  `--approve DIGEST`. The same isolated Git candidate and publication checks
  apply. Assess dependency and identity impact manually. The helper cannot
  edit an external map or maintain a retirement ledger in pure mode.
- **Managed** uses the controlled lifecycle below. Include verification
  references to planned cases even when there is no code. Preserve the
  original receipt for audit. After publication RFlow reconciles affected FlowSpec
  indexes and required new imports within the reviewed scope. No separate
  index prompt is needed. See [index synchronization](integrations/speckit.md#update-and-resume).
  Report stale plans, stages and evidence. A blocked refresh after integration
  leaves the source revision published. Retry only outstanding operations
  after verifying it.

Try these follow-ups on their own resolved tasks in either mode.

| Request to `rcreate` | Finish with | Expected boundary |
| --- | --- | --- |
| Tighten delivery from 5 s to 3 s | `rfinalize --spec` | Review sensor, gateway, display and latency cases. Keep the trip limit and calibration exception. |
| Assess a lower sampling rate with no latency evidence | `rfinalize --spec` | Hold pending timing evidence. No source edit unless recording a separately approved decision. |
| Fix the alarm at exactly 8 °C during monitoring | `rfinalize --direct` | Reproduce an inclusive comparison, repair it, check both sides and calibration, verify governing bytes unchanged. |
| “Fix” the alarm so that 8 °C also trips | `rclarify` | Resolve the changed threshold semantics with the owner before specification review. |

The repair uses the normal verified prompt save and direct execution. It adds
no feature, staging, task regeneration or specification approval. Required
safety and review gates still apply. See the disposable lifecycle and search
tests in `.agents/skills/_rflow_shared/tests/test_library.py`. Skill routing
checks in `.agents/skills/rfinalize/tests/test_delegation_modes.py` inspect
the native instructions. Neither suite simulates a human approval decision.

## Deterministic operations

Examples below are operator and CI equivalents of the helper operations used
by the skills. Run from the repository root with the configured interpreter.
Keep receipts outside the indexed library and out of the working changes,
e.g. in ignored runtime storage. Use a protected copy from the accepted base
for audits. A candidate must never supply its own comparison baseline.

```sh
helper=.agents/skills/_rflow_shared/scripts/library.py
python -B "$helper" search "alarm threshold thermal"
python -B "$helper" inspect
python -B "$helper" next-id 001-alarm/FR
python -B "$helper" trace 001-alarm/FR-001
python -B "$helper" packets --feature 001-alarm
python -B "$helper" verify-links
```

Pure mode supports inspect, search, optional Git proposals with explicit
`--pure` and explicit forward migration. Managed inspections include hashes,
source locations, declared edges, test references, blockers and a revision
independent of personal model IDs.
Search ranks literal terms, returns a bounded page and provides a next offset.
Search by alternate names as well. Use `Consumes: specs/path.md` on its own
line to record a dependency on another document. Indirect consumers are
found by reverse traversal. Inventory the actual product too. Undeclared
consumers, synonymous requirements and policy conflicts need human review.

Use `next-id PREFIX` with a feature-qualified native prefix or a globally
unique engineering prefix. It returns the next number above live and retired
numbers. It does not reserve an ID across branches. Re-preview at the exact
integration base. Review collisions before merging concurrent branches.
Only controlled changes can retire an identity. Include a reason and optional
replacement under `retire`, keyed by the old qualified ID. Keep
`.rflow-retired.json` tracked and append-only. Reordering rows changes raw
hashes but does not renumber requirements. For stable native scenarios append
`[scenario:alarm-trip]` to a Given line. Old ordinal aliases remain supported.

## Native authoring setup

The supported authoring profile is [GitHub Spec Kit v1.5.1](https://github.com/github/spec-kit/tree/v1.5.1)
at `76b80b5f439b7413978c2b28c752a09f92918b3e`. Use a trusted separate
installation. With uv, from outside the project in an empty parent directory:

```sh
uvx --from git+https://github.com/github/spec-kit.git@76b80b5f439b7413978c2b28c752a09f92918b3e specify init kit --integration codex --integration-options="--skills" --script py --ignore-agent-tools --non-interactive
```

Pass its absolute path as KIT_ROOT when asking RFlow to update a feature.
The host must be able to run the complete generated skills. No CLI is needed
after bootstrap. Keep the runtime directory ignored and the base clean.
Use the project's reviewed constitution. Do not copy a blank kit's example
constitution into the product. This profile pins the generated skill, script
and template bytes and stages a single feature. Custom hooks, presets and
overrides require their own review. Never silently omit applicable layers.
Existing imports, approved-source execution and pure mode need no kit.

| Responsibility | Owner |
| --- | --- |
| Draft, explicit answers, material unresolved questions | RFlow task definition and product owner |
| Project-wide principles at managed initialization | Upstream speckit-constitution and explicit project review |
| Formal creation or amendment and native requirements quality checklist | Upstream speckit-specify in isolation |
| Coverage review, accepted answers, incremental edits and checklist reassessment | Upstream speckit-clarify |
| Domain-specific requirements questions | Upstream speckit-checklist, generated unchecked |
| Confirmation that every question is satisfied | Designated reviewer, recorded against the exact preview |
| Stable IDs and auditable planned or executable test links | Deterministic library checks plus owner review of meaning |
| Exact approval, Git publication and reconciliation | RFlow orchestration |
| Planning, implementation, verification and recovery | Existing RFlow roles |

The middle step formerly used text replacements supplied to the library.
Native review accepts finished documents, with no replacement strings. Upstream
specify initializes the selected file from the composed template. Run it only
inside the new stage, even for amendments. Its numeric examples do not reserve
identities across updates. Preserve existing numbers and allocate new ones with
next-id, including after retirement. The check rejects gaps in new native
sequences and undeclared amendments. Semantic equivalence of rewritten prose
still needs review. Link actual obligations to a test case or planned case
using Test lines. Locators prove presence only. An unchanged source does
not require another native authoring pass. Native analyze needs a plan and
tasks, so it is outside specification-only publication. Eligible features
use it during [managed planning](integrations/speckit.md#consistency-review-before-staging).

## Domain checklist review

Use the same `rfinalize --spec` prompt. RFlow also applies this review when
an authorized implementation needs new managed requirements. It selects
domains from the project definition and feature risks after clarification.
The same pinned installation supplies `speckit-checklist`. Restage any
unpublished drafts made with the previous asset set. Before a plan exists,
the [native handoff](../.agents/skills/_rflow_shared/native_specification.md)
uses the pinned path and template helpers for the checklist setup step.

For an alarm, `checklists/timing.md` might ask whether the five-second
deadline starts at the first high sample or after filtering. A separate
`checklists/sensor.md` might ask which measurement uncertainty applies.
The built-in `checklists/requirements.md` remains separate.

The assistant prepares a private native review request like this one.

```yaml
owner: Product lead
reason: Define alarm behavior
checklists: [timing, sensor]
```

1. Run `library.py native-review STAGE REQUEST.yml`. The initial diff shows
   unchecked items. Outstanding items block approval (exit 1). Review the
   questions, requirements and other blockers. Resolve gaps before proceeding.
2. Only after the designated reviewer confirms **all** new items, add the
   following decision to the request, substituting the real reviewer and
   `native.stage.checklist_review.digest` from that preview.

   ```yaml
   checklist_review:
     reviewer: Systems lead
     digest: "<unchecked checklist review digest>"
   ```

3. Repeat the preview. The staged questions stay unchecked. The proposed
   publication now shows checked items. Obtain explicit owner approval for
   the complete diff and use the new top-level `digest` with `--approve`.
   The candidate commit records the reviewer, checklist IDs and review
   digest. Preserve the underlying authorization separately.

For an editorial-only amendment use `checklist_skip: Correct spelling in the introduction`
instead of both checklist fields. Changed identities or checklist files
prevent this shortcut. Never use it for a change in meaning. Bounded repairs
under approved requirements, pure Markdown and constitution updates keep
their existing workflows.

## Worked managed lifecycle

1. **Create.** Agree the threshold, units, timing origin, error paths and test
   conditions. Send `rcreate Specify the temperature alarm as feature 001-alarm`,
   clarify the limit and deadline, then `rfinalize --spec`. The agent runs
   `library.py native-stage 001-alarm --kit KIT_ROOT`, enters the returned
   stage and runs Specify, Clarify and the relevant domain checklists.
   The [handoff](../.agents/skills/_rflow_shared/native_specification.md)
   defines the required evidence. Example lines from a resulting spec:

   ```text
   - FR-001: Signal an alarm above 8 °C.
   - SC-001: Deliver the alarm within 5 s of the first high sample.
   Test: V-TRIP | tests/test_alarm.py::test_trip | 001-alarm/FR-001, 001-alarm/SC-001
   ```

   The global test ID links both ways. Keep the test body in its own file.
   An external test plan can use a controlled Markdown file as the locator.
   Capture a reviewed `inspect` result when freezing this revision.

2. **Amend.** A gateway specification consumes the alarm spec. A mobile
   specification consumes the gateway. Tighten 5 s to 3 s with a request stored
   outside tracked files. The following YAML assumes both edges are declared.

   ```yaml
   owner: Product lead
   reason: Earlier warning for refrigerated cargo
   amend: [001-alarm/SC-001]
   checklists: [timing]
   reviews:
     specs/002-gateway/spec.md: Queue budget reviewed. Rerun latency and reconnect cases.
     specs/003-mobile/spec.md: No protocol delta. Check oldest supported client at 3 s.
   ```

   Give the changed limit and unchanged rules to Specify and Clarify in a
   fresh stage. Append timing questions and follow the reviewer step above. The request holds decisions only. For creation omit amend.
   At the project root preview with `native-review STAGE REQUEST.yml` using
   the returned repo-relative stage. Inspect the exact diff, missing reviews,
   checklist, links and IDs. For reviewed discovery or trace companions,
   supply their exact relative Markdown paths in companions. On recorded
   approval repeat the preview and use
   `native-review STAGE REQUEST.yml --approve DIGEST`. Approval creates a candidate commit
   via a temporary Git index. It changes no branch, worktree or live index.
   Record its SHA promptly. Inspect it with `git show CANDIDATE`. Publish
   through a reviewed branch or an authorized `git merge --ff-only CANDIDATE`
   at the original base. Do not publish an outdated preview. An unreachable
   candidate can be garbage collected. Recreate it from the reviewed request
   if necessary. A digest identifies bytes and does not prove authorization.

3. **Repair.** If the implementation takes four seconds under the now-approved
   three-second rule, use the short defect path. Keep the same requirement,
   add a failing case and verify the repaired candidate.

4. **Extend.** For escalation add separately owned FRs to the alarm, gateway
   and mobile modules. Reference each with its feature namespace. Add or
   amend test links and design contracts in the same reviewed change. Review
   old clients and rollback. Reconcile upstream indexes before downstream
   plans. A refreshed provider alone cannot revalidate an unchanged consumer.
   Run the integrated alarm scenario against the assembled result.

Use `check REVISION` before dispatch and resume. Use `compare BASELINE.json`
to identify impacted documents. A task checkbox receives a separate progress
classification. Raw hashes still change. Rebind rather than restamp plans.
Keep old evidence tied to its exact candidate.

Run `audit BASELINE.json` on the proposed integrated revision in protected CI.
Use `verify-links` for a first baseline. These return nonzero on structural
errors, unresolved checks, missing links, unsupported identity removal or
test location failures. The optional selector is a literal string checked
in the file. Test code is never run by parsing a document. Execute the actual
suite separately, capture candidate-bound results and independently review
semantic coverage. A rewritten obligation under the same ID needs owner
review even when all structural checks pass. Compare reports changes for
review. It does not decide whether a product change should ship.

## Multidisciplinary systems

Enable `engineering: true` inside the managed library mapping when the
project uses the following two-level table convention. Split the tables
across controlled Markdown files as needed. Use one blank line between
tables. Keep units and numerical limits in the owning row or linked contract.
Here is a complete small example for a feature spec.

```markdown
| ID | Requirement | Owner |
|---|---|---|
| SYS-01 | Alarm on unsafe temperature | Product |

| ID | Requirement | SYS parents | Contracts |
|---|---|---|---|
| EL-01 | Sample the sensor | 01 | IF-01 |
| SW-01 | Forward an alarm within 3 s | 01 | IF-01 |

| SYS parent | Detailed requirements |
|---|---|
| SYS-01 | EL-01, SW-01 |

| Contract | Owner | Consumers | Version |
|---|---|---|---|
| IF-01 | EL | SW | 1 |

| Model | Owner | Satisfies |
|---|---|---|
| M-01 | Thermal team | EL-01, SW-01 |

| Case | Lead | Verifies | Models |
|---|---|---|---|
| V-01 | QA | EL-01, SW-01 | M-01 |
```

Use explicit numeric IDs with uppercase discipline prefixes. Detailed rows
default to the prefix owner. Multiple parents are comma-separated. Cases,
models and contracts are linked artifacts. Add a Test column to a case or a
separate `Test:` link to bind executable tests. A case without a test file
is a planning link only. The validator checks the exact reciprocal sets,
unique IDs, typed references and verification coverage. It does not infer
physical tolerances, model adequacy, safety certification or test outcomes.

## Adopt an existing pure library

1. Freeze the current Git revision and preserve untracked files. Inventory
   all active plans, external evidence and unresolved owners. Review any
   legacy settings. Keep using pure operation on the live branch.
2. In an isolated clean checkout supply a migration request with owner, reason
   and the actual approved constitution text. Use `migrate REQUEST.yml`.
   It previews the per-document identity mapping, SHA-256 values, generated
   files, historical inputs and missing reviews. The converter links the
   original Markdown files in place through `000-adoption/spec.md`. It keeps
   paths, IDs, units, relative links and old evidence intact. No specs means
   no synthetic first feature. Existing target collisions block conversion.
3. Review each source under `reviews` by path. Split conflicting authorities
   or settle the precedence before approval. Linked prose is initially
   tracked at document granularity. Formalize individual rows and test links
   before relying on requirement-level coverage. Preserve trace aliases.
   YAML comments move to the top of the normalized configuration. Review
   the settings diff, especially existing host rules and any custom root.
4. Re-preview after edits. With exact approval use
   `migrate REQUEST.yml --approve DIGEST`. The candidate contains all
   documents, settings and mapping together. Run checks in a disposable
   checkout before publishing that single revision. Verify fresh discovery,
   `rinitrepo doctor`, the old evidence links and the first plan. Preserve
   previously running work or replan it against the new library.
5. Interrupted preparation leaves the original branch authoritative. Retry
   from a clean base. Already managed returns that state. Missing dependencies
   do not change the mode. After cutover restore the missing capability,
   repair forward or recover the entire failed cutover under review.

## Context and provider boundaries

The existing rinitrepo profile determines compact or standard context. The
helper suggests sequential groups targeting four or twelve indexed items.
It keeps story groups together and flags oversized groups. These are planning
heuristics, not measured model capacities or authority to run in parallel.
Review dependencies and shared resources before adopting any draft chunks.
Keep the same tests and requirement IDs on every profile.

The legacy template helper remains for resolver diagnostics. The old
`propose` API remains compatible with existing change requests and pure Git
review. Neither runs a native skill. Use the native handoff for all new
managed authoring. No upstream implementation workflow is started.
