---
title: Name source_uri when it cannot be normalized
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Name source_uri when it cannot be normalized

## Goal Capsule

A caller whose record holds a malformed `source_uri` learns which field to fix.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, a record with `source_uri` set to `https://[example.com/doc` fails with `Invalid IPv6 URL`. Validation attributes that to the whole record, and `stamp_content_iris` raises the bare phrase. The text comes from Python's `urlsplit`; neither message mentions `source_uri`.

### Requirements

- R1. Prefix the reason with `source_uri cannot be normalized: ` in record validation and stamping.
- R2. Keep the exception types and the original reason.
- R3. Do not blame `source_uri` for text that cannot be encoded.
- R4. Leave the frozen identity module alone.

## Planning Contract

### Key Technical Decisions

- KTD1. Add the context where the record's field is known, in `interchange.py`. Rejected: editing `identity.py`, whose recipe is frozen.
- KTD2. Omit the URI's value, which can carry credentials. Rejected: echoing it.

## Implementation Units

### U1. Name source_uri when it cannot be normalized

- **Requirements** · R1–R4
- **Files** · `src/folio_propositions/interchange.py`, `tests/test_interchange.py`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Use an unclosed bracket and a host character that NFKC expands, through both paths. Stamp text that holds a lone surrogate.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
