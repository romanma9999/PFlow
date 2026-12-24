# Shared contract directory

Optional lookup for maintainers and ambiguous tasks. Start with the invoked skill's `SKILL.md` and follow its required references directly. This index creates no new loading requirement. Each linked file owns its own procedure.

| Question | Read as applicable |
| --- | --- |
| Who owns a decision or may receive context? | [Role ownership](role_ownership_contract.md), [isolation](agent_isolation_contract.md), [context profiles](context_profile_contract.md) |
| How do prompts and corrections work? | [Core](prompt_definition_core.md), [workflow conventions](prompt_workflow_conventions.md), [handoff](task_definition_handoff_contract.md), [automatic application](auto_application_contract.md) |
| How are settings and options selected? | [Portability](portable.md), [menus](settings_menu.md), [flags](flag_contract.md), [schema](config.schema.json) |
| What governs a project or a product change? | [Project definition](project_definition_contract.md), [specifications](spec_contract.md), [library](library_contract.md), [native authoring](native_specification.md) |
| How are managed features planned and staged? | [Bootstrap](flowspec_bootstrap_context_contract.md), [index](flowspec_contract.md), [role prelude](flowspec_role_prelude.md), [staging](specexec_contract.md) |
| How is a route or plan checked? | [Direct route](direct_route_contract.md), [complexity](complexity_rating.md), [plan paths](plan_path_contract.md), [phase gates](phase_gate_contract.md) |
| Can independent children run together? | [Independence](independence_contract.md), [child metadata](batch_child_metadata_contract.md), [batch index](batch_index_contract.md) |
| How does an execution continue after interruption? | [Execution architecture](execution_architecture_contract.md), [state](workflow_state_contract.md), [JSON mechanics](json_tooling_contract.md) |
| What makes a check sufficient? | [Criteria](criteria_terms.md), [evidence](execution_evidence_contract.md), [testing principles](testing_design_principles.md) |
| What can be saved? | [Artifacts](artifact_contract.md), [file conventions](file_save_conventions.md), [timestamps](timestamp_contract.md), [pain store](pain_store_contract.md) |
| What governs implementation style? | [Lean code defaults](lean_code_defaults.md) |
| How are explicit benchmarks isolated? | [Dispatch](rbench_dispatch_contract.md), [diary](rbench_diary_contract.md) |
