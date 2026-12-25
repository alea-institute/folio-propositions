"""Signed axiom lifecycle for propositions.

A proposition starts as a plain ``proposition``. Promotion, demotion,
rejection, overrides, and supersession are recorded as an append-only history of
:class:`AxiomTransition` entries, each signed by the acting identity (a DID).
:func:`apply_transition` is the only sanctioned way to advance
``Proposition.axiom_status``; it checks the transition table and verifies the
signature through a caller-supplied :class:`TransitionVerifier`.

Each entry carries its 0-based ``sequence`` (its history index), and the
signature covers the proposition id, its stamped content IRI, and that
sequence. An old signed entry therefore cannot be re-appended to roll a status
back, nor replayed onto another proposition or span. A signed transition
requires a stamped ``content_iri``.

Two actions record *why* a status changed rather than adding new statuses:

- ``reject`` moves an unreviewed ``proposition`` to ``demoted`` when automated
  verification or a reviewer rejects it. It is the only way to reach
  ``demoted`` without first being ``promoted``.
- ``override`` lets an authorized person overturn a status between
  ``promoted`` and ``demoted`` in either direction (for example, demoting an
  axiom that automated verification promoted). It shares those pairs with the
  default ``demote`` and ``promote`` actions; the action label is what marks
  the change as a human override of an automated status.

Both require a non-blank ``reason``. The signer is the recorded author, and
the reason and action are covered by the signature.

``did:key`` identities are self-certifying: a valid signature proves only that
the holder of that key signed. Consumers must check ``actor_did`` against their
own set of authorized signers.

The ``migrate`` action is reserved for schema migrations that must record a
pre-v4 status for which no signed transition exists. It is never accepted by
:func:`apply_transition` and carries no signature, so :func:`verify_history`
rejects it unless the caller opts in with ``allow_legacy_migrate=True``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal, Protocol

from pydantic import BaseModel, Field, model_validator

if TYPE_CHECKING:
    from .models import Proposition

# The signing payload is a frozen wire format. It stays at 4 even if the
# record SCHEMA_VERSION later advances, so existing signatures keep verifying.
SIGNING_PAYLOAD_VERSION = 4


class AxiomStatus(str, Enum):
    PROPOSITION = "proposition"
    PROMOTED = "promoted"
    DEMOTED = "demoted"
    SUPERSEDED = "superseded"


class AxiomAction(str, Enum):
    PROMOTE = "promote"
    DEMOTE = "demote"
    SUPERSEDE = "supersede"
    REJECT = "reject"
    OVERRIDE = "override"
    MIGRATE = "migrate"


# Default action for each legal status pair. Kept one-action-per-pair for
# backward compatibility; AXIOM_TRANSITION_ACTIONS is the full legality table.
AXIOM_TRANSITIONS: Mapping[tuple[AxiomStatus, AxiomStatus], AxiomAction] = (
    MappingProxyType(
        {
            (AxiomStatus.PROPOSITION, AxiomStatus.PROMOTED): AxiomAction.PROMOTE,
            (AxiomStatus.PROPOSITION, AxiomStatus.DEMOTED): AxiomAction.REJECT,
            (AxiomStatus.PROMOTED, AxiomStatus.DEMOTED): AxiomAction.DEMOTE,
            (AxiomStatus.DEMOTED, AxiomStatus.PROMOTED): AxiomAction.PROMOTE,
            (AxiomStatus.PROPOSITION, AxiomStatus.SUPERSEDED): AxiomAction.SUPERSEDE,
            (AxiomStatus.PROMOTED, AxiomStatus.SUPERSEDED): AxiomAction.SUPERSEDE,
            (AxiomStatus.DEMOTED, AxiomStatus.SUPERSEDED): AxiomAction.SUPERSEDE,
        }
    )
)

# Every action legal for each status pair: the default action plus
# ``override`` between promoted and demoted.
_OVERRIDABLE = frozenset(
    {
        (AxiomStatus.PROMOTED, AxiomStatus.DEMOTED),
        (AxiomStatus.DEMOTED, AxiomStatus.PROMOTED),
    }
)
AXIOM_TRANSITION_ACTIONS: Mapping[
    tuple[AxiomStatus, AxiomStatus], frozenset[AxiomAction]
] = MappingProxyType(
    {
        pair: (
            frozenset({action, AxiomAction.OVERRIDE})
            if pair in _OVERRIDABLE
            else frozenset({action})
        )
        for pair, action in AXIOM_TRANSITIONS.items()
    }
)

# Actions that must carry a non-blank ``reason``.
REASON_REQUIRED_ACTIONS: frozenset[AxiomAction] = frozenset(
    {AxiomAction.REJECT, AxiomAction.OVERRIDE}
)


class IllegalAxiomTransition(ValueError):
    """A status change or history violates the axiom lifecycle rules."""


class AxiomSignatureError(ValueError):
    """A transition signature is missing or does not verify."""


class TransitionSignature(BaseModel):
    algorithm: Literal["ed25519"]
    key_id: str
    value: str


def _utc_instant(at: datetime) -> datetime:
    """Return ``at`` in UTC; raise ``ValueError`` unless it is a storable instant.

    Convert before comparing: Python orders two datetimes that share one
    ``tzinfo`` by wall clock and ignores ``fold``, which misorders entries
    signed in the hour a clock change repeats. JSON writes offsets as
    ``+HH:MM``, so an offset with seconds would reload as another instant and
    break the signature.
    """

    offset = at.utcoffset()
    if offset is None:
        raise ValueError("transition timestamp must be timezone-aware")
    if offset % timedelta(minutes=1):
        raise ValueError(
            "transition timestamp UTC offset must be a whole number of minutes"
        )
    try:
        return at.astimezone(UTC)
    except OverflowError as error:
        raise ValueError(
            "transition timestamp is outside the range representable in UTC"
        ) from error


def _label(member: Enum) -> str:
    """Return an enum value for a message.

    Models do not validate assignment, so a caller who assigns the stored
    spelling leaves a plain value here instead of an enum member.
    """

    return str(member.value if isinstance(member, Enum) else member)


def _check_legal(
    from_status: AxiomStatus,
    to_status: AxiomStatus,
    action: AxiomAction,
    reason: str | None = None,
) -> str | None:
    """Return why the transition is illegal, or ``None`` when it is legal."""

    if action is AxiomAction.MIGRATE:
        if from_status == to_status:
            return "a migrate entry must change the status"
        return None
    allowed = AXIOM_TRANSITION_ACTIONS.get((from_status, to_status))
    if allowed is None:
        return f"illegal axiom transition {_label(from_status)} -> {_label(to_status)}"
    if action not in allowed:
        names = " or ".join(sorted(value.value for value in allowed))
        return (
            f"transition {_label(from_status)} -> {_label(to_status)} requires "
            f"action {names}, not {_label(action)}"
        )
    if action in REASON_REQUIRED_ACTIONS and (reason is None or not reason.strip()):
        return f"a {_label(action)} transition requires a non-blank reason"
    return None


class _TransitionBody(BaseModel):
    sequence: int = Field(ge=0)
    from_status: AxiomStatus
    to_status: AxiomStatus
    action: AxiomAction
    actor_did: str | None
    at: datetime | None
    reason: str | None = None

    def _validate_body(self) -> None:
        # A migrate entry's time is never ordered or signed, so it only has to
        # be timezone-aware; stored records with an extreme one keep loading.
        if self.at is not None and self.at.utcoffset() is None:
            raise ValueError("transition timestamp must be timezone-aware")
        if self.at is not None and self.action is not AxiomAction.MIGRATE:
            _utc_instant(self.at)
        if self.action is not AxiomAction.MIGRATE and (
            self.actor_did is None or self.at is None
        ):
            raise ValueError("signed transitions require actor_did and at")
        problem = _check_legal(
            self.from_status, self.to_status, self.action, self.reason
        )
        if problem is not None:
            raise ValueError(problem)


class AxiomTransitionDraft(_TransitionBody):
    """An unsigned transition: the input to :func:`sign_transition`."""

    @model_validator(mode="after")
    def validate_draft(self) -> AxiomTransitionDraft:
        self._validate_body()
        return self


class AxiomTransition(_TransitionBody):
    """One recorded, signed (or legacy ``migrate``) status change."""

    signature: TransitionSignature | None = None

    @model_validator(mode="after")
    def validate_transition(self) -> AxiomTransition:
        self._validate_body()
        if self.action is AxiomAction.MIGRATE:
            if self.signature is not None:
                raise ValueError("migrate entries must not carry a signature")
        elif self.signature is None:
            raise ValueError("signed transitions require a signature")
        return self


def _format_at(at: datetime | None) -> str | None:
    if at is None:
        return None
    return _utc_instant(at).isoformat().replace("+00:00", "Z")


def transition_signing_payload(
    proposition_id: str,
    content_iri: str | None,
    transition: AxiomTransition | AxiomTransitionDraft,
) -> bytes:
    """Return the canonical bytes a transition signature covers.

    The payload is ``json.dumps(..., sort_keys=True, separators=(",", ":"),
    ensure_ascii=False)`` encoded as UTF-8 over the proposition id, content
    IRI, sequence, from/to status, action, actor DID, UTC timestamp (ISO-8601
    with ``Z``), reason, and ``schema_version`` 4. The signature itself is
    excluded. For these value types (strings, ``null``, and small
    non-negative integers) this output equals RFC 8785 JCS output.

    Raises ``ValueError`` when ``content_iri`` is ``None``: a signed
    lifecycle transition requires a stamped content IRI.
    """

    if content_iri is None:
        raise ValueError(
            f"proposition {proposition_id} has no content_iri; a signed "
            "lifecycle transition requires a stamped content IRI"
        )
    obj: dict[str, Any] = {
        "proposition_id": proposition_id,
        "content_iri": content_iri,
        "sequence": transition.sequence,
        "from_status": transition.from_status.value,
        "to_status": transition.to_status.value,
        "action": transition.action.value,
        "actor_did": transition.actor_did,
        "at": _format_at(transition.at),
        "reason": transition.reason,
        "schema_version": SIGNING_PAYLOAD_VERSION,
    }
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


class TransitionVerifier(Protocol):
    def verify(
        self, payload: bytes, signature: TransitionSignature, actor_did: str
    ) -> bool: ...


def _verify_entry(
    proposition_id: str,
    content_iri: str | None,
    transition: AxiomTransition,
    verifier: TransitionVerifier,
) -> None:
    location = f"proposition {proposition_id} at axiom_history[{transition.sequence}]"
    if transition.signature is None or transition.actor_did is None:
        raise AxiomSignatureError(f"transition is not signed for {location}")
    if content_iri is None:
        raise AxiomSignatureError(
            f"proposition {proposition_id} has no content_iri; a signed "
            "lifecycle transition requires a stamped content IRI"
        )
    payload = transition_signing_payload(proposition_id, content_iri, transition)
    if not verifier.verify(payload, transition.signature, transition.actor_did):
        raise AxiomSignatureError(f"signature does not verify for {location}")


def apply_transition(
    proposition: Proposition,
    transition: AxiomTransition,
    verifier: TransitionVerifier,
) -> Proposition:
    """Return a new proposition with ``transition`` appended and applied.

    The result is an independent copy: it shares no nested state, including
    history entries and signatures, with either input.

    Raises :class:`IllegalAxiomTransition` when the transition does not start
    from the proposition's current status, uses ``migrate``, is not in
    :data:`AXIOM_TRANSITION_ACTIONS`, lacks the ``reason`` a ``reject`` or
    ``override`` requires, does not carry the next ``sequence``
    (``len(axiom_history)``), or is not strictly later than the last signed
    entry; raises :class:`AxiomSignatureError` when the proposition has no
    ``content_iri`` or the signature is missing or does not verify. The input
    is never modified.
    """

    if transition.action is AxiomAction.MIGRATE:
        raise IllegalAxiomTransition("migrate transitions are reserved for migrations")
    if transition.from_status != proposition.axiom_status:
        raise IllegalAxiomTransition(
            f"transition starts from {_label(transition.from_status)} but proposition "
            f"{proposition.id} is {_label(proposition.axiom_status)}"
        )
    problem = _check_legal(
        transition.from_status,
        transition.to_status,
        transition.action,
        transition.reason,
    )
    if problem is not None:
        raise IllegalAxiomTransition(problem)
    expected_sequence = len(proposition.axiom_history)
    if transition.sequence != expected_sequence:
        raise IllegalAxiomTransition(
            f"transition sequence {transition.sequence} is not the next history "
            f"index {expected_sequence} of proposition {proposition.id}"
        )
    last_at = _last_signed_at(proposition.axiom_history)
    if (
        last_at is not None
        and transition.at is not None
        and _utc_instant(transition.at) <= _utc_instant(last_at)
    ):
        raise IllegalAxiomTransition(
            "transition time must be strictly later than the last signed entry"
        )
    _verify_entry(proposition.id, proposition.content_iri, transition, verifier)
    applied = proposition.model_copy(
        update={
            "axiom_history": [*proposition.axiom_history, transition],
            "axiom_status": transition.to_status,
        }
    )
    return applied.model_copy(deep=True)


def _last_signed_at(history: list[AxiomTransition]) -> datetime | None:
    """Return the timestamp of the last signed (non-migrate) entry, if any."""

    for entry in reversed(history):
        if entry.action is not AxiomAction.MIGRATE:
            return entry.at
    return None


def verify_history(
    proposition: Proposition,
    verifier: TransitionVerifier,
    *,
    allow_legacy_migrate: bool = False,
) -> None:
    """Validate the current history structure and re-verify its signatures.

    Raises :class:`IllegalAxiomTransition` if the history or final status
    violates the proposition's history rules.

    A ``migrate`` entry is an unsigned, pre-v4 status claim that nobody can
    verify. By default it raises :class:`AxiomSignatureError` ("unverified
    legacy status"); pass ``allow_legacy_migrate=True`` to skip such entries
    when the caller deliberately trusts its migrated v3 data.
    """

    try:
        proposition._validate_axiom_history()
    except ValueError as exc:
        raise IllegalAxiomTransition(str(exc)) from exc

    for transition in proposition.axiom_history:
        if transition.action is AxiomAction.MIGRATE:
            if allow_legacy_migrate:
                continue
            raise AxiomSignatureError(
                f"unverified legacy status on proposition {proposition.id}: "
                "migrate entries carry no signature"
            )
        _verify_entry(proposition.id, proposition.content_iri, transition, verifier)
