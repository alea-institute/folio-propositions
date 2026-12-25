# Weekly drain handoff, 2026-12-25

## State

Five independent pull requests branch from `main` at `fecfdd4`:

| Branch | Change |
|---|---|
| `claude/drain-1224-transition-instants` | Compare and store transition timestamps as UTC instants. |
| `claude/drain-1224-detached-transition-result` | Return a fully independent proposition from `apply_transition`. |
| `claude/drain-1224-locate-failing-entry` | Name the failing index in four error messages. |
| `claude/drain-1224-property-tests` | Add Hypothesis properties for identity, history, and migration. |
| `claude/drain-1224-runnable-docs` | Run every documentation example in the test suite; record two interpreter-dependent identities. |

## Constraints

- The identity recipe, the signature format, and `SCHEMA_VERSION` stay frozen.
- Releases, tags, and publishing stay with the owner.

## Open questions for the owner

- Which result is canonical for `file:////server/share/a.pdf` and `file:report.pdf`? See "Edges a port must reproduce" in `docs/conformance.md`.
- Should the models refuse a `schema_version` other than the current one? Today they accept any positive integer, so a record from a future schema loads without a warning.
- Should `migrate_record` add proposition fields to a document that omits `propositions`? Today it treats that document as a bare proposition. The model ignores the extra keys.

## Next step

Review and merge the pull requests. To resume, start from this file at `docs/handoffs/2026-12-25-weekly-drain.md`; there is no private companion.
