---
title: Keep every documentation example runnable
type: docs
date: 2026-12-25
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Keep every documentation example runnable

## Goal Capsule

A reader can paste any Python example from the README or docs and watch it run. A test keeps that true. The conformance page also records two source URI shapes whose identity depends on the Python patch release.

## Product Contract

### Problem Frame

On `origin/main` at `fecfdd4`, the migration examples in the v0.3.0, v0.4.0, and v0.5.0 notes stop with `NameError`: they use `stored_record`, or several names, that the reader never sees. Separately, `urlunsplit` changed inside released Python versions, so `file:////server/share/a.pdf` and `file:report.pdf` mint different IRIs on different interpreters.

### Requirements

- R1. Every fenced `python` block in the README and `docs/*.md` runs from the repository root with the development dependencies.
- R2. The test suite collects and runs those blocks.
- R3. Record the interpreter-dependent identities with observed versions and leave the frozen recipe alone.

## Planning Contract

### Key Technical Decisions

- KTD1. Make each example self-contained. Rejected: skipping fragments through a marker, which leaves the reader with code that fails.
- KTD2. Reuse `DemoSigner` from the consumer example for the v0.5.0 page, as the v0.4.0 page does. Rejected: inlining key generation, which would obscure the override it demonstrates.
- KTD3. Document the identity divergence without a conformance vector. Rejected: adding a vector, which would pick the canonical answer for the recipe's owner and fail on some interpreters.

## Implementation Units

### U1. Run and repair the examples

- **Requirements** · R1, R2
- **Files** · `tests/test_documentation_examples.py`, `docs/migration-0.3.0.md`, `docs/migration-0.4.0.md`, `docs/migration-0.5.0.md`
- **Execution note** · Add the test first and observe three examples fail.

### U2. Record the divergent identities

- **Requirements** · R3
- **Files** · `docs/conformance.md`

## Verification Contract

Run the README's development checks in a fresh environment on the pushed head, and the README's shell blocks verbatim. Run the new test against the base's documentation and confirm that it fails.

## Definition of Done

All examples run on every supported Python available, and the identity table matches observed output.
