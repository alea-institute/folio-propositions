"""Property-based tests for the promises consumers build on.

Hypothesis generates the inputs. The profile is derandomized, so every run
checks the same examples and a CI failure reproduces locally.
"""

import json
import unicodedata
from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from jsonschema import Draft202012Validator

from folio_propositions import (
    AXIOM_TRANSITION_ACTIONS,
    AxiomStatus,
    AxiomTransitionDraft,
    DidKeyEd25519Verifier,
    Proposition,
    PropositionDocumentRecord,
    apply_transition,
    content_identity,
    content_iri,
    did_key_from_public_bytes,
    migrate_record,
    normalize_source_uri,
    normalize_span,
    sign_transition,
    stamp_content_iris,
    transition_signing_payload,
    verify_history,
)

STABLE = settings(derandomize=True, deadline=None, database=None)
SOURCE_URI = "https://example.com/opinions/palsgraf"
RECORD_SCHEMA = Draft202012Validator(
    json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "conformance"
            / "document-record.schema.json"
        ).read_text(encoding="utf-8")
    )
)


def with_shuffled_keys(value, rng):
    """Rebuild nested JSON with every object's keys in a random order."""

    if isinstance(value, dict):
        items = [(key, with_shuffled_keys(item, rng)) for key, item in value.items()]
        rng.shuffle(items)
        return dict(items)
    if isinstance(value, list):
        return [with_shuffled_keys(item, rng) for item in value]
    return value


# --- Content identity -------------------------------------------------------

UNICODE_FORMS = st.sampled_from(["NFC", "NFD"])
LINES = st.lists(
    st.text(st.characters(exclude_characters="\r\n", exclude_categories=["Cs"])),
    min_size=1,
    max_size=4,
)
PADDING = st.text(st.sampled_from(" \t\n\r\u001c\u0085\u00a0\u2003\u3000"), max_size=3)
SPANS = st.text(min_size=1).filter(normalize_span)


@STABLE
@given(LINES, st.sampled_from(["\n", "\r\n", "\r"]), UNICODE_FORMS, PADDING, PADDING)
def test_equivalent_spans_share_one_identity(lines, newline, form, before, after):
    span = "\n".join(lines)
    assume(normalize_span(span))
    variant = before + unicodedata.normalize(form, newline.join(lines)) + after

    assert content_identity(SOURCE_URI, variant) == content_identity(SOURCE_URI, span)


@STABLE
@given(SPANS)
def test_normalized_span_keeps_its_identity(span):
    normalized = normalize_span(span)

    assert normalize_span(normalized) == normalized
    assert content_iri(SOURCE_URI, normalized) == content_iri(SOURCE_URI, span)


@STABLE
@given(SPANS, SPANS)
def test_different_normalized_spans_have_different_identities(first, second):
    assume(normalize_span(first) != normalize_span(second))

    assert content_identity(SOURCE_URI, first) != content_identity(SOURCE_URI, second)


@STABLE
@given(
    st.lists(st.text(min_size=1, max_size=6), min_size=1, max_size=3),
    UNICODE_FORMS,
    st.sampled_from(["https://example.com", "HTTPS://Example.COM"]),
    st.sampled_from(["", "/", "//"]),
)
def test_equivalent_source_uris_share_one_identity(segments, form, origin, tail):
    # urlsplit gives these characters structural meaning or drops them.
    path = "".join("/" + segment for segment in segments)
    assume(not set(path) & set("?#\t\r\n") and not path.endswith("/"))
    canonical = normalize_source_uri("https://example.com" + path)
    variant = origin + unicodedata.normalize(form, path) + tail

    assert normalize_source_uri(variant) == canonical
    assert normalize_source_uri(canonical) == canonical
    assert content_iri(variant, "span") == content_iri(canonical, "span")


@STABLE
@given(st.lists(SPANS, min_size=1, max_size=4), st.randoms(use_true_random=False))
def test_stamps_survive_key_order_and_serialization(spans, rng):
    record = stamp_content_iris(
        PropositionDocumentRecord(
            document_id="doc",
            source_uri=SOURCE_URI,
            propositions=[
                proposition(f"p-{index}", span) for index, span in enumerate(spans)
            ],
        )
    )
    stored = with_shuffled_keys(json.loads(record.model_dump_json()), rng)

    reloaded = PropositionDocumentRecord.model_validate_json(json.dumps(stored))

    assert reloaded == record
    assert stamp_content_iris(reloaded) == record
    assert [item.content_iri for item in reloaded.propositions] == [
        content_iri(SOURCE_URI, span) for span in spans
    ]


