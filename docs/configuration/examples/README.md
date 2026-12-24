# Example configuration files

[Documentation](../../README.md) · [Setup](../overview.md) · [Compatibility](../compatibility.md)

These are version 1 examples for individual situations. Keep the original file paths for existing tooling. For a new installation start with `rinitrepo` and use `rconfigrepo` to change individual choices. Review existing settings before merging any example.

| Example | Destination | When to use it |
| --- | --- | --- |
| [Minimal](../../examples/minimal.yml) | Shared | Check fallback behavior with a minimal file |
| [Generic](../../examples/generic.yml) | Shared | Basic execution without multiple agents |
| [Codex](../../examples/codex.yml) | Shared | Limit execution to standard |
| [Copilot](../../examples/copilot.yml) | Shared | Configure the older Copilot adapter |
| [Opus and Sol](../../examples/copilot-opus-sol.yml) | Personal | Override role assignments for one checkout |
| [Laguna and Gemma](../../examples/copilot-laguna-gemma.yml) | Personal | Provide exact client IDs and sequential operation |
| [Advanced](../../examples/advanced.yml) | Shared | Require advanced capabilities without fallback |
| [Custom paths and checks](../../examples/custom.yml) | Shared | Reference an existing AGENTS.md and reviewed check commands |
| [Spec Kit](../../examples/speckit.yml) | Shared | Use an existing reviewed constitution under managed setup |

Shared files are `rflow.yml`. Personal settings use an ignored, untracked `rflow.local.yml`. Use `rconfigrepo validate` for the merged preferences and `rinitrepo doctor` for host checks. See [workflow examples](../preferences.md) for version 2.
