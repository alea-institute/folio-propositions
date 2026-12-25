# Defect search handoff, 2026-12-25

## State

Pull requests #24 to #28 merged, so the
[weekly drain handoff](2026-12-25-weekly-drain.md) now describes finished work.
Ten independent pull requests branch from `main` at `e00464e`. They merge in any
order without conflicts:

| Branch | Change |
|---|---|
| `claude/defects-1225-migrate-non-object` | Report a non-object record as `ValueError`. |
| `claude/defects-1225-plain-status-errors` | Report a plainly assigned status as `IllegalAxiomTransition`. |
| `claude/defects-1225-migration-step-contract` | Reject a migration step that returns an unstamped record. |
| `claude/defects-1225-duplicate-migration` | Refuse to replace a registered migration step silently. |
| `claude/defects-1225-source-uri-errors` | Name `source_uri` when it cannot be normalized. |
| `claude/defects-1225-typed-registration` | Give `register_migration` a typed return. |
| `claude/defects-1225-migrate-entry-tests` | Test two `migrate` entry rules that no test covered. |
| `claude/defects-1225-mapping-examples` | Correct the shard mapping page and test it. |
| `claude/defects-1225-unicode-version` | Record how the Unicode version affects identities. |
| `claude/defects-1225-generator-bytes` | Compare conformance files as bytes, and repair damaged ones. |

## Constraints

- The identity recipe, the signature format, v4 records, and `SCHEMA_VERSION` stay frozen.
- Merging, releases, tags, and publishing stay with the owner.

## Open questions for the owner

The three questions in the weekly drain handoff remain open. This search adds two:

- Should a record refuse `NaN` and infinite numbers in `document_metadata`? Today it loads them and writes `null`.
- Should a record refuse two propositions with the same `id`? Today it accepts them.

## Next step

Review and merge the pull requests. To resume, start from this file at
`docs/handoffs/2026-12-25-defect-search.md`; there is no private companion.
