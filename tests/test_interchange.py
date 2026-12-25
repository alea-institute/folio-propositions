from copy import deepcopy

import pytest
from pydantic import ValidationError

from folio_propositions import (
    MIGRATIONS,
    SCHEMA_VERSION,
    Proposition,
    PropositionDocumentRecord,
    content_iri,
    migrate_record,
    register_migration,
    stamp_content_iris,
)


def test_interchange_record_json_round_trip_preserves_schema_version():
    record = PropositionDocumentRecord(
        document_id="doc-1",
        propositions=[
            Proposition(
                id="p-1",
                proposition_type="judicial notice",
                asserter=None,
                validator={"role": "court"},
                disposition="accepted",
                citation_edges=[],
            )
        ],
        document_metadata={"title": "Example", "word_count": 1200},
        generator={"tool": "folio-enrich", "version": "0.1.0"},
    )
    restored = PropositionDocumentRecord.model_validate_json(record.model_dump_json())
    assert restored == record
    assert restored.schema_version == SCHEMA_VERSION


def legacy_proposition(proposition_type, is_new_type=True):
    return {
        "id": f"p-{proposition_type}",
        "schema_version": 1,
        "proposition_type": proposition_type,
        "is_new_type": is_new_type,
        "asserter": {"role": "court"},
        "validator": {"role": "court"},
        "disposition": "accepted",
    }


def test_v1_to_v2_migration_normalizes_cycle_1_record():
    affected_types = [
        "dissenting judicial proposition",
        "hypothetical party claim",
        "cited-authority proposition",
        "hypothetical illustration",
        "policy proposition",
        "definitional proposition",
    ]
    stored = {
        "document_id": "doc-legacy",
        "schema_version": 1,
        "propositions": [legacy_proposition(value) for value in affected_types],
        "document_metadata": {"title": "Legacy"},
    }
    migrated = migrate_record(stored, target_version=2)
    assert migrated["schema_version"] == 2
    assert stored["schema_version"] == 1
    assert [item["proposition_type"] for item in migrated["propositions"]] == [
        "judicial proposition of law",
        "hypothetical illustration",
        "cited-authority proposition",
        "hypothetical illustration",
        "policy proposition",
        "definitional proposition",
    ]
    assert [item["is_new_type"] for item in migrated["propositions"]] == [
        False,
        False,
        False,
        False,
        False,
        True,
    ]
    assert all(item["schema_version"] == 2 for item in migrated["propositions"])
    # Current models validate the current taxonomy, so a historical v2 payload
    # must continue through v3 and v4 before model validation.


def test_v1_to_v2_migration_accepts_bare_proposition_dict():
    stored = legacy_proposition("dissenting judicial proposition")
    at_v3 = migrate_record(stored, target_version=3)
    migrated = migrate_record(stored)

    assert at_v3["schema_version"] == 3
    assert at_v3["proposition_type"] == "Judicial Legal Conclusion"
    assert migrated["schema_version"] == 4
    assert migrated["proposition_type"] == "Judicial Legal Conclusion"
    assert migrated["is_new_type"] is False
    assert migrated["axiom_history"] == []
    assert stored["schema_version"] == 1
    assert stored["proposition_type"] == "dissenting judicial proposition"
    assert Proposition.model_validate(migrated).schema_version == 4


def test_v2_to_v3_migration_aligns_folio_labels_and_preserves_local_types():
    stored = {
        "document_id": "doc-v2",
        "schema_version": 2,
        "propositions": [
            legacy_proposition("party proposition of law", False),
            legacy_proposition("judicial proposition of law", False),
            legacy_proposition("party proposition of fact", False),
            legacy_proposition("judicial proposition of fact", False),
            legacy_proposition("policy proposition", False),
        ],
    }
    for proposition in stored["propositions"]:
        proposition["schema_version"] = 2

    migrated = migrate_record(stored)

    assert migrated["schema_version"] == 4
    assert [item["proposition_type"] for item in migrated["propositions"]] == [
        "Legal Proposition",
        "Judicial Legal Conclusion",
        "Factual Statement",
        "Judicial Finding of Fact",
        "policy proposition",
    ]
    assert all(item["schema_version"] == 4 for item in migrated["propositions"])
    assert stored["schema_version"] == 2
    assert PropositionDocumentRecord.model_validate(migrated).schema_version == 4


