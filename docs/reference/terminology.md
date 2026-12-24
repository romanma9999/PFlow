# Terminology

[Documentation](../README.md) · [Skill reference](skills.md)

| Term | Meaning in RFlow |
| --- | --- |
| TDF | Task Definition Flow. Create, clarify as needed, optionally refine, then finalize. |
| NDF | Nominal Development Flow. Follow task definition with `rplan --exec`. |
| PIF | Project Initialization Flow. Define project-wide policy through a reviewed specification change. |
| Route | Direct handoff, one cohesive plan or one independent batch. |
| Cohesive plan | One unit of work with a shared task, candidate and acceptance decision. |
| Batch | Independent child plans integrated in a declared order and reviewed together. |
| Assurance | The type of evidence a workflow requests. Eligibility depends on the route and policy. |
| Candidate | The exact implementation under review, identified by Git and recorded evidence in durable runs. |
| Judge | An independent reviewer of an assigned candidate. The orchestrator owns acceptance. |
| FlowSpec | Derived index linking approved sources to chunks and plans. |
| SpecExec | Staged execution of managed plans in dependency order. A wave can include independent children. |
| TRL | Technology readiness level. A target, an evidence-based assessment and an approval are separate facts. |
| Pain file | A stored lesson from work. Recording and retrieval have separate controls. |
| Effective value | The result after merging applicable defaults and explicit choices within project policy. |
