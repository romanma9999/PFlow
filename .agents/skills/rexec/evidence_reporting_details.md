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

Always append exactly one current-invocation section, including on failed or
blocked execution:

```text
Pain files created: None
```

or `Pain files created:` followed by sorted, unique repository-relative paths,
one per line. Aggregate only direct-owner creation events and validated
`rexec_review_cycle_result.material_events`; never scan or read the canonical
store. Pain paths are operational reporting only and never criterion, check,
artifact, candidate, or semantic-verdict evidence.
