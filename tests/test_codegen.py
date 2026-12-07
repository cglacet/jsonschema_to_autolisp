"""Tests de génération d'un projet complet depuis un répertoire."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from jsonschema_to_autolisp.codegen import (
    DEFAULT_RUNTIME_NAME,
    ProjectError,
    discover_project,
    generate_project,
    resolve_runtime_path,
)
from jsonschema_to_autolisp.paths import project_relative

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Person",
    "type": "object",
    "required": ["name", "age", "active"],
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer"},
        "active": {"type": "boolean"},
        "deletedAt": {"type": ["string", "null"]},
        "tags": {"type": "array", "items": {"type": "string"}},
    },
}

VALID_DATA = {
    "name": "Alice",
    "age": 42,
    "active": True,
    "deletedAt": None,
    "tags": ["lisp", "json"],
}


def write_json(path: Path, value: object) -> Path:
    """Écrit une valeur JSON dans un fichier."""
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


def write_project(
    directory: Path,
    *,
    schema_name: str = "person.schema.json",
    data_names: tuple[str, ...] = ("data1.json", "data2.json"),
) -> Path:
    """Crée un petit projet valide dans un répertoire."""
    directory.mkdir(parents=True, exist_ok=True)
    write_json(directory / schema_name, SCHEMA)
    for index, name in enumerate(data_names, start=1):
        data = dict(VALID_DATA, name=f"Person {index}")
        write_json(directory / name, data)
    return directory


def test_discover_project_with_named_schema(tmp_path: Path) -> None:
    directory = write_project(tmp_path / "project")

    project = discover_project(directory)

    assert project.directory == directory
    assert project.schema_path.name == "person.schema.json"
    assert [path.name for path in project.data_paths] == ["data1.json", "data2.json"]


def test_discover_project_with_schema_json(tmp_path: Path) -> None:
    directory = write_project(tmp_path / "project", schema_name="schema.json")

    project = discover_project(directory)

    assert project.schema_path.name == "schema.json"


def test_discover_project_detects_schema_content(tmp_path: Path) -> None:
    directory = write_project(tmp_path / "project", schema_name="person.json")

    project = discover_project(directory)

    assert project.schema_path.name == "person.json"


def test_discover_project_reports_ambiguous_schema(tmp_path: Path) -> None:
    directory = tmp_path / "project"
    directory.mkdir()
    write_json(directory / "one.json", SCHEMA)
    write_json(directory / "two.json", SCHEMA)
    write_json(directory / "data.json", VALID_DATA)

    with pytest.raises(ProjectError, match="plusieurs schémas"):
        discover_project(directory)


def test_discover_project_requires_data(tmp_path: Path) -> None:
    directory = tmp_path / "project"
    directory.mkdir()
    write_json(directory / "schema.json", SCHEMA)

    with pytest.raises(ProjectError, match="aucune donnée"):
        discover_project(directory)


def test_discover_project_requires_json_files(tmp_path: Path) -> None:
    directory = tmp_path / "project"
    directory.mkdir()

    with pytest.raises(ProjectError, match="aucun fichier JSON"):
        discover_project(directory)


def test_discover_project_requires_directory(tmp_path: Path) -> None:
    with pytest.raises(ProjectError, match="répertoire introuvable"):
        discover_project(tmp_path / "missing")


def test_resolve_runtime_path(tmp_path: Path) -> None:
    directory = tmp_path / "runtime"
    directory.mkdir()
    file_without_suffix = tmp_path / "runtime-file"
    file_without_suffix.write_text("", encoding="utf-8")

    assert resolve_runtime_path(directory) == directory / DEFAULT_RUNTIME_NAME
    assert resolve_runtime_path(tmp_path / "new") == (
        tmp_path / "new" / DEFAULT_RUNTIME_NAME
    )
    assert resolve_runtime_path(f"{tmp_path / 'other'}/") == (
        tmp_path / "other" / DEFAULT_RUNTIME_NAME
    )
    assert resolve_runtime_path(tmp_path / "custom.lsp") == tmp_path / "custom.lsp"
    assert resolve_runtime_path(file_without_suffix) == file_without_suffix


def test_generate_project_without_runtime(  # noqa: PLR0915
    tmp_path: Path,
) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text(
        '[remote "origin"]\n    url = git@github.com:owner/repo.git\n',
        encoding="utf-8",
    )
    schema_output = tmp_path / "schema-output"
    data_output = tmp_path / "data-output"

    result = generate_project(
        project,
        schema_output_dir=schema_output,
        data_output_dir=data_output,
        docs_output_dir=tmp_path / "docs",
    )

    assert result.accessor_path == schema_output / "person.schema.lsp"
    assert result.data_outputs == (
        data_output / "data1.lsp",
        data_output / "data2.lsp",
    )
    assert result.runtime_path is None
    assert result.loader_path == schema_output / "codegen_loader.lsp"
    assert result.manifest_path == tmp_path / "docs" / "index.md"
    assert not (schema_output / "index.md").exists()
    assert result.schema_output_dir == schema_output
    assert result.data_output_dir == data_output
    assert result.docs_output_dir == tmp_path / "docs"
    assert result.command_line.startswith("jsc2lsp codegen ")
    assert result.accessors > 0
    accessor_text = result.accessor_path.read_text(encoding="windows-1252")
    assert f";;; Source : {project_relative(project.schema_path)}" in accessor_text
    assert ";;; Commande : jsc2lsp codegen " in accessor_text
    assert "--schema-output" in accessor_text
    assert "--data-output" in accessor_text
    assert "--runtime-output" not in accessor_text
    assert "(defun jsc_get" not in accessor_text
    assert "(defun person->name" in accessor_text
    data_text = result.data_outputs[0].read_text(encoding="windows-1252")
    assert f";;; Source : {project_relative(project.data_paths[0])}" in data_text
    assert ";;; Commande : jsc2lsp codegen " in data_text
    assert '(name . "Person 1")' in data_text
    assert "(active . true)" in data_text
    assert "(deletedAt . null)" in data_text
    assert "(defun jsc_get" not in data_text
    data_index_text = (data_output / "index.lsp").read_text(encoding="windows-1252")
    assert (
        "(setq *liste_donnees:person* '(*donnee:data1* *donnee:data2*))"
        in data_index_text
    )
    assert "dico_donnees" not in data_index_text
    assert "(defun *donnee:person* (id" not in data_index_text
    loader_text = result.loader_path.read_text(encoding="windows-1252")
    assert "(defun codegen_load_dir (dossier" in loader_text
    assert "(defun codegen_load (dossier_codegen" in loader_text
    assert "@Param dossier_codegen" in loader_text
    assert '(vl-directory-files base "*.lsp" 1)' in loader_text
    assert "(foreach sous_dossier (vl-directory-files base nil -1)" in loader_text
    assert '(not (member (strcase sous_dossier) \'("." "..")))' in loader_text
    assert '(not (equal (strcase sous_dossier) "DATA-OUTPUT"))' in loader_text
    assert '(strcat base "/data-output")' in loader_text
    assert "CODEGEN_LOADER.LSP" in loader_text
    manifest_text = result.manifest_path.read_text(encoding="utf-8")
    assert manifest_text.startswith("---\nicon: lucide/file-code-2\n---")
    assert "# Code autogénéré type `person`" in manifest_text
    assert ";;; Utilisation :" in manifest_text
    assert "codegen_loader.lsp" in manifest_text
    assert '(codegen_load "' in manifest_text
    assert "écrivez `person->`" in manifest_text
    assert "::: person->name" in manifest_text
    assert "::: person->get" in manifest_text
    assert "hide_heading: true" in manifest_text
    assert "show_signature: true" in manifest_text
    assert "## Variables de données générés" in manifest_text
    assert "::: *donnee:data1*" in manifest_text
    assert "show_description: true" in manifest_text
    assert "### Liste complète" in manifest_text
    assert "| Variable | Fichier JSON |" in manifest_text
    assert (
        "[`data1.json`](https://github.com/owner/repo/blob/HEAD/project/data1.json)"
        in manifest_text
    )


def write_id_project(directory: Path) -> Path:
    """Crée un projet avec un champ id à la racine."""
    directory.mkdir()
    (directory / "schema.json").write_text(
        json.dumps(
            {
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
    (directory / "data1.json").write_text(
        json.dumps({"id": 1, "name": "Alice"}),
        encoding="utf-8",
    )
    (directory / "data2.json").write_text(
        json.dumps({"id": "b", "name": "Bob"}),
        encoding="utf-8",
    )
    return directory


def test_generate_project_data_dictionary_with_id(tmp_path: Path) -> None:
    project = discover_project(write_id_project(tmp_path / "project"))

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
    )

    text = (tmp_path / "data" / "index.lsp").read_text(encoding="windows-1252")
    assert (
        '(setq *dico_donnees:person* \'((1 . *donnee:data1*) ("b" . *donnee:data2*)))'
    ) in text
    assert "(defun *donnee:person* (id / entree)" in text
    assert "(assoc id *dico_donnees:person*)" in text
    assert "(vl-symbol-value (cdr entree))" in text


def test_generate_project_custom_data_structures(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {
                    "uuid": {"type": "string"},
                    "name": {"type": "string"},
                },
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"uuid": "a", "name": "Alice"}),
        encoding="utf-8",
    )
    (project_dir / "data2.json").write_text(
        json.dumps({"name": "Bob"}), encoding="utf-8"
    )
    project = discover_project(project_dir)

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        data_prefix="app:",
        data_list_prefix="liste:",
        data_dict_prefix="dico:",
        data_id_field="uuid",
        global_data=False,
    )

    text = (tmp_path / "data" / "index.lsp").read_text(encoding="windows-1252")
    assert "(setq liste:person '(app:data1 app:data2))" in text
    assert '(setq dico:person \'(("a" . app:data1)))' in text
    assert "(defun app:person (id / entree)" in text
    assert "(assoc id dico:person)" in text
    assert "@Global" in text


def test_generate_project_rejects_list_dict_collision(tmp_path: Path) -> None:
    project = discover_project(write_id_project(tmp_path / "project"))

    with pytest.raises(ProjectError, match="collision entre la liste"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
            data_list_prefix="x:",
            data_dict_prefix="x:",
        )


def test_generate_project_rejects_empty_id_field(tmp_path: Path) -> None:
    project = discover_project(write_id_project(tmp_path / "project"))

    with pytest.raises(ProjectError, match="data_id_field"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
            data_id_field="",
        )


def test_generate_project_rejects_getter_dict_collision(tmp_path: Path) -> None:
    project = discover_project(write_id_project(tmp_path / "project"))

    with pytest.raises(ProjectError, match="fonction de lecture"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
            data_prefix="x:",
            data_dict_prefix="x:",
        )


def test_generate_project_rejects_duplicate_ids(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "name": {"type": "string"},
                },
            }
        ),
        encoding="utf-8",
    )
    for name in ("data1.json", "data2.json"):
        (project_dir / name).write_text(
            json.dumps({"id": 1, "name": name}),
            encoding="utf-8",
        )
    project = discover_project(project_dir)

    with pytest.raises(ProjectError, match="id 1 défini"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_dictionary_with_root_ref(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "$ref": "#/$defs/Person",
                "$defs": {
                    "Person": {
                        "title": "Person",
                        "type": "object",
                        "properties": {
                            "id": {"type": "integer"},
                            "name": {"type": "string"},
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"id": 1, "name": "Alice"}),
        encoding="utf-8",
    )
    project = discover_project(project_dir)

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
    )

    text = (tmp_path / "data" / "index.lsp").read_text(encoding="windows-1252")
    assert "(setq *dico_donnees:person* '((1 . *donnee:data1*)))" in text


def test_generate_project_can_omit_the_command(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    schema_output = tmp_path / "schema"
    data_output = tmp_path / "data"
    runtime = tmp_path / "runtime"

    result = generate_project(
        project,
        schema_output_dir=schema_output,
        data_output_dir=data_output,
        docs_output_dir=tmp_path / "docs",
        runtime_output=runtime,
        include_command=False,
    )

    assert result.runtime_path is not None
    texts = [
        result.accessor_path.read_text(encoding="windows-1252"),
        result.data_outputs[0].read_text(encoding="windows-1252"),
        result.runtime_path.read_text(encoding="windows-1252"),
        result.loader_path.read_text(encoding="windows-1252"),
    ]
    for text in texts:
        assert ";;; Commande :" not in text
    assert result.command_line.startswith("jsc2lsp codegen ")


def test_generate_project_manifest_without_accessors(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps({"title": "Code", "type": "string"}),
        encoding="utf-8",
    )
    (project_dir / "data.json").write_text(
        json.dumps("value"),
        encoding="utf-8",
    )
    project = discover_project(project_dir)

    result = generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
    )

    manifest_text = result.manifest_path.read_text(encoding="utf-8")
    assert "# Code autogénéré type `code`" in manifest_text
    assert "Aucun accesseur généré." in manifest_text


def test_generate_project_data_list_without_global(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        global_data=False,
    )

    text = (tmp_path / "data" / "index.lsp").read_text(encoding="windows-1252")
    assert "(setq liste_donnees:person '(donnee:data1 donnee:data2))" in text
    assert "@Global" not in text


def test_generate_project_rejects_data_index_collision(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {"name": {"type": "string"}},
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "index.json").write_text(
        json.dumps({"name": "Alice"}),
        encoding="utf-8",
    )
    project = discover_project(project_dir)

    with pytest.raises(ProjectError, match="collision de fichiers de sortie"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_with_separate_runtime(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    output = tmp_path / "output"
    runtime_dir = tmp_path / "runtime"

    result = generate_project(
        project,
        schema_output_dir=output,
        data_output_dir=output,
        docs_output_dir=tmp_path / "docs",
        runtime_output=runtime_dir,
        runtime_prefix="rt_",
    )

    assert result.runtime_path == runtime_dir / DEFAULT_RUNTIME_NAME
    accessor_text = result.accessor_path.read_text(encoding="windows-1252")
    runtime_text = result.runtime_path.read_text(encoding="windows-1252")
    schema_source = f";;; Source : {project_relative(project.schema_path)}"
    assert schema_source in accessor_text
    assert schema_source in runtime_text
    assert "--runtime-output" in accessor_text
    assert "--runtime-output" in runtime_text
    loader_text = result.loader_path.read_text(encoding="windows-1252")
    assert "(defun codegen_load_dir (dossier" in loader_text
    assert "(defun codegen_load (dossier_codegen" in loader_text
    assert "(foreach sous_dossier (vl-directory-files base nil -1)" in loader_text
    assert '(strcat base "/output")' in loader_text
    manifest_text = result.manifest_path.read_text(encoding="utf-8")
    assert "# Code autogénéré type `person`" in manifest_text
    assert "(defun jsc_get" not in accessor_text
    assert "(rt_get donnee_person" in accessor_text
    assert "(defun rt_get" in runtime_text
    assert "(defun jsc_get" not in runtime_text


def test_generate_project_with_runtime_file(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    runtime = tmp_path / "custom-runtime.lsp"

    result = generate_project(
        project,
        schema_output_dir=tmp_path / "output",
        data_output_dir=tmp_path / "output",
        docs_output_dir=tmp_path / "docs",
        runtime_output=runtime,
    )

    assert result.runtime_path == runtime
    assert runtime.exists()


def test_generate_project_adds_optional_dates(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))

    result = generate_project(
        project,
        schema_output_dir=tmp_path / "output",
        data_output_dir=tmp_path / "output",
        docs_output_dir=tmp_path / "docs",
        source_date=True,
        generated_at=True,
    )

    accessor_text = result.accessor_path.read_text(encoding="windows-1252")
    data_text = result.data_outputs[0].read_text(encoding="windows-1252")
    assert ";;; Date du schéma : " in accessor_text
    assert ";;; Date de génération : " in accessor_text
    assert ";;; Date du JSON : " in data_text
    assert ";;; Date de génération : " in data_text


def test_generate_project_validates_data_before_writing(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    write_json(
        project.directory / "data1.json",
        {"name": "Alice", "age": "old", "active": True},
    )
    output = tmp_path / "output"

    with pytest.raises(ProjectError, match=r"data1\.json : #/age"):
        generate_project(
            project,
            schema_output_dir=output,
            data_output_dir=output,
            docs_output_dir=tmp_path / "docs",
        )

    assert not output.exists()


def test_generate_project_reports_invalid_json(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    (project.directory / "data1.json").write_text("{", encoding="utf-8")

    with pytest.raises(ProjectError, match=r"data1\.json : JSON invalide"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "output",
            data_output_dir=tmp_path / "output",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_encodes_before_writing(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    output = tmp_path / "output"

    with pytest.raises(UnicodeEncodeError):
        generate_project(
            project,
            schema_output_dir=output,
            data_output_dir=output,
            docs_output_dir=tmp_path / "docs",
            encoding="ascii",
        )

    assert not output.exists()


def test_generate_project_validates_local_refs(tmp_path: Path) -> None:
    directory = tmp_path / "project"
    directory.mkdir()
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Person",
        "type": "object",
        "required": ["address"],
        "properties": {"address": {"$ref": "#/$defs/Address"}},
        "$defs": {
            "Address": {
                "type": "object",
                "required": ["city"],
                "properties": {"city": {"type": "string"}},
            }
        },
    }
    write_json(directory / "person.schema.json", schema)
    write_json(directory / "data1.json", {"address": {"city": "Paris"}})

    project = discover_project(directory)
    result = generate_project(
        project,
        schema_output_dir=tmp_path / "output",
        data_output_dir=tmp_path / "output",
        docs_output_dir=tmp_path / "docs",
    )

    accessor_text = result.accessor_path.read_text(encoding="windows-1252")
    data_text = result.data_outputs[0].read_text(encoding="windows-1252")
    assert "(defun address->city (donnee_address)" in accessor_text
    assert '(city . "Paris")' in data_text


def test_discover_project_detects_schema_by_type(tmp_path: Path) -> None:
    directory = tmp_path / "project"
    directory.mkdir()
    write_json(directory / "person.json", {"type": "object"})
    write_json(directory / "data1.json", VALID_DATA)
    write_json(directory / "data2.json", VALID_DATA)

    project = discover_project(directory)

    assert project.schema_path.name == "person.json"


def test_generate_project_reports_non_utf8_source(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    (project.directory / "data1.json").write_bytes(
        b'{"name": "Al\xe9", "age": 42, "active": true}'
    )

    with pytest.raises(
        ProjectError, match=r"data1\.json : le fichier doit être en UTF-8"
    ):
        generate_project(
            project,
            schema_output_dir=tmp_path / "output",
            data_output_dir=tmp_path / "output",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_rejects_invalid_root_schema(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    write_json(project.schema_path, ["not", "a", "schema"])

    with pytest.raises(ProjectError, match="le schéma doit être un objet"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "output",
            data_output_dir=tmp_path / "output",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_reports_root_validation_error(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    write_json(project.directory / "data1.json", "not-an-object")

    with pytest.raises(ProjectError, match=r"data1\.json : # :"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "output",
            data_output_dir=tmp_path / "output",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_reports_unrepresentable_data(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    write_json(
        project.directory / "data1.json",
        {"name": "a\u0001b", "age": 42, "active": True},
    )

    with pytest.raises(ProjectError, match=r"data1\.json : une chaîne"):
        generate_project(
            project,
            schema_output_dir=tmp_path / "output",
            data_output_dir=tmp_path / "output",
            docs_output_dir=tmp_path / "docs",
        )


def test_generate_project_uses_windows_1252_by_default(tmp_path: Path) -> None:
    project = discover_project(
        write_project(tmp_path / "project", data_names=("data1.json",))
    )
    write_json(
        project.directory / "data1.json",
        {"name": "Café €", "age": 42, "active": True},
    )

    result = generate_project(
        project,
        schema_output_dir=tmp_path / "output",
        data_output_dir=tmp_path / "output",
        docs_output_dir=tmp_path / "docs",
    )

    data_text = result.data_outputs[0].read_text(encoding="windows-1252")
    assert '(name . "Café €")' in data_text


def test_generate_project_supports_explicit_utf8(tmp_path: Path) -> None:
    project = discover_project(
        write_project(tmp_path / "project", data_names=("data1.json",))
    )
    write_json(
        project.directory / "data1.json",
        {"name": "Café €", "age": 42, "active": True},
    )

    result = generate_project(
        project,
        schema_output_dir=tmp_path / "output",
        data_output_dir=tmp_path / "output",
        docs_output_dir=tmp_path / "docs",
        encoding="utf-8",
    )

    data_text = result.data_outputs[0].read_text(encoding="utf-8")
    assert '(name . "Café €")' in data_text


def test_generated_headers_include_repository_hash(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commit = "b" * 40
    monkeypatch.setattr(
        "jsonschema_to_autolisp.emitters.repository_hash",
        lambda: commit,
    )
    monkeypatch.setattr(
        "jsonschema_to_autolisp.json_to_lisp.repository_hash",
        lambda: commit,
    )
    project = discover_project(write_project(tmp_path / "project"))
    result = generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        runtime_output=tmp_path / "runtime",
    )

    assert result.runtime_path is not None
    for path in (result.accessor_path, *result.data_outputs, result.runtime_path):
        text = path.read_text(encoding="windows-1252")
        assert f";;; Commit jsc2lsp : {commit}" in text


def test_generate_project_uses_global_data_variable(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    result = generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
    )

    data_text = result.data_outputs[0].read_text(encoding="windows-1252")
    assert ";;; Variable : *donnee:data1*" in data_text
    assert "\n  @Global\n" in data_text
    assert "(defun *donnee:data1* () nil)" in data_text
    assert "(setq *donnee:data1* '(" in data_text
    assert "{@link person->name}" in data_text
    assert "--data-prefix" in data_text


def test_generate_project_supports_non_global_data(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    result = generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        data_prefix="app_",
        global_data=False,
    )

    data_text = result.data_outputs[0].read_text(encoding="windows-1252")
    assert ";;; Variable : app_data1" in data_text
    assert "@Global" not in data_text
    assert "(setq app_data1 '(" in data_text
    assert "--data-prefix" in data_text
    assert "--no-global-data" in data_text

    accessor_text = result.accessor_path.read_text(encoding="windows-1252")
    assert "(defun person->name (app_person)" in accessor_text
    assert "Exemple : `app_person`" in accessor_text


def test_generate_project_rejects_docs_mixed_with_lisp(tmp_path: Path) -> None:
    project = discover_project(write_project(tmp_path / "project"))
    output = tmp_path / "output"

    with pytest.raises(ProjectError, match="--docs-output doit être séparé"):
        generate_project(
            project,
            schema_output_dir=output,
            data_output_dir=tmp_path / "data",
            docs_output_dir=output,
        )

    assert not output.exists()


def test_generate_project_rejects_duplicate_data_variables(tmp_path: Path) -> None:
    project = discover_project(
        write_project(
            tmp_path / "project",
            data_names=("a-b.json", "a_b.json"),
        )
    )

    with pytest.raises(ProjectError) as error:
        generate_project(
            project,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
        )

    message = str(error.value)
    assert "variable de données '*donnee:a_b*'" in message
    assert str((project.directory / "a-b.json").resolve()) in message
    assert str((project.directory / "a_b.json").resolve()) in message
    assert not (tmp_path / "schema").exists()


def test_generate_project_writes_function_list(tmp_path: Path) -> None:
    project = discover_project(write_id_project(tmp_path / "project"))
    functions = tmp_path / "functions.txt"

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        runtime_output=tmp_path / "runtime",
        functions_output=functions,
    )

    names = functions.read_text(encoding="utf-8").splitlines()
    assert names == sorted(names)
    assert "person->name" in names
    assert "person->get" in names
    assert "*donnee:person*" in names
    assert "jsc_get" in names
    assert "opt_is_none" in names
    assert "codegen_load" in names
    assert "codegen_load_dir" not in names


def test_generate_project_function_list_without_runtime(tmp_path: Path) -> None:
    project = discover_project(write_id_project(tmp_path / "project"))
    functions = tmp_path / "functions.txt"

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        functions_output=functions,
    )

    names = functions.read_text(encoding="utf-8").splitlines()
    assert "person->name" in names
    assert "jsc_get" not in names
    assert "opt_or" not in names
    assert "codegen_load" in names


def test_generate_project_uses_local_ref_schema_as_schema(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "common.json").write_text(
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
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "additionalProperties": {"$ref": "common.json#/$defs/Tag"},
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"name": "Alice", "metadata": {"label": "x"}}),
        encoding="utf-8",
    )

    result = generate_project(
        discover_project(project_dir),
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
    )

    assert not (tmp_path / "data" / "common.lsp").exists()
    assert {path.name for path in result.data_outputs} == {"data1.lsp"}
    accessor = result.accessor_path.read_text(encoding="windows-1252")
    assert "(defun tag->label (donnee_tag)" in accessor
    assert "(defun person->metadata" not in accessor


def test_generate_project_validates_local_ref_data(tmp_path: Path) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "common.json").write_text(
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
    (project_dir / "schema.json").write_text(
        json.dumps(
            {
                "title": "Person",
                "type": "object",
                "additionalProperties": {"$ref": "common.json#/$defs/Tag"},
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"metadata": {"label": "x"}}),
        encoding="utf-8",
    )
    project = discover_project(project_dir)

    generate_project(
        project,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
    )
    (project_dir / "data1.json").write_text(
        json.dumps({"metadata": 1}),
        encoding="utf-8",
    )

    with pytest.raises(ProjectError, match="données invalides"):
        generate_project(
            discover_project(project_dir),
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
        )
