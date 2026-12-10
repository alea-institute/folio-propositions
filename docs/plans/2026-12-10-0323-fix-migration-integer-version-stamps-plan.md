---
title: Reject Invalid Schema Version Stamps Before Migration
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Reject Invalid Schema Version Stamps Before Migration

## Goal Capsule

Callers can migrate valid proposition records and get a `ValueError` for an invalid schema stamp before a migration callback runs. The worker verifies and commits the change locally for orchestrator review.

## Product Contract

### Summary

Require positive integer versions at the `migrate_record` boundary for the record, target, and explicit nested stamps.

### Problem Frame

At `f0d8600`, `migrate_record` accepts a Boolean root through Python's integer type hierarchy and compares target and nested stamps numerically. An integer-valued float can pass those comparisons and reach a migration callback.

### Requirements

- R1. Reject Boolean, float, and other invalid stamps with `ValueError` before dispatch, including zero and negative integers.
- R2. Require explicit nested stamps to match the record. Let historical migration steps fill missing nested stamps and require stamps in the result.
- R3. Preserve valid v1–v4 paths, the downgrade and missing-step contracts, and independent copies on both migration and same-version calls.

## Planning Contract

### Key Technical Decisions

- KTD1. Apply one positive-integer check at each version boundary in `src/folio_propositions/interchange.py`. Check type before numeric comparison so Python equality and ordering cannot mask invalid inputs.
- KTD2. Retain the existing nested preflight and result checks. A missing key can take the legacy repair path. An explicit null is an invalid stamp.

## Implementation Units

### U1. Validate the migration boundary

**Requirements** R1–R3. **Dependencies** None.

**Files** `tests/test_interchange.py` and `src/folio_propositions/interchange.py`.

**Approach** Apply KTD1 and KTD2 around the existing registry dispatch. Extend the interchange test patterns for invalid values, custom callbacks, and deep copies.

**Execution note** Run the parametrized regressions against the original code first and confirm the reported failures before implementing the fix.

**Test scenarios**

- Pass invalid root and target stamps and assert `ValueError` identifies the boundary. Include Booleans, integer-valued and fractional floats, and nonpositive integers.
- Pass invalid explicit nested stamps, including values equal to a valid version under Python equality. Assert `ValueError` and verify a registered step receives no calls for invalid inputs.
- Migrate matching positive integer records from v1 through v4. Assert the output version and nested stamps, then mutate the output and confirm the stored input is independent.
- Exercise the existing missing-stamp repair, same-version missing-stamp rejection, and signed migration examples.

## Verification Contract

Run the interchange and migration example tests together. Run the documented development checks using the available environment and record offline limitations for the orchestrator.

## Definition of Done

The new regressions fail on the original implementation and pass with the fix. Existing migration tests and signed examples pass, and the worker report records exact commands, counts, exits, and pending checks.
