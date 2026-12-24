# RFlow changes

## Offline manual

- Added `RFlow-Documentation.html` with local search, expandable flowcharts, sortable references, themes and printing. The [maintenance guide](docs/architecture/maintenance.md#build-the-offline-manual) covers regeneration and checks.

## Documentation restructure

- Added a [task-oriented index](docs/README.md), generated reference tables and an optional agent contract index.
- Retained the earlier [configuration](docs/configuration.md), [project initialization](docs/project-initialization.md) and [Spec Kit](docs/speckit.md) pages for existing bookmarks. Example YAML files retain their original paths.

## Keyboard menus · 1dfd2c0

- Added interactive terminal menus for repository setup, preferences and project decisions. Refresh Python dependencies for prompt_toolkit. Project answers remain drafts.

## Workflow preferences · 032aa8c

- Added `rconfigrepo`, project and personal defaults, lesson controls and configurable routing.
- `rfinalize --exec` selects a route automatically by default. To preserve direct delegation use `rfinalize --exec --route direct`. See [migration and overrides](docs/configuration/preferences.md).
