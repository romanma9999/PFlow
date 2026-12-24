# Workflow options

Resolve once before side effects. For top-level prompts with settings or explicit
options, use the configured interpreter to run
`python -B .agents/scripts/rconfigrepo.py explain SKILL [option tokens]`.
Use only unquoted standalone options from the command, excluding examples,
quoted text, code blocks and task data. Pass argv directly, never a shell string.
Keep the original prompt text separate. For rexec parse the original invocation
with its direct runtime. Stop on invalid or duplicate options.

Python-free task definition still works. With no tools use built-in defaults
and explicit prompt options only. Never infer authority from unvalidated files.
If a requested operation requires execution tooling, stop before any side effect.

Order from lowest to highest is built-in, project global, project skill, personal
global, personal skill and explicit. A delegated operation keeps the originating
mode and supplied choices. Forward resolved non-built-in applicable options once,
including explicit false or auto. Do not reapply a nested execution default.
Resume uses persisted settings. Project policy and host authorization always apply.

- Boolean options support --no-NAME except --spec, which is always explicit and exclusive.
  --dry-run prevents writes and dispatch. An explicit preview suppresses configured exec.
  Reject explicit --exec with --dry-run. Use --no-dry-run --exec to override preview.
- --route auto uses the router. direct requires direct eligibility, single requires one
  plan and batch requires proof. No forced route silently falls back.
- --assurance auto preserves project rules. development requires direct development
  evidence. verify requires an independent verdict. accept and strict require durable
  acceptance. Only strict rotates the judge on required-full escalation.
- Compatibility spellings are --single for --route single, --verify for --assurance verify,
  --strict-judge for --assurance strict, --direct for --exec --route direct and
  --plan-exec for --exec --route auto. The once-retired rfinalize --exec now routes
  automatically unless configured. Flag this change for migrating users.
- Use --fix-cycles auto or a nonnegative count for direct work. Worker --model and
  --effort apply to planned implementation only. --max-concurrency limits batches.
  Reject incompatible explicit choices. Apply route-specific defaults only on that route.
- For rplan, retain the option tokens in the draft's workflow_options array (no task text).
  On delegation include the originating non-built-in routing and execution choices.
  Keep plan_group and plan_prefix in artifact naming only. After derivation use the
  exact returned command. Preview, validation and execution consume the same decision.
