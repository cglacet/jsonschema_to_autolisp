"""Tests directs des fonctions de la CLI."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from rich.console import Console

from jsonschema_to_autolisp import __main__ as cli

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

    assert generation.source_name == "person.json"
    assert generation.text == text
    assert "(defun person->name (x)" in text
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
    assert "(defun person->name (x)" in stdout.getvalue()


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
