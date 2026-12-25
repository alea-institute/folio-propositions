---
title: Order and store transition timestamps as instants
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Order and store transition timestamps as instants

## Goal Capsule

A signed history that verifies in memory still loads and verifies after a JSON round trip, whatever time zone its signer's clock used. Keep the signing payload bytes and `SCHEMA_VERSION` unchanged.

## Product Contract

### Problem Frame

On `origin/main` at `fecfdd4`, transition timestamps misbehave at three edges.

- Python compares two datetimes that share one `tzinfo` by wall clock and ignores `fold`. In the hour that a clock change repeats, `apply_transition` refuses a later entry and accepts an earlier one. The accepted history then fails to load from JSON, where offsets are fixed.
- A `tzinfo` offset with seconds signs one instant, but JSON stores `+HH:MM`. The reloaded instant differs and the signature no longer verifies.
- A timestamp such as `0001-01-01T00:00:00+14:00` validates, then `verify_history` raises `OverflowError`, which callers catching `ValueError` miss.

### Requirements

- R1. Compare signed timestamps as UTC instants in both `apply_transition` and history validation.
- R2. Reject, with `ValueError`, a signed timestamp whose offset is not a whole number of minutes or whose UTC value falls outside the supported range.
- R3. Preserve signing payload bytes, stored offsets, and every history that JSON can already express within the UTC range.

## Planning Contract

### Key Technical Decisions

- KTD1. Put the checks and the conversion in one helper, `_utc_instant`, used by entry validation, both ordering guards, and payload formatting. Separate checks would let the guards disagree again. Rejected: comparing `(at, fold)` pairs, which only works within one zone.
- KTD2. Reject sub-minute offsets. Rejected: silently converting `at` to UTC, because it would rewrite the caller's recorded offset. JSON input cannot carry such an offset, so no stored record changes.

## Implementation Units

### U1. Normalize before comparing and signing

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/lifecycle.py`, `src/folio_propositions/models.py`, `tests/test_lifecycle.py`, `docs/migration-0.4.0.md`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Sign across a repeated hour in both orders with a real `ZoneInfo`, then reload and verify. Reject offsets with seconds or microseconds. Round-trip whole-minute offsets, including quarter hours. Reject both ends of the range as `ValidationError`. Report a naive timestamp assigned after validation as `IllegalAxiomTransition`.

## Verification Contract

Run the README's development checks in a fresh environment on the pushed head, on every supported Python available. Run the new tests against the base source and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the fix. Existing payload and conformance vectors pass unchanged.
