---
name: pupdatespecs
description: Reconcile changed OpenSpec source inputs into existing FlowSpec state and report minimal affected chunk and plan impact.
argument-hint: "<flowspec-folder> [--source <openspec-folder>] [--dry-run] [--apply] [--force] [--force-all]"
---

# pupdatespecs

When configured, apply the relevant sections of `_pflow_shared/portable.md`. Check features.specifications before loading spec contracts.

Use this skill when:
- the user invokes `pupdatespecs` under `_pflow_shared/prompt_definition_core.md` Command Token Invocation
- the user asks to update an existing FlowSpec folder after OpenSpec current specs, changes, or archives moved or changed
- a later OpenSpec-to-pflow workflow phase needs stale, superseded, or needs-review impact before planning or staging

`pupdatespecs` is the incremental reconciliation owner. It compares OpenSpec source state against an existing `source-map.yml` and `context-index.yml`, then reports or applies the smallest safe FlowSpec lifecycle and mapping updates. It does not create first-time FlowSpec chunks, generate pflow plans, stage SpecExec waves, execute work, delete superseded chunks, or mutate OpenSpec source files.

Follow `_pflow_shared/flowspec_role_prelude.md` for common OpenSpec-to-pflow routing, side-effect boundaries, and focused-contract triggers. This role additionally relies on `_pflow_shared/flowspec_bootstrap_context_contract.md` for bootstrap/context-index loading and `_pflow_shared/flowspec_contract.md` for source-map events, update impact fields, lifecycle states, archive awareness, unknown-field preservation, and plan staleness policy.

## Commands

Supported command shape:

```text
pupdatespecs <flowspec-folder> [--source <openspec-folder>] [--dry-run] [--apply] [--force] [--force-all]
```


Arguments and flags:

- `<flowspec-folder>`: existing repository-local FlowSpec folder, normally `specs/flowspecs/<slug>`.
- `--source <openspec-folder>`: optional OpenSpec source root or change folder to compare. If omitted, use `source-map.yml`, `pflow-specs.yml`, and `specs/openspec/pflow-openspec.yml` to resolve referenced sources.
- `--dry-run`: write nothing; report impact and proposed writes. This is the default when `--apply` is absent.
- `--apply`: write bounded impact, source-map, lifecycle, plan-status, registry, coverage, and report updates for affected items only.
- `--force`: allow supported bounded continuation after overrideable validation warnings. Forced continuation must mark affected chunks `needs_review` or `blocked` when evidence remains uncertain.
- `--force-all`: operator override that expands plan impact to all selected chunks or plans. It does not generate plans, execute plans, delete chunks, or mutate OpenSpec sources.

`--dry-run` and `--apply` are mutually exclusive in effect. If both appear, refuse and ask for exactly one mode because a dry-run confirmation must never be ambiguous about writes.

## Preconditions

Load `_pflow_shared/flowspec_contract.md` before interpreting lifecycle states, update events, or impact output, and `_pflow_shared/flowspec_bootstrap_context_contract.md` before interpreting bootstrap or context-index metadata. Load `pflow-specs.yml`, `specs/openspec/pflow-openspec.yml`, `<flowspec-folder>/context-index.yml`, `<flowspec-folder>/source-map.yml`, `<flowspec-folder>/flowspec-index.yml`, and `<flowspec-folder>/plan-registry.yml` when present.

Use metadata-first loading:

1. Load bootstrap/index files from `context-index.yml`.
2. Metadata-validate broad candidate sources, chunk handoffs, and plan-status files from indexes and source maps.
3. Full-load only source files with new or changed hashes, affected chunk files, affected handoff files, and affected plan-status files.
4. Use folder traversal only as validation against the indexes, source map, or explicitly supplied source root.

Block if required FlowSpec indexes are missing, outside the repository, or malformed.

## Behavior

