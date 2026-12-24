# Task lifecycle and preference resolution

[Architecture](overview.md) · [User walkthrough](../getting-started/quickstart.md)

## From request to result

```mermaid
flowchart TD
    A[Request] --> B[rcreate]
    B --> C{Open decisions?}
    C -->|Yes| D[rclarify]
    D --> C
    C -->|No| E[Optional rrefine]
    E -->|Gaps| D
    E --> F[rfinalize]
    F -->|Prompt only| G[Finalized task]
    F -->|Save| H[rsavefinal]
    F -->|Explicit spec| I[Review exact diff]
    I -->|Approved| J[Publish and stop]
    G -->|Continue development| K[rplan]
    F -->|Automatic execution| K
    F -->|Forced direct execution| L[Save then rexec]
    K --> M{Execute?}
    M -->|No| N[Return plan or handoff]
    M -->|Yes| O[Selected execution owner]
```

The ordinary task definition flow ends with a finalized prompt. The nominal development flow adds `rplan --exec`. A preview returns a decision without creating planning artifacts. The save-and-plan shortcut saves first and delegates with execution disabled. A project definition can proceed only through reviewed publication. A managed feature can use the [staged path](../integrations/speckit.md) once approved.

## Why an option won

```mermaid
flowchart LR
    A[Built-in] --> B[Project global]
    B --> C[Project skill]
    C --> D[Personal global]
    D --> E[Personal skill]
    E --> F[Explicit invocation]
    F --> G{Policy and compatibility}
    G -->|Valid| H[Effective options]
    G -->|Invalid| I[Stop before side effects]
```

The diagram applies to configurable workflow flags. A personal global preference can override a project skill preference. Shared limits still bind. Use `rconfigrepo explain rfinalize --exec` to inspect the chosen source and forwarded options. For example, a direct preference scoped to `rfinalize` can change its destination while leaving a separate `rplan --exec` automatic.

The [flag resolver](../../.agents/skills/_rflow_shared/scripts/rflow_flags.py) parses explicit tokens and applies defaults. Delegation carries forward selected choices. Resume reuses saved settings. See [workflow defaults](../reference/settings.md#workflow-defaults).
