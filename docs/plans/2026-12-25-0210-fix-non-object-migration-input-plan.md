---
title: Reject a stored record that is not an object
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Reject a stored record that is not an object

## Goal Capsule

A caller who loads a malformed file gets the migration API's documented `ValueError`, not an internal `AttributeError`.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, `migrate_record` reports a malformed `propositions` list, proposition, or history as `ValueError`. A file whose top level is an array, `null`, a string, or a number skips those guards and stops with `'list' object has no attribute 'get'`. A caller that catches `ValueError` to quarantine a bad file crashes instead.

### Requirements

- R1. Raise `ValueError` with the message `record must be an object` for any top level other than a dictionary.
- R2. Raise it before copying the input or running a step.
- R3. Change nothing for dictionaries.

## Planning Contract

### Key Technical Decisions

- KTD1. Check with `isinstance(data, dict)`, as the nested guards do. Rejected: accepting any `Mapping`, because the steps assign into the copy.
- KTD2. Raise `ValueError`. Rejected: `TypeError`, because the migration API reports malformed stored data as `ValueError` everywhere else.

## Implementation Units

### U1. Reject a stored record that is not an object

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/interchange.py`, `tests/test_interchange.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Pass each non-object JSON type and confirm that no migration step runs.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