1. Apply `_pflow_shared/flowspec_role_prelude.md`.
2. Resolve the repository root, FlowSpec folder, optional source root, configured OpenSpec roots, and update output path. Reject paths outside the repository.
3. Validate that `<flowspec-folder>` is an existing FlowSpec folder with `context-index.yml`, `source-map.yml`, and `flowspec-index.yml`; block rather than synthesizing a first-time FlowSpec state.
4. Detect or use recorded OpenSpec CLI capability. When strict validation is available for the selected source, run it before parsing. Validation failure blocks apply mode unless `--force` is explicit and every uncertain item is marked `needs_review` or `blocked`.
5. Re-hash referenced OpenSpec source files from `source-map.yml` and compare with stored hashes. For an explicit `--source`, metadata-validate candidate source files, then full-load only changed, added, moved, archived, or consolidation-relevant files.
6. Detect requirement events using stable requirement IDs, normalized body hashes, scenario trace IDs, and documented OpenSpec structures only:
   - `added`
   - `changed`
   - `removed`
   - `moved`
   - `split`
   - `merged`
   - `archived`
   - `current_spec_consolidated`
7. Build separate source, chunk, and plan impact sections with keys from `_pflow_shared/flowspec_contract.md`, including `changed_requirement_ids`, `changed_source_paths`, `affected_chunk_ids`, `stale_chunk_ids`, `still_valid_chunk_ids`, `needs_new_chunk_ids`, `removed_chunk_ids`, `superseded_chunk_ids`, `needs_review_chunk_ids`, `affected_plan_ids`, `stale_plan_ids`, and `still_valid_plan_ids`.
8. For added requirements that no existing chunk owns, record `needs_new_chunk_ids` and next-owner hints for `pcreatespecs` or a later chunk-creation workflow. Do not create first-time chunk bodies in this role.
9. For changed requirements within an existing stable chunk boundary, update source hashes, requirement events, lifecycle state, and affected plan status. Mark only impacted plans stale.
10. For moved requirements with unchanged IDs and normalized hashes, update mappings without plan staleness when identity evidence is clear. If identity evidence is uncertain, mark affected chunks `needs_review`.
11. For split or merged requirements, mark affected chunks `needs_review` and preserve prior source mappings and lifecycle history. Do not silently reshape chunk boundaries.
12. For removed requirements, mark removed chunks or obsolete mappings `superseded` and retain chunk history. Do not delete chunk folders or plan files.
13. For archived changes or `current_spec_consolidated` events with unchanged IDs and normalized hashes, update source mappings, archive/current paths, and event history without unnecessary `stale` impact.
14. If `--force-all` is explicit, include all selected chunk plans in plan impact and mark that the broad stale set came from operator override, not source-derived necessity. Do not regenerate all plans.
15. In dry-run mode, stop after reporting the full preview and proposed writes. Do not write `source-map.yml`, `impact.yml`, chunk files, plan-status files, registry files, or reports.
16. In apply mode, write only affected FlowSpec state under `<flowspec-folder>`:
    - `source-map.yml`
    - `flowspec-index.yml`
    - `context-index.yml`
    - `plan-registry.yml`
    - `coverage.md`
    - `reports/openspec-status-report.md`
    - `reports/update-impact-report.md`
    - `updates/<timestamp>/impact.yml`
    - affected chunk `chunk.md`, `pcreate-input.md`, `pflow-handoff.yml`, and `plan-status.yml` when an existing chunk owns the changed requirement
17. After apply writes, verify direct artifact state, current artifact shape, lifecycle vocabulary, source-map event persistence, plan-registry impact, and OpenSpec source non-mutation evidence.

## Staleness And Review Policy

Plan impact is conservative and minimal:

- Stable requirement IDs with unchanged normalized content and only path/archive/current-spec movement update mappings without stale plans.
- Stable requirement IDs with changed content mark only chunks and plans that reference those requirement IDs stale.
- Scenario-only changes mark chunks stale only when acceptance criteria or verification hooks derive from the changed scenario.
- Dependency, produced-artifact, consumed-artifact, exclusive-path, risk, or prompt-budget changes mark affected downstream chunk plans stale only when the changed handoff can alter execution behavior.
- Missing optional fields warn and preserve existing state; missing required fields block or mark `blocked`.
- Unknown fields are preserved unless they contradict owned source, lifecycle, or impact fields.

