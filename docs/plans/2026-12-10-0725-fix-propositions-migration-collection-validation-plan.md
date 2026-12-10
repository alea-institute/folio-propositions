---
title: Reject malformed proposition collections - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Reject malformed proposition collections - Plan

## Goal Capsule

Callers can tell which part of a stored proposition collection is malformed before a migration can run. Extend the existing migration validator (KTD1). The task brief governs behavior and worker scope. This is one local change for the orchestrator to review and publish. Stop if upstream already implements the requested behavior.

## Product Contract

### Summary

Require a present `propositions` field to contain a list of dictionaries.

### Problem Frame

On `origin/main` at `186420fa`, the migration validator ignores non-list collections and skips non-dictionary entries. The migration can advance the parent schema version while leaving malformed data in place.

### Requirements

- R1. Raise `ValueError` naming `propositions` for a non-list value and `propositions[index]` for a non-dictionary entry.
- R2. Validate the collection before calling a registered migration and when the requested version equals the stored version.
- R3. Keep bare proposition dictionaries, empty lists, and valid document records supported.

## Planning Contract

### Key Technical Decisions

- KTD1. Extend the nested version validator in `src/folio_propositions/interchange.py` with collection shape checks. It already runs before migration dispatch and before return.
- KTD2. Use the field and zero-based index wording from the adjacent `axiom_history` validation. Preserve the existing schema version and downgrade checks.

## Implementation Units

### U1. Validate collections at the migration boundary

- **Goal and requirements** · Reject malformed collections while preserving migration behavior for supported records (R1–R3).
- **Files** · `tests/test_interchange.py` and `src/folio_propositions/interchange.py`.
- **Execution note** · Add regression tests and observe them failing against the base before changing the validator.
- **Test scenarios** · Cover null, object, and scalar containers, malformed entries following a valid dictionary, and a no-op current-version call. Use the existing dispatch guard to prove the failure precedes any migration. Confirm empty lists stay empty during migration and use existing bare and document tests.
- **Verification** · The targeted interchange tests pass and error messages identify the field or index.

## Verification Contract

Run `tests/test_interchange.py` and the related migration example, consumer compatibility, and conformance tests serially in the installed development environment. Run the documented Ruff, mypy, and conformance generation checks where available. The orchestrator owns the complete README gates.

## Definition of Done

The tests reproduce the defect on the base and pass with the validator change. Local commits contain only the plan, implementation, and regression tests. Record command results and any pending host gates in the worker report.