def test_v2_to_v3_preserves_custom_type_that_collides_with_new_taxonomy():
    stored = legacy_proposition("Legal Proposition", True)
    stored["schema_version"] = 2

    migrated = migrate_record(stored)

    assert migrated["proposition_type"] == "Legal Proposition"
    assert migrated["is_new_type"] is True


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize(
    "type_field",
    [
        pytest.param({"proposition_type": []}, id="array"),
        pytest.param({"proposition_type": {"label": "invalid"}}, id="object"),
        pytest.param({"proposition_type": 1}, id="number"),
    ],
)
def test_taxonomy_migration_rejects_malformed_bare_type(version, type_field):
    stored = {"schema_version": version, **type_field}

    with pytest.raises(ValueError, match=r"^proposition_type must be a string$"):
        migrate_record(stored, target_version=version + 1)


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize(
    "invalid",
    [
        pytest.param({"id": "p-invalid", "proposition_type": []}, id="with-id"),
        pytest.param({"proposition_type": {"label": "invalid"}}, id="without-id"),
    ],
)
def test_taxonomy_migration_reports_nested_type_without_mutating_input(version, invalid):
    valid = legacy_proposition("party proposition of law")
    valid["schema_version"] = version
    stored = {
        "document_id": "doc-legacy",
        "schema_version": version,
        "propositions": [valid, invalid],
    }
    original = deepcopy(stored)

    with pytest.raises(
        ValueError, match=r"^propositions\[1\]\.proposition_type must be a string$"
    ):
        migrate_record(stored, target_version=version + 1)

    assert stored == original


@pytest.mark.parametrize("version", [1, 2])
def test_taxonomy_migration_preserves_unfamiliar_type(version):
    stored = legacy_proposition("local taxonomy label")
    stored["schema_version"] = version

    migrated = migrate_record(stored, target_version=version + 1)

    assert migrated["proposition_type"] == "local taxonomy label"
    assert migrated["is_new_type"] is True


@pytest.mark.parametrize("version", [1, 2])
def test_taxonomy_migration_preserves_explicit_null_type(version):
    stored = {"schema_version": version, "proposition_type": None}

    migrated = migrate_record(stored)

    assert migrated["proposition_type"] is None
    assert migrated["schema_version"] == SCHEMA_VERSION


def test_document_shaped_v1_record_migrates_to_v4_and_is_idempotent():
    stored = {
        "document_id": "doc-v1",
        "schema_version": 1,
        "propositions": [legacy_proposition("dissenting judicial proposition")],
    }

    migrated = migrate_record(stored)

    assert migrated["schema_version"] == 4
    assert migrated["propositions"][0]["schema_version"] == 4
    assert migrated["propositions"][0]["proposition_type"] == (
        "Judicial Legal Conclusion"
    )
    assert migrate_record(migrated) == migrated


def test_migrate_record_rejects_mixed_parent_and_proposition_versions():
    stored = {
        "document_id": "partial-v3",
        "schema_version": 3,
        "propositions": [legacy_proposition("party proposition of law", True)],
    }
    stored["propositions"][0]["schema_version"] = 2

    with pytest.raises(ValueError, match="proposition schema_version"):
        migrate_record(stored)


SOURCE_URI = "https://example.com/opinions/palsgraf"


