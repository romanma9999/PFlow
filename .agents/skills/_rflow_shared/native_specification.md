---
canonical_path: .agents/skills/_rflow_shared/native_specification.md
load_tier: workflow_on_demand
---

# Managed specification handoff

Only for managed initialization or a managed change of product intent. The current agent runs the
actual installed GitHub Spec Kit v1.5.1 skills. A Python invocation can
prepare isolation or review bytes. It cannot perform a skill's reasoning.

## Project constitution

Managed rinitrepo reports the configured constitution and directs new projects
to `rinitproject`, `rclarify` and `rfinalize --spec`. It does not
author or invoke Spec Kit. Preserve any approved document byte for byte.
Tracked content and scaffolds do not establish approval.

Map a finalized `task_type: project_definition` to the adapter's internal
`constitution` stage only in managed mode. At a clean project base run
`library.py native-constitution [--kit KIT_ROOT]`.
Review the returned base, existing constitution path and previous SHA-256.
Use the staged installed `speckit-constitution/SKILL.md` with the resolved
principles, prior answers and exact amendment intent. Follow its scope guard,
hooks, real template resolver, version and impact report instructions. Native
can discover the complete configured library corpus inside the stage. Keep
the Sync Impact Report in private evidence and remove it from the proposed
source per the upstream instructions. Preserve settled policy and ask only
for consequential missing decisions. Include the agreed `rflow-project`
block in the native output. Validate the staged constitution against the
original project binding and decisions before native review and publication.
With a custom destination, the stage still uses Spec Kit's standard location.

Run `native-review STAGE REQUEST.yml` with owner, reason and any necessary
consumer review rationale. Show the full diff for the constitution and the
approval receipt along with the native impact report. Repeat preview and
require explicit approval of that exact digest before materializing or
integrating a candidate. Decline leaves live files unchanged. A stale base
requires a fresh native review. Stop at the documentation receipt.

## Before feature authoring

Use the current reviewed constitution. A new approval records the exact
constitution bytes in the tracked receipt. For legacy projects with approval
predating the receipt, independently verify the exact bytes against the
existing project approval record before supplying
`--legacy-approved-constitution SHA256` to native-stage. Never pass the digest
just because a file exists. If no approval can be verified, stop and use
the constitution workflow above. A stale tracked receipt requires review.

1. Finish RFlow definition QA on the latest draft, owner decisions and
   explicit clarifications. Keep the existing objective, scope, stable IDs,
   accepted answers with sources, applicable assumptions, unresolved items
   and acceptance examples together. Read current rules and linked tests.
   For amendments include the complete original spec, checklist, prior
   clarifications, unchanged obligations and the exact owner delta. Do not
   turn assumptions or a proposed design into approved behavior.
2. Resolve consequential choices that block the draft through rclarify.
   Check the answer record before asking. Never guess material intent,
   silently pick a recommended answer, or restart an interview. Distinguish
   absent decisions from already settled requirements.
3. At the clean repository base save the library inspect receipt in ignored
   scratch. Run the configured library.py helper with
   `native-stage FEATURE [--kit KIT_ROOT]`. KIT_ROOT is the trusted clean
   Spec Kit v1.5.1 installation generated for Codex with skills and Python scripts.
   It defaults to this project. Require the helper to verify pinned assets. Stop on missing capabilities or an unsupported installation.
   No edits-based fallback. Review source overrides, hooks and governance
   before proceeding. Do not install or activate untrusted hooks.

## Native ownership

Use the returned stage as working root only for native skills. Pass
SPECIFY_INIT_DIR as its absolute path and SPECIFY_FEATURE_DIRECTORY as the
returned relative feature_directory. Do not inherit a different feature.
Start with these two files in order, using the host's skill mechanism
or following the complete installed instructions directly in this session.
Do not resolve a same-named global copy.

1. The SKILL.md in the staged speckit-specify folder ($speckit-specify) receives
   the finalized definition and answers above. For amendments read and retain
   the existing source before the native template step. Specify starts from
   the resolved template even on update. Carry the old obligations through
   this operation in isolation, preserving unaffected identities, user
   sections, links and decisions. Run the real resolver, write the native
   feature pointer, complete its quality checklist and validation loop.
2. The SKILL.md in the staged speckit-clarify folder ($speckit-clarify) receives the
   same decisions and the staged specification. Run its actual paths-only
   prerequisite once, verify FEATURE_SPEC is exactly the staged file and
   follow its coverage, incremental update and checklist rules. For either
   skill, supply the owner's established answer when it resolves a question.
   If a consequential question is genuinely open, pause and return just
   that decision with options to the owner. Resume the native step with
   the answer, keeping the live source unchanged. Never invent consent.
