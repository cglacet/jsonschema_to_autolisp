"""Tests d'exécution du code généré avec VeLisp."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from jsonschema_to_autolisp import convert_json_data, generate
from jsonschema_to_autolisp.codegen import (
    discover_project,
    discover_workspace,
    generate_project,
    generate_workspace,
)
from jsonschema_to_autolisp.names import OptNames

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


def test_dynamic_accessors_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {
            "nom": {"type": "string"},
            "deletedAt": {"type": "string"},
            "address": {
                "type": "object",
                "properties": {"ville": {"type": "string"}},
            },
        },
    }
    script = (
        generate(schema)
        + """
(setq p '((nom . "Alice") (deletedAt . "2026") (address . ((ville . "Paris")))))
(if (not (equal (person->get "nom" p) "Alice")) (exit 1))
(if (not (equal (person->get "deleted_at" p) "2026")) (exit 1))
(if (not (equal (person->get "deletedAt" p) "2026")) (exit 1))
(if (not (equal (person:address->get "ville" (person->address p)) "Paris"))
  (exit 1))
(if (not (equal (person->address->get "ville" p) "Paris")) (exit 1))
(if (not (eq (person->get "inconnu" p) 'missing)) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_dynamic_accessor_applies_nil_options(
    velisp: str,
    tmp_path: Path,
) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"nom": {"type": "string"}},
    }
    script = (
        generate(schema, missing_as_nil=True, null_as_nil=True)
        + """
(if (not (null (person->get "inconnu" '((nom . "Alice"))))) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_missing_and_null_can_be_replaced_by_nil(
    velisp: str,
    tmp_path: Path,
) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, missing_as_nil=True, null_as_nil=True)
        + """
(if (not (null (person->name '((age . 42))))) (exit 1))
(if (not (null (person->name 'null))) (exit 1))
(if (not (opt_is_none nil)) (exit 1))
(if (opt_is_some nil) (exit 1))
(if (not (equal (opt_or nil "defaut") "defaut")) (exit 1))
(if (not (eq (person->name '((name . false))) 'false)) (exit 1))
(if (not (opt_is_some 'false)) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_missing_as_nil_keeps_null(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, missing_as_nil=True)
        + """
(if (not (null (person->name '((age . 42))))) (exit 1))
(if (not (eq (person->name 'null) 'null)) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_null_as_nil_keeps_missing(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, null_as_nil=True)
        + """
(if (not (null (person->name 'null))) (exit 1))
(if (not (eq (person->name '((age . 42))) 'missing)) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_nil_sentinels_with_prefixed_runtime(
    velisp: str,
    tmp_path: Path,
) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(schema, runtime_prefix="rt_", missing_as_nil=True, null_as_nil=True)
        + """
(if (not (null (person->name '((age . 42))))) (exit 1))
(if (not (null (person->name 'null))) (exit 1))
(if (not (opt_is_none nil)) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_custom_opt_names_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    schema = {
        "title": "Person",
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    script = (
        generate(
            schema,
            opt_names=OptNames(
                is_none="absent",
                is_some="present",
                or_="ou",
                expect="exiger",
            ),
        )
        + """
(if (not (absent 'missing)) (exit 1))
(if (not (present "Alice")) (exit 1))
(if (not (equal (ou 'null "defaut") "defaut")) (exit 1))
(if (not (equal (exiger "Alice" "erreur") "Alice")) (exit 1))
(exit 0)
"""
    )
    assert_lisp_ok(velisp, script, tmp_path)


def test_converted_data_runs_in_velisp(velisp: str, tmp_path: Path) -> None:
    value = {
        "name": "Alice",
        "active": True,
        "deletedAt": None,
        "tags": ["lisp", "json"],
        "location": {"city": "Paris"},
        "previousAddresses": [{"city": "Lyon"}],
    }
    data_path = tmp_path / "data.lsp"
    data_path.write_text(
        convert_json_data(value, source_name="data.json"),
        encoding="utf-8",
    )
    script = f"""(load "{data_path.as_posix()}")
(if (not (equal (cdr (assoc 'name *donnee:data*)) "Alice")) (exit 1))
(if (not (eq (cdr (assoc 'active *donnee:data*)) 'true)) (exit 1))
(if (not (eq (cdr (assoc 'deletedAt *donnee:data*)) 'null)) (exit 1))
(if (not (equal (nth 0 (cdr (assoc 'tags *donnee:data*))) "lisp")) (exit 1))
(if (not (equal (cdr (assoc 'city
                             (cdr (assoc 'location *donnee:data*))))
                "Paris"))
  (exit 1))
(if (not (equal (cdr (assoc 'city
                             (nth 0 (cdr (assoc 'previousAddresses
                                                *donnee:data*)))))
                "Lyon"))
  (exit 1))
(exit 0)
"""
    assert_lisp_ok(velisp, script, tmp_path)


def test_codegen_outputs_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "title": "Person",
                "type": "object",
                "required": ["name", "age"],
                "properties": {
                    "name": {"type": "string"},
                    "age": {"type": "integer"},
                },
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"name": "Alice", "age": 42}),
        encoding="utf-8",
    )

    project = discover_project(project_dir)
    result = generate_project(
        project,
        schema_output_dir=tmp_path / "out" / "schema",
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=tmp_path / "out" / "docs",
        runtime_output=tmp_path / "out" / "runtime",
        encoding="utf-8",
    )
    assert result.runtime_path is not None
    script = f"""(load "{result.loader_path.as_posix()}")
(codegen_load "{(tmp_path / "out").as_posix()}")
(if (not (equal (person->name *donnee:data1*) "Alice")) (exit 1))
(if (not (= (person->age *donnee:data1*) 42)) (exit 1))
(exit 0)
"""
    assert_lisp_ok(velisp, script, tmp_path)


def test_data_dictionary_getter_runs_in_velisp(velisp: str, tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "title": "Person",
                "type": "object",
                "properties": {
                    "id": {"type": ["integer", "string"]},
                    "name": {"type": "string"},
                },
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"id": 1, "name": "Alice"}),
        encoding="utf-8",
    )
    (project_dir / "data2.json").write_text(
        json.dumps({"id": "b", "name": "Bob"}),
        encoding="utf-8",
    )
    output = tmp_path / "out"
    generate_project(
        discover_project(project_dir),
        schema_output_dir=output / "schema",
        data_output_dir=output / "data",
        docs_output_dir=output / "docs",
        runtime_output=output / "codegen_runtime.lsp",
        encoding="utf-8",
    )
    loader = output / "schema" / "codegen_loader.lsp"
    script = f"""(load "{loader.as_posix()}")
(codegen_load "{output.as_posix()}")
(if (not (equal (person->name (*donnee:person* 1)) "Alice")) (exit 1))
(if (not (equal (person->name (*donnee:person* "b")) "Bob")) (exit 1))
(if (*donnee:person* 99) (exit 1))
(exit 0)
"""
    assert_lisp_ok(velisp, script, tmp_path)


def test_workspace_loaders_run_in_velisp(velisp: str, tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    for directory, title, field, data_name in (
        ("clients", "Client", "name", "client1.json"),
        ("invoices", "Invoice", "amount", "invoice1.json"),
    ):
        project = workspace / directory
        project.mkdir(parents=True)
        (project / "schema.json").write_text(
            json.dumps(
                {
                    "$schema": "https://json-schema.org/draft/2020-12/schema",
                    "title": title,
                    "type": "object",
                    "properties": {field: {"type": "string"}},
                }
            ),
            encoding="utf-8",
        )
        (project / data_name).write_text(
            json.dumps({field: data_name}),
            encoding="utf-8",
        )

    discovered = discover_workspace(workspace)
    result = generate_workspace(
        discovered,
        schema_output_dir=tmp_path / "out" / "schema",
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=tmp_path / "out" / "docs",
        runtime_output=tmp_path / "out" / "codegen_runtime.lsp",
        encoding="utf-8",
    )
    assert (tmp_path / "out" / "codegen_runtime.lsp").is_file()
    (tmp_path / "out" / "data" / "clients" / "note.txt").write_text(
        "ignore",
        encoding="utf-8",
    )
    (tmp_path / "out" / "schema" / "note.txt").write_text(
        "ignore",
        encoding="utf-8",
    )
    (tmp_path / "decoy.lsp").write_text(
        "(setq codegen_parent_loaded T)\n",
        encoding="utf-8",
    )
    loader = tmp_path / "out" / "schema" / "codegen_loader.lsp"
    script = f"""(load "{loader.as_posix()}")
(codegen_load "{(tmp_path / "out").as_posix()}")
(if (boundp 'codegen_parent_loaded) (exit 1))
(if (not (equal (client->name *donnee:client1*) "client1.json")) (exit 1))
(if (not (member '*donnee:client1* *liste_donnees:client*)) (exit 1))
(if (not (equal (invoice->amount *donnee:invoice1*) "invoice1.json"))
  (exit 1))
(if (not (member '*donnee:invoice1* *liste_donnees:invoice*)) (exit 1))
(exit 0)
"""
    assert result.root_manifest_path is not None
    assert_lisp_ok(velisp, script, tmp_path)
