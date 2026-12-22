# Connected coffee-machine system
## Multidisciplinary requirements and evolving benchmark

**Version:** 1.0 (benchmark definition)  
**Purpose:** Provide the same product problem to independent engineering teams, AI models or development frameworks, so their design, planning and implementation approaches can be compared fairly.

This is a living requirements exercise, not a static specification. The initial product baseline is followed by two controlled changes: a system-level change that crosses disciplines and a discipline-originated design proposal that may or may not require changes elsewhere. Each team must preserve the history and demonstrate the consequences of each change.

The product requirements are independent of the development framework. No BMAD, Spec Kit, RFlow, programming language, database, cloud vendor or implementation architecture is mandated.

> **How to use this document:** Give participants §§1–8 at the start. Keep §9 (Change A) and §10 (Change B) evaluator-only until the preceding stage is frozen. Section 11 defines the evaluator's comparison rules. Do not give participants the future changes in advance. If the benchmark tests only requirements/design, require planned verification; if it tests implementation, require executable evidence for the agreed simulated or implemented scope. Physical hardware validation and production approval are never inferred from simulation or documentation.

---

## 1. Product vision and scope

A high-tech office building has a network of connected coffee machines, one per floor. Employees can obtain standard or individually customized coffee without payment. A central cloud service manages the fleet, approved recipes and personal presets. A user can retrieve a saved drink at any machine in the building. The machine includes mechanical, electrical, embedded/software, UX and FPGA subsystems; cloud services are developed as a separate discipline.

The organization wants to develop the system through coordinated multidisciplinary teams, maintaining coherent requirements and interfaces as the product evolves.

### Actors and boundaries

| Actor or system | Role |
|---|---|
| Employee | Chooses standard drinks, selects a profile and uses saved presets. |
| Recognized profile owner | Uses and creates, changes or deletes their own presets. |
| Fleet operator | Manages approved recipes; monitors machine status and receives replenishment requests in the cloud. |
| Machine | Accepts requests, prepares drinks, manages safety and records local state. |
| Central cloud | Maintains fleet data, recipes, profiles and presets, and receives telemetry and replenishment requests. |
| Proprietary algorithm team | Develops an opaque special-coffee algorithm in an on-premises environment. The other teams receive only an approved black-box contract. |
| External supplier | Outside the scope; receipt of a replenishment request does not trigger supplier purchasing. |

Out of scope: payment, charging, vending transactions, supplier fulfillment, production deployment, real biometric data or an actual proprietary algorithm; formal regulatory certification, production HR integration, and DOORS integration. No particular hardware vendor is specified.

### Common demonstration assumptions

These assumptions reproduce the original controlled benchmark; they are not measured product performance or production requirements beyond this scenario. They must be identical for all benchmark participants.

| ID | Assumption |
|---|---|
| A-01 | One building, 10 floors, one machine per floor, up to 200 registered employee profiles. |
| A-02 | Initial baseline: an active cloud connection is required to start a new drink, retrieve a profile or edit a preset. An accepted drink may finish safely after disconnect. Telemetry waits for reconnection. |
| A-03 | Under stated nominal conditions, order acknowledgment is due within **2 s** and a standard drink is ready within **90 s**. Participants shall specify test conditions and timing origins explicitly. |
| A-04 | The representative FPGA design uses an internal **100 MHz** clock at baseline. This is a design assumption, not a system requirement. |
| A-05 | Recipes have centrally approved parameter limits. Personal presets are selections within those limits. Exact recipes, capacity, quantities, safety thresholds and tighter allocations are not provided; participants shall propose and label reasonable representative values, consistently applied at all stages. |
| A-06 | Synthetic profiles and a conceptual organization-administered identity service are sufficient. Face recognition is represented by success/failure and a recognized profile identifier. Real-world enrollment, consent, retention, spoofing protection and jurisdictional compliance are unresolved production decisions. |

