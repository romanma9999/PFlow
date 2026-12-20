# Full and Delta Audit Procedure

For every audit, confirm assignment integrity, exact Git identity, and a clean
detached checkout. A full audit maps direct evidence to every criterion, runs
or reuses every required local check, explicitly defers only assigned `ci`
checks, validates all artifact obligations, and records canonical
findings. A delta audit correlates the prior immutable verdict, active finding
state, and exact cumulative previous-to-current commit diff, then determines
whether the final repair candidate resolves those findings without relevant
local regression or requires a complete audit.

Emit exactly one `judge_result` containing the canonical verdict and prove the
checkout remained unchanged.
