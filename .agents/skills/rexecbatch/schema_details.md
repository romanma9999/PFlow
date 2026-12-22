# Batch State Shape

Use only `batch_run.schema.json` for execution batch state. Current writes
persist explicit parent `strict_judge`, `worker_model`, and `worker_effort`;
every compact child summary persists the same strict-judge value, and every
child cohesive run persists worker settings matching its parent batch. Embed
exact integrated judge references without a second semantic verdict field.
Child role exchanges and cohesive state remain in their canonical shared
schemas and child-owned run folders.
