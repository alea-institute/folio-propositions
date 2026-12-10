---
title: Require Well-Formed Transition Signatures - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
execution: code
product_contract_source: ce-plan-bootstrap
---

# Require Well-Formed Transition Signatures - Plan

## Goal Capsule

Give consumers a predictable encoding contract for Ed25519 transition signatures while preserving verification of existing well-formed signatures.

## Product Contract

### Summary

Validate the signature text and decoded byte length before constructing the Ed25519 public key for verification.

### Problem Frame

The signer emits unpadded base64url. The verifier uses a permissive decoder that can discard invalid characters, accept standard Base64 characters, or accept extra padding. It also passes decoded values of the wrong length into cryptography.

### Requirements

- R1. Accept the signer's canonical unpadded base64url representation of a 64-byte Ed25519 signature. Also accept the same representation followed by exactly two trailing padding characters (`==`).
- R2. Return `False` for malformed alphabet, padding, or decoded length before calling cryptography.
- R3. Continue verifying the bound transition payload and honoring the existing caller-owned authorization policy.

### Scope Boundaries

The encoding contract lives in the optional Ed25519 verifier. The interchange schema continues to support the existing verifier interface.

## Planning Contract

### Key Technical Decisions

- KTD1. Use a bounded, strict decode and compare the text with the existing signer's encoding. The comparison checks the URL-safe alphabet and canonical pad bits even when the decoder accepts other spellings.
- KTD2. Keep correctly padded legacy values readable. The migration examples use the signer, which emits unpadded text, and the current verifier already accepts the correctly padded form.

## Implementation Units

### U1. Enforce the encoding contract at verification

**Goal** Reject malformed signature text before passing bytes into cryptography.

**Requirements** R1–R3 and KTD1–KTD2.

**Files** `tests/test_signing.py`, `src/folio_propositions/signing.py`, and `docs/migration-0.4.0.md`.

**Approach** Extend the existing in-memory signing tests, then validate during decoding. Document both accepted representations in the verifier and the migration guide.

**Execution note** Run the new tests against the existing verifier first to demonstrate the regression.

**Patterns to follow** Use the real key and payload in signing tests. Use the existing lifecycle and migration-example tests to verify payload binding and authorization.

**Test scenarios**

- Verify a signed transition after JSON serialization and parsing. Verify an independently encoded, correctly padded signature over the same payload.
- Alter a valid signature with whitespace, punctuation, standard Base64 characters, incorrect padding, or nonzero pad bits. Each altered value must return `False`.
- Confirm that a valid base64url string for 63 or 65 bytes returns `False` before cryptography constructs a key.

**Verification** New tests expose the permissive behavior on the original verifier and pass with the fix. Existing lifecycle and migration-example tests continue to pass.

## Verification Contract

Run the signing acceptance suite and the documented offline development gates using the installed interpreter and this checkout's source. Compare any failing gate with the scouted base and the worker's starting commit. Record counts, exit statuses, and pending host checks in `WORKER-REPORT.md`.

## Definition of Done

The plan and fix are committed locally. The untracked worker report contains the test evidence and orchestrator handoff.
