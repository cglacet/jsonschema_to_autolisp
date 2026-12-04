"""Tests de la ligne de commande."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from jsonschema_to_autolisp.__main__ import VERSION

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "person.schema.json"


def run_cli(
    *args: str,
    input: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Lance la CLI dans un processus séparé."""
    return subprocess.run(
        [sys.executable, "-m", "jsonschema_to_autolisp", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        input=input,
        timeout=30,
        check=False,
    )


def test_stdout_and_hyphen_separator() -> None:
    result = run_cli(str(FIXTURE), "--separator=-", "--no-runtime")
    assert result.returncode == 0, result.stderr
    assert "(defun person-name (x)" in result.stdout
    assert "(defun jsc_get" not in result.stdout


def test_arrow_separator() -> None:
    result = run_cli(str(FIXTURE), "--separator=->", "--no-runtime")
    assert result.returncode == 0, result.stderr
    assert "(defun person->name (x)" in result.stdout
    assert '(jsc_get x "name")' in result.stdout


def test_writes_output_file(tmp_path: Path) -> None:
    output = tmp_path / "person.lsp"
    result = run_cli(str(FIXTURE), "--separator", "_", "-o", str(output))
    assert result.returncode == 0, result.stderr
    text = output.read_text(encoding="utf-8")
    assert "(defun person_name (x)" in text
    assert "(defun jsc_get" in text


def test_invalid_schema_reports_error(tmp_path: Path) -> None:
    schema_path = tmp_path / "bad.json"
    schema_path.write_text(json.dumps({"type": 42}), encoding="utf-8")
    result = run_cli(str(schema_path))
    assert result.returncode == 1
    assert "JSON Schema invalide" in result.stderr


def test_stdin_input() -> None:
    result = run_cli(
        "-",
        "--no-runtime",
        input=FIXTURE.read_text(encoding="utf-8"),
    )
    assert result.returncode == 0, result.stderr
    assert ";;; Source : <stdin>" in result.stdout
    assert "(defun person:name (x)" in result.stdout


def test_version() -> None:
    result = run_cli("--version")
    assert result.returncode == 0, result.stderr
    assert f"jsc2lsp {VERSION}" in result.stdout


def test_help_lists_options() -> None:
    result = run_cli("--help")
    assert result.returncode == 0, result.stderr
    for option in (
        "--separator",
        "--no-runtime",
        "--include-schema",
        "--source-date",
        "--generated-at",
        "--runtime-at-end",
        "--quiet",
    ):
        assert option in result.stdout


def test_runtime_at_end_option() -> None:
    result = run_cli(str(FIXTURE), "--runtime-at-end")
    assert result.returncode == 0, result.stderr
    assert result.stdout.index("(defun person:name") < result.stdout.index(
        "(defun jsc_get"
    )


def test_prefix_option() -> None:
    result = run_cli(str(FIXTURE), "--prefix", "schme_")
    assert result.returncode == 0, result.stderr
    assert ";;; Préfixe : schme_" in result.stdout
    assert "(defun schme_person:name (x)" in result.stdout
    assert "(defun jsc_get (obj key / pair)" in result.stdout
    assert "schme_jsc_get" not in result.stdout


def test_metadata_options() -> None:
    result = run_cli(
        str(FIXTURE),
        "--no-runtime",
        "--include-schema",
        "--source-date",
        "--generated-at",
    )
    assert result.returncode == 0, result.stderr
    assert ";;; --- Schéma JSON ---" in result.stdout
    assert ";;; Date du schéma : " in result.stdout
    assert ";;; Date de génération : " in result.stdout


def test_output_write_error_is_reported(tmp_path: Path) -> None:
    output = tmp_path / "missing" / "person.lsp"
    result = run_cli(str(FIXTURE), "-o", str(output))
    assert result.returncode == 1
    assert "erreur :" in result.stderr
    assert "Traceback" not in result.stderr