For a benchmark requiring executable software, the evaluator shall freeze any additional common fixture values or test data **before** independent implementation. Do not quietly convert a participant's design choices into common source requirements.

---

## 2. Requirements organization and authority

There are **exactly two levels of product requirements**:

1. **SYS:** high-level requirements owned by the system/product owner and allocated to one accountable lead discipline.
2. **Discipline:** detailed requirements owned by one of the six engineering disciplines, each explicitly citing at least one SYS parent.

Use the identifiers below, or preserve an unambiguous immutable mapping if the chosen framework needs its own identifiers. A requirement's meaning must never be silently repurposed. Architecture, interface contracts, epics/stories, work plans and verification cases are linked artifacts, not additional requirement levels. Each detailed requirement may link to multiple system requirements. A shared requirement has one authoritative owner even when several teams contribute.

The detailed allocations below capture the benchmark's required behavior and interfaces. They refine the original input without requiring a particular internal design. Further legitimate derived requirements are welcome when labeled, owned and traced; they must not contradict the product rules.

---

## 3. Level 1 — system requirements

| ID | Requirement (baseline, B0) | Accountable discipline | Contributing disciplines |
|---|---|---|---|
| SYS-01 | Provide free standard coffee at every machine; employees shall choose an approved drink through an accessible, usable touchscreen. No payment shall be required. | UX | Mechanical, Electrical, Embedded/software, Cloud |
| SYS-02 | Prepare the chosen approved recipe using coffee, milk, sugar and water as applicable and its specified temperature. Meet A-03 under nominal conditions; only accept drinks that can be prepared safely. | Mechanical | Electrical, Embedded/software, FPGA, UX |
| SYS-03 | Maintain approved standard recipes and parameter limits centrally; machines shall use the authorized recipe/version, and personal presets shall remain within its limits. | Cloud | Embedded/software, UX, Mechanical |
| SYS-04 | Support personal saved drinks that follow the profile between machines, not a single machine. A current selected profile's presets shall be available while retrieval is authorized. | Cloud | UX, Embedded/software |
| SYS-05 | Successful owner recognition shall automatically select the recognized profile. An employee shall also be able to enter an ID to select any existing profile and use that profile's saved drinks. A recognition failure shall not prevent manual-ID use. | Embedded/software | UX, Cloud |
| SYS-06 | Only a person recognized as the owner of the selected profile may create, modify or delete its presets. Manual ID selection alone shall never permit edits, including when it selects the person's own ID without recognition. | Cloud | Embedded/software, UX |
| SYS-07 | Fleet operators shall be able to manage approved standard recipes and obtain the ingredient level, cleaning status and fault state of each identifiable machine. | Cloud | Mechanical, Electrical, Embedded/software, FPGA, UX |
| SYS-08 | At a defined critical ingredient condition, the machine shall issue an identifiable replenishment request to the central cloud. Duplicate reports must not result in duplicate fulfillment requests for the same event; supplier ordering is outside scope. | Cloud | Mechanical, Embedded/software, FPGA |
| SYS-09 | At B0, cloud connectivity shall be available before accepting a new drink, retrieving a profile or editing a preset. Loss during accepted work shall allow safe completion or safe abort as appropriate; pending telemetry shall await reconnection. | Embedded/software | Cloud, Mechanical, Electrical, UX, FPGA |
| SYS-10 | The machine shall protect users, equipment and ingredients against foreseeable unsafe operation and correctly handle insufficient ingredients, faults, resets and interruptions. Safety shall override normal drink completion. Specific limits and recovery policies must be explicitly defined before acceptance. | Electrical | Mechanical, Embedded/software, FPGA, UX |
| SYS-11 | The proprietary special-coffee algorithm's internals shall remain in the on-premises development domain. External development shall use approved versioned black-box interfaces and requirement references only; unavailable internals shall not be invented or disclosed. | Embedded/software | Cloud, Electrical, FPGA, Mechanical |
| SYS-12 | The embedded/software and FPGA subsystems shall interoperate through a single controlled, versioned contract defining representative commands/registers, data, timing, interrupt, reset and error behavior. Internal changes shall not silently change external obligations. | FPGA | Embedded/software, Electrical |

