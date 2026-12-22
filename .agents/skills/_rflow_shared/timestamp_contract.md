# Rflow Timestamp Contract

All newly written rflow timestamps must use UTC RFC 3339 with millisecond precision:

```text
YYYY-MM-DDTHH:MM:SS.fffZ
```

Generate that value with the shared formatter instead of a language runtime's default serializer:

```text
python .agents/skills/_rflow_shared/scripts/rflow_timestamp.py
```

Readers accept only this canonical form. Whole-second, non-millisecond,
explicit-offset, and other timestamp encodings are invalid.

The same policy applies to workflow creation/update, worker observations,
material events, phase-gate checks, verification evidence, acceptance records,
and role-result timestamps. JSON schemas and semantic validation enforce the
same canonical form.
