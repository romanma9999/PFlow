# Direct Evidence Reporting

Report exact changed files, check commands and outcomes, observed failures,
fix-cycle mode, auto decision and concise reason when applicable, selected and
completed cycle counts, criterion-level observations, blockers, and
residual risk. When the last available cycle changed files and no later clean
cycle ran, state that the repairs were not independently re-reviewed. For a
failed or blocked main pass in implicit auto mode, report `auto_decision=null`
and zero selected/completed cycles; do not invent a decision reason. For a
direct handoff, report the validated handoff digest and use the label
`direct development evidence`. Label main-pass and cycle checks as development
evidence; never represent them as a semantic verdict or accepted execution
evidence.

With `--verify`, add the exact immutable `rverify` result separately as
`terminal rverify verdict`, including its candidate identity and durable result
reference. Do not paraphrase findings or convert blocked/infrastructure results
to PASS. A successful `PASS`/`ACCEPT` supplies independent terminal review of
the final repairs, but it does not become `rexec`-authored acceptance or durable
`rexecplan` state.

Report useful operational observations or warnings only when present.