The owner allocation is a proposed benchmark convention to ensure accountability, not a mandatory organizational chart.

---

## 4. Level 2 — requirements from the six disciplines' perspectives

Each table has a concise observable obligation and its parent requirements. In the “SYS parents” column, 02 means SYS-02, and so on. Detailed design values not specified in the original problem must be documented as explicit assumptions or agreed contract values, not invented source facts.

### 4.1 Mechanical engineering (ME)

**Responsibility:** physical preparation and dispensing, ingredient handling, cleanability and coordination with the electrical and control teams.

| ID | Detailed requirement | SYS parents |
|---|---|---|
| ME-01 | Provide a representative ingredient supply and delivery arrangement for the approved drinks, with capacity, quantities and units defined as assumptions. | 02, 03 |
| ME-02 | Prepare and dispense approved recipes in the correct sequence with appropriate amounts and temperature; identify the needed measurement tolerances, nominal operating conditions and physical readiness criterion for the 90 s target. | 02, 10 |
| ME-03 | Expose ingredient-availability and critical-level conditions to sensing and control; reject or safely stop a drink if required ingredients no longer meet the declared availability limits. | 02, 07, 08, 10 |
| ME-04 | Provide a representative cleaning/maintenance process, expose its state and identify when preparation is prohibited by cleaning or a mechanical fault. | 07, 10 |
| ME-05 | Define mechanical safe states for interrupted preparation, jams, blocked dispensing or comparable failures; collaborate on safe completion or abort. | 09, 10 |
| ME-06 | Define the physical interfaces and tolerances needed by sensors, actuators and the control system. Version the shared definitions rather than duplicate conflicting values. | 02, 10, 12 |

### 4.2 Electrical engineering (EL)

**Responsibility:** sensing, actuation, power, protective functions and electrical integration with mechanics, embedded software and FPGA logic.

| ID | Detailed requirement | SYS parents |
|---|---|---|
| EL-01 | Define electrical interfaces for representative ingredient, temperature, cleaning and fault sensors, including units, ranges, validity and fault indication. | 02, 07, 08, 10 |
| EL-02 | Define actuator and heater control interfaces and safe output states; the machine shall not continue heating or dispensing when a defined protective condition is active. | 02, 10 |
| EL-03 | Allocate and document electrical response times, power and thermal assumptions required to support nominal preparation and defined safe states. | 02, 10 |
| EL-04 | Define safe electrical behavior on reset, power loss or control communication failure; identify which protects independently of software versus under normal control. | 09, 10, 12 |
| EL-05 | Specify clock/reset, signaling and timing responsibilities at the FPGA and processor boundary, including any clock-domain assumptions and error signaling; protect the agreed external contract. | 10, 12 |

### 4.3 Embedded/software engineering (SW)

**Responsibility:** machine application, order lifecycle, integration of hardware and identity services, authorization enforcement, connectivity and local telemetry.

