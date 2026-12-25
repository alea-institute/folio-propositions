# Conformance files

The `conformance/` directory publishes this library's contracts in a form that
consumers in other languages can test against. Every file is generated from the
Python implementation by `scripts/generate_conformance.py`; never edit one by
hand. `tests/test_conformance.py` regenerates each file and fails when the
committed copy differs, so the files cannot drift from the code.

```bash
.venv/bin/python scripts/generate_conformance.py          # rewrite after a change
.venv/bin/python scripts/generate_conformance.py --check  # fail on drift
```

## `identity-vectors.json`

Content-identity vectors for `content_identity`, `content_iri`, and
`document_source_uri`. The file is ASCII-only JSON: every non-ASCII or control
character appears as a `\uXXXX` escape, and each string input also appears as
UTF-8 hex, so no editor or transport can silently normalize a vector.

Top-level fields:

| Field | Meaning |
|---|---|
| `format` | Always `folio-propositions/identity-vectors`. |
| `format_version` | Layout version of this file (currently `1`). Bumped only when the JSON layout changes. |
| `recipe` | Identity recipe the vectors exercise (`folio-content-iri-v1`). The recipe is frozen; a new recipe would ship as a separately named file. |
| `generated_by` | Library version that generated the file. |
| `spec` | IRI prefix, hex length, document-URI prefix, and the recipe steps in prose. |
| `content_identity` | Vectors that mint an IRI. |
| `content_identity_errors` | Inputs that must be refused. |
| `document_source_uri` | Vectors for the default document URI. |

A `content_identity` vector:

```json
{
  "id": "span-leading-u001c",
  "description": "U+001C FILE SEPARATOR is stripped by Python str.strip() but NOT by Rust str::trim(); a port must strip it.",
  "input": {
    "source_uri": "https://example.com/doc",
    "source_uri_utf8_hex": "68747470733a2f2f6578616d706c652e636f6d2f646f63",
    "span": "\u001cspan",
    "span_utf8_hex": "1c7370616e"
  },
  "expected": {
    "normalized_source_uri": "https://example.com/doc",
    "normalized_span": "span",
    "normalized_span_utf8_hex": "7370616e",
    "payload_utf8_hex": "68747470733a2f2f6578616d706c652e636f6d2f646f630a7370616e",
    "provenance_hash": "5cf42353ce439b2d52c664b670fdc4bc3ccbcd467ac986182255dea68512628a",
    "iri": "urn:folio:shard/5cf42353ce439b2d52c664b670fdc4bc"
  }
}
```

A port should check each step in order: `normalized_source_uri`,
`normalized_span`, `payload_utf8_hex` (the exact bytes hashed),
`provenance_hash`, then `iri`. An error vector's `expected` is
`{"error": "ValueError", "message": "..."}`; a port must refuse the input with
its own error type. A `document_source_uri` vector's `expected` holds
`normalized_text`, its UTF-8 hex, and `uri`.

### Edges a port must reproduce

- **Python `str.strip()`, not Unicode `White_Space`.** `normalize_span` strips
  every character for which Python's `str.isspace()` is true. That set equals
  Unicode `White_Space` plus U+001C-U+001F (file, group, record, and unit
  separators). Rust's `str::trim()` and most other languages' trims use
  `White_Space` alone, so a direct port leaves those four characters in place
  and mints a different IRI, or mints one for a span that Python refuses as
  empty. The `span-*-u001*` and `error-separators-only-span` vectors cover
  this.
- **NFC, not NFKC.** Compatibility characters such as ligatures and full-width
  digits survive.
- **CRLF before CR.** CRLF becomes LF first, then any lone CR becomes LF.
- **`urllib.parse.urlsplit`.** It strips leading C0 controls and spaces and
  removes every tab, CR, and LF before splitting. Trailing spaces stay and
  percent-encode as `%20`.
- **Two URI shapes depend on the Python patch release.** `urlunsplit` changed
  inside released Python versions, so the frozen recipe mints a different IRI
  for these source URIs depending on the interpreter. Observed results:

  | Source URI | Normalized by | Result |
  |---|---|---|
  | `file:////server/share/a.pdf` | 3.11.18, 3.12.13, 3.13.18, 3.14.6 | `file:////server/share/a.pdf` |
  | `file:////server/share/a.pdf` | 3.12.3 | `file://server/share/a.pdf` |
  | `file:report.pdf` | 3.12.13, 3.13.18, 3.14.6 | `file:report.pdf` |
  | `file:report.pdf` | 3.11.18, 3.12.3 | `file:///report.pdf` |

  The first shape has no host and a path that starts with `//`; the second has
  a scheme such as `file` or `https` but no `//` and no leading slash. No
  committed vector covers either. Until the recipe's owner pins one answer,
  avoid both shapes as a `source_uri`: write `file://server/share/a.pdf` or
  `file:///report.pdf`.
- **Some text depends on the Unicode version.** NFC and
  lowercasing use the interpreter's Unicode data, and each Python release ships
  a newer version. A character that Unicode has not yet assigned passes through
  unchanged, so the same input can mint different IRIs. Observed results:

  | Input | Python 3.11 (Unicode 14.0) | 3.12 (15.0), 3.13 (15.1) | 3.14 (16.0) |
  |---|---|---|---|
  | Span U+11382 U+113C9 | unchanged | unchanged | U+11383 |
  | Span U+0628 U+0301 U+10EFD | unchanged | U+0628 U+10EFD U+0301 | U+0628 U+10EFD U+0301 |
  | Host U+1C89 | unchanged | unchanged | U+1C8A |
  | Host U+0061 U+03A3 U+1171E U+0062 | U+0061 U+03C3 U+1171E U+0062 | U+0061 U+03C3 U+1171E U+0062 | U+0061 U+03C2 U+1171E U+0062 |

  For characters that Unicode 14.0 already assigned, NFC is stable, because
  Unicode guarantees that their normalization never changes. Lowercasing a host
  has no such guarantee, as the last row shows. A capital sigma becomes final
  `ς` or medial `σ` depending on the characters around it, and Unicode 16.0
  reclassified U+1171E, which 14.0 already assigned. No committed vector covers
  these cases. When a corpus uses a newly encoded script, or a host mixes a
  capital sigma with such a character, mint every IRI with one Unicode version,
  in Python or in a port, and check the version with
  `unicodedata.unidata_version`.
- **Path quoting.** `quote(safe="/%:@")`: unreserved characters plus `/`, `%`,
  `:`, and `@` stay literal; existing escapes keep their case; new escapes use
  uppercase hex. Trailing slashes go unless the path is exactly `/`.
- **Host.** NFC then lowercase; no IDNA encoding.
- **Query and fragment.** NFC only; no case change or encoding.

## `proposition.schema.json` and `document-record.schema.json`

JSON Schemas (draft 2020-12) for one `Proposition` and one
`PropositionDocumentRecord`, generated with pydantic's `model_json_schema`.
They carry `x-folio-schema-version` (the record `SCHEMA_VERSION`) and
`x-folio-invariants`, a list of cross-field rules that JSON Schema cannot
express (span fields supplied together, the history chain, the transition
table, signature verification). A document that validates against the schema
has the right shape; a consumer must still enforce the listed invariants, or
round-trip through this library, before treating it as valid.