def spanned(proposition_id, text, **overrides):
    values = {
        "id": proposition_id,
        "start_char": 0,
        "end_char": len(text),
        "text": text,
        "proposition_type": "Legal Proposition",
        "asserter": {"role": "party"},
        "validator": None,
        "disposition": "unresolved",
    }
    values.update(overrides)
    return Proposition(**values)


def test_stamp_content_iris_matches_identity_and_leaves_input_untouched():
    record = PropositionDocumentRecord(
        document_id="doc-identity",
        source_uri=SOURCE_URI,
        propositions=[
            spanned("p-1", "The risk reasonably to be perceived defines the duty."),
            spanned(
                "p-2",
                "The risk reasonably to be perceived defines the duty.",
                proposition_type="Factual Statement",
            ),
            Proposition(
                id="p-3",
                proposition_type="judicial notice",
                asserter=None,
                validator={"role": "court"},
                disposition="accepted",
            ),
        ],
    )

    stamped = stamp_content_iris(record)

    expected = content_iri(
        SOURCE_URI, "The risk reasonably to be perceived defines the duty."
    )
    assert [item.content_iri for item in stamped.propositions] == [
        expected,
        expected,  # identity is per (source, span), not per proposition type
        None,
    ]
    assert all(item.content_iri is None for item in record.propositions)
    restored = PropositionDocumentRecord.model_validate_json(stamped.model_dump_json())
    assert restored == stamped


@pytest.mark.parametrize("edit_input", [False, True], ids=["stamped", "input"])
def test_stamp_content_iris_detaches_nested_fields(edit_input):
    record = PropositionDocumentRecord(
        document_id="doc-editable",
        source_uri=SOURCE_URI,
        document_metadata={"sections": [{"labels": ["original"]}]},
        generator={"tool": "example-extractor", "version": "1"},
        propositions=[
            spanned(
                "p-1",
                "First span",
                citation_edges=[
                    {"edge_type": "cites", "authority_individual_id": "example-1"}
                ],
            ),
            spanned("p-2", "Second span", triple_ids=["triple-1"]),
            spanned("p-empty", " \t", triple_ids=["triple-2"]),
        ],
    )
    input_json = record.model_dump_json()

    stamped = stamp_content_iris(record)
    restamped = stamp_content_iris(stamped)

    assert record.model_dump_json() == input_json
    assert [prop.content_iri for prop in stamped.propositions] == [
        content_iri(SOURCE_URI, "First span"),
        content_iri(SOURCE_URI, "Second span"),
        None,
    ]
    stamped_json = stamped.model_dump_json()
    assert restamped.model_dump_json() == stamped_json

    if edit_input:
        edited, untouched, untouched_json = record, stamped, stamped_json
    else:
        edited, untouched, untouched_json = stamped, record, input_json

    edited.document_metadata["sections"][0]["labels"].append("edited")
    edited.generator.version = "2"
    edited.propositions[0].citation_edges[0].authority_text = "Edited authority"
    edited.propositions[1].asserter.name = "Edited party"
    edited.propositions[1].triple_ids.append("triple-3")
    edited.propositions[2].triple_ids.append("triple-4")

    assert untouched.model_dump_json() == untouched_json
    assert restamped.model_dump_json() == stamped_json


def test_stamp_content_iris_requires_source_uri():
    record = PropositionDocumentRecord(
        document_id="doc", propositions=[spanned("p-1", "text")]
    )
    with pytest.raises(ValueError, match="source_uri"):
        stamp_content_iris(record)


def test_stamp_content_iris_rejects_blank_source_uri():
    record = PropositionDocumentRecord(
        document_id="doc",
        source_uri=" \t ",
        propositions=[spanned("p-1", "text")],
    )
    with pytest.raises(ValueError, match="source_uri must be a non-empty string"):
        stamp_content_iris(record)


