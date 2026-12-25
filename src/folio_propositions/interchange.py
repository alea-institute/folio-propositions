"""Per-document interchange records and schema migration hooks."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from copy import deepcopy
from typing import Any, TypeGuard

from pydantic import BaseModel, Field, model_validator

from .identity import content_iri, normalize_source_uri, normalize_span
from .lifecycle import AxiomAction
from .models import SCHEMA_VERSION, Proposition


def _record_content_iri(source_uri: str, text: str) -> str:
    """Return the content IRI, naming ``source_uri`` when it cannot be split.

    ``urlsplit`` reports a malformed host without saying which value held it.
    """

    try:
        normalize_source_uri(source_uri)
    except ValueError as error:
        raise ValueError(f"source_uri cannot be normalized: {error}") from error
    return content_iri(source_uri, text)


class GeneratorInfo(BaseModel):
    tool: str
    version: str


class PropositionDocumentRecord(BaseModel):
    document_id: str
    schema_version: int = Field(default=SCHEMA_VERSION, ge=1)
    propositions: list[Proposition] = Field(default_factory=list)
    document_metadata: dict[str, Any] | None = None
    generator: GeneratorInfo | None = None
    source_uri: str | None = None

    @model_validator(mode="after")
    def validate_record_contract(self) -> PropositionDocumentRecord:
        for proposition in self.propositions:
            if proposition.schema_version != self.schema_version:
                raise ValueError(
                    f"proposition {proposition.id} schema_version "
                    f"{proposition.schema_version} does not match the record "
                    f"schema_version {self.schema_version}"
                )
        if self.source_uri is not None:
            for proposition in self.propositions:
                if proposition.text is None or proposition.content_iri is None:
                    continue
                if not normalize_span(proposition.text):
                    raise ValueError(
                        f"proposition {proposition.id} has a content_iri but its "
                        "text is empty after normalization"
                    )
                expected = _record_content_iri(self.source_uri, proposition.text)
                if proposition.content_iri != expected:
                    raise ValueError(
                        f"proposition {proposition.id} content_iri does not match "
                        "content_iri(source_uri, text)"
                    )
        return self


def stamp_content_iris(record: PropositionDocumentRecord) -> PropositionDocumentRecord:
    """Return an independent copy with content IRIs stamped on propositions.

    Requires ``record.source_uri``; the input record is not modified.
    Propositions without text, or whose text is empty after normalization, are
    left unchanged: the library deliberately refuses to mint an identity for an
    empty span (folio-insights' ``mint_shard_iri`` would hash one), so consumers
    stamp only non-empty text.

    Raises ``ValueError`` naming the proposition when stamping would change an
    existing ``content_iri`` on a proposition whose history holds a signed
    entry, because those signatures are bound to the old IRI.
    """

    source_uri = record.source_uri
    if source_uri is None:
        raise ValueError("stamp_content_iris requires record.source_uri")
    stamped = record.model_copy(deep=True)
    for proposition in stamped.propositions:
        if proposition.text is None or not normalize_span(proposition.text):
            continue
        iri = _record_content_iri(source_uri, proposition.text)
        signed = any(
            entry.action is not AxiomAction.MIGRATE
            for entry in proposition.axiom_history
        )
        if (
            signed
            and proposition.content_iri is not None
            and proposition.content_iri != iri
        ):
            raise ValueError(
                f"proposition {proposition.id} has signed axiom transitions bound "
                "to its existing content_iri; refusing to change it"
            )
        proposition.content_iri = iri
    return stamped


MigrationStep = Callable[[dict[str, Any]], dict[str, Any]]
MIGRATIONS: dict[tuple[int, int], MigrationStep] = {}


def _is_same_step(first: MigrationStep, second: MigrationStep) -> bool:
    """Return whether two steps are one definition, perhaps from a module reload."""

    if first is second:
        return True
    name = getattr(first, "__qualname__", None)
    return (
        name is not None
        and name == getattr(second, "__qualname__", None)
        and first.__module__ == second.__module__
    )


_V2_WORKING_TAXONOMY = frozenset(
    {
        "party proposition of law",
        "party proposition of fact",
        "judicial proposition of law",
        "judicial proposition of fact",
        "stipulation",
        "arguendo assumption",
        "judicial notice",
        "cited-authority proposition",
        "hypothetical illustration",
        "policy proposition",
    }
)


def register_migration(
    version_from: int, version_to: int
) -> Callable[[MigrationStep], MigrationStep]:
    """Register a single, consecutive schema migration step."""

    if version_to != version_from + 1:
        raise ValueError("migration steps must advance exactly one version")

    def decorator(function: MigrationStep) -> MigrationStep:
        # A reloaded module registers its own step again; anything else would
        # silently change how every other caller migrates stored records.
        registered = MIGRATIONS.get((version_from, version_to))
        if registered is not None and not _is_same_step(registered, function):
            raise ValueError(
                f"a migration from v{version_from} to v{version_to} is already "
                "registered"
            )
        MIGRATIONS[(version_from, version_to)] = function
        return function

    return decorator


def _legacy_proposition_types(
    data: dict[str, Any],
) -> Iterator[tuple[dict[str, Any], str | None]]:
    propositions = data.get("propositions")
    if isinstance(propositions, list):
        records = propositions
        is_document = True
    else:
        records = [data]
        is_document = False
    for index, proposition in enumerate(records):
        if not isinstance(proposition, dict):
            continue
        stored_type = proposition.get("proposition_type")
        if stored_type is not None and not isinstance(stored_type, str):
            field = "proposition_type"
            if is_document:
                field = f"propositions[{index}].{field}"
            raise ValueError(f"{field} must be a string")
        yield proposition, stored_type


@register_migration(1, 2)
def _migrate_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """Apply cycle-1 taxonomy decisions and advance proposition stamps."""

    type_rewrites = {
        "dissenting judicial proposition": "judicial proposition of law",
        "hypothetical party claim": "hypothetical illustration",
    }
    for proposition, stored_type in _legacy_proposition_types(data):
        proposition_type = (
            type_rewrites.get(stored_type, stored_type)
            if stored_type is not None
            else None
        )
        proposition["proposition_type"] = proposition_type
        if proposition_type in _V2_WORKING_TAXONOMY:
            proposition["is_new_type"] = False
        elif proposition_type == "definitional proposition":
            proposition["is_new_type"] = True
        proposition["schema_version"] = 2

    data["schema_version"] = 2
    return data


@register_migration(2, 3)
def _migrate_v2_to_v3(data: dict[str, Any]) -> dict[str, Any]:
    """Align the four matched proposition types to canonical FOLIO metadata."""

    type_rewrites = {
        "party proposition of law": "Legal Proposition",
        "party proposition of fact": "Factual Statement",
        "judicial proposition of law": "Judicial Legal Conclusion",
        "judicial proposition of fact": "Judicial Finding of Fact",
    }
    for proposition, stored_type in _legacy_proposition_types(data):
        if stored_type is not None and stored_type in type_rewrites:
            proposition["proposition_type"] = type_rewrites[stored_type]
            proposition["is_new_type"] = False
        else:
            proposition["proposition_type"] = stored_type
        proposition["schema_version"] = 3

    data["schema_version"] = 3
    return data


@register_migration(3, 4)
def _migrate_v3_to_v4(data: dict[str, Any]) -> dict[str, Any]:
    """Add the signed-lifecycle history; content IRIs need a source URI."""

    def migrate_proposition(
        proposition: dict[str, Any], history_field: str = "axiom_history"
    ) -> None:
        history = proposition.get("axiom_history")
        if history is not None and not isinstance(history, list):
            raise ValueError(f"{history_field} must be a list")
        if not history:
            status = proposition.get("axiom_status", "proposition")
            if status is not None and status != "proposition":
                history = [
                    {
                        "sequence": 0,
                        "from_status": "proposition",
                        "to_status": status,
                        "action": "migrate",
                        "actor_did": None,
                        "at": None,
                        "reason": "pre-v4 status without recorded transition",
                        "signature": None,
                    }
                ]
            else:
                history = []
        else:
            for index, entry in enumerate(history):
                if not isinstance(entry, dict):
                    # The migration API reports malformed stored fields as ValueError.
                    raise ValueError(  # noqa: TRY004
                        f"{history_field}[{index}] must be an object"
                    )
                entry.setdefault("sequence", index)
        proposition["axiom_history"] = history
        proposition["schema_version"] = 4

    propositions = data.get("propositions")
    if isinstance(propositions, list):
        for index, proposition in enumerate(propositions):
            if isinstance(proposition, dict):
                migrate_proposition(proposition, f"propositions[{index}].axiom_history")
    else:
        migrate_proposition(data)

    data["schema_version"] = 4
    return data


def _is_positive_schema_version(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def migrate_record(
    data: dict[str, Any], target_version: int = SCHEMA_VERSION
) -> dict[str, Any]:
    """Return a migrated copy of a stored interchange record.

    Raise ``ValueError`` for a record other than an object, invalid schema
    versions, a present ``propositions``
    field other than a list of objects, a historical ``proposition_type``
    other than a string or null, or v3 ``axiom_history`` other than a list of
    objects or null.

    Also raise ``ValueError`` when a registered step does not return the record
    stamped with the version it migrates to.
    """

    # The migration API reports malformed stored fields as ValueError.
    if not isinstance(data, dict):
        raise ValueError("record must be an object")  # noqa: TRY004
    migrated = deepcopy(data)
    current_version = migrated.get("schema_version")
    if not _is_positive_schema_version(current_version):
        raise ValueError("record schema_version must be an integer greater than zero")
    if not _is_positive_schema_version(target_version):
        raise ValueError("target_version must be an integer greater than zero")
    if target_version < current_version:
        raise ValueError("schema downgrades are not supported")
    _check_propositions(migrated, current_version)
    while current_version < target_version:
        next_version = current_version + 1
        try:
            step = MIGRATIONS[(current_version, next_version)]
        except KeyError as error:
            raise ValueError(
                f"no migration registered for v{current_version} to v{next_version}"
            ) from error
        migrated = step(migrated)
        stamp = migrated.get("schema_version") if isinstance(migrated, dict) else None
        if not _is_positive_schema_version(stamp) or stamp != next_version:
            raise ValueError(
                f"migration v{current_version} to v{next_version} must return a "
                f"record with schema_version {next_version}"
            )
        current_version = next_version
    _check_propositions(migrated, target_version, require=True)
    return migrated


def _check_propositions(
    data: dict[str, Any], version: int, *, require: bool = False
) -> None:
    """Check collection shape and require explicit nested stamps to match the record.

    Before migrating, an absent proposition stamp is tolerated (each step
    writes one); after migrating, every nested proposition must carry it.
    """

    if "propositions" not in data:
        return
    propositions = data["propositions"]
    # The migration API reports malformed stored fields as ValueError.
    if not isinstance(propositions, list):
        raise ValueError("propositions must be a list")  # noqa: TRY004
    for index, proposition in enumerate(propositions):
        if not isinstance(proposition, dict):
            raise ValueError(f"propositions[{index}] must be an object")  # noqa: TRY004
        if not require and "schema_version" not in proposition:
            continue
        stamp = proposition.get("schema_version")
        if not _is_positive_schema_version(stamp) or stamp != version:
            raise ValueError(
                f"propositions[{index}]: proposition schema_version must match "
                "the record schema_version"
            )
