# Where files go

[Documentation](../README.md) · [Settings](settings.md) · [Recovery](../guides/recovery.md)

Use `rconfigrepo show paths` to see the current roots. Substitute the configured roots in these examples. Trust the actual paths returned for an individual run.

| Artifact | Location or pattern | Owner and handling |
| --- | --- | --- |
| Team policy | `rflow.yml` | Review and share with the project. |
| Personal settings | `rflow.local.yml` | Keep ignored and untracked. |
| Saved task | `prompts/<topic>.md` | `rsavefinal` writes only the finalized prompt and avoids name collisions. |
| Cohesive plan | `prompts/<group>/plan-<topic>.md` | `rplan` can omit the group. Preserve the approved plan during execution. |
| Batch | `prompts/<group>/batch-<topic>/batch-index.md` | Includes source order, independence evidence and child plans in sibling files and folders. |
| Run state | `runs/<id>/run.json` under the reported owner folder | Inspect with `rstate`. Only the execution owner may advance the run. |
| Assignments and results | `assignments/` and `results/` in the run folder | Keep evidence bound to the same run and candidate. |
| Worktrees | `prompts/.rflow/wt/` | Retain until the owner confirms cleanup. |
| Pure project definition | `specs/project.md` | Optional, published after review. |
| Managed definition | `.specify/memory/constitution.md` by default | Replaces the pure definition as authority. |
| Managed index and stage | `prompts/flowspecs/<feature>/index.yml` and `prompts/specexec/` | Derived records, separate from approved source text. |
| Project readiness | `reports/project-readiness.yml` | Optional evidence references bound to the definition. |
| Lessons | `.runtime/rflow/lessons/` after fresh setup | Owner-controlled pain files. Inspect [defaults](settings.md) for older layouts. |

Changing a root affects future output. Existing records stay in place. Keep historic ignore rules and plan any migration separately.