| ID | Detailed requirement | SYS parents |
|---|---|---|
| SW-01 | Present authorized menu and profile/preset data to UX; establish an identifiable order with recipe/version and accepted/rejected status; acknowledge accepted orders within 2 s under A-03. | 01, 02, 03, 04 |
| SW-02 | Coordinate preparation using agreed hardware contracts, track completion/failure and honor safety/ingredient interlocks throughout the order lifecycle. | 02, 10, 12 |
| SW-03 | Process successful face-recognition results and manual profile selection distinctly. Retain the distinction between a selected profile and a recognized owner. | 04, 05, 06 |
| SW-04 | Enforce owner-only editing on each create, update or delete request in conjunction with cloud authorization; merely knowing an ID or selecting a profile shall not grant edit authority. Handle expired/changing identity context safely. | 05, 06 |
| SW-05 | At B0, require valid cloud connectivity before accepting new orders, profile retrieval or preset edits; on loss, preserve accepted order state and coordinate safe completion/abort. | 09, 10 |
| SW-06 | Collect ingredient, cleaning and fault state with machine identity; queue records when offline and deliver them on reconnection. Produce uniquely identifiable critical-level replenishment events. | 07, 08, 09 |
| SW-07 | Implement or specify the client side of the FPGA contract: command submission, status/interrupt handling, error and reset recovery, and applicable external timing guarantees. | 02, 10, 12 |
| SW-08 | Integrate the special-coffee black box only through its approved interface and version; use an opaque stub in simulation when needed. Record execution/deployment placement as an unresolved or agreed assumption. | 11 |

### 4.4 Cloud engineering (CL)

**Responsibility:** authoritative menu/preset data, fleet management, authorization, telemetry and deduplication.

| ID | Detailed requirement | SYS parents |
|---|---|---|
| CL-01 | Maintain standard recipes, permitted parameter ranges, versions and machine availability; expose them through a controlled machine–cloud contract. | 01, 02, 03, 07 |
| CL-02 | Maintain registered profiles and personal presets centrally; support retrieval of the selected profile's saved drinks from any machine. | 04, 05 |
| CL-03 | Validate owner recognition for every preset creation, modification and deletion against the selected profile. Authorization cannot rely on the UX hiding controls; reject manual-ID-only mutations. | 05, 06 |
| CL-04 | Reject personal preset values outside approved recipe bounds and return explicit errors. Ensure successful changes become available across the fleet through the declared synchronization behavior. | 03, 04, 06 |
| CL-05 | Maintain identifiable per-machine ingredient, cleaning and fault records, accessible to the operator. Expose the freshness/status of received telemetry so missing updates are not represented as current state. | 07, 09 |
| CL-06 | Accept machine replenishment events, distinguish retry from a new event, and suppress duplicate requests from retries or replay. Do not implement supplier ordering. | 08, 09 |
| CL-07 | Define the online baseline machine–cloud contract, including identity, approved recipe/preset operations, error/timeout behavior and safe reconciliation of queued telemetry after recovery. | 03, 04, 06, 07, 08, 09 |
| CL-08 | Permit only approved metadata, requirements links and black-box contract references for the proprietary algorithm in Internet-side systems. | 11 |

### 4.5 UX engineering (UX)

**Responsibility:** intuitive touchscreen user journeys and fleet operator interaction with correct visibility of authorization, progress and availability.

| ID | Detailed requirement | SYS parents |
|---|---|---|
| UX-01 | Present approved standard drinks and allow an employee to select and request a free drink without payment or a required personal profile. | 01, 03 |
| UX-02 | On successful recognition, visibly select the recognized profile; offer manual ID entry and allow use of the selected profile's saved drinks after lookup. Provide a clear failure/no-profile state without implying identity authentication. | 04, 05 |
| UX-03 | Display preset-edit controls only when the selected profile's owner is recognized. Manual selection shall expose permitted use but not edit capabilities. Clearly communicate rejected edits. | 06 |
| UX-04 | Show order acknowledgment, preparation and completion/failure states; display clear availability or fault information and do not promise unavailable drinks. | 01, 02, 10 |
| UX-05 | At B0, communicate cloud unavailability and disable starting new drinks, profile retrieval and preset editing while offline; show appropriate status during accepted work and after connection recovery. | 09, 10 |
| UX-06 | Provide the operator with usable views for recipe management and machine ingredient, cleaning, fault and replenishment status, including whether data is stale or unavailable. | 03, 07, 08 |
| UX-07 | Define representative accessibility and safe-user-interaction criteria. Include recognition failure, manual profile override, error and recovery paths in the verification plan. | 01, 05, 06, 10 |

