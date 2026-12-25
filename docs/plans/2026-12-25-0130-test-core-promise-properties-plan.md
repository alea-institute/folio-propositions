---
title: Check the core promises with property-based tests
type: test
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Check the core promises with property-based tests

## Goal Capsule

Generated inputs, not only hand-picked ones, hold the library to the promises its consumers build on: stable content identity, tamper-evident signed history, and meaning-preserving migration. No runtime code changes.

## Product Contract

### Requirements

- R1. Equivalent spans and source URIs share one identity across newline style, Unicode form, padding, case, and trailing slashes. Different normalized spans do not. Stamps survive key reordering and JSON round trips.
- R2. A signed history verifies after key reordering and a JSON round trip. Reordering, removing an entry, editing a signed field, or moving the history to another proposition or span is detected.
- R3. Migration is idempotent, leaves its input alone, ignores key order, gives the same result directly or version by version, and preserves every field it does not document as rewritten.

## Planning Contract

### Key Technical Decisions

- KTD1. Add Hypothesis as a development dependency with a lower bound, like its neighbours. Rejected: seeded `random` loops, which neither shrink a failure nor cover Unicode well.
- KTD2. Derandomize the committed profile so that CI never fails on an example a reviewer cannot reproduce. Rejected: fresh random examples on each run. Raise `max_examples` locally without `derandomize` to explore.
- KTD3. State the truncation promise as the documentation does: a shortened history is detected when its end no longer matches the recorded status. A shortened history that ends in the recorded status is valid on its own, and `docs/migration-0.4.0.md` already tells callers to keep independent checkpoints. Rejected: a stronger test, which the frozen signature format cannot satisfy.
- KTD4. Write the expected v4 meaning of each historical type as an end-to-end table. Rejected: deriving it from the migration steps, which would repeat their mistakes.

## Implementation Units

### U1. Add the properties

- **Requirements** · R1–R3
- **Files** · `tests/test_properties.py`, `pyproject.toml`, `.gitignore`
- **Execution note** · The properties describe existing behavior, so they pass on the base. Prove that they can fail by mutating the source.

## Verification Contract

Run the README's development checks in a fresh environment on the pushed head. Mutate one identity, payload, validation, or migration line at a time and confirm that a property fails.

## Definition of Done

All properties pass on every supported Python available, and each surviving mutant has a recorded reason.
