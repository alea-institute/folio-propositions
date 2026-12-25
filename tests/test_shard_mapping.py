"""Hold docs/shard-mapping.md to the promises it makes about the public API."""

import json
import re
from pathlib import Path

import pytest
from pydantic import BaseModel

import folio_propositions
from folio_propositions import Proposition, PropositionDocumentRecord, content_iri

PAGE = (Path(__file__).resolve().parents[1] / "docs" / "shard-mapping.md").read_text(
    encoding="utf-8"
)
EXAMPLES = [
    json.loads(block)
    for block in re.findall(r"^```json\n(.*?)^```$", PAGE, re.DOTALL | re.MULTILINE)
]
TABLE = PAGE[PAGE.index("\n## Public API completeness") :]
MODELS = [
    value
    for name in folio_propositions.__all__
    if isinstance(value := getattr(folio_propositions, name), type)
    and issubclass(value, BaseModel)
]


def model_of(example):
    return PropositionDocumentRecord if "propositions" in example else Proposition


def test_every_shard_subtype_has_an_example():
    assert len(EXAMPLES) == 5


@pytest.mark.parametrize("example", EXAMPLES)
def test_example_uses_only_accepted_fields_and_values(example):
    # Models ignore unknown keys, so compare with what the model kept.
    kept = model_of(example).model_validate(example).model_dump(mode="json")

    def assert_kept(written, stored):
        if isinstance(written, dict):
            for key, value in written.items():
                assert key in stored
                assert_kept(value, stored[key])
        elif isinstance(written, list):
            assert len(written) == len(stored)
            for value, item in zip(written, stored, strict=True):
                assert_kept(value, item)
        else:
            assert written == stored

    assert_kept(example, kept)


@pytest.mark.parametrize("example", EXAMPLES)
def test_example_offsets_span_the_example_text(example):
    value = model_of(example).model_validate(example)
    for item in getattr(value, "propositions", [value]):
        if item.text is not None:
            assert item.end_char - item.start_char == len(item.text), item.id


def test_simple_assertion_carries_the_identity_its_text_states():
    source_uri = re.search(r'`content_iri\("([^"]+)", text\)`', PAGE)[1]
    stamped = [example for example in EXAMPLES if example.get("content_iri")]

    assert [example["id"] for example in stamped] == ["prop-simple-1"]
    assert stamped[0]["content_iri"] == content_iri(source_uri, stamped[0]["text"])


@pytest.mark.parametrize("name", folio_propositions.__all__)
def test_table_lists_every_public_export(name):
    assert f"`{name}`" in TABLE or f"`{name} " in TABLE


@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.__name__)
def test_table_lists_every_public_model_field(model):
    missing = [
        field
        for field in model.model_fields
        if f"`{field}`" not in TABLE and f"`{model.__name__}.{field}`" not in TABLE
    ]
    assert missing == []