@pytest.mark.parametrize(
    "source_uri", ["https://[example.com/doc", "https://ex\u2100mple.com/doc"]
)
def test_unusable_source_uri_error_names_the_field(source_uri):
    message = r"source_uri cannot be normalized: "
    record = PropositionDocumentRecord(
        document_id="doc", source_uri=source_uri, propositions=[spanned("p-1", "text")]
    )
    with pytest.raises(ValueError, match=rf"^{message}"):
        stamp_content_iris(record)

    stamped = spanned("p-1", "text", content_iri=content_iri(SOURCE_URI, "text"))
    with pytest.raises(ValidationError, match=message):
        PropositionDocumentRecord(
            document_id="doc", source_uri=source_uri, propositions=[stamped]
        )


def test_unencodable_text_is_not_blamed_on_the_source_uri():
    record = PropositionDocumentRecord(
        document_id="doc", source_uri=SOURCE_URI, propositions=[spanned("p-1", "\ud800")]
    )
    with pytest.raises(ValueError, match="surrogates not allowed") as raised:
        stamp_content_iris(record)
    assert "source_uri" not in str(raised.value)


def test_record_rejects_content_iri_that_does_not_match_source_and_text():
    wrong = content_iri("https://example.com/other", "text")
    with pytest.raises(ValidationError, match="p-bad"):
        PropositionDocumentRecord(
            document_id="doc",
            source_uri=SOURCE_URI,
            propositions=[spanned("p-bad", "text", content_iri=wrong)],
        )
    # Without a source URI the record cannot check, so it accepts the stamp.
    PropositionDocumentRecord(
        document_id="doc", propositions=[spanned("p-ok", "text", content_iri=wrong)]
    )


def test_record_rejects_mismatched_proposition_schema_version():
    with pytest.raises(ValidationError, match="schema_version"):
        PropositionDocumentRecord(
            document_id="doc",
            propositions=[spanned("p-old", "text", schema_version=3)],
        )


@pytest.mark.parametrize(
    "bad_iri",
    [
        "urn:folio:shard/ABCDEF0123456789abcdef0123456789",
        "urn:folio:shard/abc",
        "urn:folio:other/0123456789abcdef0123456789abcdef",
        "urn:folio:shard/0123456789abcdef0123456789abcdef0",
    ],
)
def test_proposition_rejects_malformed_content_iri(bad_iri):
    with pytest.raises(ValidationError, match="content_iri"):
        spanned("p", "text", content_iri=bad_iri)


@pytest.mark.parametrize(
    "history_field",
    [
        pytest.param({}, id="absent"),
        pytest.param({"axiom_history": None}, id="null"),
        pytest.param({"axiom_history": []}, id="empty"),
    ],
)
def test_v3_to_v4_migration_adds_history_and_legacy_migrate_entry(history_field):
    stored = {
        "document_id": "doc-v3",
        "schema_version": 3,
        "propositions": [
            {
                **legacy_proposition("Legal Proposition", False),
                "schema_version": 3,
                **history_field,
            },
            {
                **legacy_proposition("Judicial Legal Conclusion", False),
                "schema_version": 3,
                "axiom_status": "promoted",
                **history_field,
            },
        ],
    }
    original = deepcopy(stored)

    migrated = migrate_record(stored)

    assert migrated["schema_version"] == 4
    first, second = migrated["propositions"]
    assert first["axiom_history"] == []
    assert "content_iri" not in first
    assert second["axiom_history"] == [
        {
            "sequence": 0,
            "from_status": "proposition",
            "to_status": "promoted",
            "action": "migrate",
            "actor_did": None,
            "at": None,
            "reason": "pre-v4 status without recorded transition",
            "signature": None,
        }
    ]
    record = PropositionDocumentRecord.model_validate(migrated)
    assert record.propositions[1].axiom_status.value == "promoted"
    assert record.propositions[1].axiom_history[0].action.value == "migrate"
    assert stored == original
    assert migrate_record(migrated) == migrated


