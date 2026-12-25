"""Run the Unicode version table in docs/conformance.md on this interpreter."""

import re
import unicodedata
from pathlib import Path

import pytest

from folio_propositions import normalize_source_uri, normalize_span

PAGE = (Path(__file__).resolve().parents[1] / "docs" / "conformance.md").read_text(
    encoding="utf-8"
)
ROWS = {
    cells[0]: cells[1:]
    for line in re.findall(r"^  \| ((?:Span|Host) .*U\+.*) \|$", PAGE, re.MULTILINE)
    if (cells := line.split(" | "))
}
UNICODE_MAJOR = int(unicodedata.unidata_version.split(".")[0])
# The columns hold Unicode 14.0, 15.0 and 15.1, and 16.0.
COLUMN = min(max(UNICODE_MAJOR, 14), 16) - 14


def characters(cell):
    return "".join(chr(int(code, 16)) for code in re.findall(r"U\+([0-9A-F]+)", cell))


@pytest.mark.parametrize("label", ROWS)
def test_table_row_matches_this_interpreter(label):
    value = characters(label)
    expected = ROWS[label][COLUMN]
    if label.startswith("Span"):
        observed = normalize_span(value)
    else:
        observed = normalize_source_uri(f"https://{value}/").split("/")[2]

    assert observed == (value if expected == "unchanged" else characters(expected))


def test_page_records_a_host_of_older_characters_that_still_changes():
    # Unicode 14.0 assigned every character here, so age alone does not make a
    # host safe: 16.0 changed how the sigma lowercases.
    row = ROWS["Host U+0061 U+03A3 U+1171E U+0062"]

    assert row[0] == row[1] != row[2]
