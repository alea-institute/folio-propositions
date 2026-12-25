"""Run every Python example in the README and docs exactly as written."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BLOCK = re.compile(r"^```python\n(.*?)^```$", re.DOTALL | re.MULTILINE)


def examples():
    for page in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
        text = page.read_text(encoding="utf-8")
        for match in BLOCK.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            yield f"{page.name}:{line}", match[1]


EXAMPLES = dict(examples())


@pytest.mark.parametrize("location", EXAMPLES)
def test_documentation_example_runs(location, monkeypatch):
    # Pages say that their examples run from the repository root.
    monkeypatch.chdir(ROOT)
    monkeypatch.syspath_prepend(str(ROOT))

    exec(compile(EXAMPLES[location], location, "exec"), {})  # noqa: S102


def test_every_page_with_examples_is_collected():
    assert {location.rpartition(":")[0] for location in EXAMPLES} >= {
        "README.md",
        "consumer-compatibility.md",
        "migration-0.3.0.md",
        "migration-0.4.0.md",
        "migration-0.5.0.md",
    }