# --- Signed history ---------------------------------------------------------


def did_of(key):
    raw = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return did_key_from_public_bytes(raw)


KEY = Ed25519PrivateKey.generate()
DID = did_of(KEY)
OTHER_DID = did_of(Ed25519PrivateKey.generate())
VERIFIER = DidKeyEd25519Verifier()
START = datetime(2026, 1, 1, tzinfo=UTC)


def proposition(proposition_id, text, **overrides):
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


@st.composite
def signed_records(draw, min_entries=1):
    """A stored record whose one proposition followed random legal transitions."""

    value = proposition("p-1", "span", content_iri=content_iri(SOURCE_URI, "span"))
    at = START
    for sequence in range(draw(st.integers(min_entries, 5))):
        choices = [
            (target, action)
            for (source, target), actions in AXIOM_TRANSITION_ACTIONS.items()
            for action in sorted(actions)
            if source is value.axiom_status
            and (target is not AxiomStatus.SUPERSEDED or sequence + 1 >= min_entries)
        ]
        if not choices:
            break
        to_status, action = draw(st.sampled_from(choices))
        at += timedelta(microseconds=draw(st.integers(1, 10**12)))
        zone = timezone(timedelta(minutes=draw(st.integers(-14 * 60, 14 * 60))))
        entry = AxiomTransitionDraft(
            sequence=sequence,
            from_status=value.axiom_status,
            to_status=to_status,
            action=action,
            actor_did=DID,
            at=at.astimezone(zone),
            reason=draw(st.text(min_size=1, max_size=20).filter(str.strip)),
        )
        signed = sign_transition(value.id, value.content_iri, entry, KEY, f"{DID}#key")
        value = apply_transition(value, signed, VERIFIER)
    record = PropositionDocumentRecord(
        document_id="doc", source_uri=SOURCE_URI, propositions=[value]
    )
    return json.loads(record.model_dump_json())


def load_and_verify(stored):
    record = PropositionDocumentRecord.model_validate_json(json.dumps(stored))
    for value in record.propositions:
        verify_history(value, VERIFIER)
    return record


@STABLE
@given(signed_records(), st.randoms(use_true_random=False))
def test_signed_history_verifies_after_key_order_and_serialization(stored, rng):
    record = load_and_verify(with_shuffled_keys(stored, rng))

    assert json.loads(record.model_dump_json()) == stored
    RECORD_SCHEMA.validate(stored)


@STABLE
@given(signed_records())
def test_signing_payload_is_canonical_and_covers_every_signed_field(stored):
    value = load_and_verify(stored).propositions[0]
    for entry, raw in zip(
        value.axiom_history, stored["propositions"][0]["axiom_history"], strict=True
    ):
        at = datetime.fromisoformat(raw["at"]).astimezone(UTC).replace(tzinfo=None)
        expected = {
            "action": raw["action"],
            "actor_did": raw["actor_did"],
            "at": f"{at.isoformat()}Z",
            "content_iri": value.content_iri,
            "from_status": raw["from_status"],
            "proposition_id": value.id,
            "reason": raw["reason"],
            "schema_version": 4,
            "sequence": raw["sequence"],
            "to_status": raw["to_status"],
        }

        payload = transition_signing_payload(value.id, value.content_iri, entry)

        assert payload.decode("utf-8") == json.dumps(
            expected, separators=(",", ":"), ensure_ascii=False
        )


@STABLE
@given(signed_records(min_entries=2), st.data(), st.booleans())
def test_reordered_history_is_detected(stored, data, renumber):
    value = stored["propositions"][0]
    history = value["axiom_history"]
    order = data.draw(st.permutations(range(len(history))))
    assume(order != sorted(order))
    value["axiom_history"] = [history[index] for index in order]
    if renumber:
        for index, entry in enumerate(value["axiom_history"]):
            entry["sequence"] = index
        value["axiom_status"] = value["axiom_history"][-1]["to_status"]

    with pytest.raises(ValueError):
        load_and_verify(stored)


@STABLE
@given(signed_records(), st.data(), st.booleans())
def test_removing_an_entry_before_the_last_is_detected(stored, data, renumber):
    value = stored["propositions"][0]
    history = value["axiom_history"]
    assume(len(history) > 1)
    del history[data.draw(st.integers(0, len(history) - 2))]
    if renumber:
        for index, entry in enumerate(history):
            entry["sequence"] = index

    with pytest.raises(ValueError):
        load_and_verify(stored)


