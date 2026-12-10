---
title: Reject empty normalized source identifiers - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Reject empty normalized source identifiers - Plan

## Goal Capsule

Callers that mint or stamp content IRIs receive a source-specific error when an identifier is blank or has no normalized content. Use the shared minting guard (KTD1). Follow the task and worker contract at safe work boundaries. Deliver local commits for a single reviewed PR owned by the orchestrator.

## Product Contract

### Problem Frame

`content_identity()` checks raw truthiness. Nonempty strings that normalize to empty can therefore produce a shard IRI with a missing source component.

### Requirements

- R1. Raise the existing source `ValueError` for whitespace-only identifiers and identifiers with empty normalized output before hashing.
- R2. Preserve the shared FOLIO Insights normalization and hashes for valid identifiers.
- R3. Reject a blank source when stamping a proposition with text.

## Planning Contract

### Key Technical Decisions

- KTD1. Validate raw whitespace and empty normalized output in `content_identity()`. Both direct minting and document stamping call this function. Preserve the existing span validation and use the existing source error message.

## Implementation Units

### U1. Validate source identifiers at minting

**Goal** · Stop minting when the source is blank or normalizes to empty.

**Requirements** · R1–R3

**Dependencies** · The existing normalizer and unchanged golden vectors.

**Files** · `tests/test_identity.py`, `tests/test_interchange.py`, `src/folio_propositions/identity.py`, `scripts/generate_conformance.py`, `conformance/identity-vectors.json`

**Approach** · Extend the current empty-input table and add a stamping test. Apply KTD1 and document the guard in the content identity docstring and the published conformance steps. Preserve every existing vector and expected value.

**Execution note** · Run the new regression cases against the original implementation before editing it.

**Test scenarios**

- Submit ASCII whitespace, Unicode whitespace, and bare query and fragment delimiters as sources with a nonempty span. Each raises the source error.
- Stamp a document with a blank source and a text-bearing proposition. Stamping raises a source error.
- Run the original golden vectors and compare the IRIs and full hashes with the existing expected values.

**Verification** · The focused regressions pass, the generated conformance steps describe the guard, and every vector record retains its original bytes.

## Verification Contract

Run `python -m pytest --noconftest -q tests/test_identity.py tests/test_interchange.py` serially with the installed interpreter and the worktree source. Run `tests/test_consumer_compatibility.py` and `tests/test_conformance.py` for the portable corpus and published vectors. Run the available offline Ruff, mypy, and conformance checks. CI owns the full test suite and interpreter matrix under the worker's focused-test scope. Compare any unexpected failure against the base and record commands and results.

## Definition of Done

The regressions fail on the original minting path and pass with the guard. The golden vectors pass unchanged. The plan and implementation have focused local commits, and the untracked worker report records verification and remaining checks.
