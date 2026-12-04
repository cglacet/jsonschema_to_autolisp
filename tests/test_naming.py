"""Tests de normalisation des noms AutoLISP."""

from __future__ import annotations

import pytest

from jsonschema_to_autolisp.names import identifier, pascal, unique, validate_prefix


@pytest.mark.parametrize(
    ("separator", "expected"),
    [
        (":", "deleted:at"),
        ("->", "deleted->at"),
        ("_", "deleted_at"),
        ("-", "deleted-at"),
    ],
)
def test_camel_case_with_each_separator(separator: str, expected: str) -> None:
    assert identifier("deletedAt", separator) == expected


@pytest.mark.parametrize(
    ("value", "separator", "expected"),
    [
        ("URLValue", ":", "url:value"),
        ("person.address", ":", "person:address"),
        ("Person Address", "-", "person-address"),
        ("numéro", ":", "numero"),
        ("Château", ":", "chateau"),
        ("1st", ":", "n1st"),
        ("***", ":", "unnamed"),
    ],
)
def test_identifier(value: str, separator: str, expected: str) -> None:
    assert identifier(value, separator) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("personAddress", "PersonAddress"),
        ("URLValue", "UrlValue"),
    ],
)
def test_pascal(value: str, expected: str) -> None:
    assert pascal(value) == expected


def test_unique_appends_a_counter() -> None:
    used: set[str] = set()
    assert unique("person", used, ":") == "person"
    assert unique("person", used, ":") == "person:2"
    assert unique("person", used, ":") == "person:3"


@pytest.mark.parametrize("prefix", ["", "schme_", "my-prefix:", "x1"])
def test_valid_prefix(prefix: str) -> None:
    assert validate_prefix(prefix) == prefix


@pytest.mark.parametrize("prefix", ["1bad", "bad prefix", "bad.prefix", "bad/prefix"])
def test_invalid_prefix(prefix: str) -> None:
    with pytest.raises(ValueError):
        validate_prefix(prefix)
