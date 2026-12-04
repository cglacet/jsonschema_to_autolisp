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

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA_FIXTURE = FIXTURES / "person.schema.json"


def load_fixture() -> dict[str, Any]:
    """Charge le schéma Person utilisé par les tests d'exécution."""
    return json.loads(SCHEMA_FIXTURE.read_text(encoding="utf-8"))


def load_lisp(name: str) -> str:
    """Lit un script AutoLISP placé dans les fixtures."""
    return (FIXTURES / name).read_text(encoding="utf-8")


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
    assert_lisp_ok(
        velisp, generated + "\n" + load_lisp("person_assertions.lsp"), tmp_path
    )


def test_symbol_keys_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    generated = generate(load_fixture(), source_name="person.schema.json")
    assert_lisp_ok(
        velisp,
        generated + "\n" + load_lisp("person_symbol_assertions.lsp"),
        tmp_path,
    )


def test_accessor_prefix_executes(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, prefix="schme_")
        + "\n"
        + load_lisp("prefixed_accessor_assertions.lsp")
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_runtime_prefix_executes(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, runtime_prefix="rt_")
        + "\n"
        + load_lisp("prefixed_runtime_assertions.lsp")
    )
    assert_lisp_ok(velisp, script, tmp_path)
