---
title: Report a plainly assigned status without crashing
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Report a plainly assigned status without crashing

## Goal Capsule

`verify_history` and `apply_transition` raise their documented exceptions when a caller has assigned a status as a plain string. No input changes from refused to accepted or back.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, the README warns that models are mutable and that assignment bypasses validation. After `proposition.axiom_status = "promoted"`, `verify_history` detects the mismatch, then crashes while it formats the message: `'str' object has no attribute 'value'`. The caller sees `AttributeError` instead of `IllegalAxiomTransition`. Six messages share the flaw.

### Requirements

- R1. Raise `IllegalAxiomTransition` with the assigned value in the message.
- R2. Keep every existing message for enum members.
- R3. Leave the rules, the signing payload, and signature checks alone.

## Planning Contract

### Key Technical Decisions

- KTD1. Format through one helper, `_label`. Rejected: `validate_assignment=True`, which would change what every consumer may assign and break stepwise edits.
- KTD2. Print the assigned value as it is. Rejected: converting through `AxiomStatus(value)`, which replaces the useful message when the value is not a status.

## Implementation Units

### U1. Report a plainly assigned status without crashing

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/lifecycle.py`, `src/folio_propositions/models.py`, `tests/test_lifecycle.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Assign a known status, an unknown one, and `None` to a proposition. Assign a plain status to a history entry and to a transition before applying it.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
