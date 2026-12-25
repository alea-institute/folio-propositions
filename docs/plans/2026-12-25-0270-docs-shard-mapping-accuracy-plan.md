---
title: Hold the shard mapping page to its own promises
type: docs
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Hold the shard mapping page to its own promises

## Goal Capsule

The shard mapping page's examples and its public API table match the library, and a test keeps them so.

## Product Contract

### Problem Frame

On `origin/main` at `e00464e`, `docs/shard-mapping.md` makes checkable promises that no test covers, and two are false. The `simple_assertion` example gives its 60-character text a 64-character span, 120 to 184. The table claims to list every public model field but omits `citation_edges`, and gives type names where `validator` and `disposition` belong. The documentation index also still calls the v2.0 disposition a draft, though its own page records confirmation on 2026-09-30.

### Requirements

- R1. Correct the span, the table, and the index entry.
- R2. Test that each JSON example uses only accepted fields and values, spans its own text, and carries the identity it states.
- R3. Test that the table lists every export and every public model field.

## Planning Contract

### Key Technical Decisions

- KTD1. Correct `end_char` to 180. Rejected: changing the text, which would change the example's `content_iri`.
- KTD2. Check span length in the documentation test only. Rejected: enforcing it in the model, which would refuse stored records whose offsets count other units.

## Implementation Units

### U1. Hold the shard mapping page to its own promises

- **Requirements** · R1–R3
- **Files** · `docs/shard-mapping.md`, `docs/README.md`, `tests/test_shard_mapping.py`, `docs/handoffs/2026-12-25-defect-search.md`
- **Execution note** · Observe each regression fail against the base first.
- **Test scenarios** · Run the new tests against the base page and observe the span and field checks fail.

## Verification Contract

Run the README's development checks on the pushed head and on every supported Python available. Run the new tests against the base and confirm that they fail.

## Definition of Done

The regressions fail on the base and pass with the change. Existing tests pass unchanged.
