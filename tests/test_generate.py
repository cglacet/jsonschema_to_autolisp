"""Tests de génération du code AutoLISP."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from jsonschema.exceptions import SchemaError

from jsonschema_to_autolisp import __version__, generate
from jsonschema_to_autolisp.compiler import SchemaCompiler
from jsonschema_to_autolisp.emitters import (
    _schema_digest,
    accessor_count,
    accessor_groups,
)
from jsonschema_to_autolisp.names import OptNames

FIXTURE = Path(__file__).parent / "fixtures" / "person.schema.json"


@pytest.fixture
def schema() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_generated_names(schema: dict[str, Any]) -> None:
    output = generate(schema)
    expected = {
        "person->name": "donnee_person",
        "person->deleted_at": "donnee_person",
        "person->address": "donnee_person",
        "person:address->city": "donnee_person_address",
        "person->address->city": "donnee_person",
        "address->city": "donnee_address",
    }
    for name, argument in expected.items():
        assert f"(defun {name} ({argument})" in output


def test_accessor_uses_json_key(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert '(jsc_get donnee_person "deletedAt")' in output
    assert '(jsc_get donnee_person "previousAddresses")' in output


def test_inline_object_gets_synthetic_type(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert "(defun person->address (donnee_person)" in output
    assert "(defun person:address->city (donnee_person_address)" in output
    assert "(defun person->address->city (donnee_person)" in output


def test_nested_accessors_read_correct_objects(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert (
        "(defun person:address->city (donnee_person_address)\n"
        '  (jsc_get donnee_person_address "city")\n'
        ")\n"
    ) in output
    assert (
        "(defun person->address->city (donnee_person)\n"
        '  (jsc_get (jsc_get donnee_person "address") "city")\n'
        ")\n"
    ) in output


def test_ref_reuses_named_type(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert "(defun address->city (donnee_address)" in output
    assert "(defun person->office->city (donnee_person)" not in output


def test_inline_array_item_type_name() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {
            "previousAddresses": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"city": {"type": "string"}},
                },
            }
        },
    }
    output = generate(schema)
    assert "(defun person->previous_addresses (donnee_person)" in output
    assert (
        "(defun person:previous_addresses->city (donnee_person_previous_addresses)"
        in output
    )
    assert "(defun person->previous_addresses->city (donnee_person)" not in output


def test_nested_inline_object_in_array_item_uses_item_relative_alias() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {
            "previousAddresses": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "geo": {
                            "type": "object",
                            "properties": {"lat": {"type": "number"}},
                        }
                    },
                },
            }
        },
    }
    output = generate(schema)
    assert (
        "(defun person:previous_addresses:geo->lat "
        "(donnee_person_previous_addresses_geo)"
    ) in output
    assert (
        "(defun person:previous_addresses->geo->lat (donnee_person_previous_addresses)"
        in output
    )
    assert "(defun person->previous_addresses->geo->lat (donnee_person)" not in output


def test_accessor_groups_match_generated_defuns(schema: dict[str, Any]) -> None:
    types = SchemaCompiler(schema).build()
    output = generate(schema, include_runtime=False)
    defuns = set(re.findall(r"(?m)^\(defun\s+([^\s()]+)", output))
    grouped = {name for _, names in accessor_groups(types) for name in names}

    assert grouped == defuns


def test_accessor_groups_include_parent_aliases(schema: dict[str, Any]) -> None:
    groups = {
        td.name: names for td, names in accessor_groups(SchemaCompiler(schema).build())
    }

    assert "person->name" in groups["person"]
    assert "person->address->city" in groups["person"]
    assert "person:address->city" in groups["person:address"]
    assert "person->get" in groups["person"]
    assert "person->address->get" in groups["person"]
    assert "person:address->get" in groups["person:address"]


def test_accessor_count_matches_generated_defuns(schema: dict[str, Any]) -> None:
    types = SchemaCompiler(schema).build()
    output = generate(schema, include_runtime=False)
    defun_count = sum(1 for line in output.splitlines() if line.startswith("(defun "))
    assert sum(accessor_count(td) for td in types) == defun_count


def test_scalar_definition_does_not_get_accessors(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert "Code (String)" in output
    assert "(defun code->" not in output


def test_docstring_standard(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert ";| @Global" in output
    assert "   Full name." in output
    assert (
        "   @Param donnee_person <Person object (list of pairs), 'null, 'missing> : "
        "Objet Person à parcourir. Exemple : `*donnee:person*`."
    ) in output
    assert (
        "   @Returns <String, 'null, 'missing> Champ JSON \"name\" dans Person."
    ) in output
    assert "|;\n(defun person->name (donnee_person)" in output


def test_defun_closing_paren_is_on_its_own_line(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert (
        '(defun person->name (donnee_person)\n  (jsc_get donnee_person "name")\n)\n'
        in output
    )
    assert "(defun jsc_string_p (valeur)\n  (eq (type valeur) 'STR)\n)\n" in output


def test_boolean_return_documentation(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert "  @Returns <'true, 'false, 'null, 'missing>" in output


def test_array_return_documentation(schema: dict[str, Any]) -> None:
    output = generate(schema)
    assert "  @Returns <Array (list of String), 'null, 'missing>" in output
    assert "  @Returns <Array (list of Address object), 'null, 'missing>" in output


def test_no_runtime(schema: dict[str, Any]) -> None:
    output = generate(schema, include_runtime=False)
    assert "(defun jsc_get" not in output
    assert "(defun person->name (donnee_person)" in output


def test_header_is_reproducible(schema: dict[str, Any]) -> None:
    first = generate(schema, include_runtime=False)
    second = generate(schema, include_runtime=False)
    assert first == second
    assert f";;; Version : {__version__}" in first
    assert ";;; Préfixe runtime : jsc_" in first
    assert ";;; Schéma SHA-256 : " in first
    assert "Date de génération" not in first


def test_include_schema_comment(schema: dict[str, Any]) -> None:
    output = generate(schema, include_runtime=False, include_schema=True)
    assert ";;; --- Schéma JSON ---" in output
    assert ';;;   "title": "Person"' in output


def test_optional_dates() -> None:
    output = generate(
        {"type": "string"},
        include_runtime=False,
        generated_at="2026-01-01T00:00:00+00:00",
        source_modified_at="2025-01-01T00:00:00+00:00",
    )
    assert ";;; Date du schéma : 2025-01-01T00:00:00+00:00" in output
    assert ";;; Date de génération : 2026-01-01T00:00:00+00:00" in output


def test_schema_digest_ignores_key_order() -> None:
    assert _schema_digest({"a": 1, "b": 2}) == _schema_digest({"b": 2, "a": 1})


def test_prefix_applies_to_accessors_only(schema: dict[str, Any]) -> None:
    output = generate(schema, prefix="schme_")
    assert "(defun schme_person->name (donnee_person)" in output
    assert "(defun jsc_get (objet cle / paire)" in output
    assert '(jsc_get donnee_person "name")' in output
    assert "schme_jsc_get" not in output
    assert ";;; Préfixe : schme_" in output


def test_runtime_prefix() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    output = generate(schema, runtime_prefix="rt_")
    assert "(defun rt_get (objet cle / paire)" in output
    assert '(rt_get donnee_person "name")' in output
    assert "jsc_get" not in output
    assert ";;; Préfixe runtime : rt_" in output


def test_invalid_prefix(schema: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        generate(schema, prefix="bad prefix")


def test_invalid_runtime_prefix(schema: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        generate(schema, runtime_prefix="bad:prefix")


def test_invalid_schema() -> None:
    with pytest.raises(SchemaError):
        generate({"type": 42})


def test_scalar_root_is_allowed() -> None:
    output = generate({"type": "string"})
    assert "Aucun accesseur généré" in output


def test_nullable_array_documentation() -> None:
    schema = {
        "title": "Thing",
        "type": "object",
        "properties": {
            "aliases": {
                "type": ["array", "null"],
                "items": {"type": "string"},
            }
        },
    }
    output = generate(schema)
    assert "  @Returns <Array (list of String), 'null, 'missing>" in output


def test_root_ref_reuses_definition() -> None:
    schema = {
        "$ref": "#/$defs/Person",
        "$defs": {
            "Person": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
            }
        },
    }
    output = generate(schema)
    assert "(defun person->name (donnee_person)" in output
    assert output.count("(defun person->name (donnee_person)") == 1


def test_root_array_with_inline_items() -> None:
    schema = {
        "title": "People",
        "type": "array",
        "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
        },
    }
    output = generate(schema)
    assert "(defun people:item->name (donnee_people_item)" in output


def test_root_name_collision_is_rejected() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "$defs": {
            "Person": {
                "type": "object",
                "properties": {"other": {"type": "string"}},
            }
        },
    }
    with pytest.raises(ValueError, match="collision") as exc_info:
        generate(schema)
    message = str(exc_info.value)
    assert "#/title" in message
    assert "#/$defs/Person" in message


def test_reference_chain_is_followed() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"$ref": "#/$defs/Alias"}},
        "$defs": {
            "Alias": {"$ref": "#/$defs/Name"},
            "Name": {"type": "string", "description": "A name."},
        },
    }
    output = generate(schema)
    assert "(defun person->name (donnee_person)" in output
    assert "  @Returns <Name (String), 'null, 'missing>" in output


def test_root_reference_chain_is_followed() -> None:
    schema = {
        "$ref": "#/$defs/Alias",
        "$defs": {
            "Alias": {"$ref": "#/$defs/Person"},
            "Person": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
            },
        },
    }
    output = generate(schema)
    assert "(defun person->name (donnee_person)" in output
    assert output.count("(defun person->name (donnee_person)") == 1


def test_runtime_names_do_not_collide_with_accessors() -> None:
    schema = {
        "title": "JSC",
        "type": "object",
        "properties": {"get": {"type": "string"}},
    }
    output = generate(schema, dynamic_accessor_name="champ")
    assert "(defun jsc_get (objet cle / paire)" in output
    assert "(defun jsc->get (donnee_jsc)" in output
    assert "(defun jsc->champ (cle donnee_jsc)" in output


def test_empty_object_gets_dynamic_accessor() -> None:
    output = generate(
        {"title": "Empty", "type": "object", "properties": {}},
        include_runtime=False,
    )

    assert "(defun empty->get (cle donnee_empty)" in output


def test_dynamic_accessor_uses_normalized_keys() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {
            "deletedAt": {"type": "string"},
            "address": {
                "type": "object",
                "properties": {"zipCode": {"type": "string"}},
            },
        },
    }

    output = generate(schema, include_runtime=False)

    assert "(defun person->get (cle donnee_person)" in output
    assert "@Param cle \\<String\\>" in output
    assert "@Returns \\<R, 'null, 'missing\\>" in output
    assert '(equal cle "deleted_at") "deletedAt"' in output
    assert "(defun person:address->get (cle donnee_person_address)" in output
    assert '(equal cle "zip_code") "zipCode"' in output
    assert "(defun person->address->get (cle donnee_person)" in output


def test_dynamic_accessor_name_collides_with_property() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"get": {"type": "string"}},
    }

    with pytest.raises(ValueError, match="accesseur dynamique"):
        generate(schema)


def test_dynamic_accessor_name_can_be_changed() -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"get": {"type": "string"}},
    }

    output = generate(schema, dynamic_accessor_name="champ")

    assert "(defun person->get (donnee_person)" in output
    assert "(defun person->champ (cle donnee_person)" in output
    assert (
        "(defun person->champ (cle donnee_person)\n  (jsc_get donnee_person cle)"
        in output
    )


def test_runtime_can_be_emitted_at_end(schema: dict[str, Any]) -> None:
    output = generate(schema, runtime_at_end=True)
    assert output.index("(defun person->name") < output.index("(defun jsc_get")


def test_titles_cannot_escape_comments() -> None:
    schema = {
        "title": "X\n(defun evil () 1)",
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "bad |; (defun evil2 () 2)",
            }
        },
    }
    output = generate(schema, source_name="file\n(defun evil3 () 3).json")
    for name in ("evil", "evil2", "evil3"):
        assert f"\n(defun {name}" not in output


def test_explicit_type_wins_over_properties() -> None:
    schema = {
        "title": "Thing",
        "type": "string",
        "properties": {"name": {"type": "string"}},
    }
    output = generate(schema)
    assert "Aucun accesseur généré" in output
    assert "(defun thing->name" not in output


def test_whitespace_only_title_uses_root() -> None:
    schema = {
        "title": "   ",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    output = generate(schema)
    assert "(defun root->name (donnee_root)" in output


def test_draft7_definitions() -> None:
    schema = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Company",
        "type": "object",
        "properties": {"owner": {"$ref": "#/definitions/Person"}},
        "definitions": {
            "Person": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
            }
        },
    }
    output = generate(schema)
    assert "(defun company->owner (donnee_company)" in output
    assert "(defun person->name (donnee_person)" in output


@pytest.mark.parametrize(
    "dialect",
    [
        "http://json-schema.org/draft-07/schema#",
        "https://json-schema.org/draft/2020-12/schema",
    ],
)
def test_canonical_dialects_are_detected(dialect: str) -> None:
    schema = {
        "$schema": dialect,
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }

    output = generate(schema)

    assert "(defun person->name (donnee_person)" in output


def test_recursive_ref() -> None:
    schema = {
        "title": "Node",
        "type": "object",
        "properties": {"child": {"$ref": "#"}},
    }
    output = generate(schema)
    assert "(defun node->child (donnee_node)" in output
    assert "  @Returns <Node object (list of pairs), 'null, 'missing>" in output


def test_invalid_ref_raises_value_error() -> None:
    with pytest.raises(ValueError):
        generate(
            {
                "type": "object",
                "properties": {"x": {"$ref": "#/$defs/Missing"}},
            }
        )


def test_circular_ref_chain_raises_value_error() -> None:
    with pytest.raises(ValueError):
        generate(
            {
                "title": "Thing",
                "type": "object",
                "properties": {"x": {"$ref": "#/$defs/A"}},
                "$defs": {
                    "A": {"$ref": "#/$defs/B"},
                    "B": {"$ref": "#/$defs/A"},
                },
            }
        )


def test_duplicate_normalized_property_names_raise() -> None:
    schema = {
        "title": "Thing",
        "type": "object",
        "properties": {
            "first-name": {"type": "string"},
            "firstName": {"type": "string"},
        },
    }
    with pytest.raises(ValueError, match="collision") as exc_info:
        generate(schema)
    message = str(exc_info.value)
    assert "#/properties/first-name" in message
    assert "#/properties/firstName" in message


def test_duplicate_normalized_definition_names_raise() -> None:
    schema = {
        "title": "Thing",
        "type": "object",
        "properties": {"x": {"$ref": "#/$defs/Foo Bar"}},
        "$defs": {
            "Foo Bar": {"type": "string"},
            "foo-bar": {"type": "string"},
        },
    }
    with pytest.raises(ValueError, match="collision") as exc_info:
        generate(schema)
    message = str(exc_info.value)
    assert "#/$defs/Foo Bar" in message
    assert "#/$defs/foo-bar" in message


def test_collision_paths_escape_json_pointer_tokens() -> None:
    schema = {
        "title": "Thing",
        "type": "object",
        "properties": {
            "a/b": {"type": "string"},
            "a~b": {"type": "string"},
        },
    }
    with pytest.raises(ValueError, match="collision") as exc_info:
        generate(schema)
    message = str(exc_info.value)
    assert "#/properties/a~1b" in message
    assert "#/properties/a~0b" in message


def test_custom_opt_names_replace_runtime_helpers(schema: dict[str, Any]) -> None:
    output = generate(
        schema,
        opt_names=OptNames(
            is_none="absent",
            is_some="present",
            or_="ou",
            expect="exiger",
        ),
    )

    assert "(defun absent (valeur)" in output
    assert "(defun present (valeur)" in output
    assert "(defun ou (valeur defaut)" in output
    assert "(defun exiger (valeur message)" in output
    assert "(defun opt_is_none" not in output
    assert "(opt_is_none valeur)" not in output


def test_invalid_opt_names_are_rejected(schema: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="collision"):
        generate(schema, opt_names=OptNames(or_="opt_is_none"))

    with pytest.raises(ValueError, match="minuscules"):
        generate(schema, opt_names=OptNames(is_none="ABSENT"))

    with pytest.raises(ValueError, match="symbole AutoLISP réservé"):
        generate(schema, opt_names=OptNames(expect="nil"))


def test_opt_names_collide_with_runtime_helpers(schema: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="collision avec un helper runtime"):
        generate(schema, opt_names=OptNames(or_="jsc_get"))


def test_local_file_ref_in_additional_properties(tmp_path: Path) -> None:
    (tmp_path / "common.json").write_text(
        json.dumps(
            {
                "$defs": {
                    "Tag": {
                        "type": "object",
                        "properties": {"label": {"type": "string"}},
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "additionalProperties": {"$ref": "common.json#/$defs/Tag"},
    }

    output = generate(
        schema,
        include_runtime=False,
        base_uri=(tmp_path / "schema.json").as_uri(),
    )

    assert "(defun person->get (cle donnee_person)" in output
    assert "(defun tag->label (donnee_tag)" in output
    assert "(defun person->foo" not in output


def test_local_file_ref_in_property(tmp_path: Path) -> None:
    (tmp_path / "common.json").write_text(
        json.dumps(
            {
                "$defs": {
                    "Tag": {
                        "type": "object",
                        "properties": {"label": {"type": "string"}},
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"tag": {"$ref": "common.json#/$defs/Tag"}},
    }

    output = generate(
        schema,
        include_runtime=False,
        base_uri=(tmp_path / "schema.json").as_uri(),
    )

    assert "(defun person->tag (donnee_person)" in output
    assert "(defun tag->label (donnee_tag)" in output


def test_missing_local_ref_is_reported(tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "additionalProperties": {"$ref": "missing.json#/$defs/Tag"},
    }

    with pytest.raises(ValueError, match="référence introuvable"):
        generate(
            schema,
            base_uri=(tmp_path / "schema.json").as_uri(),
        )


def test_remote_ref_is_rejected(tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "additionalProperties": {"$ref": "https://example.com/tag.json"},
    }

    with pytest.raises(ValueError, match="référence introuvable"):
        generate(
            schema,
            base_uri=(tmp_path / "schema.json").as_uri(),
        )


def test_invalid_local_schema_is_reported(tmp_path: Path) -> None:
    (tmp_path / "bad.json").write_text('{"type": 42}', encoding="utf-8")
    schema = {
        "title": "Person",
        "type": "object",
        "additionalProperties": {"$ref": "bad.json"},
    }

    with pytest.raises(SchemaError):
        generate(
            schema,
            base_uri=(tmp_path / "schema.json").as_uri(),
        )


def test_invalid_local_json_is_reported(tmp_path: Path) -> None:
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    schema = {
        "title": "Person",
        "type": "object",
        "additionalProperties": {"$ref": "bad.json"},
    }

    with pytest.raises(ValueError, match="JSON invalide"):
        generate(
            schema,
            base_uri=(tmp_path / "schema.json").as_uri(),
        )


def test_local_file_ref_uses_target_title_for_type_name(tmp_path: Path) -> None:
    (tmp_path / "person_schema.json").write_text(
        json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {"nom": {"type": "string"}},
            }
        ),
        encoding="utf-8",
    )
    schema = {
        "title": "Wrapper",
        "type": "object",
        "properties": {"person": {"$ref": "person_schema.json"}},
    }

    output = generate(
        schema,
        include_runtime=False,
        base_uri=(tmp_path / "root.json").as_uri(),
    )

    assert "(defun person->nom (donnee_person)" in output
    assert "person_schema_json" not in output


def test_defs_title_defines_type_name() -> None:
    schema = {
        "title": "Wrapper",
        "type": "object",
        "properties": {"person": {"$ref": "#/$defs/person_schema_json"}},
        "$defs": {
            "person_schema_json": {
                "title": "Person",
                "type": "object",
                "properties": {"nom": {"type": "string"}},
            }
        },
    }

    output = generate(schema, include_runtime=False)

    assert "(defun person->nom (donnee_person)" in output
    assert "person_schema_json" not in output