3. Follow **Domain checklists after clarification** below.
4. Record skill paths and versions, inputs and answer sources, actual helper
   commands and results, questions answered or outstanding, quality findings,
   files and hashes. A pinned asset or a passing parser alone is no evidence
   of native execution. Never use only a template, an RFlow requirements
   writer, or hand-authored replacement prose outside the native steps.
   Native analyze requires plan and tasks. Do not create them to satisfy it.
   Do not follow suggested native plan, tasks, implement or converge handoffs.

## Domain checklists after clarification

For new managed features and material amendments select the smallest set of
domains that covers the changed obligations. Use the reviewed constitution,
project disciplines, environments, evidence gates, intended users, feature
scope and risk. Explain the selection briefly. For example, a sensor alarm
may need timing and sensor accuracy, while a login change may need recovery
and accessibility. Reuse settled decisions. Only an editorial amendment with
unchanged obligations, test links and checklist files may use a nonempty
`checklist_skip` rationale instead. Existing approved features, bounded fixes,
pure mode and constitution review do not run this step.

For each selected domain, follow the SKILL.md in the staged
speckit-checklist folder (`$speckit-checklist`) in the same
isolated feature context. Supply the domain, audience, depth, affected IDs
and known answers. Keep the upstream ownership, questions, template,
generation and reporting rules. Use the following setup for v1.5.1.

- When the source includes a plan, run the skill's normal prerequisite.
  Stop on failure. Treat existing plan and task documents as context only.
- Before planning, the upstream prerequisite requires a plan even with
  `--require-spec`. Replace only its setup step with these pinned helpers
  from the stage root, using the same feature environment as clarification.

  ```sh
  python -B .specify/scripts/python/check_prerequisites.py --json --paths-only
  python -B .specify/scripts/python/resolve_template.py checklist-template --json
  ```

  Require the exact staged FEATURE_DIR and nonempty FEATURE_SPEC. Use
  TEMPLATE_CONTENT and only the documents actually present there. Record
  the adapted setup. Never create a placeholder plan or launch planning.
  If the host cannot apply this adaptation, stop and report the blocker.

Write only `checklists/<domain>.md` below the selected feature. Use lowercase
slugs such as `timing`. Preserve existing bytes and append unchecked questions
numbered from `- [ ] CHK001` or the next number in that file. Cite requirements
or flag gaps. Keep `requirements.md` under Specify and Clarify ownership.
Never pre-check generated questions. Review quality of the requirements
themselves. No checkbox demonstrates implementation success.

## Reviewer decision before publication

After finalizing stable IDs, links and companions, include `checklists` as a
list of domain slugs in the native review request. Omit `checklist_review`
initially. Use `native-review STAGE REQUEST.yml`. Exit 1 with outstanding
items is the expected pending preview. Inspect all other blockers too.
Show the reviewer the actual questions grouped by file and ID, linked
requirements, gaps, diff and `native.stage.checklist_review.digest`.

Wait for a designated reviewer to confirm every new item against that
exact preview. Assist evaluation only on their explicit request. Partial
review, rejection or uncertainty leaves the stage pending. Return open
decisions to the owner, revise through the owning native skills and repeat
review on changed bytes. Never infer sign-off from generation, a prior
review, or the request to implement.

Only after explicit complete sign-off add `checklist_review` with `reviewer`
and the exact nested `digest` to the request. Leave staged files unchecked.
The helper projects the reviewed markers into the proposed diff. Recheck
the diff and obtain separate publication approval using the new top-level
digest. A changed base, spec, companion or checklist requires fresh review.
The reviewer record binds a decision to content. The host must establish
authority and retain the actual decision.

## Return to RFlow

Preserve IDs by meaning and use next-id for additions. Keep test links current
using the library change format. Resolve gaps inside the owning native skill.
Leave ordinary downstream planning and execution artifacts alone. Stage only
necessary companion references (for example a declared Markdown discovery map)
at their exact repository-relative paths under the stage. For an existing
companion start with a full copy of the current source. Staging copies
the configured library corpus and constitution automatically. Native discovers
relevant documents on demand; this does not guarantee semantic coverage.

At the original repository root run `native-review STAGE REQUEST.yml`.
Supply owner and reason, plus only applicable amend (exact changed IDs),
retire, reviews, companions (paths) and the checklist fields above. Never
include replacement text.
Inspect the complete diff against the input and reject incidental rewrites,
unresolved markers, checklist failures, missing links or omitted requirements.
Present the base, digest, diff, impact, unchanged boundaries, validation and
index consequences. Wait for explicit approval of this exact preview and
destination. Decline or cancel leaves sources and indexes untouched. A new
base or change invalidates approval. Restage and reconcile through the skills.

Follow the Git candidate and reconciliation sections of
`rfinalize/specification_mode.md` for both routes. Repeat the identical
native-review, then append `--approve DIGEST` only with recorded approval.
After publication bind to the actual reviewed source revision.
`rfinalize --spec` stops at the publication receipt. For an authorized
implementation route return to RFlow final QA with the approved sources,
then the selected RFlow save, planning, execution and verification owners.
Never let staging authorize implementation or bypass required reviews.