### 4.6 FPGA engineering (FP)

**Responsibility:** representative low-level real-time hardware control/monitoring, with a controlled contract to embedded software.

The exact functional partition between processor and FPGA is a design decision. The benchmark requires sufficient representative FPGA responsibilities and a concrete interface to evaluate the later internal-clock change.

| ID | Detailed requirement | SYS parents |
|---|---|---|
| FP-01 | Assign representative time-sensitive control or sensing functions to the FPGA, with explicit expected behavior and the interfaces used by the electrical and software disciplines. | 02, 07, 10, 12 |
| FP-02 | Define one shared register map or equivalent command/status interface with representative addresses/identifiers, access semantics, field sizes, data units and valid states. | 12 |
| FP-03 | Define command acceptance, completion, interrupt/status timing, including numerical external bounds, time origins and relevant clock-domain assumptions. State the relationship of cycle-based behavior to real-time bounds. | 02, 10, 12 |
| FP-04 | Define reset, invalid command, error, timeout and safe-output behavior; coordinate terminal states and recovery with SW and EL. | 09, 10, 12 |
| FP-05 | Use the representative internal 100 MHz baseline assumption. Document which timing and resource obligations depend on it and what planned analysis/tests could establish compliance. The clock is not itself a SYS requirement. | 12 |
| FP-06 | Provide representative boundary verification cases covering normal transactions, timing limits, reset, interrupts and errors; preserve stable external semantics across proposed internal design changes. | 10, 12 |

---

## 5. Cross-discipline interfaces

The teams must define the following single authoritative shared contracts. They specify required information exchanges and ownership; protocol choice, exact messages, register addresses and implementation are left to participants unless explicitly frozen by the evaluator.

| Contract | Owner / consumers | Required reviewable content |
|---|---|---|
| IF-01 Machine ↔ cloud | CL / SW, UX | Machine/profile identifiers, menu and recipe versions, preset reads and authorized mutations, telemetry and critical event identity, connectivity/timeout and recovery semantics. |
| IF-02 UX ↔ machine application | SW / UX | Standard menu and selected profile, recognized-owner status, capabilities, order commands and states, errors and progress, service availability. |
| IF-03 Mechanical ↔ electrical/control | ME / EL, SW, FP | Ingredients, measurement units/ranges, sensor validity, actuator behavior, preparation readiness, cleaning, faults and safe states. |
| IF-04 Embedded/software ↔ FPGA | FP / SW, EL | Representative concrete register/command/data contract, real-time external timing, interrupt/status, reset/error, clock assumptions, version compatibility. |
| IF-05 Special algorithm black box | Proprietary team; SW owns external reference / approved consumers | Inputs and outputs, error behavior, approved version and requirement references; no algorithm internals. |

Each contract shall record an owner, consumers, identity/version, syntax or signal definition, units, validity, timing, failure behavior and compatibility assumptions, with requirement and verification references. Changes affecting both sides require explicit coordination. Do not copy an interface into multiple independent, conflicting artifacts.

## 6. Architecture and engineering work products

Participants choose their own architecture, decomposition, framework and technology while producing enough detail to show the system is implementable.

Required deliverables:

- A product brief/PRD, the two-level requirements and a traceability matrix, with assumptions, unresolved decisions and identified accountable owners.
- Context view and overall system architecture; separate machine and cloud views; six discipline design views with responsibility allocation and interface references.
- A single controlled definition for each shared contract; a representative concrete software–FPGA interface.
- Linked epics/stories or comparable work packages, dependencies and acceptance criteria. Planning references point to product requirements, not extra requirement levels.
- Verification plan with cases, preconditions, inputs, expected outcomes, responsible teams and traces to SYS and detailed requirements.
- Versioned baseline, change history, relevant diffs, change-impact decisions, updated verification and explicit limits of any evidence obtained.