def test_v3_to_v4_migration_accepts_bare_proposition_dict():
    stored = {
        **legacy_proposition("policy proposition", False),
        "schema_version": 3,
        "axiom_status": "superseded",
    }

    migrated = migrate_record(stored)

    assert migrated["schema_version"] == 4
    assert migrated["axiom_history"][0]["to_status"] == "superseded"
    assert Proposition.model_validate(migrated).axiom_status.value == "superseded"


def test_v1_record_with_axiom_status_chains_to_v4():
    stored = {
        "document_id": "doc-v1",
        "schema_version": 1,
        "propositions": [
            {
                **legacy_proposition("dissenting judicial proposition"),
                "axiom_status": "demoted",
            }
        ],
    }

    migrated = migrate_record(stored)

    proposition = migrated["propositions"][0]
    assert proposition["schema_version"] == 4
    assert proposition["proposition_type"] == "Judicial Legal Conclusion"
    assert proposition["axiom_history"][0]["to_status"] == "demoted"
    assert PropositionDocumentRecord.model_validate(migrated).schema_version == 4


def test_stamp_refuses_to_change_iri_bound_by_signed_history():
    from datetime import UTC, datetime

    old_iri = content_iri("https://example.com/old", "text")
    entry = {
        "sequence": 0,
        "from_status": "proposition",
        "to_status": "promoted",
        "action": "promote",
        "actor_did": "did:key:z6MkExample",
        "at": datetime(2026, 10, 9, tzinfo=UTC),
        "signature": {
            "algorithm": "ed25519",
            "key_id": "did:key:z6MkExample#k",
            "value": "AA",
        },
    }
    signed_prop = spanned(
        "p-signed",
        "text",
        content_iri=old_iri,
        axiom_status="promoted",
        axiom_history=[entry],
    )
    record = PropositionDocumentRecord(document_id="doc", propositions=[signed_prop])
    record = record.model_copy(update={"source_uri": SOURCE_URI})
    with pytest.raises(ValueError, match="p-signed"):
        stamp_content_iris(record)

    # Same IRI is fine, and an unsigned proposition may be re-stamped freely.
    same = record.model_copy(update={"source_uri": "https://example.com/old"})
    assert stamp_content_iris(same).propositions[0].content_iri == old_iri
    unsigned = record.model_copy(
        update={"propositions": [spanned("p-free", "text", content_iri=old_iri)]}
    )
    assert stamp_content_iris(unsigned).propositions[0].content_iri == content_iri(
        SOURCE_URI, "text"
    )


@pytest.mark.parametrize("text", ["", "   ", " \r\n\t "])
def test_stamp_skips_empty_text_and_record_rejects_iri_on_empty_text(text):
    record = PropositionDocumentRecord(
        document_id="doc",
        source_uri=SOURCE_URI,
        propositions=[spanned("p-empty", text), spanned("p-full", "text")],
    )
    stamped = stamp_content_iris(record)
    assert stamped.propositions[0].content_iri is None
    assert stamped.propositions[1].content_iri == content_iri(SOURCE_URI, "text")

    iri = content_iri(SOURCE_URI, "text")
    with pytest.raises(ValidationError, match="p-empty"):
        PropositionDocumentRecord(
            document_id="doc",
            source_uri=SOURCE_URI,
            propositions=[spanned("p-empty", text, content_iri=iri)],
        )


def test_v3_to_v4_migration_with_null_axiom_status_invents_no_history():
    stored = {
        **legacy_proposition("Legal Proposition", False),
        "schema_version": 3,
        "axiom_status": None,
    }

    migrated = migrate_record(stored)

    assert migrated["axiom_history"] == []
    assert migrated["axiom_status"] is None  # left for model validation to judge
    with pytest.raises(ValidationError):
        Proposition.model_validate(migrated)


