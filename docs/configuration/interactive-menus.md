# Interactive menus

[Documentation](../README.md)

## Keyboard menus

Install the repository's [Python dependencies](../../requirements.txt) in your
trusted environment. The full-screen menus use prompt_toolkit. Run one command
from the project root in a terminal where you control the keyboard.

| Command | What you can change |
| --- | --- |
| `python -B .agents/scripts/rinitrepo.py menu` | Environment, profile, model IDs and initial specification mode. Review setup, then continue to preferences. |
| `python -B .agents/scripts/rconfigrepo.py menu` | Workflow defaults, pain files, artifact paths, checks, limits and capabilities. Environment and models opens setup separately. |
| `python -B .agents/scripts/rinitproject.py menu` | Draft project scope, disciplines, technology readiness targets, environments, deliverables and review obligations. |

Use ↑/↓ to move, Enter to open a group or choose a value, and Esc to go back.
Home, End and Page Up/Down work on long lists. Ctrl-U clears a text field.
An asterisk marks an edit. Press **S** to review and select **Apply changes**
to save. Review starts on **Back to settings**. Ctrl-C discards pending edits.
An already confirmed setup remains in place when you close preferences.

For example, in `rconfigrepo` select **rfinalize → --route → direct**, press
**S**, check the destination and select **Apply changes**. Reopen the same
setting to reset it to the inherited value. **Preference scope** selects personal
or project defaults. Paths and policy always belong to the project. Finish
pending edits before switching scopes. Trusted verification commands and
existing library migrations stay in their dedicated review procedures.

For `rinitproject`, review the existing definition first. Choose **Propose
amendment** to edit it. **Print draft answers** outputs a source-bound
interview summary to your terminal. Give it to `rinitproject` in the same
checkout to continue the interview. Existing Markdown outside the structured
block still governs. No file is written or policy approved by this menu.

The Codex chat skill can show native choices when the client provides them
and numbered choices otherwise. Its tool session cannot take over your
terminal. For read-only inspection use `menu --json`, optionally with
`--group '*'` for a compact index or `--group rfinalize` for a specific group.
The older `rinitrepo.py wizard` and direct commands remain available.
