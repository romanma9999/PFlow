# Project interview

Use the smallest relevant subset. For an amendment revisit only changed
decisions and consequences. Explain abbreviations on first use.

1. Identify the application, mission, scope, interfaces, disciplines and
   critical technologies. Allow combinations and custom disciplines.
2. For each technology and the integrated system ask what was demonstrated,
   where, with which configuration and evidence. Accept unknown. Separate
   assessed readiness and approved readiness from targets. Never average
   subsystem levels. Define laboratory, relevant and operational environments
   in concrete terms (data, load, interfaces, hardware and conditions).
3. Ask for the next milestone target and ultimate target (integers 1–9,
   next ≤ ultimate). Explain adjacent levels and agree on measurable success
   criteria. A target means work to plan, never a claim of achievement.
4. Show a short, editable selection of applicable deliverables for the next
   milestone. Identify gaps against current evidence, including missing
   tests. For each confirm owner, scope, due gate, template or location,
   verification method, evidence, approvals and justified exclusions.
5. Ask about safety, standards and versions, regulatory and contractual
   duties at every level. Set independence, review and change authorities,
   failed or deferred test handling, release gates and TRL approval authority.
   Flag conflicts and missing decisions. Never waive mandatory duties.

## Readiness guide

Use [NASA NPR 7123.1D Appendix E](https://nodis3.gsfc.nasa.gov/displayDir.cfm?Internal_ID=N_PR_7123_001D_&page_name=AppendixE)
and the applicable hardware or software criteria. Describe adaptations to
non-flight operation. The last column contains editable RFlow suggestions,
not NASA document requirements. Carry forward applicable earlier obligations.

| TRL | Evidence to discuss | Suggested additions |
| --- | --- | --- |
| 1 | Observed basic principles | Reviewed research, assumptions |
| 2 | Formulated application and feasibility | Concept, preliminary requirements |
| 3 | Experimental proof of critical functions against predictions | Key requirements, experiment design and measured results |
| 4 | Component validation in the lab | Requirements, test plan and design, lab report, preliminary design and trace |
| 5 | Validation in a representative environment | Baselined design, requirements, test design, results, traceability matrix and risks |
| 6 | System or subsystem prototype demonstrated under realistic conditions | Interface controls, integrated prototype evidence |
| 7 | Prototype demonstrated in operational conditions | Operational tests and deployment procedures |
| 8 | Completed system qualified through tests and demonstrations | Full verification and validation, user, training and maintenance documentation |
| 9 | Successful actual operations | Operational performance records, maintenance and sustaining support |

## Tailor the selection

- Software: SRS, SDD, STPD, STR and RTM as defined in the shared contract.
  Consider unit, integration, system, performance, security and acceptance tests.
- Embedded: include software plus target hardware, timing, power, fault
  injection and hardware-in-the-loop tests where relevant.
- Electronics: consider schematics, parts, electrical limits, board bring-up
  and measured environmental or compatibility tests.
- Mechanical: consider drawings, tolerances, load analysis, materials,
  prototypes, inspection and endurance results.
- Multidisciplinary: combine applicable sets, resolve interface owners and
  cross-domain risks and define integrated acceptance independently.
- Research and other: agree on hypotheses, reproducibility, data rights,
  uncertainty and appropriate discipline-specific evidence with the owner.

Offer a small default set. Do not require unrelated software documents or
generate the proposed deliverables. For example, a lab controller moving
from TRL 4 toward 6 may need an interface agreement and representative
hardware tests even when the existing lab suite passes.
