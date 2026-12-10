---
title: Recheck proposition history during signature verification
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Recheck proposition history during signature verification

## Goal Capsule

Callers can trust that a successful `verify_history` call attests to both the signatures and the history as it exists at verification time. Reuse the model's history validator. The task and worker contract govern execution. Honor matching stop requests at safe boundaries and deliver focused local commits for orchestrator review.

## Product Contract

### Problem Frame

`Proposition` checks history structure during model validation. The history and status can be edited afterward. The current signature loop accepts genuine signed entries in a different order and accepts a status that diverges from the chain's end.

### Requirements

- R1. On every verification call, check sequence, predecessor status, increasing signed timestamps, legacy entry placement, and the final status.
- R2. Use the existing lifecycle exceptions and preserve the explicit legacy migration opt-in for structurally valid histories.
- R3. Preserve signing payload bytes and serialized interchange.

## Planning Contract

### Key Technical Decisions

- KTD1. Call `Proposition._validate_axiom_history` before the signature loop so model construction and signature verification enforce the same history rules. Translate its `ValueError` to `IllegalAxiomTransition` with the original detail, consistent with structural rejection in `apply_transition`. Keep existing missing or invalid signature and unsigned migration errors as `AxiomSignatureError`.
- KTD2. Apply structural checks before the migration opt-in can skip an unsigned entry. Verify subsequent signed entries through the existing loop.

## Implementation Units

### U1. Enforce history structure at verification

**Requirements** · R1–R3

**Dependencies** · Existing validator in `src/folio_propositions/models.py` and synthetic Ed25519 fixtures in `tests/test_lifecycle.py`.

**Files** · `tests/test_lifecycle.py`, `src/folio_propositions/lifecycle.py`

**Execution note** · Add regression tests and run them against the original verifier before implementing KTD1 and KTD2.

**Test scenarios**

- Verify a valid multi-entry signed chain, reverse its genuine signed entries in place, and expect a sequence error.
- Mutate the proposition's final status after construction and expect an end-state error.
- Substitute genuine signed entries with a mismatched predecessor or an equal timestamp and expect the corresponding structural error.
- Exercise the existing valid legacy and mixed histories with explicit opt-in and confirm default rejection. Verify that opt-in still rejects a structurally invalid legacy history.

## Verification Contract

Run the lifecycle pytest target and the documented full pytest, Ruff, type, conformance, and coverage checks where available, using the existing environment read-only and the worktree's source. Compare failures against the assigned base. Record any unavailable matrix, dependency audit, or isolated-wheel checks for the orchestrator.

## Definition of Done

The regressions fail against the original verifier and pass with the fix. The full available checks support local commits of the plan and implementation. Record exact outcomes and commits in the untracked worker report.
