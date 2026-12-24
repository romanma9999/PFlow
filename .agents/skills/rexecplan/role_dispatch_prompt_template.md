# Resident Role Turn Carriers

## Worker assignment carrier

Create, reactivate, or reconstruct `rflow_executor` as specified by the durable
assignment lifecycle. Initial creation uses zero inherited history; ordinary
later turns reactivate the same resident worker.

- Workspace path: `{workspace_path}`
- Assignment path: `{assignment_path}`
- Assignment SHA-256: `{assignment_sha256}`
- Expected profile: `rflow_executor`

Use Workspace path as workdir. Verify the immutable assignment and return the structured result only to the owner.

The orchestrator applies the run's durable worker model and effort directly to
initial creation or reconstruction. They are intentionally absent from this
carrier and every assignment/result payload. Ordinary reactivation retains the
resident worker's existing runtime settings.

## Judge assignment carrier

Create, reactivate, replace, or reconstruct `rflow_judge` as specified by the
durable assignment lifecycle.

- Workspace path: `{workspace_path}`
- Assignment path: `{assignment_path}`
- Assignment SHA-256: `{assignment_sha256}`
- Expected profile: `rflow_judge`

Use Workspace path as workdir, verify the immutable assignment, and load the
stable judge profile. No executor-only out-of-band values or additional
operational context are authorized. Return only to the orchestrator; no
peer-role channel or unrecorded context is authorized.
