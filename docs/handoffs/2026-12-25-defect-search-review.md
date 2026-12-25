# Defect search review handoff, 2026-12-25

## State

This review covers the ten pull requests that the defect search handoff lists.
Nine stand as written. This branch, `claude/drain-1225-unicode-version`, replaces
the tenth, `claude/defects-1225-unicode-version`: it keeps that change and
corrects one sentence, which called every character assigned by Unicode 14.0
safe. A capital sigma beside U+1171E lowercases differently on Python 3.14.

## Constraints

- The identity recipe, the signature format, v4 records, and `SCHEMA_VERSION` stay frozen.
- Merging, releases, tags, and publishing stay with the owner.

## Next step

Merge the nine and this branch, and close the pull request that it replaces. To
resume, start from this file at `docs/handoffs/2026-12-25-defect-search-review.md`;
there is no private companion.
