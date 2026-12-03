from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from jsonschema.exceptions import SchemaError

from jsonschema_to_autolisp import generate

FIXTURE = Path(__file__).parent / "fixtures" / "person.schema.json"


def load_fixture() -> dict[str, Any]:
    with FIXTURE.open(encoding="utf-8") as handle:
        return json.load(handle)


class GenerateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = load_fixture()

    def test_default_colon_names(self) -> None:
        output = generate(self.schema, source_name="person.schema.json")
        self.assertIn("(defun person:name (x)", output)
        self.assertIn("(defun person:deleted:at (x)", output)
        self.assertIn("(defun person:address:city (x)", output)
        self.assertIn("(defun address:city (x)", output)

    def test_hyphen_names(self) -> None:
        output = generate(self.schema, separator="-")
        self.assertIn("(defun person-name (x)", output)
        self.assertIn("(defun person-deleted-at (x)", output)
        self.assertIn("(defun person-address-city (x)", output)

    def test_underscore_names(self) -> None:
        output = generate(self.schema, separator="_")
        self.assertIn("(defun person_name (x)", output)
        self.assertIn("(defun person_deleted_at (x)", output)
        self.assertIn("(defun person_address_city (x)", output)

    def test_accessor_uses_json_key(self) -> None:
        output = generate(self.schema)
        self.assertIn('(jsc-get x "deletedAt")', output)
        self.assertIn('(jsc-get x "previousAddresses")', output)

    def test_inline_object_gets_synthetic_type(self) -> None:
        output = generate(self.schema)
        self.assertIn("(defun person:address (x)", output)
        self.assertIn("(defun person:address:city (x)", output)

    def test_ref_reuses_named_type(self) -> None:
        output = generate(self.schema)
        self.assertIn("(defun address:city (x)", output)
        self.assertNotIn("(defun person:office:city (x)", output)

    def test_scalar_definition_does_not_get_accessors(self) -> None:
        output = generate(self.schema)
        self.assertIn("Code (String)", output)
        self.assertNotIn("(defun code:", output)

    def test_docstring_standard(self) -> None:
        output = generate(self.schema)
        self.assertIn(";|", output)
        self.assertIn("  @Description Full name.", output)
        self.assertIn("  @Param x Person object (alist), 'null, or 'missing.", output)
        self.assertIn("  @Returns String, 'null, or 'missing.", output)
        self.assertIn('  @Remark JSON property "name" of Person.', output)
        self.assertIn("|;\n(defun person:name (x)", output)

    def test_boolean_return_documentation(self) -> None:
        output = generate(self.schema)
        self.assertIn("  @Returns 'true, 'false, 'null, or 'missing.", output)

    def test_array_return_documentation(self) -> None:
        output = generate(self.schema)
        self.assertIn("  @Returns Array (list of String), 'null, or 'missing.", output)
        self.assertIn(
            "  @Returns Array (list of Address object), 'null, or 'missing.",
            output,
        )

    def test_no_runtime(self) -> None:
        output = generate(self.schema, include_runtime=False)
        self.assertNotIn("(defun jsc-get", output)
        self.assertIn("(defun person:name (x)", output)

    def test_invalid_schema(self) -> None:
        with self.assertRaises(SchemaError):
            generate({"type": 42})

    def test_scalar_root_is_allowed(self) -> None:
        output = generate({"type": "string"})
        self.assertIn("No object accessors were generated", output)

    def test_nullable_array_documentation(self) -> None:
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
        self.assertIn(
            "  @Returns Array (list of String), 'null, or 'missing.",
            output,
        )

    def test_root_ref_reuses_definition(self) -> None:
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
        self.assertIn("(defun person:name (x)", output)
        self.assertEqual(output.count("(defun person:name (x)"), 1)

    def test_root_array_with_inline_items(self) -> None:
        schema = {
            "title": "People",
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
            },
        }
        output = generate(schema)
        self.assertIn("(defun people:item:name (x)", output)

    def test_root_name_wins_over_definition_collision(self) -> None:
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
        output = generate(schema)
        self.assertIn("(defun person:name (x)", output)
        self.assertIn("(defun person:2:other (x)", output)

    def test_reference_chain_is_followed(self) -> None:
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
        self.assertIn("(defun person:name (x)", output)
        self.assertIn("  @Returns Name (String), 'null, or 'missing.", output)

    def test_root_reference_chain_is_followed(self) -> None:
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
        self.assertIn("(defun person:name (x)", output)
        self.assertEqual(output.count("(defun person:name (x)"), 1)

    def test_nested_id_resolves_in_its_own_scope(self) -> None:
        schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": "https://example.com/root.json",
            "title": "Root",
            "type": "object",
            "properties": {"a": {"$ref": "#/$defs/A"}},
            "$defs": {
                "A": {
                    "$id": "https://example.com/a.json",
                    "type": "object",
                    "properties": {"x": {"$ref": "#/$defs/B"}},
                    "$defs": {
                        "B": {
                            "type": "object",
                            "properties": {"y": {"type": "string"}},
                        }
                    },
                }
            },
        }
        output = generate(schema)
        self.assertIn("(defun root:a (x)", output)
        self.assertIn("(defun a:x (x)", output)
        self.assertIn("(defun a:x:y (x)", output)

    def test_global_accessor_collisions_get_a_suffix(self) -> None:
        schema = {
            "title": "Person",
            "type": "object",
            "properties": {
                "address": {
                    "type": "object",
                    "properties": {"city": {"type": "string"}},
                },
                "address.city": {"type": "string"},
            },
        }
        output = generate(schema)
        self.assertIn("(defun person:address:city (x)", output)
        self.assertIn("(defun person:address:city:2 (x)", output)

    def test_runtime_names_are_reserved(self) -> None:
        schema = {
            "title": "JSC",
            "type": "object",
            "properties": {"get": {"type": "string"}},
        }
        output = generate(schema, separator="-")
        self.assertIn("(defun jsc-get (obj key / pair)", output)
        self.assertIn("(defun jsc-get-2 (x)", output)

    def test_titles_cannot_escape_comments(self) -> None:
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
            self.assertNotIn(f"\n(defun {name}", output)

    def test_explicit_type_wins_over_properties(self) -> None:
        schema = {
            "title": "Thing",
            "type": "string",
            "properties": {"name": {"type": "string"}},
        }
        output = generate(schema)
        self.assertIn("No object accessors were generated", output)
        self.assertNotIn("(defun thing:name", output)

    def test_whitespace_only_title_uses_root(self) -> None:
        schema = {
            "title": "   ",
            "type": "object",
            "properties": {"name": {"type": "string"}},
        }
        output = generate(schema)
        self.assertIn("(defun root:name (x)", output)

    def test_draft7_definitions(self) -> None:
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
        self.assertIn("(defun company:owner (x)", output)
        self.assertIn("(defun person:name (x)", output)

    def test_recursive_ref(self) -> None:
        schema = {
            "title": "Node",
            "type": "object",
            "properties": {"child": {"$ref": "#"}},
        }
        output = generate(schema)
        self.assertIn("(defun node:child (x)", output)
        self.assertIn("  @Returns Node object (alist), 'null, or 'missing.", output)

    def test_invalid_ref_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            generate(
                {
                    "type": "object",
                    "properties": {"x": {"$ref": "#/$defs/Missing"}},
                }
            )

    def test_circular_ref_chain_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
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

    def test_duplicate_normalized_property_names(self) -> None:
        schema = {
            "title": "Thing",
            "type": "object",
            "properties": {
                "first-name": {"type": "string"},
                "firstName": {"type": "string"},
            },
        }
        output = generate(schema)
        self.assertIn("(defun thing:first:name (x)", output)
        self.assertIn("(defun thing:first:name:2 (x)", output)
        self.assertIn('(jsc-get x "first-name")', output)
        self.assertIn('(jsc-get x "firstName")', output)


if __name__ == "__main__":
    unittest.main()
