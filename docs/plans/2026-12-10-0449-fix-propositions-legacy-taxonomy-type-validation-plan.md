---
title: Validate Historical Proposition Types - Plan
type: fix
date: 2026-12-10
artifact_contract: ce-unified-plan/v1
execution: code
product_contract_source: ce-plan-bootstrap
---

# Validate Historical Proposition Types - Plan

## Goal Capsule

Give consumers of stored v1 and v2 proposition records a predictable error they can use to locate a malformed taxonomy field. Verify locally with the installed development environment and leave the commits for orchestrator review.

## Product Contract

### Summary

Validate `proposition_type` when either historical taxonomy migration runs, for both bare propositions and document envelopes.

### Problem Frame

The v1 and v2 steps use the historical field in set or dictionary lookups. A JSON array or object reaches a lookup and raises a Python `TypeError` without identifying the field or nested record.

### Requirements

- R1. A malformed historical `proposition_type` raises `ValueError` with the field name. A nested error also identifies the failed proposition.
- R2. Valid strings retain the existing rewrite and `is_new_type` rules, including for unfamiliar labels.
- R3. A failed migration preserves the caller's entire input, including any valid sibling processed before the failure.

### Scope Boundaries

The change applies to the v1-to-v2 and v2-to-v3 taxonomy steps. Envelope shape and other fields remain governed by the existing migration and model validation contracts.

## Planning Contract

### Key Technical Decisions

- KTD1. Share historical type validation and record traversal across the two taxonomy steps. Report a zero-based field path such as `propositions[1].proposition_type` for nested records, even when an ID is absent.
- KTD2. Keep validation within the migration step so existing stamp checks still run first. Rely on the existing deep copy for R3.

### Historical Compatibility

Sparse historical records can migrate with a missing type. Preserve the existing null placeholder for missing and explicit null values. Other non-string values receive the field error in R1.

## Implementation Units

### U1. Validate types before applying taxonomy rules

- **Requirements** R1–R3 and KTD1–KTD2.
- **Files** `tests/test_interchange.py` and `src/folio_propositions/interchange.py`.
- **Execution note** Write and run the regression cases before changing migration code.
- **Test scenarios** Exercise malformed bare v1 and v2 records. Place an invalid nested record after a valid sibling and compare the input to a pre-call snapshot after failure. Exercise an unfamiliar string in both versions and retain the existing canonical rewrite assertions.

## Verification Contract

Run the interchange tests and the README development checks available offline. Compare any failing gate on the branch's starting commit and the scouted base `5ec41cf`. Record commands, counts, exit statuses, and remaining gates in `WORKER-REPORT.md`.

## Definition of Done

The regression cases reproduce the original failure, then pass with the documented `ValueError` behavior. The plan and fix are committed locally, and the report identifies any host checks still due.
