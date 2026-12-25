---
title: Return a fully independent proposition from apply_transition
type: fix
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Return a fully independent proposition from apply_transition

## Goal Capsule

Callers can edit a proposition after applying a transition without changing the other copy. Transition rules, signing bytes, and serialized output stay the same.

## Product Contract

### Problem Frame

On `origin/main` at `fecfdd4`, `apply_transition` detaches the history but shares `asserter`, `validator`, `citation_edges`, and `triple_ids` between its input and its result. Appending a triple to the promoted proposition also appends it to the original. The v0.4.0 notes promise a new proposition and an unchanged input, and `stamp_content_iris` already returns an independent copy.

### Requirements

- R1. Share no nested mutable state between the result and either input, in both directions.
- R2. Preserve the existing history isolation, transition rules, and serialized interchange.

## Planning Contract

### Key Technical Decisions

- KTD1. Assemble the updated proposition, then deep-copy it once. Rejected: listing each mutable field by name, because a field added later would leak again.
- KTD2. Supersede the earlier history-only scope recorded in `2026-12-10-0412-fix-applied-transition-history-isolation-plan.md`. That plan kept the behavior of other fields; the later `stamp_content_iris` change chose full independence, and the two functions now agree.

## Implementation Units

### U1. Detach the whole result

- **Requirements** · R1, R2
- **Files** · `src/folio_propositions/lifecycle.py`, `tests/test_lifecycle.py`
- **Execution note** · Observe the regression fail against the base first.
- **Test scenarios** · Edit every nested field on the result and compare the input's dump, then reverse the roles. The existing history isolation tests must keep passing.

## Verification Contract

Run the README's development checks in a fresh environment on the pushed head. Run the new tests against the base source and confirm that they fail.

## Definition of Done

The regression fails on the base in both directions and passes with the fix.
