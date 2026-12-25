---
title: Refuse to replace a registered migration step
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Refuse to replace a registered migration step

## Goal Capsule

Two pieces of code cannot register different steps for one version pair without someone noticing.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, `register_migration` overwrites silently. The migration notes call the historical steps frozen, yet `register_migration(1, 2)` in any imported module replaces the built-in step for the whole process. When two modules register the same new pair, import order decides which one runs.

### Requirements

- R1. Raise `ValueError` when a different step already covers the version pair, and keep the first step.
- R2. Allow the same definition to register again, so that `importlib.reload` and notebook reruns keep working.
- R3. Leave the `MIGRATIONS` dictionary itself open.

## Planning Contract

### Key Technical Decisions

- KTD1. Compare module and qualified name to recognize a reload. Rejected: refusing every second registration, which breaks reloads.
- KTD2. Leave direct assignment to `MIGRATIONS` as the deliberate override. Rejected: an `overwrite` flag, which adds public API that nobody has asked for.

## Implementation Units

### U1. Refuse to replace a registered migration step

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/interchange.py`, `tests/test_interchange.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Try to replace the built-in v1 to v2 step. Register one function twice, then a second copy of the same definition.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
