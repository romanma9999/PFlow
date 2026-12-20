---
name: pcreatespecs
description: Derive domain-structured FlowSpec chunks from OpenSpec current specs and change folders.
argument-hint: "<openspec-change-or-spec-folder> [--slug <slug>] [--mode current|change|combined] [--dry-run] [--force]"
---

# pcreatespecs

When configured, apply the relevant sections of `_pflow_shared/portable.md`. Check features.specifications before loading spec contracts.

Use this skill when:
- the user invokes `pcreatespecs` under `_pflow_shared/prompt_definition_core.md` Command Token Invocation
- the user asks to create FlowSpec chunks from OpenSpec current specs, one OpenSpec change folder, or a combined current-plus-change view
- a later OpenSpec-to-pflow workflow phase needs initial `specs/flowspecs/<slug>/` artifacts before planning or staging

`pcreatespecs` is the initial FlowSpec creation owner. It reads OpenSpec source artifacts and writes derived FlowSpec definitions only under `specs/flowspecs/<slug>/`. It does not update existing chunks incrementally, create pflow plans, stage SpecExec waves, execute work, or mutate OpenSpec source files.

Follow `_pflow_shared/flowspec_role_prelude.md` for common OpenSpec-to-pflow routing, side-effect boundaries, and focused-contract triggers. This role additionally relies on `_pflow_shared/flowspec_bootstrap_context_contract.md` for bootstrap/source-mode behavior and `_pflow_shared/flowspec_contract.md` for FlowSpec creation schemas, lifecycle, source hashes, coverage, and reports.

## Commands

Supported command shape:

```text
pcreatespecs <openspec-change-or-spec-folder> [--slug <slug>] [--mode current|change|combined] [--dry-run] [--force]
```


Arguments and flags:

- `<openspec-change-or-spec-folder>`: repository-local OpenSpec current spec folder or change folder to read. Resolve relative paths from the repository root unless already absolute.
- `--slug <slug>`: FlowSpec slug and output folder name. If omitted, derive a stable lowercase slug from the source folder or change ID.
- `--mode current|change|combined`: selects source interpretation. Default is `change` for a configured change folder, otherwise `current`.
- `--dry-run`: write nothing; report exact would-write paths, source mode, validation status, chunk grouping, conflicts, and blockers.
- `--force`: allow replacing an existing FlowSpec slug or continuing after supported overrideable validation warnings. It does not allow path escape, OpenSpec source mutation, undocumented parsing, or silent success after strict validation failure.

## Preconditions

Load `_pflow_shared/flowspec_contract.md` before interpreting output schemas and `_pflow_shared/flowspec_bootstrap_context_contract.md` before interpreting source structures, bootstrap config, or OpenSpec adapter policy. Load `pflow-specs.yml` and `specs/openspec/pflow-openspec.yml` when present to obtain configured roots, `scale_profile`, `app_type`, OpenSpec CLI metadata, parser policy, and source-mode support. If bootstrap files are missing, continue only when the supplied source path and output root can be resolved conservatively; record the missing bootstrap state in the output and generated report.

If `specs/flowspecs/<slug>/` already exists, block unless `--force` is supplied or `--dry-run` is reporting intended updates.

## Behavior

