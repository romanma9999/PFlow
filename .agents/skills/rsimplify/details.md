---
canonical_path: .agents/skills/rsimplify/details.md
---

# rsimplify Details

Load this file only when a `rsimplify` execution needs pattern examples or
deeper review heuristics. `_rflow_shared/lean_code_defaults.md` owns lean-code
policy; `SKILL.md` owns invocation, authority, approval, execution, and output.

## Controlled Semantic Changes

Classify each candidate before editing:

- A behavior-preserving cleanup changes expression or structure without changing inputs, outputs, side effects, ordering, validation, errors, warnings, compatibility, or edge cases.
- A semantic delta intentionally changes one or more of those observable behaviors to satisfy an applicable lean default.
- Behavior outside the identified semantic delta remains unchanged.

An explicit `rsimplify` invocation authorizes an in-scope semantic delta only
when it is consistent with user requirements and repository authority. If the
delta conflicts with or requires changing that authority, make no repository
edits and use the `approval_required` gate in `SKILL.md`.

For every intentional semantic delta, identify the before/after contract and
the directly affected tests. Update those tests to the authorized behavior
without weakening unrelated assertions or coverage.

## Repository and Boundary Discovery

Before choosing a change:

1. Read governing instructions and applicable authoritative specs.
2. Inspect callers, callees, neighboring implementations, tests, and the current worktree diff.
3. Identify performance, platform, compatibility, or historical constraints that remain authoritative.
4. Match established naming, error, import, function, and type conventions unless a higher-precedence requirement directs otherwise.

Treat a validation check as a possible redundant internal guard only when the
value has already passed a canonical boundary and cannot be invalidated before
use. Preserve checks that protect user or external input, security, filesystem
access, destructive operations, configuration parsing, or another real trust
boundary. When ownership is uncertain, discover the governing contract rather
than inferring that the check is redundant.

## Operational Process

### Understand the target

Answer these before editing:

- What responsibility does the target own?
- What calls it, and what does it call?
- Which inputs and outputs are authoritative?
- Which errors, warnings, side effects, ordering, and compatibility behavior are observable?
- Which tests and specs own those behaviors?
- Which proposed changes are behavior-preserving and which are semantic deltas?

If the target or authority cannot be understood well enough to classify a
change, use clarification or report `blocked` instead of guessing.

### Identify candidates

Use this catalog as diagnostic signals, not mechanical rewrite rules. Apply a
pattern only when an applicable lean default supports it and the result is a
net simplification in the repository's context.

| Pattern                  | Signal                                  | Candidate change                                                         |
| ------------------------ | --------------------------------------- | ------------------------------------------------------------------------ |
| Deep nesting             | Control flow is hard to follow          | Use guards or a focused helper when they clarify the operation           |
| Mixed responsibilities   | One function owns unrelated operations  | Separate only the responsibilities that have distinct active ownership   |
| Nested ternaries         | Readers must hold a mental stack        | Use a clear branch or lookup                                              |
| Opaque boolean flags     | Call meaning is difficult to see        | Use an established options pattern or clearer operation names            |
| Repeated conditionals    | The same check is duplicated            | Reuse an existing predicate or extract one when it removes real repetition |
| Generic names            | Names hide the represented value        | Rename within scope to express actual meaning                            |
| Misleading names         | Names hide mutation or side effects     | Rename to reflect observable behavior                                    |
| What-only comments       | Comments restate obvious code           | Remove them after preserving useful rationale                            |
| Duplicated logic         | The same operation has multiple owners  | Reuse the canonical operation or helper                                  |
| Dead code                | Code has no reachable or referenced use | Remove it after confirming no dynamic or governed use                    |
| Empty wrapper            | A wrapper adds no policy or naming value | Call the canonical operation directly                                   |
| One-strategy abstraction | Extensibility has no active requirement | Use the direct implementation when authority permits                     |
| Redundant internal guard | A canonical boundary already owns it    | Remove only after confirming no intervening trust boundary               |

### Apply and verify

Apply one coherent, reviewable set of changes at a time when risk is
meaningful. For behavior-preserving cleanup, a failing behavioral test usually
means the cleanup is incorrect. For an authorized semantic delta, update only
the expectations that represent the changed contract and retain direct
coverage of meaningful boundaries.

Compare before and after:

- Is the result easier to understand without hiding active constraints?
- Does it follow established repository patterns?
- Is every semantic change explicitly identified and authorized?
- Are specs, tests, and discovery artifacts aligned when required?
- Is behavior outside the authorized delta unchanged?
- Is the diff limited, coherent, and reviewable?

Undo or revise a change when it adds indirection, obscures behavior, or cannot
be verified proportionally.

## Language-Neutral Examples

These examples illustrate candidate transformations only; repository context
and authority decide whether they apply.

### Remove an unnecessary async wrapper

```text
Before:
async function load_record(id)
    return await repository.find_by_id(id)
end

After:
function load_record(id)
    return repository.find_by_id(id)
end
```

### Replace redundant boolean return

```text
Before:
function is_valid(input)
    if has_minimum_length(input) and below_maximum_length(input)
        return true
    end
    return false
end

After:
function is_valid(input)
    return has_minimum_length(input) and below_maximum_length(input)
end
```

### Replace nested conditionals with guards

```text
Before:
function process(data)
    if data is not missing
        if is_valid(data)
            if has_permission(data)
                return do_work(data)
            else
                raise "No permission"
            end
        else
            raise "Invalid data"
        end
    else
        raise "Data is missing"
    end
end

After:
function process(data)
    if data is missing
        raise "Data is missing"
    end
    if not is_valid(data)
        raise "Invalid data"
    end
    if not has_permission(data)
        raise "No permission"
    end
    return do_work(data)
end
```

## Common Rationalizations

| Rationalization                           | Review response                                                              |
| ----------------------------------------- | ---------------------------------------------------------------------------- |
| Fewer lines is always simpler             | Check readability and active constraints rather than line count              |
| I can simplify unrelated code quickly     | Keep the change inside the explicit scope                                    |
| Types make every internal guard redundant | Confirm the canonical boundary and mutation path before removing a check     |
| This abstraction might be useful later    | Look for an active requirement before preserving speculative machinery       |
| Existing tests forbid any behavior change | Distinguish protected contracts from expectations that follow an authorized delta |
| The invocation lets me update any spec    | Approval is required before contradicting authoritative behavior             |

## Red Flags

- A semantic change is not named or cannot be tied to an applicable lean default.
- A contract conflict is discovered after edits have already begun.
- Validation is removed without identifying its trust-boundary owner.
- Tests are changed without a corresponding authorized behavior delta.
- Assertions or unrelated coverage are weakened merely to make checks pass.
- The result introduces new abstraction, configuration, or defensive machinery without an active need.
- Renames reflect personal preference rather than repository convention.
- The diff includes unrelated cleanup or implicit repository-wide changes.
- Required spec, discovery, build, lint, or test verification is skipped without a blocker rationale.

## Review Checklist

- The explicit target and any required companion artifacts are identified.
- Applicable lean defaults are referenced rather than duplicated.
- Behavior-preserving cleanup and semantic deltas are distinguished.
- Every semantic delta is authorized and covered by aligned tests.
- Behavior outside the authorized delta is preserved.
- Protected trust-boundary validation remains intact.
- Governing specs and discovery artifacts are current when affected.
- The diff contains no unrelated changes or needless complexity.
- Required tests and repository checks pass, or the result is reported as `blocked`.
- The final result is a net simplification for an informed reviewer.
