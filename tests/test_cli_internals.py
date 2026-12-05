"""Tests directs des fonctions de la CLI."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from rich.console import Console

from jsonschema_to_autolisp import __main__ as cli
from jsonschema_to_autolisp.codegen import (
    CodegenResult,
    discover_workspace,
    generate_workspace,
)
from jsonschema_to_autolisp.paths import project_relative

SCHEMA = {
    "title": "Person",
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer"},
    },
}


@pytest.fixture
def output_stream(monkeypatch: pytest.MonkeyPatch) -> io.StringIO:
    """Remplace la console Rich par un flux capturable."""
    stream = io.StringIO()
    console = Console(
        file=stream,
        force_terminal=True,
        width=100,
        color_system=None,
    )
    monkeypatch.setattr(cli, "console", console)
    return stream


def write_schema(path: Path, content: object) -> Path:
    """Écrit un schéma JSON ou un contenu brut dans un fichier temporaire."""
    text = content if isinstance(content, str) else json.dumps(content)
    path.write_text(text, encoding="utf-8")
    return path


def run_generate(
    schema_path: Path,
    output: Path,
    *,
    source_date: bool = False,
    generated_at: bool = False,
) -> cli.Generation:
    """Lance la génération directe avec des options par défaut sobres."""
    return cli._generate(
        str(schema_path),
        output=str(output),
        include_runtime=False,
        include_schema=False,
        source_date=source_date,
        generated_at=generated_at,
        prefix="",
        runtime_prefix=cli.DEFAULT_RUNTIME_PREFIX,
        runtime_at_end=False,
        quiet=True,
    )


def test_read_schema_from_stdin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(json.dumps(SCHEMA)))

    schema, source_name, base_uri = cli._read_schema("-")

    assert schema == SCHEMA
    assert source_name == "<stdin>"
    assert base_uri == "urn:root"


def test_generate_writes_file_with_optional_dates(tmp_path: Path) -> None:
    schema_path = write_schema(tmp_path / "person.json", SCHEMA)
    output = tmp_path / "person.lsp"

    generation = run_generate(
        schema_path,
        output,
        source_date=True,
        generated_at=True,
    )
    text = output.read_text(encoding="utf-8")

    assert generation.source_name == project_relative(schema_path)
    assert generation.text == text
    assert "(defun person->name (donnee_person)" in text
    assert ";;; Date du schéma :" in text
    assert ";;; Date de génération :" in text


def test_generate_writes_to_stdout(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    schema_path = write_schema(tmp_path / "person.json", SCHEMA)
    stdout = io.StringIO()
    monkeypatch.setattr(cli.sys, "stdout", stdout)

    generation = cli._generate(
        str(schema_path),
        output=None,
        include_runtime=False,
        include_schema=False,
        source_date=False,
        generated_at=False,
        prefix="",
        runtime_prefix=cli.DEFAULT_RUNTIME_PREFIX,
        runtime_at_end=False,
        quiet=True,
    )

    assert stdout.getvalue() == generation.text
    assert "(defun person->name (donnee_person)" in stdout.getvalue()


def test_summary_reports_generated_accessors(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    schema_path = write_schema(tmp_path / "person.json", SCHEMA)
    generation = run_generate(schema_path, tmp_path / "person.lsp")
    output_stream.seek(0)
    output_stream.truncate(0)

    cli._summary(generation, None, False)

    rendered = output_stream.getvalue()
    assert "Résumé" in rendered
    assert "Person" in rendered
    assert "2 accesseurs" in rendered


def test_summary_is_silent_when_quiet(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    schema_path = write_schema(tmp_path / "person.json", SCHEMA)
    generation = run_generate(schema_path, tmp_path / "person.lsp")

    cli._summary(generation, None, True)

    assert output_stream.getvalue() == ""


def test_banner_and_error_render(output_stream: io.StringIO) -> None:
    cli._banner(True)
    assert output_stream.getvalue() == ""

    cli._banner(False)
    assert "jsonschema-to-autolisp" in output_stream.getvalue()

    output_stream.seek(0)
    output_stream.truncate(0)
    cli._error("boom")
    assert "erreur" in output_stream.getvalue()


def test_run_writes_output_file(output_stream: io.StringIO, tmp_path: Path) -> None:
    schema_path = write_schema(tmp_path / "person.json", SCHEMA)
    output = tmp_path / "person.lsp"

    assert cli.run(str(schema_path), output=str(output), quiet=True) == 0
    assert output.exists()


def test_run_reports_missing_file(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    assert cli.run(str(tmp_path / "missing.json"), quiet=True) == 1
    assert "erreur" in output_stream.getvalue()


def test_run_reports_invalid_json(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    schema_path = write_schema(tmp_path / "bad.json", "{")

    assert cli.run(str(schema_path), quiet=True) == 1
    assert "JSON invalide" in output_stream.getvalue()


def test_run_reports_invalid_schema(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    schema_path = write_schema(tmp_path / "bad.json", {"type": 42})

    assert cli.run(str(schema_path), quiet=True) == 1
    assert "JSON Schema invalide" in output_stream.getvalue()


def test_run_reports_invalid_prefix(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    schema_path = write_schema(tmp_path / "person.json", SCHEMA)

    assert cli.run(str(schema_path), prefix="bad prefix", quiet=True) == 1
    assert "préfixe invalide" in output_stream.getvalue()


def test_data_summary_reports_size(output_stream: io.StringIO) -> None:
    cli._data_summary(42, "person.json", "person.lsp", False)

    rendered = output_stream.getvalue()
    assert "person.json" in rendered
    assert "42 octets" in rendered


def test_convert_data_writes_file(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    source = write_schema(
        tmp_path / "person.json",
        {"name": "Alice", "active": True, "deletedAt": None},
    )
    output = tmp_path / "person.lsp"

    assert (
        cli.convert_data(
            str(source),
            output=str(output),
            source_date=True,
            generated_at=True,
            quiet=True,
        )
        == 0
    )
    text = output.read_text(encoding="utf-8")
    assert f";;; Source : {project_relative(source)}" in text
    assert '(name . "Alice")' in text
    assert "(active . true)" in text
    assert "(deletedAt . null)" in text
    assert ";;; Date du JSON :" in text
    assert ";;; Date de génération :" in text


def test_convert_data_reads_stdin_and_writes_stdout(
    monkeypatch: pytest.MonkeyPatch,
    output_stream: io.StringIO,
) -> None:
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO('{"name": "Alice"}'))
    stdout = io.StringIO()
    monkeypatch.setattr(cli.sys, "stdout", stdout)

    assert cli.convert_data("-", quiet=True) == 0
    assert ";;; Source : <stdin>" in stdout.getvalue()
    assert '(name . "Alice")' in stdout.getvalue()


def test_codegen_summary_reports_files(output_stream: io.StringIO) -> None:
    result = CodegenResult(
        schema_path=Path("person.schema.json"),
        accessor_path=Path("schema-out/person.schema.lsp"),
        data_outputs=(
            Path("data-out/data1.lsp"),
            Path("data-out/data2.lsp"),
        ),
        runtime_path=Path("runtime/codegen_runtime.lsp"),
        loader_path=Path("schema-out/codegen_loader.lsp"),
        manifest_path=Path("docs-out/codegen_manifest.md"),
        accessors=8,
        schema_output_dir=Path("schema-out"),
        data_output_dir=Path("data-out"),
        docs_output_dir=Path("docs-out"),
        prefix="",
        runtime_prefix="jsc_",
        encoding="windows-1252",
        command_line="jsc2lsp codegen project --schema-output schema-out "
        "--data-output data-out",
    )

    cli._codegen_summary(result, False)

    rendered = output_stream.getvalue()
    assert "person.schema.lsp" in rendered
    assert "data1.lsp" in rendered
    assert "codegen_runtime.lsp" in rendered
    assert "codegen_loader.lsp" in rendered
    assert "codegen_manifest.md" in rendered
    assert "8 accesseurs" in rendered
    assert "Sorties et options" in rendered
    assert "Sortie schéma" in rendered
    assert "Sortie données" in rendered
    assert "windows-1252" in rendered
    assert "Commande : jsc2lsp codegen" in rendered


def test_codegen_summary_reports_missing_runtime(
    output_stream: io.StringIO,
) -> None:
    result = CodegenResult(
        schema_path=Path("person.schema.json"),
        accessor_path=Path("schema-out/person.schema.lsp"),
        data_outputs=(Path("data-out/data1.lsp"),),
        runtime_path=None,
        loader_path=Path("schema-out/codegen_loader.lsp"),
        manifest_path=Path("docs-out/codegen_manifest.md"),
        accessors=2,
        schema_output_dir=Path("schema-out"),
        data_output_dir=Path("data-out"),
        docs_output_dir=Path("docs-out"),
        prefix="",
        runtime_prefix="jsc_",
        encoding="windows-1252",
        command_line="jsc2lsp codegen project --schema-output schema-out "
        "--data-output data-out",
    )

    cli._codegen_summary(result, False)

    rendered = output_stream.getvalue()
    assert "non généré" in rendered


def test_codegen_project_direct(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "schema.json").write_text(
        json.dumps(SCHEMA),
        encoding="utf-8",
    )
    (project / "data1.json").write_text(
        json.dumps({"name": "Alice", "age": 42}),
        encoding="utf-8",
    )
    output = tmp_path / "output"
    runtime = tmp_path / "runtime"

    assert (
        cli.codegen_project(
            str(project),
            schema_output=str(output),
            data_output=str(output),
            docs_output=str(tmp_path / "docs"),
            runtime_output=str(runtime),
            prefix="",
            runtime_prefix=cli.DEFAULT_RUNTIME_PREFIX,
            encoding="utf-8",
            include_schema=False,
            source_date=False,
            generated_at=False,
            quiet=True,
        )
        == 0
    )
    assert (output / "schema.lsp").is_file()
    assert (output / "data1.lsp").is_file()
    assert (tmp_path / "docs" / "codegen_manifest.md").is_file()
    assert (runtime / "codegen_runtime.lsp").is_file()


def test_workspace_summary_reports_projects(
    output_stream: io.StringIO,
    tmp_path: Path,
) -> None:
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
            json.dumps({field: "value"}),
            encoding="utf-8",
        )
    discovered = discover_workspace(workspace)
    result = generate_workspace(
        discovered,
        schema_output_dir=tmp_path / "schema",
        data_output_dir=tmp_path / "data",
        docs_output_dir=tmp_path / "docs",
        runtime_output=tmp_path / "runtime",
    )

    cli._workspace_summary(result, False)

    rendered = output_stream.getvalue()
    assert "Workspace" in rendered
    assert "clients" in rendered
    assert "invoices" in rendered
    assert "Sorties et options" in rendered
    assert "Manifeste racine" in rendered
