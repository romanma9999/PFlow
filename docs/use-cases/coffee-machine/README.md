# Equipment documentation use case for the architecture review

Can a team use ordinary RFlow prompts to create and maintain the engineering documents for a connected coffee machine? Assess this in two independent repositories, one using pure RFlow and the other using RFlow + Spec Kit. Use the same product inputs and acceptance rules in both.

The [original benchmark, version 1.0](Coffee_Machine_Benchmark_Requirements.md) is the authority for this exercise. This guide defines what the architecture reviewer should demonstrate. Keep the example outside project configuration and live specification discovery.

## Separate the review from a benchmark run

The architecture reviewer can read the full source to assess the design. In a scored run the evaluator must supply only §§1–8 initially, release §9 after freezing B0, and release §10 after freezing A1. Keep §§11–12 with the evaluator. Give participants isolated workspaces without the complete evaluator file, repository history or earlier review findings. A reviewer who has seen the future changes cannot serve as a blind participant.

## What the review should produce

For each mode show the prompts a product owner would use, a proposed document tree, and a table mapping the following deliverables to paths, owners, inputs, revision identifiers and validation steps. Identify which outputs are supported today, which require manual work and which need new framework capabilities.

| Engineering deliverable | Minimum content to demonstrate |
| --- | --- |
| Product brief and requirements | Preserve §§1–4, including assumptions, open decisions, 12 SYS requirements and 40 detailed requirements. Keep exactly two levels. Preserve IDs or provide an immutable mapping. |
| Discipline and system views | Show system context, machine and cloud architecture, and the responsibilities of mechanical, electrical, embedded/software, cloud, UX and FPGA teams. Record units, bounds and assumptions where relevant. |
| Controlled interface documents | Give IF-01 through IF-05 one authoritative definition each. Identify owners, consumers, versions, timing, failure behavior and compatibility. Keep the proprietary algorithm opaque. |
| Traceability and work plan | Reconcile detailed parents with the reciprocal matrix in §7. Connect requirements to contracts, dependent work packages and tests. Keep plans, stories and tests outside the requirement hierarchy. |
| Verification plan | Map V-01 through V-10 to detailed obligations, leads, preconditions, inputs, expected observations, tolerances and required evidence. Distinguish proposed tests, simulated observations and physical measurements. |
| Revision and change records | Show how to freeze B0, A1 and B2. For each transition identify the decision authority, changed and unchanged obligations, affected consumers, required rechecks and gaps. Retain evidence against its original revision. |

## Work through one equipment example

Use SYS-12 to connect the FPGA, embedded/software and electrical views. Include a short illustrative excerpt of the IF-04 interface document and a linked V-09 verification case. Trace FP-03, SW-07 and EL-05 in both directions through the contract. Show who owns the external deadline, when timing starts and ends, how the units are interpreted and what observation would fail the check. Label any proposed values as design assumptions. Keep the internal clock assumption distinct from the external guarantee.

For each controlled change, show a sample change record based on the preceding frozen revision. Explain how the design distinguishes a product-owner revision from a discipline proposal awaiting a decision. Show how an unaffected document can retain its revision and when earlier evidence needs to be replaced. Apply the critical fidelity rules in §11 before discussing scores. A design walkthrough provides no measured benchmark result, physical safety validation or production approval.

## Migration and provider independence

Use a copy of the pure RFlow baseline to illustrate the proposed repository-wide migration. Show how to detect lost identifiers, missing parent links, altered units, duplicated contracts and unsupported content before switching. Explain how the thin abstraction layer preserves these relationships independently of the provider's file format. In particular, check whether the current importer can represent the benchmark's tables and identifiers directly. Document any conversion required and how its fidelity would be checked.
