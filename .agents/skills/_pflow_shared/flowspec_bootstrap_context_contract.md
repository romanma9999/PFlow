---
canonical_path: .agents/skills/_pflow_shared/flowspec_bootstrap_context_contract.md
---

# FlowSpec Bootstrap And Context Contract

This file owns repository bootstrap schemas, scale/app metadata, prompt-budget mapping, and `context-index.yml` loading behavior for OpenSpec-to-pflow roles. Load it when bootstrapping a pflow/OpenSpec repository, interpreting bootstrap config, selecting context profile from FlowSpec metadata, or using `context-index.yml` for metadata-first loading.

`_pflow_shared/flowspec_contract.md` remains the core FlowSpec lifecycle, adapter, update-impact, and FlowSpec definition contract. This companion file is a focused loading target for bootstrap and context-index details.

## Repository Bootstrap Schemas

### `pflow-specs.yml`

Repository-level OpenSpec-to-pflow settings. Required fields:

- `repo_id`
- `scale_profile`: one of `minimal`, `standard`, or `complex`
- `app_type`: one of `cli_util`, `library`, `script`, `web_app`, `website`, `mobile_app`, `desktop_app`, `data_pipeline`, `service_api`, or `multi_service_product`
- `openspec_root`
- `flowspec_root`
- `specexec_root`
- `context_index_policy`
- `tracking_profile`
- `created_at`
- `updated_at`

`scale_profile` controls workflow weight:

- `minimal`: few chunks, conservative single-domain structure, single-wave staging when possible, and no mandatory batch overhead for one valid chunk.
- `standard`: normal domain/chunk grouping, plan registry, coverage, dependency metadata, and dependency-aware waves.
- `complex`: full context index, cross-domain dependency mapping, resource/conflict checks, scenario scoring, staged waves, archive readiness, and richer reports.

`app_type` controls templates, acceptance criteria, and verification hooks:

- `cli_util` and `script`: commands, inputs, outputs, errors, exit behavior, and filesystem side effects.
- `library`: public API, compatibility, tests, and docs examples.
- `service_api`: endpoints, schemas, auth, persistence, migrations, and integration tests.
- `web_app` and `website`: routes, components, UX states, accessibility, responsive behavior, assets, navigation, browser checks, and visual verification.
- `mobile_app` and `desktop_app`: install/runtime surfaces, platform UX, persistence, offline state, and platform verification.
- `data_pipeline`: sources, transformations, reproducibility, materialized artifacts, validation, and rerun behavior.
- `multi_service_product`: service boundaries, contracts, deployments, cross-service dependencies, and integration checks.

`prompt_budget_profile` values map into pflow `context_profile` without weakening pflow guarantees:

- `lean` -> `lean`
- `normal` -> `auto`
- `full` -> `full`
- `complex` scale or cross-domain staged execution escalates to `full` when required.

Single-chunk planning roles record the stamped pflow `context_profile` selector
in the saved plan and keep selection/escalation explanations in current gate
evidence. Execution materializes the detailed resolved loading record once in
protected state. `prompt_budget_profile` selects the initial profile, while
`scale_profile: complex`, cross-domain dependency evidence, or any full-context
trigger from `_pflow_shared/context_profile_contract.md` escalates the resolved
loading level to `full`. This mapping never skips artifact, spec,
execution-evidence, shape-validation, or workflow-state obligations.

### `specs/openspec/pflow-openspec.yml`

OpenSpec adapter configuration. Required fields:

- `openspec_docs`
- `openspec_cli`
- `parser_strategy`
- `source_modes`
- `pflow_compatibility`
- `updated_at`

`openspec_docs` records official documentation URLs and `last_checked`. The default documentation keys are:

- `workflow_url`: `https://openspec.pro/workflow/`
- `best_practices_url`: `https://openspec.pro/best-practices/`
- `spec_format_url`: `https://thedocs.io/openspec/concepts/spec-format/`
- `cli_reference_url`: `https://github.com/Fission-AI/OpenSpec/blob/main/docs/cli.md`
- `conventions_url`: `https://github.com/Fission-AI/OpenSpec/blob/main/openspec/specs/openspec-conventions/spec.md`

`openspec_cli` records `available`, `version`, `package_name`, `package_version_checked`, `detected_commands`, `detected_capabilities`, `detection_command`, `validation_command`, `validation_command_json`, `strict_validation_required`, `last_checked`, and optional `detection_error`. CLI absence is not a bootstrap or adapter failure. A strict validation failure is blocking when the CLI is available, the selected source mode has validation coverage, and `parser_strategy.require_validate_strict_when_available` is true.

`parser_strategy` must include `prefer_openspec_cli`, `require_validate_strict_when_available`, `fallback_markdown_parse`, and `conflict_policy`. Fallback Markdown parsing is allowed only against documented OpenSpec structures. If docs, CLI output, local structure, or fallback parser expectations conflict, mark affected items `needs_review`.

`source_modes` must declare support for:

- `current`: read consolidated/current OpenSpec specs only.
- `change`: read one active OpenSpec change folder, including proposal, delta specs, design, and advisory tasks.
- `combined`: read current specs plus one change folder, treating change deltas as proposed overlays without rewriting the current source.

OpenSpec `tasks.md` is advisory only. Pflow saved plans remain executable plan truth.

### `specs/openspec/pflow-policy.md`

Human-readable pflow/OpenSpec policy. It must cover stable requirement IDs, no ID reuse after removal, deprecated/removed markers, split/merge metadata, change event documentation, acceptance criteria, verification hints, domain or capability ownership, cross-domain dependencies, and scenario trace IDs.

## Context Index Contract

`context-index.yml` is authoritative for FlowSpec context loading. Roles must load bootstrap/index files first, metadata-validate broad candidate sets, and full-load only selected, affected, stale, conflicting, or dependency-relevant chunks.

Required fields:

- `flowspec_id`
- `load_tiers`
- `source_mode`
- `scale_profile`
- `app_type`
- `chunk_metadata`
- `dependency_edges`
- `exclusive_resources`
- `generated_at`
- `updated_at`

`load_tiers.bootstrap` should include repository and FlowSpec indexes such as:

- `pflow-specs.yml`
- `specs/openspec/pflow-policy.md`
- `specs/openspec/pflow-openspec.yml`
- `specs/flowspecs/<slug>/flowspec-index.yml`
- `specs/flowspecs/<slug>/source-map.yml`
- `specs/flowspecs/<slug>/plan-registry.yml`

`load_tiers.metadata` should include domain summaries, `pflow-handoff.yml`, and `plan-status.yml`.

`load_tiers.on_demand` should include chunk bodies, pcreate inputs, detailed reports, and generated execution evidence.

Folder traversal is validation only. Discovery and loading decisions come from indexes, manifests, source maps, and selected IDs.

`chunk_metadata` entries should mirror `flowspec-index.yml` enough for metadata-first decisions: `chunk_id`, `domain_id`, `lifecycle_state`, `requirement_ids`, `scenario_ids`, `source_hashes`, `dependencies`, `risk_level`, `prompt_budget_profile`, `app_type_verification_hooks`, and paths to the chunk body and handoff files. `dependency_edges` and `exclusive_resources` support conservative loading, planning, staging, and later conflict checks without full-loading every chunk.
