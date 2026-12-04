"""Tests de normalisation des noms AutoLISP."""

from __future__ import annotations

import pytest

from jsonschema_to_autolisp.names import identifier, pascal, reserve, validate_prefix


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("deletedAt", "deleted_at"),
        ("URLValue", "url_value"),
        ("person.address", "person_address"),
        ("Person Address", "person_address"),
        ("numéro", "numero"),
        ("Château", "chateau"),
        ("1st", "n1st"),
        ("***", "unnamed"),
    ],
)
def test_identifier(value: str, expected: str) -> None:
    assert identifier(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("personAddress", "PersonAddress"),
        ("URLValue", "UrlValue"),
    ],
)
def test_pascal(value: str, expected: str) -> None:
    assert pascal(value) == expected


def test_reserve_rejects_collisions() -> None:
    used: dict[str, str] = {}
    assert reserve("person", used, "#/title") == "person"
    with pytest.raises(ValueError, match="collision") as exc_info:
        reserve("person", used, "#/$defs/Person")
    message = str(exc_info.value)
    assert "#/title" in message
    assert "#/$defs/Person" in message


@pytest.mark.parametrize("prefix", ["", "schme_", "my-prefix", "x1"])
def test_valid_prefix(prefix: str) -> None:
    assert validate_prefix(prefix) == prefix


@pytest.mark.parametrize(
    "prefix",
    ["1bad", "bad prefix", "bad.prefix", "bad/prefix", "bad:prefix", "bad->prefix"],
)
def test_invalid_prefix(prefix: str) -> None:
    with pytest.raises(ValueError):
        validate_prefix(prefix)