1. Apply `_pflow_shared/flowspec_role_prelude.md`.
2. Resolve the repository root, source path, configured OpenSpec roots, and output path.
3. Reject source paths outside the repository or outside configured OpenSpec roots unless the user explicitly supplied a repository-local source path and the fallback is recorded.
4. Reject output paths outside `specs/flowspecs/<slug>/`. Normalize and re-check the resolved absolute path before any write.
5. Select `current`, `change`, or `combined` mode and validate that the selected mode is supported by `_pflow_shared/flowspec_bootstrap_context_contract.md` and any loaded `pflow-openspec.yml`.
6. Detect or use recorded OpenSpec CLI capability. When strict validation is available for the selected source, run it before parsing. Validation failure blocks writes unless a role-supported override is explicit; forced continuation must mark affected mappings or chunks `needs_review`.
7. If the CLI is unavailable, package manager checks cannot run, or validation capability is not present, record a bounded skip reason and use fallback Markdown parsing only for documented OpenSpec structures from `_pflow_shared/flowspec_bootstrap_context_contract.md`.
8. Parse only documented current specs, change delta specs, proposal/design context, and advisory tasks. Do not infer requirements from prose-only proposal, design, task, README, or arbitrary Markdown sections.
9. Preserve OpenSpec source paths and content hashes in `source-map.yml` and every chunk `pflow-handoff.yml`. Use stable requirement and scenario IDs independent of folder paths.
10. Group requirements into domain-structured chunks under `domains/<domain-id>/chunks/<chunk-id>/`. Domain grouping should come from explicit source domain/capability metadata when present, then from documented requirement grouping, and only then from a conservative fallback domain such as `general`.
11. Apply `scale_profile` and `app_type` using `_pflow_shared/flowspec_bootstrap_context_contract.md`. Role-specific consequence: these values control chunk granularity, prompt budgets, chunk templates, acceptance criteria, and verification hook themes without weakening acceptance-criteria completeness or source traceability.
12. Assign each chunk `lifecycle_state`. Use `ready_for_plan` only when source hashes, acceptance criteria, scenario mappings, dependencies, artifact metadata, exclusive resources, risk, prompt budget, and verification hooks are complete enough for pflow planning. Use `needs_review` or `blocked` for parser conflicts, missing required IDs, strict validation failures, unsupported source structures, missing acceptance criteria, or contradictory evidence.
13. In normal mode, write or update the FlowSpec output set:
    - `specs/flowspecs/<slug>/flowspec-index.yml`
    - `specs/flowspecs/<slug>/context-index.yml`
    - `specs/flowspecs/<slug>/source-map.yml`
    - `specs/flowspecs/<slug>/plan-registry.yml`
    - `specs/flowspecs/<slug>/coverage.md`
    - `specs/flowspecs/<slug>/reports/openspec-status-report.md`
    - `specs/flowspecs/<slug>/reports/creation-report.md`
    - `specs/flowspecs/<slug>/domains/<domain-id>/domain.md`
    - `specs/flowspecs/<slug>/domains/<domain-id>/chunks/<chunk-id>/chunk.md`
    - `specs/flowspecs/<slug>/domains/<domain-id>/chunks/<chunk-id>/pcreate-input.md`
    - `specs/flowspecs/<slug>/domains/<domain-id>/chunks/<chunk-id>/pflow-handoff.yml`
    - `specs/flowspecs/<slug>/domains/<domain-id>/chunks/<chunk-id>/plan-status.yml`
14. Validate direct artifact state after writes: required-present files exist, chunk discovery comes from `flowspec-index.yml`, context loading comes from `context-index.yml`, source hashes are preserved, and OpenSpec source files are unchanged.

## Side-Effect Boundaries

`pcreatespecs` may create or update only files under `specs/flowspecs/<slug>/`. It also follows the shared no-bypass, OpenSpec source non-mutation, and folder-traversal boundaries in `_pflow_shared/flowspec_role_prelude.md`.

It must not:

- write outside `specs/flowspecs/<slug>/`

If strict validation, parser evidence, or configured roots conflict, mark affected items `needs_review` or block instead of guessing.

## Output

For normal mode, report:

- source path and selected source mode
- output folder
- OpenSpec validation status or bounded skip reason
- created, updated, unchanged, and blocked artifact paths
- domain count and chunk count
- `scale_profile`, `app_type`, and prompt budget decisions
- conflicts, `needs_review` items, blockers, and forced overrides
- direct artifact checks and OpenSpec source non-mutation evidence

For dry-run mode, report:

- no-write confirmation
- exact would-write paths
- selected source mode and slug
- OpenSpec validation status or bounded skip reason
- proposed domains, chunks, lifecycle states, prompt budgets, and verification hook themes
- conflicts or blockers

Do not claim success when required FlowSpec artifacts are missing, source hashes were not recorded, OpenSpec validation failed without a recorded forced `needs_review` override, or any write escaped `specs/flowspecs/<slug>/`.

## Verification

Minimum post-creation checks:

- `Test-Path 'specs/flowspecs/<slug>/flowspec-index.yml'`
- `Test-Path 'specs/flowspecs/<slug>/context-index.yml'`
- `Test-Path 'specs/flowspecs/<slug>/source-map.yml'`
- `Test-Path 'specs/flowspecs/<slug>/coverage.md'`
- `Test-Path 'specs/flowspecs/<slug>/reports/openspec-status-report.md'`
- `rg "lifecycle_state|source_hashes|requirement_ids|scenario_ids|prompt_budget_profile|verification_hooks" specs/flowspecs/<slug>`
- `rg "pcreatespecs <openspec-change-or-spec-folder>|--mode current\|change\|combined|specs/flowspecs|source_hashes|prompt_budget_profile|app_type|scale_profile" .agents/skills/pcreatespecs/SKILL.md .agents/skills/_pflow_shared/flowspec_contract.md .agents/skills/_pflow_shared/flowspec_bootstrap_context_contract.md`
- direct source non-mutation check against the selected OpenSpec source paths
