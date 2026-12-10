---
title: Isolate Applied Transition History - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Isolate Applied Transition History - Plan

## Goal Capsule

Callers can keep editing their inputs after applying a signed transition while the returned proposition keeps a verifiable history. Copy the history at the application boundary (KTD1). The task and worker contract govern execution. Stop at a safe boundary for a matching stop request. Deliver one focused local change for orchestrator review.

## Product Contract

### Summary

An applied proposition owns a snapshot of its signed history.

### Problem Frame

`apply_transition` creates a new list containing the same mutable transition models. Editing an input reason or signature after application changes the returned history and can invalidate it.

### Requirements

- R1. Detach every returned entry and nested signature from the incoming transition and preceding proposition.
- R2. Preserve canonical signing bytes, transition rules, and serialized interchange.
- R3. Prove isolation with caller-side mutations and in-memory Ed25519 signatures.

## Planning Contract

### Key Technical Decisions

- KTD1. Deep-copy the history entries as they are assembled after validation. Pydantic can copy each entry and its signature together, including a legacy unsigned entry. Scope the copy to history so the update preserves the existing behavior of other proposition fields.

## Implementation Units

### U1. Snapshot the applied history

**Goal** · Keep an applied history verifiable after callers edit either input.

**Requirements** · R1–R3

**Dependencies** · Existing lifecycle signer fixture and Pydantic models.

**Files** · `tests/test_lifecycle.py`, `src/folio_propositions/lifecycle.py`

**Approach** · Use the existing application and verification path. Implement KTD1 where the new history is assembled.

**Execution note** · Run the regression against the original code first and confirm that it fails on caller mutation.

**Test scenarios**

- Apply a signed promotion and override. Edit the reason of the incoming override and of the promotion in the preceding history. The returned entries retain their original serialized values and both signatures verify.
- Repeat with in-place edits to the nested signature values. Compare the returned history with the original signed entries and verify both signatures.

**Verification** · The mutation cases pass alongside the existing signed-action, legacy migration, canonical payload, and conformance checks.

## Verification Contract

Run the lifecycle pytest target and the full documented local checks with the installed environment. Compare failures against the base and record offline limits.

## Definition of Done

The regression fails before the fix and passes afterward. The full available checks are recorded, the plan and fix are committed by explicit path, and the worker report and status give the orchestrator the remaining checks. Remove temporary verification artifacts from the worktree.
