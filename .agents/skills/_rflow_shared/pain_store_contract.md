---
canonical_path: .agents/skills/_rflow_shared/pain_store_contract.md
---

# Pain Store Contract

This file is the concise shared owner for runtime pain recording by rflow roles that execute or delegate agent work. It owns only qualification, canonical path resolution, one-shot record creation, record content, safety, Git-ignore and isolation behavior, path-only events, write-failure behavior, and current-invocation execution reporting.

## Qualification

Record an observation only when it is unexpected rflow, tooling, environment,
or orchestration friction, materially affected or unnecessarily complicated
execution, and would help rflow maintainers improve execution behavior. Do not
record normal task complexity, ordinary implementation bugs, expected test
failures, vague preferences, routine successful retries, or repository-specific
design disagreements.

Pain recording must not trigger remedy or recipe lookup, extra retries, special fix cycles, recovery injection, historical-store scanning, or any attempt to solve the pain beyond normal execution and verification. Similar pain observed by separate agents may produce separate files; never deduplicate by content.

## Canonical Store

The canonical store is the invoking or main workspace's
`.agents/skills/_rflow_env/` directory. The top-level execution role resolves
its absolute path once at entry, keeps it only in transient dispatch context,
and passes `PAIN_STORE_PATH` only to eligible delegated workers. Never serialize
the absolute path into assignments, results, `run.json`, handoffs, or judge
context. Delegated or isolated agents must write only to that canonical
directory, never to a worker worktree or alternate fallback, so records survive
worker cleanup.

Create the directory on demand and place records directly at `.agents/skills/_rflow_env/*.md`. Do not add an index, registry, manifest, nested pain directory, or other lifecycle machinery. Records are Git-ignored, human-owned runtime artifacts and must never be committed automatically. Canonical-store writes are a narrow isolation exception and do not weaken any other worker boundary.

## One Final Create-New Write

Keep a qualifying observation in transient agent context until its disposition is known, then create exactly one final Markdown file. Do not create an unresolved placeholder and later overwrite or revise it.

Use status `solved` only when a solution was applied and validated during the run. Suggested, attempted, or unverified solutions are `unresolved`. Before a blocked or terminal handoff, write the final unresolved record when possible.

Write with exclusive create-new semantics and never overwrite or revise an
existing record. On collision, generate another nonce. Use a filesystem-safe
name equivalent to
`YYYYMMDDTHHMMSSmmmZ-<role>-<run8-or-direct>-<safe-slug>-<nonce8>.md`,
where the slug is short, generic, and non-sensitive.

## Record Content and Safety

Keep each record short and human-readable, without front matter or a registry
schema. Use this shape:

```text
# <Concise title>

Source: <role, run, and cycle/part when available>
Status: solved | unresolved

Pain: <concise description>
Impact: <concise execution impact>
Resolution: <validated solution or "No validated solution was found.">
Evidence: <optional compact safe local references>
```

Include only:

- a concise title;
- execution source such as role, run, and part when available;
- status: `solved` or `unresolved`;
- a concise description of the pain and its impact;
- the applied and validated solution, or a short statement that no solution was found;
- compact local evidence references only when useful.

Never include raw prompts, transcripts, credentials, secrets, patient data, bulky logs, long command output, or sensitive or task-specific filename content.

## Path-Only Runtime Events

Applicable writer-owned runtime surfaces record only this creation fact in
`material_events[]`:

```json
{
  "type": "pain_file_created",
  "summary": "Pain file created",
  "refs": [".agents/skills/_rflow_env/<safe-name>.md"]
}
```

The event contains exactly `type`, `summary`, and `refs`; the fixed values are
`pain_file_created` and `Pain file created`; `refs` contains exactly one
normalized repository-relative direct-child Markdown path matching
`^\.agents/skills/_rflow_env/[A-Za-z0-9][A-Za-z0-9._-]*\.md$`. Absolute paths,
parent traversal, nested paths, payloads, status, evidence text, digests, and
additional properties are invalid. `execution_run.lifecycle.events[]` remains
reserved for resident execution transitions and never contains pain events.

Do not create runtime JSON solely for a pain record. Do not serialize pain
content, status, evidence, or non-canonical summaries into JSON or another
fallback artifact. A parent may idempotently mirror a child's validated
path-only creation fact into `execution_run.material_events` only for durable
operational accounting and current-invocation reporting. Pain events never
enter `artifact_refs`, criteria/check evidence, judge assignments, verdicts, or
semantic acceptance evidence.

## Write Failure

If the canonical file cannot be created, emit no creation event and surface the
failure as a concise blocker or verification failure. Do not write the record
to a worker worktree, alternate directory, runtime JSON payload, or prose
fallback. A required pre-terminal write failure blocks terminal completion. If
an immutable verdict or durable acceptance already exists, preserve it exactly
and report the later operational failure separately.

## Execution Reporting

Every `rexec` final response and every accepted, failed, blocked, resumed, or
batch-child `rexecplan` summary reports exactly the paths created during that
invocation by the owner/orchestrator and eligible workers:

- `Pain files created: None`; or
- `Pain files created:` followed by repository-relative paths.

Build the summary only from current-invocation path-only creation facts or
paths known directly by the invocation. On resume, capture the paths already in
`execution_run.material_events` at invocation start and exclude that baseline.
Do not scan or read the store and do not report pre-existing files. Sort and
deduplicate identical path references only while rendering; never treat path
rendering as content deduplication or an index.
