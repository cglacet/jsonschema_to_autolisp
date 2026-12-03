"""Tests d'exécution du code généré avec VeLisp."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from jsonschema_to_autolisp import generate

FIXTURE = Path(__file__).parent / "fixtures" / "person.schema.json"


def load_fixture() -> dict[str, Any]:
    with FIXTURE.open(encoding="utf-8") as handle:
        return json.load(handle)


def find_velisp() -> str | None:
    candidates = [
        os.environ.get("VELISP"),
        shutil.which("velisp"),
        str(Path.home() / "velisp" / "linux" / "velisp"),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if not path.is_file():
            continue
        try:
            result = subprocess.run(
                [str(path), "--no-dcl", "--version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
        except OSError:
            continue
        if result.returncode == 0:
            return str(path)
    return None


VELISP = find_velisp()

ASSERTIONS = r"""
(setq p '(("name" . "Alice")
          ("age" . 42)
          ("active" . true)
          ("deletedAt" . null)
          ("code" . "ABC")
          ("address" . (("city" . "Paris") ("zip" . "75000")))
          ("office" . (("city" . "Lyon") ("zip" . "69000")))
          ("tags" . ("a" "b"))
          ("previousAddresses" .
            ((("city" . "Nice"))
             (("city" . "Lille"))))))

(if (not (equal (person:name p) "Alice")) (exit 1))
(if (not (= (person:age p) 42)) (exit 1))
(if (not (eq (person:active p) 'true)) (exit 1))
(if (not (eq (person:deleted:at p) 'null)) (exit 1))
(if (not (equal (person:code p) "ABC")) (exit 1))
(if (not (equal (person:address:city (person:address p)) "Paris")) (exit 1))
(if (not (equal (address:city (person:office p)) "Lyon")) (exit 1))
(if (not (equal (jsc-at (person:tags p) 1) "b")) (exit 1))
(if (not (equal (address:city (jsc-at (person:previous:addresses p) 0)) "Nice"))
  (exit 1))

; Missing keys, missing objects, and wrong container types all yield 'missing.
(if (not (eq (person:name '(("age" . 42))) 'missing)) (exit 1))
(if (not (eq (person:name nil) 'missing)) (exit 1))
(if (not (eq (person:name '("a" "b")) 'missing)) (exit 1))
(if (not (eq (person:name '((("name" . "Alice")))) 'missing)) (exit 1))
(if (not (eq (person:address:city 'missing) 'missing)) (exit 1))
(if (not (eq (jsc-at (person:tags p) 9) 'missing)) (exit 1))
(if (not (eq (jsc-at (person:tags p) -1) 'missing)) (exit 1))
(if (not (eq (jsc-at (person:tags p) 1.0) 'missing)) (exit 1))
(if (not (eq (jsc-at "not-an-array" 0) 'missing)) (exit 1))
(if (not (eq (jsc-at 'missing 0) 'missing)) (exit 1))
(if (not (eq (jsc-at 'null 0) 'null)) (exit 1))

; Null propagates through nested access.
(if (not (eq (person:address:city 'null) 'null)) (exit 1))

; Runtime type helpers.
(if (not (jsc-string-p "x")) (exit 1))
(if (jsc-string-p 1) (exit 1))
(if (not (jsc-number-p 1.0)) (exit 1))
(if (not (jsc-integer-p 1)) (exit 1))
(if (not (jsc-boolean-p 'false)) (exit 1))
(if (not (jsc-null-p 'null)) (exit 1))
(if (not (jsc-missing-p 'missing)) (exit 1))

; Explicit false stays false.
(setq inactive '(("active" . false)))
(if (not (eq (person:active inactive) 'false)) (exit 1))

; An explicitly empty array stays nil, not 'missing.
(setq empty-tags '(("tags")))
(if (not (null (person:tags empty-tags))) (exit 1))

(exit 0)
"""


def run_lisp(script: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as directory:
        script_path = Path(directory) / "generated_test.lsp"
        script_path.write_text(script, encoding="utf-8")
        return subprocess.run(
            [VELISP, "--no-dcl", str(script_path)],
            capture_output=True,
            text=True,
            timeout=30,
        )


@unittest.skipUnless(VELISP, "VeLisp is not available; set VELISP=/path/to/velisp")
class RuntimeTests(unittest.TestCase):
    def assert_lisp_ok(self, script: str) -> None:
        result = run_lisp(script)
        self.assertEqual(
            result.returncode,
            0,
            msg=f"VeLisp failed\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )

    def test_generated_accessors_run_in_velisp(self) -> None:
        schema = load_fixture()
        generated = generate(schema, source_name="person.schema.json")
        self.assert_lisp_ok(generated + "\n" + ASSERTIONS)

    def test_each_separator_produces_valid_lisp(self) -> None:
        schema = {
            "title": "Person",
            "type": "object",
            "properties": {"name": {"type": "string"}},
        }
        for separator, accessor in (
            (":", "person:name"),
            ("_", "person_name"),
            ("-", "person-name"),
        ):
            with self.subTest(separator=separator):
                generated = generate(schema, separator=separator)
                script = (
                    generated
                    + f'\n(setq p \'(("name" . "Alice")))\n'
                    + f"(if (not (equal ({accessor} p) \"Alice\")) (exit 1))\n"
                    + "(exit 0)\n"
                )
                self.assert_lisp_ok(script)


if __name__ == "__main__":
    unittest.main()