def test_v3_to_v4_migration_preserves_existing_history_and_numbers_it():
    existing = [
        {
            "sequence": 0,
            "from_status": "proposition",
            "to_status": "promoted",
            "action": "migrate",
            "actor_did": None,
            "at": None,
            "reason": "already recorded",
            "signature": None,
        },
        {
            "from_status": "promoted",
            "to_status": "demoted",
            "action": "demote",
            "actor_did": "did:key:z6MkExample",
            "at": "2026-10-09T00:00:00Z",
            "reason": "follow-up review",
            "signature": {
                "algorithm": "ed25519",
                "key_id": "did:key:z6MkExample#k",
                "value": "AA",
            },
        },
    ]
    stored = {
        **legacy_proposition("Legal Proposition", False),
        "schema_version": 3,
        "axiom_status": "demoted",
        "axiom_history": existing,
    }
    original = deepcopy(stored)

    migrated = migrate_record(stored)

    assert migrated["axiom_history"] == [existing[0], {**existing[1], "sequence": 1}]
    assert stored == original
    assert Proposition.model_validate(migrated).axiom_history[0].reason == (
        "already recorded"
    )
    migrated["axiom_history"][1]["signature"]["value"] = "AQ"
    assert stored == original


@pytest.mark.parametrize(
    "history",
    [
        pytest.param("", id="empty-string"),
        pytest.param("legacy", id="string"),
        pytest.param({}, id="empty-object"),
        pytest.param({"reason": "legacy"}, id="object"),
        pytest.param(False, id="boolean"),
        pytest.param(0, id="zero"),
        pytest.param(1, id="number"),
        pytest.param(({},), id="tuple"),
    ],
)
def test_v3_to_v4_migration_rejects_non_list_history(history):
    stored = {"schema_version": 3, "axiom_history": history}
    original = deepcopy(stored)

    with pytest.raises(ValueError, match=r"^axiom_history must be a list$"):
        migrate_record(stored)

    assert stored == original


@pytest.mark.parametrize("entry", [None, "legacy", [], 1])
def test_v3_to_v4_migration_rejects_non_object_history_entry(entry):
    stored = {"schema_version": 3, "axiom_history": [{"reason": "recorded"}, entry]}
    original = deepcopy(stored)

    with pytest.raises(ValueError, match=r"^axiom_history\[1\] must be an object$"):
        migrate_record(stored)

    assert stored == original


@pytest.mark.parametrize(
    ("history", "message"),
    [
        pytest.param({}, r"axiom_history must be a list", id="container"),
        pytest.param([False], r"axiom_history\[0\] must be an object", id="entry"),
    ],
)
def test_v3_to_v4_migration_reports_nested_history_without_mutating_input(history, message):
    stored = {
        "document_id": "doc-v3",
        "schema_version": 3,
        "propositions": [
            {"axiom_history": [{"reason": "recorded"}]},
            {"axiom_history": history},
        ],
    }
    original = deepcopy(stored)

    with pytest.raises(ValueError, match=rf"^propositions\[1\]\.{message}$"):
        migrate_record(stored)

    assert stored == original


def current_record(version=4):
    return {
        "schema_version": version,
        "propositions": [{"schema_version": version, "axiom_history": []}],
        "document_metadata": {"labels": ["original"]},
    }


def test_migration_rejects_downgrade_without_mutating_nested_input():
    stored = current_record()
    before = deepcopy(stored)
    with pytest.raises(ValueError, match="schema downgrades are not supported"):
        migrate_record(stored, target_version=3)
    assert stored == before


@pytest.mark.parametrize(
    ("version", "target_version"),
    [(1, 1), (2, 2), (3, 3), (4, 4), (1, 4), (2, 4), (3, 4)],
)
def test_migration_returns_independently_mutable_nested_data(version, target_version):
    stored = current_record(version)
    migrated = migrate_record(stored, target_version=target_version)
    assert migrated["schema_version"] == target_version
    assert migrated["propositions"][0]["schema_version"] == target_version
    if version == target_version:
        assert migrated == stored
    migrated["document_metadata"]["labels"].append("copy")
    migrated["propositions"][0]["axiom_history"].append({"reason": "copy"})
    assert stored == current_record(version)


