"""Tests de découverte et de génération d'un workspace."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from jsonschema_to_autolisp import codegen as codegen_module
from jsonschema_to_autolisp.codegen import (
    ProjectError,
    discover_workspace,
    generate_workspace,
)
from jsonschema_to_autolisp.paths import project_relative


def write_project(
    root: Path,
    directory: str,
    *,
    title: str,
    field: str,
    data_name: str,
) -> Path:
    """Crée un projet avec un titre et un fichier de données uniques."""
    project = root / directory
    project.mkdir(parents=True)
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "type": "object",
        "properties": {field: {"type": "string"}},
    }
    (project / f"{directory}.schema.json").write_text(
        json.dumps(schema),
        encoding="utf-8",
    )
    (project / data_name).write_text(
        json.dumps({field: f"value-{field}"}),
        encoding="utf-8",
    )
    return project


def write_workspace(root: Path) -> Path:
    """Crée un workspace avec deux projets indépendants."""
    write_project(
        root,
        "clients",
        title="Client",
        field="name",
        data_name="client1.json",
    )
    write_project(
        root,
        "invoices",
        title="Invoice",
        field="amount",
        data_name="invoice1.json",
    )
    return root


def test_discover_workspace_single_project(tmp_path: Path) -> None:
    project = write_project(
        tmp_path,
        "project",
        title="Person",
        field="name",
        data_name="data1.json",
    )

    workspace = discover_workspace(project)

    assert workspace.single is True
    assert [item.directory for item in workspace.projects] == [project.resolve()]


def test_discover_workspace_multiple_projects(tmp_path: Path) -> None:
    workspace = discover_workspace(write_workspace(tmp_path / "workspace"))

    assert workspace.single is False
    assert [project.directory.name for project in workspace.projects] == [
        "clients",
        "invoices",
    ]


def test_discover_workspace_ignores_excluded_directories(tmp_path: Path) -> None:
    root = write_workspace(tmp_path / "workspace")
    ignored = root / "generated"
    write_project(
        ignored,
        "ignored",
        title="Ignored",
        field="value",
        data_name="ignored1.json",
    )

    workspace = discover_workspace(root, exclude_dirs=(ignored,))

    assert [project.directory.name for project in workspace.projects] == [
        "clients",
        "invoices",
    ]


def test_generate_workspace_mirrors_outputs(  # noqa: PLR0915
    tmp_path: Path,
) -> None:
    root = write_workspace(tmp_path / "workspace")
    workspace = discover_workspace(root)
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text(
        '[remote "origin"]\n    url = git@github.com:owner/repo.git\n',
        encoding="utf-8",
    )
    schema_output = tmp_path / "out" / "schema"
    data_output = tmp_path / "out" / "data"
    docs_output = tmp_path / "out" / "docs"
    runtime = tmp_path / "out" / "runtime"

    result = generate_workspace(
        workspace,
        schema_output_dir=schema_output,
        data_output_dir=data_output,
        docs_output_dir=docs_output,
        runtime_output=runtime,
    )

    assert len(result.projects) == len(workspace.projects)
    assert result.runtime_path == runtime / "codegen_runtime.lsp"
    runtime_text = result.runtime_path.read_text(encoding="windows-1252")
    assert f";;; Source : {project_relative(root)}" in runtime_text
    assert project_relative(root / "invoices" / "invoices.schema.json") not in (
        runtime_text
    )
    assert (schema_output / "clients.schema.lsp").is_file()
    assert (schema_output / "invoices.schema.lsp").is_file()
    assert (data_output / "clients" / "client1.lsp").is_file()
    assert (data_output / "clients" / "index.lsp").is_file()
    assert (data_output / "invoices" / "invoice1.lsp").is_file()
    assert (data_output / "invoices" / "index.lsp").is_file()
    assert result.loader_path == schema_output / "codegen_loader.lsp"
    assert (schema_output / "codegen_loader.lsp").is_file()
    assert not (schema_output / "clients").exists()
    assert not (schema_output / "invoices").exists()
    assert not (schema_output / "index.md").exists()

    root_manifest = docs_output / "index.md"
    assert result.root_manifest_path == root_manifest
    manifest = root_manifest.read_text(encoding="utf-8")
    assert manifest.startswith("---\nicon: lucide/folder-tree\n---")
    assert "| Élément | Chemin |" in manifest
    assert f"| Workspace source | `{project_relative(root)}` |" in manifest
    assert f"| Accesseurs | `{project_relative(schema_output)}` |" in manifest
    assert f"| Données | `{project_relative(data_output)}` |" in manifest
    assert f"| Documentation | `{project_relative(docs_output)}` |" in manifest
    assert (
        'uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" '
        "jsc2lsp codegen"
    ) in manifest
    assert "| Projet | Variable | Fichier JSON |" in manifest
    assert "*donnee:client1*" in manifest
    assert "*donnee:invoice1*" in manifest
    assert (
        "[`client1.json`](https://github.com/owner/repo/blob/HEAD/clients/client1.json)"
    ) in manifest
    assert "## Projets" not in manifest
    assert "Fonction de chargement" not in manifest
    assert "Encodage" not in manifest
    assert (docs_output / "clients.md").is_file()
    assert (docs_output / "invoices.md").is_file()
    assert not (docs_output / "clients").exists()
    client_manifest = (docs_output / "clients.md").read_text(encoding="utf-8")
    assert "# Code autogénéré type `client`" in client_manifest
    assert ";;; Utilisation :" in client_manifest
    assert f'(load "{project_relative(result.loader_path)}")' in client_manifest
    assert f'(codegen_load "{project_relative(tmp_path / "out")}")' in client_manifest
    assert "écrivez `client->`" in client_manifest
    assert "::: client->name" in client_manifest
    assert "hide_heading: true" in client_manifest
    assert "show_signature: true" in client_manifest
    assert "## Variables de données générés" in client_manifest
    assert "::: *donnee:client1*" in client_manifest
    assert "| Variable | Fichier JSON |" in client_manifest
    assert "`client1.json`" in client_manifest
    client_index = (data_output / "clients" / "index.lsp").read_text(
        encoding="windows-1252"
    )
    assert "(setq *liste_donnees:client* '(*donnee:client1*))" in client_index

    loader = (schema_output / "codegen_loader.lsp").read_text(encoding="windows-1252")
    assert "(defun codegen_load_dir (dossier" in loader
    assert "(defun codegen_load (dossier_codegen" in loader
    assert "@Param dossier_codegen" in loader
    assert '(strcat base "/data")' in loader
    assert '"DATA"' in loader
    assert "CODEGEN_LOADER.LSP" in loader
    assert "codegen_load_clients" not in loader
    assert "codegen_load_invoices" not in loader


def test_generate_workspace_can_omit_the_command(tmp_path: Path) -> None:
    workspace = discover_workspace(write_workspace(tmp_path / "workspace"))
    schema_output = tmp_path / "out" / "schema"
    data_output = tmp_path / "out" / "data"
    runtime = tmp_path / "out" / "runtime"

    result = generate_workspace(
        workspace,
        schema_output_dir=schema_output,
        data_output_dir=data_output,
        docs_output_dir=tmp_path / "out" / "docs",
        runtime_output=runtime,
        include_command=False,
    )

    texts = [
        (schema_output / "clients.schema.lsp").read_text(encoding="windows-1252"),
        (data_output / "clients" / "client1.lsp").read_text(encoding="windows-1252"),
        (runtime / "codegen_runtime.lsp").read_text(encoding="windows-1252"),
        result.loader_path.read_text(encoding="windows-1252"),
    ]
    for text in texts:
        assert ";;; Commande :" not in text
    assert result.command_line.startswith("jsc2lsp codegen ")


def test_workspace_prefixes_colliding_schema_names(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    for directory, title, field, data_name in (
        ("clients", "Client", "name", "client1.json"),
        ("invoices", "Invoice", "amount", "invoice1.json"),
    ):
        project = root / directory
        project.mkdir(parents=True)
        (project / "schema.json").write_text(
            json.dumps(
                {
                    "title": title,
                    "type": "object",
                    "properties": {field: {"type": "string"}},
                }
            ),
            encoding="utf-8",
        )
        (project / data_name).write_text(
            json.dumps({field: "value"}),
            encoding="utf-8",
        )
    workspace = discover_workspace(root)
    schema_output = tmp_path / "out" / "schema"

    generate_workspace(
        workspace,
        schema_output_dir=schema_output,
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=tmp_path / "out" / "docs",
    )

    assert (schema_output / "clients_schema.lsp").is_file()
    assert (schema_output / "invoices_schema.lsp").is_file()
    assert not (schema_output / "clients").exists()
    assert not (schema_output / "invoices").exists()


def test_workspace_prepares_each_project_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace = discover_workspace(write_workspace(tmp_path / "workspace"))
    original = codegen_module._prepare_project
    prepared: list[Path] = []

    def count(project):
        prepared.append(project.directory)
        return original(project)

    monkeypatch.setattr(codegen_module, "_prepare_project", count)
    generate_workspace(
        workspace,
        schema_output_dir=tmp_path / "out" / "schema",
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=tmp_path / "out" / "docs",
    )

    assert prepared == [project.directory for project in workspace.projects]


def test_generate_workspace_without_runtime(tmp_path: Path) -> None:
    workspace = discover_workspace(write_workspace(tmp_path / "workspace"))
    schema_output = tmp_path / "out" / "schema"
    docs_output = tmp_path / "out" / "docs"

    result = generate_workspace(
        workspace,
        schema_output_dir=schema_output,
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=docs_output,
    )

    assert result.runtime_path is None
    assert result.loader_path == schema_output / "codegen_loader.lsp"
    loader = (schema_output / "codegen_loader.lsp").read_text(encoding="windows-1252")
    assert "(defun codegen_load (dossier_codegen" in loader
    assert "codegen_runtime.lsp" not in loader
    manifest = (docs_output / "index.md").read_text(encoding="utf-8")
    assert "| Runtime | non généré |" in manifest


def test_workspace_rejects_type_collisions(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    write_project(root, "one", title="Person", field="name", data_name="one.json")
    write_project(root, "two", title="Person", field="age", data_name="two.json")
    workspace = discover_workspace(root)

    with pytest.raises(ProjectError, match="type AutoLISP 'person'"):
        generate_workspace(
            workspace,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
        )

    assert not (tmp_path / "schema").exists()


def test_workspace_rejects_data_variable_collisions(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    write_project(root, "one", title="One", field="name", data_name="data1.json")
    write_project(root, "two", title="Two", field="age", data_name="data1.json")
    workspace = discover_workspace(root)

    with pytest.raises(ProjectError) as error:
        generate_workspace(
            workspace,
            schema_output_dir=tmp_path / "schema",
            data_output_dir=tmp_path / "data",
            docs_output_dir=tmp_path / "docs",
        )

    message = str(error.value)
    assert "variable de données '*donnee:data1*'" in message
    assert str((root / "one" / "data1.json").resolve()) in message
    assert str((root / "two" / "data1.json").resolve()) in message
    assert not (tmp_path / "schema").exists()


def test_workspace_writes_single_function_list(tmp_path: Path) -> None:
    workspace = discover_workspace(write_workspace(tmp_path / "workspace"))
    functions = tmp_path / "functions.txt"

    generate_workspace(
        workspace,
        schema_output_dir=tmp_path / "out" / "schema",
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=tmp_path / "out" / "docs",
        runtime_output=tmp_path / "out" / "runtime",
        functions_output=functions,
    )

    names = functions.read_text(encoding="utf-8").splitlines()
    assert names == sorted(names)
    assert "client->name" in names
    assert "invoice->amount" in names
    assert "jsc_get" in names
    assert "opt_or" in names
    assert "codegen_load" in names
    assert names.count("codegen_load") == 1


def test_workspace_ignores_shared_local_schemas(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    shared = workspace / "shared"
    shared.mkdir(parents=True)
    (shared / "common.json").write_text(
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
    project = workspace / "clients"
    project.mkdir()
    (project / "schema.json").write_text(
        json.dumps(
            {
                "title": "Client",
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "additionalProperties": {"$ref": "../shared/common.json#/$defs/Tag"},
            }
        ),
        encoding="utf-8",
    )
    (project / "data1.json").write_text(
        json.dumps({"name": "Alice", "metadata": {"label": "x"}}),
        encoding="utf-8",
    )

    discovered = discover_workspace(workspace)

    assert len(discovered.projects) == 1
    assert discovered.projects[0].directory == project.resolve()
    assert [path.name for path in discovered.projects[0].data_paths] == ["data1.json"]

    result = generate_workspace(
        discovered,
        schema_output_dir=tmp_path / "out" / "schema",
        data_output_dir=tmp_path / "out" / "data",
        docs_output_dir=tmp_path / "out" / "docs",
    )

    assert result.projects[0].data_outputs == (
        tmp_path / "out" / "data" / "clients" / "data1.lsp",
    )