`needs_review` is required for parser ambiguity, conflicting CLI/fallback evidence, boundary-changing moves, splits, merges, unsupported OpenSpec content, uncertain archive/current consolidation, or forced continuation after validation uncertainty.

`superseded` is required for removed chunks, merged-away chunks, split-away chunks, or archived-away chunks that should remain as history. Superseded chunks are retained in indexes and reports until a later explicit cleanup workflow exists.

## Dry-Run Preview Evidence

Dry-run output must be useful for deciding whether to run `pcreateplan`, `pplanspecs --autoplan`, `pcreatespecs`, or a human review. Include:

- no-write confirmation and selected mode
- OpenSpec validation status or bounded skip reason
- changed requirements, added requirements, removed requirements, moved requirements, split requirements, merged requirements, archived requirements, and `current_spec_consolidated` requirements
- affected chunks, stale chunks, still-valid chunks, `needs_review` chunks, superseded chunks, and needed-new chunks
- affected plans, stale plans, still-valid plans, blocked plans, and whether `--force-all` created broad plan impact
- proposed writes with exact paths and operation reasons
- lifecycle transitions with from/to states and source event IDs
- archive and current-spec consolidation observations that avoided staleness
- next-owner hints, such as `pcreatespecs` for new chunks, `pcreateplan` for stale single chunks, `pplanspecs --autoplan` for selected stale plans, or human review for `needs_review`
- blockers and forced overrides

Do not claim dry-run success when required impact keys are absent, source hashes were not compared, or required FlowSpec indexes were missing.

## Side-Effect Boundaries

`pupdatespecs` may update only existing FlowSpec artifacts under `<flowspec-folder>` and its own update reports under `<flowspec-folder>/updates/<timestamp>/`. It also follows the shared no-bypass, OpenSpec source non-mutation, and folder-traversal boundaries in `_pflow_shared/flowspec_role_prelude.md`.

It must not:

- write outside the selected FlowSpec folder
- generate first-time FlowSpec chunks for newly added requirements
- delete removed or superseded chunk folders, plan files, reports, or history

If strict validation, parser evidence, update events, or configured roots conflict, mark affected items `needs_review` or block instead of guessing.

## Output

For dry-run mode, report:

- source path or source-map roots used
- FlowSpec folder
- no-write confirmation
- OpenSpec validation status or bounded skip reason
- source impact, chunk impact, and plan impact
- changed, added, removed, moved, split, merged, archived, and `current_spec_consolidated` event summaries
- proposed writes
- lifecycle transitions
- stale, `needs_review`, blocked, and `superseded` items
- next-owner hints
- blockers and forced overrides

For apply mode, report:

- source path or source-map roots used
- FlowSpec folder
- OpenSpec validation status or bounded skip reason
- written, unchanged, blocked, and skipped artifact paths
- source impact, chunk impact, and plan impact
- persisted requirement events and `updates/<timestamp>/impact.yml` path
- lifecycle transitions
- stale, `needs_review`, blocked, and `superseded` items
- direct artifact checks and OpenSpec source non-mutation evidence

When blockers exist, do not claim update success. Name the path, field, event, or validation conflict and the smallest safe remediation.

## Verification

Minimum post-update checks:

- `Test-Path '<flowspec-folder>/context-index.yml'`
- `Test-Path '<flowspec-folder>/source-map.yml'`
- `Test-Path '<flowspec-folder>/flowspec-index.yml'`
- `rg "requirement_events|changed_requirement_ids|affected_chunk_ids|stale_plan_ids|needs_review_chunk_ids|superseded_chunk_ids" <flowspec-folder>`
- `rg "pupdatespecs <flowspec-folder>|--apply|--force-all|changed_requirement_ids|affected_chunk_ids|needs_review|superseded|current_spec_consolidated|archive" .agents/skills/pupdatespecs/SKILL.md .agents/skills/_pflow_shared/flowspec_contract.md`
- direct source non-mutation check against selected OpenSpec source paths
- direct required-absent check for deleted chunk folders