def test_missing_migration_step_preserves_input(monkeypatch):
    monkeypatch.delitem(MIGRATIONS, (3, 4))
    stored = {"schema_version": 3, "document_metadata": {"labels": ["original"]}}
    before = deepcopy(stored)
    with pytest.raises(ValueError, match="no migration registered for v3 to v4"):
        migrate_record(stored)
    assert stored == before


def test_nonconsecutive_migration_registration_is_rejected():
    with pytest.raises(ValueError, match="advance exactly one version"):
        register_migration(4, 6)


def test_duplicate_registration_cannot_replace_a_migration_step():
    builtin = MIGRATIONS[(1, 2)]

    def replacement(data):
        return data

    with pytest.raises(
        ValueError, match=r"^a migration from v1 to v2 is already registered$"
    ):
        register_migration(1, 2)(replacement)

    assert MIGRATIONS[(1, 2)] is builtin


def test_reloaded_module_may_register_its_step_again(monkeypatch):
    monkeypatch.setitem(MIGRATIONS, (4, 5), None)
    del MIGRATIONS[(4, 5)]

    def load():
        def step(data):
            return data

        return step

    first, second = load(), load()
    register_migration(4, 5)(first)
    register_migration(4, 5)(first)
    register_migration(4, 5)(second)

    assert MIGRATIONS[(4, 5)] is second


def test_consecutive_registration_returns_and_dispatches_callback_once(monkeypatch):
    # Replace the registry for this test so the callback cannot leak to later tests.
    from folio_propositions import interchange

    monkeypatch.setattr(interchange, "MIGRATIONS", {})
    calls = []

    def step(data):
        calls.append(deepcopy(data))
        data["schema_version"] = 5
        data["document_metadata"]["labels"].append("migrated")
        return data

    assert register_migration(4, 5)(step) is step
    stored = {"schema_version": 4, "document_metadata": {"labels": ["original"]}}
    before = deepcopy(stored)
    migrated = migrate_record(stored, target_version=5)
    assert calls == [before]
    assert migrated == {
        "schema_version": 5,
        "document_metadata": {"labels": ["original", "migrated"]},
    }
    assert stored == before


@pytest.mark.parametrize(
    "step",
    [
        pytest.param(lambda data: data, id="unstamped"),
        pytest.param(lambda data: {**data, "schema_version": 6}, id="wrong-stamp"),
        pytest.param(lambda data: {**data, "schema_version": "5"}, id="string-stamp"),
        pytest.param(lambda data: data.update(schema_version=5), id="returns-none"),
    ],
)
def test_step_that_does_not_return_its_stamped_record_is_rejected(step, monkeypatch):
    # A stale stamp would make the next migrate_record call run the step again.
    monkeypatch.setitem(MIGRATIONS, (4, 5), step)

    with pytest.raises(
        ValueError,
        match=r"^migration v4 to v5 must return a record with schema_version 5$",
    ):
        migrate_record({"schema_version": 4}, target_version=5)


@pytest.fixture
def migration_must_not_run(monkeypatch):
    def fail(_data):
        pytest.fail("migration step was dispatched")

    for versions in MIGRATIONS:
        monkeypatch.setitem(MIGRATIONS, versions, fail)


@pytest.mark.parametrize("propositions", [None, {}, "legacy", False, ({},)])
def test_migration_rejects_non_list_propositions_before_dispatch(
    propositions, migration_must_not_run
):
    stored = {"schema_version": 3, "propositions": propositions}

    with pytest.raises(ValueError, match=r"^propositions must be a list$"):
        migrate_record(stored)


