# Judge Result Reporting

Each criterion and check gets direct evidence and a structured status.
Each check also records its immutable evidence reference when present, whether
the result was reused, rerun, performed, or deferred, and a canonical reason
for every rerun.
Actionable findings include an ID, criterion ID, concise summary, and direct
observation. PASS is invalid when any required local item is absent,
unsatisfied, or blocked. A CI-stage item may be explicitly `not_run` only with
execution `deferred` and a named downstream gate in its direct evidence.
