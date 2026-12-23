---
canonical_path: .agents/skills/rfinalize/specification_mode.md
domain: rfinalize_specification_mode
load_tier: workflow_on_demand
---

# Specification-only finalization

Only for explicit `rfinalize --spec`. End task definition with a reviewed
specification delta. Do not produce an implementation prompt, call
`rsavefinal`, `rplan`, `rexec` or a judge, generate tasks, stage work, or
change product code. Publication is a separate authorized operation.

## Project definition

For `task_type: project_definition` apply `_rflow_shared/project_definition_contract.md`.
Require the complete create or amend handoff. Recheck the original source
binding, answers, impact and dependencies. Return unresolved choices to
`rclarify`. For a changed base return to `rinitproject` for a fresh review.
Never use an ordinary task to bypass project review.

Apply the review gates below to the definition alone and, in managed mode,
its approval receipt. Validate the full proposed Markdown with the project
`preview` procedure before showing the diff and again immediately before
publication. Compare the proposed digest, policy and all approved inputs.
Any change voids approval. Verify the published bytes against that digest.
Stop at the receipt. Do not generate deliverables or record achieved TRLs.

## Resolve and review

1. Use the latest resolved task and clarifications under
   `_rflow_shared/prompt_definition_core.md`. Apply `_rflow_shared/portable.md`
   and `_rflow_shared/spec_contract.md`. Confirm mode and recheck governing
   sources, dependencies, exceptions and actual consumers. Distinguish a new
   requirement, amendment, retirement, design proposal and defect. Stop on
   missing authority, conflicting intent or material uncertainty. Return
   focused questions for `rclarify`. Defaults cannot grant approval.
2. A duplicate or defect under existing rules needs no specification edit.
   Return the citation and appropriate next step. For a design proposal
   distinguish accept, reject and hold. Preserve current behavior and
   contracts on hold or rejection. Identify qualification evidence and
   decision owner. Only propose a decision record if explicitly requested,
   subject to the same review. Never turn a proposal into a requirement.
3. Preserve stable identities, owners, hierarchy and reciprocal links where
   present. State before/after behavior, affected and materially unaffected
   rules, interfaces, versions, consumers, work packages and verification
   cases with reasons. Include compatibility, rollback, required reviews,
   open decisions, proposed test conditions and expected results. Change
   only governing sources and necessary discovery/trace material. Identify
   downstream work needing review separately.
4. Prepare the mode-specific preview below. Present the exact complete diff
   (including new files), base identity, intended destination, scope, checks
   and any derived refresh effects. Resolve blockers and repeat the preview
   after changes. **Stop for explicit owner approval of this exact preview.**
   Invoking the flag, accepting the product goal, silence and a digest alone
   grant no publication authority. On rejection or cancellation discard the
   pending approval and leave sources, indexes and refs untouched.

## Publication procedure

Use only the selected repository mode. Immediately before applying, recheck
the base, source and target identities, scope, permissions and exact diff.
On drift or changed reviews discard approval and preview again. Respect
repository authorization for Git operations. Never push implicitly.

### Pure Markdown

Use ordinary repository edits. Show the proposed diff in memory against
exact current bytes (including absent paths) and identify governing inputs
by revision or snapshots. Include any required map edit. No provider, Git,
Python, mandated IDs or registration required. After approval apply just
the reviewed patch, preserving unrelated work. Verify resulting bytes and
scope. With no edit capability return the reviewed handoff as unapplied.

Optionally, for a clean Git repository with all edits inside the configured
Markdown tree, use `library.py propose REQUEST.yml --pure` for the same
isolated preview and Git candidate mechanics described below. Supply owner,
reason and edits with path, unique old text and new text (omit old only for
creation). Retain `--pure` on approval. Check dependencies and identities
manually. This option never enables a provider or a retirement registry.

### Managed library

For `task_type: project_definition` follow **Project constitution** in
`_rflow_shared/native_specification.md`, then the Git publication gates below.
Skip the feature route. Report the reviewed revision and affected consumers.

Use `_rflow_shared/library_contract.md` for discovery and trace, then
`_rflow_shared/native_specification.md` for the mandatory native handoff.
Return here for the approval, Git and reconciliation gates. Keep one
review of the exact native output. Never recreate it from edit instructions.

### Git candidate for either helper route

After recorded approval repeat the identical preview and compare base and
digest, then append `--approve DIGEST`. Inspect the candidate, its sole parent
and complete diff against the approved preview. Candidate creation leaves
live files untouched. Check candidate links and run applicable read-only
validation in isolation before integration. With publication authority and a clean unchanged HEAD
at that base, use the repository's reviewed integration process (for local
publication, `git merge --ff-only CANDIDATE`). Otherwise report the candidate
as pending. Verify the actual published revision and tree.

## Reconcile and stop

- Reopen changed sources and check meaning, references, preserved boundaries
  and coverage, including unchanged consumers. Run required host validation
  and discovery freshness procedures within approval. In managed mode run
  `inspect`, `check REVISION` and `audit BASELINE.json` (first release
  `verify-links`). For affected existing FlowSpec indexes and required
  new imports, follow **Index synchronization** in
  `_rflow_shared/flowspec_contract.md` within the reviewed publication scope.
  Skip imports for constitution-only work and pure Markdown.
- Report pending, declined, held, published, or blocked with actual before
  and after revisions (or file identities), changes, approval reference,
  checks, unresolved decisions, stale downstream artifacts and rechecks.
  Distinguish planned checks from executed evidence. A failed refresh or
  audit after publication is **published, reconciliation blocked**. On any
  partial failure list actual edits, preserve user work and stop. On retry
  inspect current state first, resume only outstanding authorized checks on
  an identical result, otherwise re-preview. Never replay a published patch.
