---
title: Give register_migration a typed return
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Give register_migration a typed return

## Goal Capsule

A consumer that runs mypy in strict mode can register a migration step and keep the step's type.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, the package ships `py.typed`, but `register_migration` has no return annotation. In a strict consumer, `@register_migration(4, 5)` reports `Untyped decorator makes function "step" untyped`, and the decorated function becomes `Any`, so mypy stops checking its callers.

### Requirements

- R1. Annotate the decorator's return type.
- R2. Test it from a consumer's side with the development mypy.
- R3. Change no runtime behavior.

## Planning Contract

### Key Technical Decisions

- KTD1. Return `Callable[[MigrationStep], MigrationStep]`. Rejected: a type variable, which adds machinery without a caller that needs a narrower type.
- KTD2. Run mypy on a small consumer module. Rejected: inspecting `__annotations__`, which would pass for a wrong annotation.

## Implementation Units

### U1. Give register_migration a typed return

- **Requirements** · R1–R3
- **Files** · `src/folio_propositions/interchange.py`, `tests/test_typing.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Register a step in a strict module, call it correctly, then call it with a string. Only the last line may fail.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
