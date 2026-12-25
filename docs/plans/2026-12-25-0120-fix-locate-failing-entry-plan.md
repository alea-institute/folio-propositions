---
title: Locate the failing entry in migration and verification errors
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Locate the failing entry in migration and verification errors

## Goal Capsule

A caller holding a large record can find the malformed proposition or history entry from the error message alone. Exception types and accepted inputs stay the same.

## Product Contract

### Problem Frame

On `origin/main` at `fecfdd4`, neighbouring guards name an index and four do not.

- A mismatched nested stamp raises "proposition schema_version must match the record schema_version" without the proposition's index. Its siblings in the same loop report `propositions[index]`.
- A failed or missing signature names at most the proposition, not which history entry failed.
- A misplaced `migrate` entry reports the rule but not the entry.

### Requirements

- R1. Name the zero-based index in all four messages.
- R2. Keep each existing phrase as a contiguous substring, except the bare "transition is not signed", which gains a location suffix.
- R3. Change no exception type and no accepted input.

## Planning Contract

### Key Technical Decisions

- KTD1. Reuse the `propositions[index]` and `axiom_history[index]` notation from the existing guards.
- KTD2. Omit the offending stamp's value. Rejected: echoing it, because a stored value can be arbitrarily large.

## Implementation Units

### U1. Add locations to the messages

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/interchange.py`, `src/folio_propositions/lifecycle.py`, `src/folio_propositions/models.py`, `tests/test_interchange.py`, `tests/test_lifecycle.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Place one bad stamp between two good propositions. Edit, then remove, the signature evidence of a middle history entry. Turn a later entry into a `migrate` entry.

## Verification Contract

Run the README's development checks in a fresh environment on the pushed head. Run the new tests against the base source and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the fix. Existing message assertions pass unchanged.