@STABLE
@given(signed_records(), st.data())
def test_truncated_history_is_detected_when_the_final_status_differs(stored, data):
    # A shortened history that still ends in the recorded status is valid on
    # its own; docs/migration-0.4.0.md tells callers to keep checkpoints.
    value = stored["propositions"][0]
    kept = value["axiom_history"][
        : data.draw(st.integers(0, len(value["axiom_history"]) - 1))
    ]
    remaining = kept[-1]["to_status"] if kept else "proposition"
    assume(remaining != value["axiom_status"])
    value["axiom_history"] = kept

    with pytest.raises(ValueError):
        load_and_verify(stored)


def _claim_other_actor(entry):
    entry["actor_did"] = OTHER_DID
    entry["signature"]["key_id"] = f"{OTHER_DID}#key"


def _shift_time(entry):
    at = datetime.fromisoformat(entry["at"])
    entry["at"] = (at + timedelta(microseconds=1)).isoformat()


def _flip_signature(entry):
    value = entry["signature"]["value"]
    entry["signature"]["value"] = ("A" if value[0] != "A" else "B") + value[1:]


ENTRY_EDITS = {
    "sequence": lambda entry: entry.update(sequence=entry["sequence"] + 1),
    "reason": lambda entry: entry.update(reason=entry["reason"] + "."),
    "actor": _claim_other_actor,
    "time": _shift_time,
    "signature": _flip_signature,
    "drop-reason": lambda entry: entry.update(reason=None),
    "drop-signature": lambda entry: entry.update(signature=None),
}


@STABLE
@given(signed_records(), st.data(), st.sampled_from(sorted(ENTRY_EDITS)))
def test_edited_history_entry_is_detected(stored, data, edit):
    entry = data.draw(st.sampled_from(stored["propositions"][0]["axiom_history"]))
    ENTRY_EDITS[edit](entry)

    with pytest.raises(ValueError):
        load_and_verify(stored)


@STABLE
@given(signed_records(), st.data())
def test_relabelled_status_or_action_is_detected(stored, data):
    value = stored["propositions"][0]
    entry = value["axiom_history"][-1]
    pair, action = data.draw(
        st.sampled_from(
            [
                (pair, action)
                for pair, actions in AXIOM_TRANSITION_ACTIONS.items()
                for action in sorted(actions)
            ]
        )
    )
    changes = {
        "from_status": pair[0].value,
        "to_status": pair[1].value,
        "action": action.value,
    }
    assume(any(entry[field] != label for field, label in changes.items()))
    entry.update(changes)
    value["axiom_status"] = entry["to_status"]

    with pytest.raises(ValueError):
        load_and_verify(stored)


@STABLE
@given(signed_records(), st.sampled_from(["id", "content_iri", "text"]))
def test_history_moved_to_another_proposition_is_detected(stored, field):
    value = stored["propositions"][0]
    other_iri = content_iri(SOURCE_URI, "other")
    if field == "id":
        value["id"] = "p-2"
    elif field == "content_iri":
        value["content_iri"] = other_iri
        stored["source_uri"] = None
    else:
        value.update(text="other", end_char=5, content_iri=other_iri)

    with pytest.raises(ValueError):
        load_and_verify(stored)


# --- Migration --------------------------------------------------------------

# The v4 meaning of each historical type, written out independently of the
# step-by-step rewrites. True means that the label stays a working proposal.
V2_TYPES = {
    "party proposition of law": ("Legal Proposition", False),
    "party proposition of fact": ("Factual Statement", False),
    "judicial proposition of law": ("Judicial Legal Conclusion", False),
    "judicial proposition of fact": ("Judicial Finding of Fact", False),
    "stipulation": ("stipulation", False),
    "arguendo assumption": ("arguendo assumption", False),
    "judicial notice": ("judicial notice", False),
    "cited-authority proposition": ("cited-authority proposition", False),
    "hypothetical illustration": ("hypothetical illustration", False),
    "policy proposition": ("policy proposition", False),
    "definitional proposition": ("definitional proposition", True),
    "a type nobody registered": ("a type nobody registered", True),
}
MEANINGS = {
    1: {
        **V2_TYPES,
        "dissenting judicial proposition": ("Judicial Legal Conclusion", False),
        "hypothetical party claim": ("hypothetical illustration", False),
    },
    2: V2_TYPES,
    3: {label: (label, is_new) for label, is_new in V2_TYPES.values()},
}
JSON_VALUES = st.recursive(
    st.none() | st.booleans() | st.integers(-9, 9) | st.text(max_size=5),
    lambda inner: (
        st.lists(inner, max_size=3)
        | st.dictionaries(st.text(max_size=5), inner, max_size=3)
    ),
    max_leaves=5,
)
# Fields that a migration step may rewrite; every other field must survive.
REWRITTEN = {"schema_version", "proposition_type", "is_new_type", "axiom_history"}


