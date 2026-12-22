# Failure, Verification, and Cleanup

Classify worker loss from durable state, Git, and implementation worktree facts.
Classify judge loss from durable assignment/result state and detached checkout
facts. Reconstruct the failed resident logical role once; a repeated failure
terminates. Strict required-full judge rotation is recorded as replacement, not
failure recovery.

Reject malformed/mutated verdicts, stale bindings, rewritten, non-descendant,
non-linear, or merge-containing repair history, dirty role checkouts, and
duplicate transition publication. Recover a clean interrupted repair only when
its HEAD remains a merge-free linear descendant of the rejected candidate;
invoke recovery validation with `--worker-mode repair` for that assignment.
Acceptance requires the exact current candidate and canonical `PASS`/`ACCEPT`.
Persist terminal outcome before cleanup, remove only clean correlated worktrees,
and retain ambiguous evidence. Run-scoped verification assets remain available
through judge review. After terminal publication, remove only the declared
run-scoped inventory, verify those paths are absent, and verify the tracked
candidate is unchanged. Missing evidence, residual temporary assets, or an
unclean checkout blocks successful cleanup.