@pytest.mark.parametrize("entry", [None, "legacy", [], 1])
def test_migration_rejects_non_object_proposition_before_dispatch(
    entry, migration_must_not_run
):
    stored = {"schema_version": 3, "propositions": [{"schema_version": 3}, entry]}

    with pytest.raises(ValueError, match=r"^propositions\[1\] must be an object$"):
        migrate_record(stored)


@pytest.mark.parametrize(
    ("propositions", "message"),
    [
        ({}, r"propositions must be a list"),
        ([None], r"propositions\[0\] must be an object"),
    ],
)
def test_migration_rejects_malformed_propositions_at_current_version(
    propositions, message
):
    stored = {**current_record(), "propositions": propositions}

    with pytest.raises(ValueError, match=rf"^{message}$"):
        migrate_record(stored, target_version=stored["schema_version"])


def test_migration_preserves_empty_proposition_list():
    stored = {"document_id": "empty-doc", "schema_version": 3, "propositions": []}

    assert migrate_record(stored) == {**stored, "schema_version": 4}


@pytest.mark.parametrize("stored", [None, [], [{"schema_version": 3}], "legacy", 3])
def test_non_object_record_is_rejected_before_migration(stored, migration_must_not_run):
    # json.loads returns any of these for a file that does not hold a record.
    with pytest.raises(ValueError, match=r"^record must be an object$"):
        migrate_record(stored)


@pytest.mark.parametrize(
    "stored",
    [
        {},
        {"schema_version": None},
        {"schema_version": "2"},
        {"schema_version": True},
        {"schema_version": False},
        {"schema_version": 3.0},
        {"schema_version": 3.5},
        {"schema_version": 0},
        {"schema_version": -1},
    ],
)
def test_invalid_record_version_is_rejected_before_migration(
    stored, migration_must_not_run
):
    with pytest.raises(ValueError, match="record schema_version must be an integer"):
        migrate_record(stored)


@pytest.mark.parametrize(
    "target_version", [True, False, 1.0, 4.0, 3.5, "4", None, 0, -1]
)
def test_invalid_target_version_is_rejected_before_migration(
    target_version, migration_must_not_run
):
    with pytest.raises(ValueError, match="target_version"):
        migrate_record(current_record(1), target_version=target_version)


@pytest.mark.parametrize(
    ("record_version", "child_version"),
    [
        (1, True),
        (1, False),
        (3, 3.0),
        (3, 3.5),
        (3, "3"),
        (3, None),
        (3, 0),
        (3, -1),
        (4, 4.0),
    ],
)
def test_invalid_child_version_is_rejected_before_migration(
    record_version, child_version, migration_must_not_run
):
    stored = current_record(record_version)
    stored["propositions"][0]["schema_version"] = child_version
    with pytest.raises(ValueError, match="proposition schema_version"):
        migrate_record(stored)


@pytest.mark.parametrize("stamp", [2, None, "3"])
def test_child_version_error_locates_the_proposition(stamp):
    child = legacy_proposition("Legal Proposition", False)
    good = {**child, "schema_version": 3}
    bad = {**child, "schema_version": stamp}
    stored = {"schema_version": 3, "propositions": [good, bad, good]}

    with pytest.raises(ValueError, match=r"^propositions\[1\]: proposition schema_v"):
        migrate_record(stored)


@pytest.mark.parametrize("version", [1, 2, 3])
def test_historical_migration_fills_missing_child_version(version):
    child = legacy_proposition("Legal Proposition", False)
    del child["schema_version"]
    stored = {"schema_version": version, "propositions": [child]}
    migrated = migrate_record(stored)
    assert migrated["schema_version"] == 4
    assert migrated["propositions"][0]["schema_version"] == 4
    assert "schema_version" not in child


def test_current_version_noop_rejects_missing_child_version():
    stored = {"schema_version": 4, "propositions": [{"id": "unstamped"}]}
    with pytest.raises(ValueError, match="proposition schema_version must match"):
        migrate_record(stored)
