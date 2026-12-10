import base64
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives.asymmetric import ed25519

from folio_propositions import (
    AxiomTransition,
    AxiomTransitionDraft,
    DidKeyEd25519Verifier,
    TransitionSignature,
    did_key_from_public_bytes,
    sign_transition,
    transition_signing_payload,
)
from folio_propositions.signing import base58btc_encode, public_bytes_from_did_key


@pytest.mark.parametrize("length", [31, 33])
def test_raw_public_key_requires_exactly_32_bytes(length):
    with pytest.raises(ValueError, match="Ed25519 public keys are 32 bytes"):
        did_key_from_public_bytes(bytes(length))


def test_raw_public_key_round_trip():
    raw = bytes(range(32))
    assert public_bytes_from_did_key(did_key_from_public_bytes(raw)) == raw


@pytest.mark.parametrize(
    "decoded",
    [b"\xec\x01" + bytes(32), b"\xed\x01" + bytes(31), b"\xed\x01" + bytes(33)],
    ids=["wrong-codec", "short-key", "long-key"],
)
def test_valid_base58_with_wrong_codec_or_key_length_is_rejected(decoded):
    did = "did:key:z" + base58btc_encode(decoded)
    with pytest.raises(ValueError, match="does not encode an Ed25519 public key"):
        public_bytes_from_did_key(did)


@pytest.mark.parametrize(
    "value",
    ["A" * 129, "a", "\u00e9"],
    ids=["overlong", "malformed", "non-ascii"],
)
def test_invalid_signature_encodings_return_false(value):
    key = ed25519.Ed25519PrivateKey.generate()
    did = did_key_from_public_bytes(key.public_key().public_bytes_raw())
    payload = b"synthetic signing boundary test"
    signature = TransitionSignature(
        algorithm="ed25519",
        key_id=f"{did}#key",
        value=base64.urlsafe_b64encode(key.sign(payload)).rstrip(b"=").decode("ascii"),
    )
    verifier = DidKeyEd25519Verifier()
    assert verifier.verify(payload, signature, did) is True
    invalid = signature.model_copy(update={"value": value})
    assert verifier.verify(payload, invalid, did) is False


@pytest.mark.parametrize(
    "alter",
    [
        pytest.param(lambda value: value[:4] + " \t\n" + value[4:], id="whitespace"),
        pytest.param(lambda value: value + "==!", id="punctuation"),
        pytest.param(lambda value: value.replace("-", "+"), id="standard-plus"),
        pytest.param(lambda value: value.replace("_", "/"), id="standard-slash"),
        pytest.param(lambda value: value + "=", id="one-pad"),
        pytest.param(lambda value: value + "===", id="three-pads"),
        pytest.param(
            lambda value: value[:4] + "=" + value[4:] + "==", id="interior-pad"
        ),
        # Each substitution changes only an unused bit in the last digit.
        pytest.param(
            lambda value: (
                value[:-1] + value[-1].translate(str.maketrans("AQgw", "BRhx"))
            ),
            id="nonzero-pad-bits",
        ),
    ],
)
def test_malformed_spelling_of_valid_signature_is_rejected(alter):
    # This synthetic key and payload produce both URL-specific characters.
    key = ed25519.Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    payload = b"synthetic Ed25519 signature"
    did = did_key_from_public_bytes(key.public_key().public_bytes_raw())
    encoded = base64.urlsafe_b64encode(key.sign(payload)).decode("ascii")
    value = encoded.removesuffix("==")
    signature = TransitionSignature(
        algorithm="ed25519", key_id=f"{did}#key", value=value
    )
    verifier = DidKeyEd25519Verifier()
    assert verifier.verify(payload, signature, did) is True

    altered = signature.model_copy(update={"value": alter(value)})
    assert altered.value != value
    assert verifier.verify(payload, altered, did) is False


@pytest.mark.parametrize("length", [63, 65])
def test_wrong_decoded_length_is_rejected_before_calling_cryptography(length):
    did = did_key_from_public_bytes(bytes(range(32)))
    value = base64.urlsafe_b64encode(bytes(length)).decode("ascii").rstrip("=")
    signature = TransitionSignature(
        algorithm="ed25519", key_id=f"{did}#key", value=value
    )

    with patch.object(ed25519, "Ed25519PublicKey") as public_key:
        verified = DidKeyEd25519Verifier().verify(b"synthetic payload", signature, did)

    public_key.from_public_bytes.assert_not_called()
    assert verified is False


@pytest.mark.parametrize(
    "padded", [False, True], ids=["signer-output", "legacy-padded"]
)
def test_signed_transition_verifies_after_json_round_trip(padded):
    key = ed25519.Ed25519PrivateKey.generate()
    did = did_key_from_public_bytes(key.public_key().public_bytes_raw())
    proposition_id = "p-test"
    content_iri = "urn:example:content"
    draft = AxiomTransitionDraft(
        sequence=0,
        from_status="proposition",
        to_status="promoted",
        action="promote",
        actor_did=did,
        at=datetime(2026, 12, 10, tzinfo=UTC),
        reason="Reviewed",
    )
    signed = sign_transition(proposition_id, content_iri, draft, key, f"{did}#key")
    assert signed.signature is not None
    payload = transition_signing_payload(proposition_id, content_iri, draft)
    padded_value = base64.urlsafe_b64encode(key.sign(payload)).decode("ascii")
    assert signed.signature.value + "==" == padded_value
    if padded:
        signed.signature.value = padded_value

    received = AxiomTransition.model_validate_json(signed.model_dump_json())
    assert received.signature is not None
    received_payload = transition_signing_payload(proposition_id, content_iri, received)
    verifier = DidKeyEd25519Verifier()
    assert verifier.verify(received_payload, received.signature, did) is True