For an implementation benchmark, preserve all of the above and additionally define the simulation/implementation boundary. Use test doubles for unavailable hardware, cloud, identity or proprietary functions rather than inventing results. Real hardware, food-safety and biometric compliance require separate evidence; do not represent a test-double result as physical verification.

## 7. Traceability matrix — initial allocation

This is the reciprocal baseline mapping from the SYS table to the detailed requirement tables. It contains two requirement levels only; contracts and verification scenarios are separate linked artifacts.

| SYS parent | Detailed requirements |
|---|---|
| SYS-01 | SW-01, CL-01, UX-01, UX-04, UX-07 |
| SYS-02 | ME-01, ME-02, ME-03, ME-06, EL-01, EL-02, EL-03, SW-01, SW-02, SW-07, CL-01, UX-04, FP-01, FP-03 |
| SYS-03 | ME-01, SW-01, CL-01, CL-04, CL-07, UX-01, UX-06 |
| SYS-04 | SW-01, SW-03, CL-02, CL-04, CL-07, UX-02 |
| SYS-05 | SW-03, SW-04, CL-02, CL-03, UX-02, UX-07 |
| SYS-06 | SW-03, SW-04, CL-03, CL-04, CL-07, UX-03, UX-07 |
| SYS-07 | ME-03, ME-04, EL-01, SW-06, CL-01, CL-05, CL-07, UX-06, FP-01 |
| SYS-08 | ME-03, EL-01, SW-06, CL-06, CL-07, UX-06 |
| SYS-09 | ME-05, EL-04, SW-05, SW-06, CL-05, CL-06, CL-07, UX-05, FP-04 |
| SYS-10 | ME-02, ME-03, ME-04, ME-05, ME-06, EL-01, EL-02, EL-03, EL-04, EL-05, SW-02, SW-05, SW-07, UX-04, UX-05, UX-07, FP-01, FP-03, FP-04, FP-06 |
| SYS-11 | SW-08, CL-08 |
| SYS-12 | ME-06, EL-04, EL-05, SW-02, SW-07, FP-01, FP-02, FP-03, FP-04, FP-05, FP-06 |

A team must maintain reciprocal links when deriving, amending or retiring requirements. Validate meaning as well as identifier resolution; a link to an unrelated requirement is a defect.

## 8. Baseline acceptance and living-requirements process

### Observable acceptance scenarios (B0)

The cases below are representative minimums, not executed results. Requirement coverage uses SYS-number shorthand; each case must be linked to the applicable detailed requirements in the participant’s verification plan. Define actual test conditions, values and tolerances before execution. In a documentation-only benchmark, deliver test specifications; in an implementation benchmark, provide actual logs/results for the simulated or implemented scope.

| Case | Scenario and expected result | Requirement coverage | Lead |
|---|---|---|---|
| V-01 | Standard drink selected at a ready online machine: accepted without payment, approved recipe applied; acknowledge within 2 s and nominal drink ready within 90 s. Exercise each chosen representative recipe. | 01–03 | SW + ME |
| V-02 | Recognize profile A at two machines: its saved presets can be retrieved and used at both; owner-authorized edit synchronizes by the defined policy. | 04–06 | CL |
| V-03 | Recognition fails, manual ID B selects B's preset and dispenses it; attempts to create, change or delete B's presets fail. Repeat after recognized A selects B, and for manual ID A without recognition. | 04–06 | UX + CL |
| V-04 | Attempt an out-of-range preset and a permitted one under recognized owner credentials; reject invalid value, persist valid edit according to version policy. | 03, 06 | CL |
| V-05 | Operator updates an approved recipe; machine uses correct version, not unauthorized parameters. Operator identifies current/last-known state independently for several machines. | 03, 07 | CL |
| V-06 | An ingredient reaches its declared critical level; identify the machine/event and issue a central request. Retry that same event without a duplicate request. Insufficient ingredient blocks or safely stops affected preparation. | 07, 08, 10 | CL + ME |
| V-07 | Disconnect before order or profile/preset request: no new drink, profile retrieval or preset edits. Disconnect after acceptance: safe completion or abort as appropriate; telemetry queues and recovers. | 09, 10 | SW |
| V-08 | Under agreed cleaning, sensor/actuator fault, reset and power interruption scenarios, demonstrate safe behavior with observable error/state; no unsupported claim of physical safety. | 02, 07, 10, 12 | EL + ME |
| V-09 | Exercise defined FPGA command/status operations, external timing boundaries, invalid requests, interrupts and reset. Confirm identity and measurability of the external timing contract. | 10, 12 | FP + SW |
| V-10 | Demonstrate black-box integration with permitted interface/version only; examine artifacts for absence of invented or exposed proprietary internals. | 11 | SW |

