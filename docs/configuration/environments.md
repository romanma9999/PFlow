# Choose a client and model

[Documentation](../README.md)

## Choose one configuration

Enter **`rinitrepo`** in your assistant. Choose where you run RFlow and
which models to use. Review the assignments and confirm. Later,
`rinitrepo` defaults to keeping the current selection.

- **`rinitrepo show`** displays the active selection and requested roles.
- **`rinitrepo doctor`** checks core files, native profiles and the host
  capabilities reported to RFlow.

In a terminal use `python -B .agents/scripts/rinitrepo.py menu`, `show`
or `doctor`. On Windows you can use `.venv/Scripts/python.exe` as the interpreter.

See [available environments, profiles and role assignments](../reference/models.md) for bundled choices.

In the mixed profile Anthropic plans and reviews. OpenAI coordinates and
implements. The current model option (`inherit`) lets the client choose.
For custom assignments supply a default model ID and optional overrides by
role. Check the model actually selected in your client and each delegated
turn. The bundled cloud IDs are starting values. Keep credentials in the
client. RFlow never needs API keys in its YAML files.
