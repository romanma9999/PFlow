# Install RFlow

[Documentation](../README.md) · [Next, choose a host](../configuration/overview.md)

Use this checkout directly, or copy the complete `.agents/skills/` tree including
both underscore-prefixed directories, `.agents/scripts/` and `.agents/config/`
to the root of your Git project. For a new project run `git init`. In an existing project, review
collisions, preserve unrelated files and merge the applicable guidance from
[AGENTS.md](../../AGENTS.md). Keep LF line endings for fixtures. Exclude caches, local
settings and runtime data from the copy. For Codex, include the [profiles](../../.codex/agents)
and merge [.codex/config.toml](../../.codex/config.toml) with your host settings.
Copilot and generic hosts can omit Codex files. Exclude all generated
`rflow-local-*` profiles when copying an installation.

**Choose your environment and models**

| Assistant prompt | Purpose |
| --- | --- |
| `rinitrepo` | Set up RFlow and select initial preferences |
| `rconfigrepo` | Inspect or change settings without reinstalling |
| `rinitrepo show` | See the active environment and role assignments |
| `rinitrepo doctor` | Check the installation and reported capabilities |

One environment is active per checkout. RFlow remembers your previous choices
in ignored `rflow.local.yml`. For Gemma, Laguna or Nemotron, choose VS Code
with GitHub Copilot and then select the corresponding profile. See the
[configuration guide](../configuration/environments.md).

For setup, validation and execution tools, use Python 3.11+ and the
[dependencies](../../requirements.txt) in a trusted environment. Merge them into
existing dependency management or install from this checkout. The example
assumes the RFlow requirements file is at your current root. In a copied
installation, point pip at the original requirements file or merge the
dependencies first. You can omit the human documentation directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B .agents/scripts/rinitrepo.py menu
python -B .agents/scripts/rinitrepo.py --validate
python -B .agents/scripts/refresh_skill_discovery.py refresh
python .agents/scripts/check_standalone.py
```

On Windows use `py -3 -m venv .venv` then substitute `.venv/Scripts/python.exe`
for `python`. Keep the virtual environment out of Git. Commit the installation
and create an initial project commit before Git-based execution. Review
configuration files and project commands before trusting them.

The menu previews changes before applying them. Ordinary setup creates no specification tree.

Verify the return from each step. A successful configuration check can still report unavailable or unknown host capabilities. Run `rinitrepo doctor` before requesting parallel work. See [setup problems](../troubleshooting.md).