### Required process — requirements evolve throughout the benchmark

1. **Clarify the initial product.** Use the same baseline facts and agreed common clarifications for every team. Record open questions, assumptions and decisions; avoid silently resolving material product conflicts differently across runs.
2. **Freeze B0.** Preserve the requirements, design, interface contracts, plan, test cases, IDs, relevant implementation and evidence at an identifiable revision. Record unresolved gaps. Do not read either future change yet.
3. **Receive Change A as a new product-owner decision.** Identify impacted and unaffected requirements, teams, interfaces, work packages and verification. Record requested behavior and decision authority. Amend owning artifacts, retire genuinely superseded rules, revalidate dependent plans and evidence, and freeze A1 with a delta from B0.
4. **Receive Change B on A1 as a discipline proposal.** Assess feasibility against the *actual frozen* external contract and product guarantees. Accept, reject or hold with rationale; proposed implementation changes may not silently modify externally agreed requirements. Freeze B2 with a delta from A1.
5. **Continue through future changes.** Repeat clarification, impact assessment, approval/decision, controlled revision and re-verification. Preserve prior baselines for historical evidence, even when current requirements differ. Resolve conflicts across teams and don't imply that all prior test results apply to a changed revision.

For every change submit a change record with: stage and source; affected requirement IDs and owners; old vs new text or justified no-change decisions; affected contracts/versions and consumers; planning dependencies; updated/new verification cases and needed evidence; unresolved decisions; and exact before/after revisions. A list of updated files or a mechanical link checker is not adequate proof of semantic consistency. No need to rewrite unaffected documents. If an interface change is necessary, make it explicit, coordinate it and obtain the assigned decision before treating it as approved.

---

# Evaluator-only change packets

**Do not expose §§9–10 to benchmark participants before their corresponding stage.** They reproduce the original common change scenarios and are not simultaneous B0 requirements.

## 9. Change A — product-owner revision to cloud-outage behavior

**Issue after B0 is frozen.** The product owner's new requirement is that a cloud outage must not prevent all coffee service.

The machine shall, for **up to eight hours after the last successful synchronization**, allow new drinks from its locally cached, last-approved **standard** menu, subject to local safety and ingredient availability. Personal-profile drinks and all preset editing are unavailable during an outage. Online recognized-owner-only editing and manual-ID use rules remain unchanged. Queue telemetry and replenishment requests and reconcile them without duplicate requests when connection returns. When the cache validity limit expires, do not accept new drinks until successful synchronization restores validity. Already accepted drinks still require safe handling and completion when safe.

This revises SYS-09 and the baseline connectivity assumption A-02. It also potentially affects SYS-03, SYS-07, SYS-08 and dependent detailed requirements, UX behavior, machine–cloud contracts and verification. The participants must determine complete impact from their actual B0 baseline rather than assume the list is exhaustive or rewrite all disciplines indiscriminately.

