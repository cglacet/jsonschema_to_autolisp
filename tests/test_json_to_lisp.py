"""Tests de conversion des données JSON en AutoLISP."""

from __future__ import annotations

import pytest

from jsonschema_to_autolisp import convert_json_data, parse_json_data, to_lisp


def test_atoms() -> None:
    assert to_lisp("text") == '"text"'
    assert to_lisp(True) == "true"
    assert to_lisp(False) == "false"
    assert to_lisp(None) == "null"
    assert to_lisp(42) == "42"
    assert to_lisp(1.5) == "1.5"


def test_empty_values() -> None:
    assert to_lisp({}) == "()"
    assert to_lisp([]) == "()"


def test_first_duplicate_key_wins() -> None:
    assert parse_json_data('{"name": "Alice", "name": "Bob"}') == {"name": "Alice"}


def test_symbol_keys_preserve_case() -> None:
    output = to_lisp({"name": "Alice", "deletedAt": None})

    assert '(name . "Alice")' in output
    assert "(deletedAt . null)" in output
    assert '"name"' not in output


def test_unsafe_keys_use_strings_for_the_whole_object() -> None:
    output = to_lisp({"first name": "Alice", "safe": 1})

    assert '("first name" . "Alice")' in output
    assert '("safe" . 1)' in output
    assert "(safe . 1)" not in output


def test_case_collisions_use_strings() -> None:
    output = to_lisp({"name": 1, "Name": 2})

    assert '("name" . 1)' in output
    assert '("Name" . 2)' in output
    assert "(name . 1)" not in output


def test_reserved_keys_use_strings() -> None:
    output = to_lisp({"nil": 1, "t": 2})

    assert '("nil" . 1)' in output
    assert '("t" . 2)' in output


def test_lists_and_nested_objects() -> None:
    output = to_lisp({"tags": ["a", "b"], "items": [{"x": 1}]})

    assert '(tags . ("a" "b"))' in output
    assert "(items . (" in output
    assert "(x . 1)" in output


def test_string_escaping() -> None:
    output = to_lisp('a"b\\c\n')

    assert output == '"a\\"b\\\\c\\n"'


def test_non_finite_numbers_are_rejected() -> None:
    for value in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match="finis"):
            to_lisp(value)


def test_unknown_types_are_rejected() -> None:
    with pytest.raises(TypeError, match="non pris en charge"):
        to_lisp({1, 2})


def test_header_is_reproducible() -> None:
    first = convert_json_data({"name": "Alice"})
    second = convert_json_data({"name": "Alice"})

    assert first == second
    assert first.startswith(";;; Généré par jsonschema-to-autolisp.")
    assert ";;; Version :" in first
    assert ";;; Source : data.json" in first
    assert "Date de génération" not in first
    assert first.endswith("\n")


def test_optional_dates() -> None:
    text = convert_json_data(
        {"name": "Alice"},
        source_name="person.json",
        source_modified_at="2025-01-01T00:00:00+00:00",
        generated_at="2026-01-01T00:00:00+00:00",
    )

    assert ";;; Date du JSON : 2025-01-01T00:00:00+00:00" in text
    assert ";;; Date de génération : 2026-01-01T00:00:00+00:00" in text


def test_symbols_reject_invalid_punctuation() -> None:
    output = to_lisp({"a?b": 1, "a&b": 2})

    assert '("a?b" . 1)' in output
    assert '("a&b" . 2)' in output


def test_unsupported_control_characters_are_rejected() -> None:
    for value in ("a\bb", "a\fb", "a\x00b", "a\x7fb", "a\ud800b"):
        with pytest.raises(ValueError, match="contrôle"):
            to_lisp(value)


def test_header_text_is_sanitized() -> None:
    text = convert_json_data(
        {},
        source_name="a\nb|c",
        generated_at="x\n|y",
    )

    assert ";;; Source : a b/c" in text
    assert ";;; Date de génération : x /y" in text


def test_unsupported_control_characters_in_keys_are_rejected() -> None:
    with pytest.raises(ValueError, match="contrôle"):
        to_lisp({"a\x00b": 1})


def test_string_keys_are_escaped() -> None:
    output = to_lisp({'a"b\\c': 1})

    assert '("a\\"b\\\\c" . 1)' in output
