---
title: Reject a migration step that returns an unstamped record
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Reject a migration step that returns an unstamped record

## Goal Capsule

`migrate_record` never returns a record whose stamp differs from the version it was asked for.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, `register_migration` is public. If a step migrates the data but forgets `schema_version`, `migrate_record(record, 5)` returns a version 4 record without complaint. Once stored, the next call runs the step again on migrated data. A step that forgets `return` fails with `argument of type 'NoneType' is not iterable`, which names neither the step nor the mistake.

### Requirements

- R1. After each step, require a dictionary stamped with that step's target version.
- R2. Name the step's versions in the error.
- R3. Leave the built-in steps and their output unchanged.

## Planning Contract

### Key Technical Decisions

- KTD1. Check after every step. Rejected: checking only the final result, which blames the wrong step in a chain.
- KTD2. Raise an error. Rejected: writing the stamp for the step, because a missing stamp can also mean that the step returned the wrong object.

## Implementation Units

### U1. Reject a migration step that returns an unstamped record

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/interchange.py`, `tests/test_interchange.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Register steps that omit the stamp, stamp the wrong version, stamp a string, and return nothing.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
