"""Tests d'exécution du code généré avec VeLisp."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from jsonschema_to_autolisp import generate

FIXTURE = Path(__file__).parent / "fixtures" / "person.schema.json"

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
(if (not (equal (jsc_at (person:tags p) 1) "b")) (exit 1))
(if (not (equal (address:city (jsc_at (person:previous:addresses p) 0)) "Nice"))
  (exit 1))

; Missing keys, missing objects, and wrong container types all yield 'missing.
(if (not (eq (person:name '(("age" . 42))) 'missing)) (exit 1))
(if (not (eq (person:name nil) 'missing)) (exit 1))
(if (not (eq (person:name '("a" "b")) 'missing)) (exit 1))
(if (not (eq (person:name '((("name" . "Alice")))) 'missing)) (exit 1))
(if (not (eq (person:address:city 'missing) 'missing)) (exit 1))
(if (not (eq (jsc_at (person:tags p) 9) 'missing)) (exit 1))
(if (not (eq (jsc_at (person:tags p) -1) 'missing)) (exit 1))
(if (not (eq (jsc_at (person:tags p) 1.0) 'missing)) (exit 1))
(if (not (eq (jsc_at "not-an-array" 0) 'missing)) (exit 1))
(if (not (eq (jsc_at 'missing 0) 'missing)) (exit 1))
(if (not (eq (jsc_at 'null 0) 'null)) (exit 1))

; Null propagates through nested access.
(if (not (eq (person:address:city 'null) 'null)) (exit 1))

; Runtime type helpers.
(if (not (jsc_string_p "x")) (exit 1))
(if (jsc_string_p 1) (exit 1))
(if (not (jsc_number_p 1.0)) (exit 1))
(if (not (jsc_integer_p 1)) (exit 1))
(if (not (jsc_boolean_p 'false)) (exit 1))
(if (not (jsc_null_p 'null)) (exit 1))
(if (not (jsc_missing_p 'missing)) (exit 1))

; Explicit false stays false.
(setq inactive '(("active" . false)))
(if (not (eq (person:active inactive) 'false)) (exit 1))

; An explicitly empty array stays nil, not 'missing.
(setq empty-tags '(("tags")))
(if (not (null (person:tags empty-tags))) (exit 1))

(exit 0)
"""


SYMBOL_ASSERTIONS = r"""
(setq p '((name . "Alice")
          (age . 42)
          (active . true)
          (deletedAt . null)
          (code . "ABC")
          (address . ((city . "Paris") (zip . "75000")))
          (office . ((city . "Lyon") (zip . "69000")))
          (tags . ("a" "b"))
          (previousAddresses .
            (((city . "Nice"))
             ((city . "Lille"))))))

(if (not (equal (person:name p) "Alice")) (exit 1))
(if (not (= (person:age p) 42)) (exit 1))
(if (not (eq (person:active p) 'true)) (exit 1))
(if (not (eq (person:deleted:at p) 'null)) (exit 1))
(if (not (equal (person:code p) "ABC")) (exit 1))
(if (not (equal (person:address:city (person:address p)) "Paris")) (exit 1))
(if (not (equal (address:city (person:office p)) "Lyon")) (exit 1))
(if (not (equal (jsc_at (person:tags p) 1) "b")) (exit 1))
(if (not (equal (address:city (jsc_at (person:previous:addresses p) 0)) "Nice"))
  (exit 1))

; Les clés mixtes fonctionnent.
(setq mixed '(("name" . "Alice") (age . 42)))
(if (not (equal (person:name mixed) "Alice")) (exit 1))
(if (not (= (person:age mixed) 42)) (exit 1))

; Les symboles sont insensibles à la casse.
(setq uppercase '((NAME . "Alice")))
(if (not (equal (person:name uppercase) "Alice")) (exit 1))

; En cas de doublon, la première occurrence gagne.
(setq duplicates '((name . "First") ("name" . "Second")))
(if (not (equal (person:name duplicates) "First")) (exit 1))
(setq duplicates2 '(("name" . "First") (name . "Second")))
(if (not (equal (person:name duplicates2) "First")) (exit 1))

; Les chaînes restent sensibles à la casse, les symboles non.
(if (jsc_key_equal "name" "Name") (exit 1))
(if (not (jsc_key_equal "name" 'NAME)) (exit 1))

(exit 0)
"""


def load_fixture() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def find_velisp() -> str | None:
    """Retourne un binaire VeLisp fonctionnel, s'il existe."""
    candidates = [
        os.environ.get("VELISP"),
        shutil.which("velisp"),
        str(Path.home() / "velisp" / "linux" / "velisp"),
        str(Path.home() / "velisp-0.8.0-linux-x64" / "velisp"),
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
                check=False,
            )
        except OSError:
            continue
        if result.returncode == 0:
            return str(path)
    return None


@pytest.fixture(scope="session")
def velisp() -> str:
    """Fournit VeLisp, ou ignore les tests d'exécution."""
    path = find_velisp()
    if path is None:
        pytest.skip("VeLisp n'est pas disponible ; définir VELISP=/chemin/vers/velisp")
    return path


def run_lisp(
    velisp_bin: str,
    script: str,
    tmp_path: Path,
) -> subprocess.CompletedProcess[str]:
    """Écrit et exécute un script AutoLISP avec VeLisp."""
    script_path = tmp_path / "generated_test.lsp"
    script_path.write_text(script, encoding="utf-8")
    return subprocess.run(
        [velisp_bin, "--no-dcl", str(script_path)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def assert_lisp_ok(
    velisp_bin: str,
    script: str,
    tmp_path: Path,
) -> None:
    result = run_lisp(velisp_bin, script, tmp_path)
    assert result.returncode == 0, (
        f"VeLisp a échoué\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def test_generated_accessors_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    generated = generate(load_fixture(), source_name="person.schema.json")
    assert_lisp_ok(velisp, generated + "\n" + ASSERTIONS, tmp_path)


def test_symbol_keys_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    generated = generate(load_fixture(), source_name="person.schema.json")
    assert_lisp_ok(velisp, generated + "\n" + SYMBOL_ASSERTIONS, tmp_path)


def test_prefixed_runtime_executes(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, prefix="schme_")
        + '\n(setq p \'(("name" . "Alice")))\n'
        + '(if (not (equal (schme_person:name p) "Alice")) (exit 1))\n'
        + "(exit 0)\n"
    )
    assert_lisp_ok(velisp, script, tmp_path)


@pytest.mark.parametrize(
    ("separator", "accessor"),
    [
        (":", "person:name"),
        ("_", "person_name"),
        ("-", "person-name"),
    ],
)
def test_each_separator_produces_valid_lisp(
    velisp: str,
    tmp_path: Path,
    separator: str,
    accessor: str,
) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, separator=separator)
        + '\n(setq p \'(("name" . "Alice")))\n'
        + f'(if (not (equal ({accessor} p) "Alice")) (exit 1))\n'
        + "(exit 0)\n"
    )
    assert_lisp_ok(velisp, script, tmp_path)
