---
canonical_path: .agents/skills/_rflow_shared/json_tooling_contract.md
domain: rflow_json_mechanics
load_tier: workflow_on_demand
---

# JSON Tooling Contract

`reditjson` is the canonical JSON mechanics engine. It classifies repository
JSON, validates current schemas and semantic-owner invariants, formats
deterministically, and atomically replaces complete documents. It never chooses
a transition, retry, verdict, candidate, acceptance result, integration result,
or cleanup disposition.

Each execution owner starts one resident worker and reuses it until explicit
shutdown. A plan owns one plan worker, a batch owns one batch worker, every
concurrent child owns one child-plan worker, and repeated direct execution JSON
operations may share one direct worker. The process imports the engine once and
caches compiled schema validators until schema source files change. It never
caches target documents or workflow decisions and has no idle expiry while its
owner remains active.

Startup requires an explicitly resolved compatible Python executable supplied
by explicit selection, `RFLOW_PYTHON`, environment.python, the legacy Codex environment or runtime file, or the active interpreter. Required modules are checked before worker or run
state is created. Selection from an unqualified `python` command is forbidden.

The worker is immutably bound to repository, execution kind, full run ID, run
folder, and central worktree namespace. One opaque owner token authenticates
the orchestrator. Role processes never receive it. Public requests cannot
change ownership or scope, and there are no role-specific grants or target
lists. Protected execution documents are limited to the bound run folder;
generic full-document replacements are limited to the bound worktree namespace.
Published run documents must repeat the same bound run folder and worktree
namespace. Completed role results are correlated against the live assigned Git
worktree or detached checkout before publication.

Explicit rbench action owners use execution kind `rbench`, full owner identity
from the controller assignment, and `.rbench` as both bound scopes. The public
assignment fixes the evidence target and correlation fields. The same worker
validates and atomically publishes the public handback schema; no second JSON
writer or dispatcher normalization is allowed.

Every replacement supplies the expected current digest and a deterministic
request ID. A repeated request whose desired digest is already durable succeeds
as a replay. After timeout or disconnect, probe the durable digest: matching is
complete, unchanged precondition permits one idempotent retry, and any other
digest stops the write. Ordered batches fail at the first rejected replacement;
earlier durable replacements remain committed.

Worker endpoint and immutable scope metadata stay under
`.runtime/tmp/reditjson/`. Durable run files and Git remain authoritative. A
replacement process for the same owner requires stale-process checks, matching
scope, valid `run.json`, and Git revalidation.
