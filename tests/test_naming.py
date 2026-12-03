"""Tests de normalisation des noms AutoLISP."""

from __future__ import annotations

import unittest

from jsonschema_to_autolisp.compiler import identifier, pascal, unique


class NamingTests(unittest.TestCase):
    def test_camel_case_to_words(self) -> None:
        self.assertEqual(identifier("deletedAt", ":"), "deleted:at")
        self.assertEqual(identifier("deletedAt", "_"), "deleted_at")
        self.assertEqual(identifier("deletedAt", "-"), "deleted-at")

    def test_acronyms_and_separators(self) -> None:
        self.assertEqual(identifier("URLValue", ":"), "url:value")
        self.assertEqual(identifier("person.address", ":"), "person:address")
        self.assertEqual(identifier("Person Address", "-"), "person-address")

    def test_accents(self) -> None:
        self.assertEqual(identifier("numéro", ":"), "numero")
        self.assertEqual(identifier("Château", ":"), "chateau")

    def test_leading_digit(self) -> None:
        self.assertEqual(identifier("1st", ":"), "n1st")

    def test_empty_name(self) -> None:
        self.assertEqual(identifier("***", ":"), "unnamed")

    def test_pascal(self) -> None:
        self.assertEqual(pascal("personAddress"), "PersonAddress")
        self.assertEqual(pascal("URLValue"), "UrlValue")

    def test_unique(self) -> None:
        used: set[str] = set()
        self.assertEqual(unique("person", used, ":"), "person")
        self.assertEqual(unique("person", used, ":"), "person:2")
        self.assertEqual(unique("person", used, ":"), "person:3")


if __name__ == "__main__":
    unittest.main()
