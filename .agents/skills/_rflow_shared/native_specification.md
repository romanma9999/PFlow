---
canonical_path: .agents/skills/_rflow_shared/native_specification.md
load_tier: workflow_on_demand
---

# Managed specification handoff

Only for a managed change of product intent. The current agent runs the
actual installed GitHub Spec Kit v1.5.1 skills. A Python invocation can
prepare isolation or review bytes. It cannot perform a skill's reasoning.

## Before authoring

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
   Codex/Python installation described in docs/library.md, defaulting to this
   project. Stop on missing capabilities or an unsupported installation.
   No edits-based fallback. Review source overrides, hooks and governance
   before proceeding. Do not install or activate untrusted hooks.

## Native ownership

Use the returned stage as working root only for native skills. Pass
SPECIFY_INIT_DIR as its absolute path and SPECIFY_FEATURE_DIRECTORY as the
returned relative feature_directory. Do not inherit a different feature.
Load and execute these two files in order, using the host's skill mechanism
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
3. Record skill paths and versions, inputs and answer sources, actual helper
   commands and results, questions answered or outstanding, quality findings,
   files and hashes. A pinned asset or a passing parser alone is no evidence
   of native execution. Never use only a template, an RFlow requirements
   writer, or hand-authored replacement prose outside the native steps.
   Native analyze requires plan and tasks. Do not create them to satisfy it.
   Do not follow suggested native plan, tasks, implement or converge handoffs.

## Return to RFlow

Preserve IDs by meaning and use next-id for additions. Keep test links current
using the library change format. Resolve gaps inside the owning native skill.
Leave ordinary downstream planning and execution artifacts alone. Stage only
necessary companion references (for example a declared Markdown discovery map)
at their exact repository-relative paths under the stage.

At the original repository root run `native-review STAGE REQUEST.yml`.
Supply owner and reason, plus only applicable amend (exact changed IDs),
retire, reviews and companions (paths). Never include replacement text.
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
