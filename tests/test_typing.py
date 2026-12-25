"""The package ships py.typed, so strict consumers rely on its annotations."""

from pathlib import Path

from mypy import api

ROOT = Path(__file__).resolve().parents[1]
CONSUMER = """
from typing import Any

from folio_propositions import register_migration


@register_migration(4, 5)
def step(data: dict[str, Any]) -> dict[str, Any]:
    return data


migrated: dict[str, Any] = step({})
step("not a record")
"""


def test_registered_migration_keeps_its_type_in_a_strict_consumer(
    tmp_path, monkeypatch
):
    consumer = tmp_path / "consumer.py"
    consumer.write_text(CONSUMER, encoding="utf-8")
    monkeypatch.setenv("MYPYPATH", str(ROOT / "src"))

    output, errors, _ = api.run(
        [
            "--strict",
            "--config-file=",
            "--follow-imports=silent",
            f"--cache-dir={tmp_path / 'cache'}",
            str(consumer),
        ]
    )

    assert errors == ""
    # Only the deliberate mistake: the decorated step is still checked.
    reported = [line for line in output.splitlines() if ": error: " in line]
    assert len(reported) == 1, output
    assert "[arg-type]" in reported[0]
