---
title: Detach Stamped Proposition Documents - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Detach Stamped Proposition Documents - Plan

## Goal Capsule

Callers can edit a stamped document or its source independently. The task and worker contract govern the work. Stop if the fix is already on the base or a stop request applies. Deliver focused local commits for orchestrator review.

## Product Contract

### Problem Frame

On base `462ef8b`, the shallow copies in `stamp_content_iris` share nested document and proposition fields with the input. The existing test checks identity and serialization immediately after stamping, so it misses later edits that affect both records.

### Requirements

- R1. Return an independently editable document, including metadata, generator information, and the mutable fields of every proposition.
- R2. Preserve the source URI requirement, existing content IRI recipe, empty-span behavior, and signed-history guard.
- R3. Keep serialized content and proposition identities stable on repeat stamping.

## Planning Contract

### Key Technical Decisions

- KTD1. Deep-copy the document once after checking for the required source URI. Stamp the propositions in that copy so every nested field is detached, including fields of propositions skipped by the stamping loop.

## Implementation Units

### U1. Isolate the stamped record

**Requirements** · R1–R3

**Files** · `tests/test_interchange.py` and `src/folio_propositions/interchange.py`

**Approach** · Apply KTD1 in `stamp_content_iris` and keep the current normalization, minting, and signed-transition checks.

**Execution note** · Write and run the mutation regression against the original stamper before changing production code.

**Test scenarios**

- Build a synthetic record with nested metadata, generator information, and several propositions. Mutate document and proposition fields in each direction, including a skipped proposition, and compare the other document to its pre-edit serialization.
- Stamp the unedited result again and compare serialized values and content IRIs. Use the existing interchange tests for the required source URI, shared recipe, missing and normalized-empty text, and signed identity.

## Verification Contract

Run the interchange, identity, and consumer compatibility acceptance tests. Run the documented development checks available offline before each commit using the installed environment. Compare failures against the base and record the exact commands and results in the worker report.

## Definition of Done

The mutation regression fails on the original stamper and passes with the fix. The acceptance results, offline limits, and local commit SHAs are available for orchestrator review.