@st.composite
def historical_propositions(draw, version, index=0):
    label = draw(st.sampled_from(sorted(MEANINGS[version])))
    text = draw(st.text(max_size=8))
    stored = {
        "id": f"p-{index}",
        "schema_version": version,
        "start_char": 0,
        "end_char": len(text),
        "text": text,
        "proposition_type": label,
        "is_new_type": MEANINGS[version][label][1],
        "asserter": draw(st.none() | st.just({"role": "party", "name": "A"})),
        "validator": None,
        "disposition": draw(st.sampled_from(["accepted", "unresolved"])),
        "triple_ids": draw(st.lists(st.text(max_size=3), max_size=2)),
        "consumer_extension": draw(JSON_VALUES),
    }
    if draw(st.booleans()):
        stored["axiom_status"] = draw(st.sampled_from(AxiomStatus)).value
    return stored


@st.composite
def historical_records(draw):
    version = draw(st.sampled_from([1, 2, 3]))
    if draw(st.booleans()):
        return draw(historical_propositions(version))
    return {
        "document_id": draw(st.text(max_size=5)),
        "schema_version": version,
        "document_metadata": draw(st.none() | st.just({"court": "N.Y."})),
        "propositions": [
            draw(historical_propositions(version, index))
            for index in range(draw(st.integers(0, 3)))
        ],
    }


def propositions_of(stored):
    return stored.get("propositions", [stored])


@STABLE
@given(historical_records())
def test_migration_is_idempotent_and_leaves_its_input_alone(stored):
    before = deepcopy(stored)

    migrated = migrate_record(stored)

    assert stored == before
    assert migrate_record(migrated) == migrated


@STABLE
@given(historical_records(), st.randoms(use_true_random=False))
def test_migration_ignores_key_order_serialization_and_stopovers(stored, rng):
    migrated = migrate_record(stored)
    staged = with_shuffled_keys(json.loads(json.dumps(stored)), rng)
    for version in range(stored["schema_version"], 5):
        staged = json.loads(json.dumps(migrate_record(staged, version)))

    assert staged == migrated


@STABLE
@given(historical_records())
def test_migration_preserves_meaning(stored):
    migrated = migrate_record(stored)
    model = PropositionDocumentRecord if "propositions" in stored else Proposition
    model.model_validate(migrated)

    old, new = propositions_of(stored), propositions_of(migrated)
    assert len(new) == len(old)
    for before, after in zip(old, new, strict=True):
        assert (after["proposition_type"], after["is_new_type"]) == MEANINGS[
            stored["schema_version"]
        ][before["proposition_type"]]
        assert {k: v for k, v in after.items() if k not in REWRITTEN} == {
            k: v for k, v in before.items() if k not in REWRITTEN
        }
        status = before.get("axiom_status", "proposition")
        assert Proposition.model_validate(after).axiom_status == status
        assert [entry["to_status"] for entry in after["axiom_history"]] == (
            [] if status == "proposition" else [status]
        )


@pytest.mark.parametrize("stale_flag", [False, True])
@pytest.mark.parametrize(
    ("version", "label"),
    [
        *((1, label) for label in MEANINGS[1] if label != "a type nobody registered"),
        *((2, label) for label in V2_TYPES if label.endswith((" of law", " of fact"))),
    ],
)
def test_migration_recomputes_a_stale_new_type_flag(version, label, stale_flag):
    # Enumerated, because random draws rarely hit one label with a stale flag.
    stored = {
        "schema_version": version,
        "proposition_type": label,
        "is_new_type": stale_flag,
    }

    migrated = migrate_record(stored)

    assert (migrated["proposition_type"], migrated["is_new_type"]) == MEANINGS[version][
        label
    ]