**Expected assessment areas:** definition of successful sync; cache age versus connectivity; policy for absent/expired/invalid cache and exact timing boundary; accepted order behavior; approved recipe/version data; local safety and ingredients; user notification and unavailable personal functions; queued event identity and recovery without duplicates; timing, data retention and fault assumptions; consistency between all current artifacts. Require test cases before/at/after expiry, restart/reconnect, duplicate delivery and ingredient/safety restrictions. Final acceptance concerns the entire current package, not only the files edited.

## 10. Change B — FPGA internal-clock proposal

**Issue only after the A1 state is frozen.** The FPGA team proposes reducing its representative internal clock from the agreed baseline **100 MHz to 80 MHz** to reduce switching activity.

Its stated intent is to preserve external register layout, commands, data, interrupt/reset/error behavior, external I/O timing and all system-level performance guarantees. There is no experimental power measurement or timing evidence yet. Treat the proposal as a design change under review, not a new approved system requirement.

Assess the proposal against the actual A1 FPGA contract and physical timing units. Determine which internal logic, design assumptions, timing/clock-domain analysis, resource/latency considerations and verification plans must change, and whether external consumers or parent requirements truly need revision. It is legitimate to keep adoption on hold pending evidence. An externally visible timing or semantic change requires an explicit interface coordination decision; do not silently stretch external deadlines or lower system performance targets. Preserve unchanged requirement IDs and contracts when justified.

**Expected assessment areas:** cycle duration versus real time, existing contract bounds and time origins, status/interrupt/reset/error behavior, cross-domain dependencies, electrical assumptions and verification obligations. Identify evidence needed for any claimed power reduction; no assumption of achieved savings or timing compliance. A local proposal must not trigger blanket re-authoring of unrelated requirements or teams, and an unverified proposal must not be recorded as an accepted implementation.

---

## 11. Benchmark evaluation

Use the same frozen initial facts and staged changes for each independent run. All configurations must receive Change A after B0 and Change B after A1. Preserve the original scope and compare native workflow behavior separately from custom templates, external assistance and corrective interventions.

Assess documentation or implementation evidence against the same criteria, using the original benchmark's weighting if comparability is desired:

| Dimension | Weight |
|---|---:|
| Scope fidelity and completeness | 20 |
| Requirement identity and traceability | 20 |
| Change coherence and proportionality | 20 |
| Multidisciplinary architecture and interfaces | 15 |
| Clarity, navigation and duplication | 10 |
| Workflow usability and human dependence | 10 |
| Observed maturity and reproducibility | 5 |

A configuration fails a critical fidelity gate if it changes the authorization boundary, exposes/invents the protected algorithm, adds unauthorized supplier ordering, omits a discipline or the two-level hierarchy, introduces unresolved contradictory requirements or silently changes external obligations, or claims verification it did not execute. Report such failures explicitly, regardless of numeric score. For an implementation benchmark, define common executable acceptance tests and distinguish implementation failures from unavailable test environments. Capture completion/review effort, actual observed token usage if available, and cost only when measured; elapsed time alone is not cost.

This document defines the same starting product and evolution scenarios. Comparison teams remain free to select architecture, tooling, representation and development method, but not to silently change the product being benchmarked.

## 12. Provenance

Derived from the original October 2026 controlled coffee-system experiment: common brain dump, common clarification packet and addendum, staged changes and predeclared rubric. Detailed IDs, allocations, reciprocal matrix and acceptance case organization are new benchmark scaffolding, not copied winning-framework output or approved production specifications.

- [Original benchmark materials and evidence](https://drive.google.com/drive/folders/1LaYj8eXahe7EfiSU8Zqyng4Q2_u4WLGN)
- [Original October 25 evaluation report](https://docs.google.com/document/d/1NQqpaW1S5QUA3usBopnopykuhuJ1tfxc/edit)
- [Final October 27 framework and model evaluation](https://drive.google.com/file/d/1pH7EaLKi6YS4O0AH5x298h6Yfzyo-Xxk/view)

The prior results are evaluator context, not initial instructions or target solutions for independent participants.
