---
title: Reject Malformed v3 Lifecycle History - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
execution: code
product_contract_source: ce-plan-bootstrap
---

# Reject Malformed v3 Lifecycle History

## Goal Capsule

Give callers a field-specific error when migrating a v3 proposition with malformed lifecycle history. Preserve valid history and the legacy fallback for records without entries.

## Product Contract

### Problem Frame

The v3-to-v4 step in `src/folio_propositions/interchange.py` treats every falsey history as absent and passes other values to `list()`. This can silently discard malformed data, accept invalid entries, or raise a generic `TypeError`.

### Requirements

- R1. Raise `ValueError` for a non-list, non-null `axiom_history` or a list with a non-object entry. Name the field, the zero-based entry index when applicable, and the zero-based proposition index for document records.
- R2. Preserve the existing migration for absent, null, and empty histories, including the synthetic transition for a stored legacy status that requires one.
- R3. Keep valid entries in order with their content intact and fill missing sequence numbers with their entry indexes. Preserve explicit sequence numbers.
- R4. Preserve the caller's input after successful and rejected migrations, including a valid document sibling that precedes a malformed one.

### Scope Boundaries

Apply the check in the v3-to-v4 step. Existing model validation continues to govern individual history fields.

## Planning Contract

### Key Technical Decisions

- KTD1. Use the indexed field-path convention of historical taxonomy validation, such as `propositions[1].axiom_history[0]`.
- KTD2. Use the deep copy already made by `migrate_record` to isolate writes from the caller.

## Implementation Units

### U1. Validate v3 history shape

- **Requirements** R1–R4.
- **Files** `tests/test_interchange.py` and `src/folio_propositions/interchange.py`.
- **Execution** Write and run the regression cases before changing the migrator. Then validate the history type before the legacy fallback and validate each entry before filling its sequence.
- **Test scenarios** Exercise falsey and nonempty malformed containers, including strings, dictionaries, numbers, booleans, and tuples. Exercise non-object entries in a bare proposition and in a later document proposition. Compare caller data to pre-call snapshots. Check absent, null, and empty histories with ordinary and legacy statuses. Check a valid history containing both explicit and missing sequence values.

## Verification Contract

Run focused interchange and lifecycle tests plus the README development checks available offline using the installed environment read-only. Compare any failed gate against the starting `origin/main` and scouted base `462ef8b87`. Record commands, counts, exit statuses, and remaining host gates in the untracked worker report.

## Definition of Done

The new tests reproduce the malformed-input bug and pass with indexed field errors. The plan and verified fix are committed locally.
