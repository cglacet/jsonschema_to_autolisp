"""Tests de la ligne de commande."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from jsonschema_to_autolisp.__main__ import VERSION
from jsonschema_to_autolisp.paths import project_relative

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "person.schema.json"


def run_cli(
    *args: str,
    input: str | None = None,
    cwd: Path = ROOT,
    disable_functions: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Lance la CLI dans un processus séparé."""
    command = list(args)
    if (
        disable_functions
        and command
        and command[0] == "codegen"
        and "--functions-output" not in command
        and "--no-functions-output" not in command
    ):
        command.append("--no-functions-output")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    return subprocess.run(
        [sys.executable, "-m", "jsonschema_to_autolisp", *command],
        cwd=cwd,
        capture_output=True,
        text=True,
        input=input,
        timeout=30,
        check=False,
        env=env,
    )


def test_schema_command_customizes_opt_names() -> None:
    result = run_cli(
        "-",
        "--opt-or",
        "ou",
        "--opt-expect",
        "exiger",
        input='{"type": "object"}',
    )

    assert result.returncode == 0, result.stderr
    assert "(defun ou (valeur defaut)" in result.stdout
    assert "(defun exiger (valeur message)" in result.stdout
    assert "(defun opt_or" not in result.stdout


def test_stdout_default_names() -> None:
    result = run_cli(str(FIXTURE), "--no-runtime")
    assert result.returncode == 0, result.stderr
    assert "(defun person->name (donnee_person)" in result.stdout
    assert "(defun jsc_get" not in result.stdout


def test_runtime_prefix_option() -> None:
    result = run_cli(str(FIXTURE), "--runtime-prefix", "rt_")
    assert result.returncode == 0, result.stderr
    assert "(defun rt_get (objet cle / paire)" in result.stdout
    assert '(rt_get donnee_person "name")' in result.stdout


def test_writes_output_file(tmp_path: Path) -> None:
    output = tmp_path / "person.lsp"
    result = run_cli(str(FIXTURE), "-o", str(output))
    assert result.returncode == 0, result.stderr
    text = output.read_text(encoding="utf-8")
    assert f";;; Source : {project_relative(FIXTURE)}" in text
    assert "(defun person->name (donnee_person)" in text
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
    assert "(defun person->name (donnee_person)" in result.stdout


def test_version() -> None:
    result = run_cli("--version")
    assert result.returncode == 0, result.stderr
    assert f"jsc2lsp {VERSION}" in result.stdout


def test_help_lists_options() -> None:
    result = run_cli("--help")
    assert result.returncode == 0, result.stderr
    assert "data" in result.stdout
    for option in (
        "--runtime-prefix",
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
    assert result.stdout.index("(defun person->name") < result.stdout.index(
        "(defun jsc_get"
    )


def test_prefix_option() -> None:
    result = run_cli(str(FIXTURE), "--prefix", "schme_")
    assert result.returncode == 0, result.stderr
    assert ";;; Préfixe : schme_" in result.stdout
    assert "(defun schme_person->name (donnee_person)" in result.stdout
    assert "(defun jsc_get (objet cle / paire)" in result.stdout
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


def test_data_command_writes_stdout_by_default(tmp_path: Path) -> None:
    source = tmp_path / "person.json"
    source.write_text(
        json.dumps(
            {
                "name": "Alice",
                "active": True,
                "deletedAt": None,
                "location": {"city": "Paris"},
            }
        ),
        encoding="utf-8",
    )

    result = run_cli("data", str(source))

    assert result.returncode == 0, result.stderr
    assert f";;; Source : {project_relative(source)}" in result.stdout
    assert '(name . "Alice")' in result.stdout
    assert "(active . true)" in result.stdout
    assert "(deletedAt . null)" in result.stdout
    assert '(city . "Paris")' in result.stdout
    assert not source.with_suffix(".lsp").exists()


def test_data_command_writes_output_file(tmp_path: Path) -> None:
    source = tmp_path / "person.json"
    source.write_text(json.dumps({"name": "Alice"}), encoding="utf-8")
    output = tmp_path / "person.lsp"

    result = run_cli("data", str(source), "-o", str(output))

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    text = output.read_text(encoding="utf-8")
    assert f";;; Source : {project_relative(source)}" in text
    assert '(name . "Alice")' in text


def test_data_command_reads_stdin_and_writes_stdout() -> None:
    result = run_cli("data", "-", input='{"name": "Alice"}')

    assert result.returncode == 0, result.stderr
    assert ";;; Source : <stdin>" in result.stdout
    assert "(setq *donnee:stdin* '(" in result.stdout
    assert '(name . "Alice")' in result.stdout


def test_data_command_uses_string_keys_when_needed(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text(
        json.dumps({"first name": "Alice", "safe": 1}),
        encoding="utf-8",
    )

    result = run_cli("data", str(source))

    assert result.returncode == 0, result.stderr
    assert '("first name" . "Alice")' in result.stdout
    assert '("safe" . 1)' in result.stdout


def test_data_command_reports_invalid_json(tmp_path: Path) -> None:
    source = tmp_path / "bad.json"
    source.write_text("{", encoding="utf-8")

    result = run_cli("data", str(source))

    assert result.returncode == 1
    assert "JSON invalide" in result.stderr


def test_data_command_honours_encoding(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text(json.dumps({"city": "Besançon"}), encoding="utf-8")
    output = tmp_path / "data.lsp"

    result = run_cli("data", str(source), "-o", str(output), "--encoding", "cp1252")

    assert result.returncode == 0, result.stderr
    assert "Besançon" in output.read_text(encoding="cp1252")


def test_data_command_reports_unknown_encoding(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text("{}", encoding="utf-8")

    output = tmp_path / "data.lsp"
    result = run_cli(
        "data",
        str(source),
        "-o",
        str(output),
        "--encoding",
        "not-an-encoding",
    )

    assert result.returncode == 1
    assert "encodage inconnu" in result.stderr


def test_data_command_keeps_the_first_duplicate_key(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text('{"name": "Alice", "name": "Bob"}', encoding="utf-8")

    result = run_cli("data", str(source))

    assert result.returncode == 0, result.stderr
    assert '(name . "Alice")' in result.stdout
    assert "Bob" not in result.stdout


def test_data_command_adds_optional_dates(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text('{"name": "Alice"}', encoding="utf-8")

    result = run_cli("data", str(source), "--source-date", "--generated-at")

    assert result.returncode == 0, result.stderr
    assert ";;; Date du JSON : " in result.stdout
    assert ";;; Date de génération : " in result.stdout


def test_data_command_accepts_utf8_bom(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_bytes('{"name": "Alice"}'.encode("utf-8-sig"))

    result = run_cli("data", str(source))

    assert result.returncode == 0, result.stderr
    assert '(name . "Alice")' in result.stdout


def test_data_command_accepts_explicit_stdout(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text('{"name": "Alice"}', encoding="utf-8")

    result = run_cli("data", str(source), "-o", "-")

    assert result.returncode == 0, result.stderr
    assert '(name . "Alice")' in result.stdout


def test_data_command_reports_unencodable_output(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text('{"city": "Besançon"}', encoding="utf-8")
    output = tmp_path / "data.lsp"

    result = run_cli("data", str(source), "-o", str(output), "--encoding", "ascii")

    assert result.returncode == 1
    assert "encodage impossible avec 'ascii'" in result.stderr
    assert not output.exists()


def test_data_command_reports_missing_source(tmp_path: Path) -> None:
    result = run_cli("data", str(tmp_path / "missing.json"))

    assert result.returncode == 1
    assert "Traceback" not in result.stderr


def test_data_command_reports_unsupported_control_characters(
    tmp_path: Path,
) -> None:
    source = tmp_path / "data.json"
    source.write_text('{"text": "a\\u0001b"}', encoding="utf-8")

    result = run_cli("data", str(source))

    assert result.returncode == 1
    assert "caractère de contrôle" in result.stderr


def test_data_command_reports_non_utf8_input(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_bytes(b'{"city": "Besan\xe7on"}')

    result = run_cli("data", str(source))

    assert result.returncode == 1
    assert "UTF-8" in result.stderr


CODEGEN_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Person",
    "type": "object",
    "required": ["name", "age", "active"],
    "properties": {
        "name": {"type": "string"},
        "age": {"type": "integer"},
        "active": {"type": "boolean"},
    },
}


def write_codegen_project(directory: Path, data: object | None = None) -> Path:
    """Crée un mini-projet de test pour la commande codegen."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "person.schema.json").write_text(
        json.dumps(CODEGEN_SCHEMA),
        encoding="utf-8",
    )
    (directory / "data1.json").write_text(
        json.dumps(data or {"name": "Alice", "age": 42, "active": True}),
        encoding="utf-8",
    )
    (directory / "data2.json").write_text(
        json.dumps({"name": "Bob", "age": 31, "active": False}),
        encoding="utf-8",
    )
    return directory


def test_codegen_command_generates_project(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    schema_output = tmp_path / "schema-output"
    data_output = tmp_path / "data-output"
    docs_output = tmp_path / "docs-output"
    runtime = tmp_path / "runtime"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--runtime-output",
        str(runtime),
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    assert (schema_output / "person.schema.lsp").is_file()
    assert (schema_output / "codegen_loader.lsp").is_file()
    assert (docs_output / "index.md").is_file()
    assert not (schema_output / "index.md").exists()
    assert (data_output / "data1.lsp").is_file()
    assert (data_output / "data2.lsp").is_file()
    accessor_text = (schema_output / "person.schema.lsp").read_text(
        encoding="windows-1252"
    )
    runtime_text = (runtime / "codegen_runtime.lsp").read_text(encoding="windows-1252")
    data_text = (data_output / "data1.lsp").read_text(encoding="windows-1252")
    schema_path = project / "person.schema.json"
    data_path = project / "data1.json"
    assert f";;; Source : {project_relative(schema_path)}" in accessor_text
    assert f";;; Source : {project_relative(schema_path)}" in runtime_text
    assert f";;; Source : {project_relative(data_path)}" in data_text
    for text in (accessor_text, runtime_text, data_text):
        assert ";;; Commande : jsc2lsp codegen " in text
        assert "--schema-output" in text
        assert "--data-output" in text
        assert "--runtime-output" in text
    assert "(defun jsc_get" not in accessor_text
    assert "(defun jsc_get" in runtime_text
    assert '(name . "Alice")' in data_text


def test_codegen_command_customizes_opt_names(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    schema_output = tmp_path / "schema-output"
    data_output = tmp_path / "data-output"
    docs_output = tmp_path / "docs-output"
    runtime = tmp_path / "runtime"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--runtime-output",
        str(runtime),
        "--opt-is-none",
        "absent",
        "--opt-is-some",
        "present",
        "--opt-or",
        "ou",
        "--opt-expect",
        "exiger",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    text = (runtime / "codegen_runtime.lsp").read_text(encoding="windows-1252")
    assert "(defun absent (valeur)" in text
    assert "(defun present (valeur)" in text
    assert "(defun ou (valeur defaut)" in text
    assert "(defun exiger (valeur message)" in text
    assert "(defun opt_is_none" not in text
    assert "--opt-or ou" in text


def test_codegen_command_reads_opt_names_from_toml(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        opt_is_none="absent",
        opt_is_some="present",
        opt_or="ou",
        opt_expect="exiger",
    )

    result = run_cli("codegen", "--quiet", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    text = (tmp_path / "out" / "runtime" / "codegen_runtime.lsp").read_text(
        encoding="windows-1252"
    )
    assert "(defun absent (valeur)" in text
    assert "(defun ou (valeur defaut)" in text
    assert "(defun exiger (valeur message)" in text


def test_codegen_command_replaces_sentinels_by_nil(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    schema_output = tmp_path / "schema"
    data_output = tmp_path / "data"
    docs_output = tmp_path / "docs"
    runtime = tmp_path / "runtime"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--runtime-output",
        str(runtime),
        "--missing-as-nil",
        "--null-as-nil",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    accessor = (schema_output / "person.schema.lsp").read_text(encoding="windows-1252")
    runtime_text = (runtime / "codegen_runtime.lsp").read_text(encoding="windows-1252")
    assert "jsc_nil_missing" in accessor
    assert "jsc_nil_null" in accessor
    assert "(or (eq valeur 'missing) (eq valeur 'null) (null valeur))" in runtime_text
    assert "@Returns <String, nil>" in accessor


def test_schema_command_replaces_sentinels_by_nil() -> None:
    result = run_cli(
        "-",
        "--missing-as-nil",
        "--null-as-nil",
        input=json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {"name": {"type": "string"}},
            }
        ),
    )

    assert result.returncode == 0, result.stderr
    assert "jsc_nil_missing" in result.stdout
    assert "jsc_nil_null" in result.stdout
    assert "@Returns <String, nil>" in result.stdout


def test_codegen_command_reads_sentinel_options_from_toml(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        missing_as_nil=True,
        null_as_nil=True,
    )

    result = run_cli(
        "codegen",
        "--quiet",
        cwd=tmp_path,
        disable_functions=False,
    )

    assert result.returncode == 0, result.stderr
    accessor = (tmp_path / "out" / "schema" / "person.schema.lsp").read_text(
        encoding="windows-1252"
    )
    assert "jsc_nil_missing" in accessor
    assert "jsc_nil_null" in accessor
    assert "@Returns <String, nil>" in accessor


def test_codegen_command_customizes_dynamic_accessor(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    output = tmp_path / "out"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output / "schema"),
        "--data-output",
        str(output / "data"),
        "--docs-output",
        str(output / "docs"),
        "--runtime-output",
        str(output / "runtime"),
        "--dynamic-accessor-name",
        "champ",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    accessor = (output / "schema" / "person.schema.lsp").read_text(
        encoding="windows-1252"
    )
    assert "(defun person->champ (cle donnee_person)" in accessor
    assert "(defun person->get (cle donnee_person)" not in accessor
    assert "--dynamic-accessor-name champ" in accessor


def test_schema_command_customizes_dynamic_accessor() -> None:
    result = run_cli(
        "-",
        "--dynamic-accessor-name",
        "champ",
        input=json.dumps(
            {
                "title": "Person",
                "type": "object",
                "properties": {"name": {"type": "string"}},
            }
        ),
    )

    assert result.returncode == 0, result.stderr
    assert "(defun person->champ (cle donnee_person)" in result.stdout
    assert "(defun person->get (cle donnee_person)" not in result.stdout


def test_codegen_command_reads_dynamic_accessor_from_toml(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        dynamic_accessor_name="champ",
    )

    result = run_cli(
        "codegen",
        "--quiet",
        cwd=tmp_path,
        disable_functions=False,
    )

    assert result.returncode == 0, result.stderr
    accessor = (tmp_path / "out" / "schema" / "person.schema.lsp").read_text(
        encoding="windows-1252"
    )
    assert "(defun person->champ (cle donnee_person)" in accessor


def test_codegen_command_writes_default_function_list(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    schema_output = tmp_path / "schema"
    data_output = tmp_path / "data"
    docs_output = tmp_path / "docs"
    runtime = tmp_path / "runtime"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--runtime-output",
        str(runtime),
        "--quiet",
        cwd=tmp_path,
        disable_functions=False,
    )

    assert result.returncode == 0, result.stderr
    functions = tmp_path / ".vscode" / "codegen_fonctions_autolisp.txt"
    names = functions.read_text(encoding="utf-8").splitlines()
    assert names == sorted(names)
    assert "person->name" in names
    assert "jsc_get" in names
    assert "opt_or" in names
    assert "codegen_load" in names
    assert "codegen_load_dir" not in names


def test_codegen_command_custom_function_list_path(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    output = tmp_path / "out"
    functions = tmp_path / "symbols.txt"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output / "schema"),
        "--data-output",
        str(output / "data"),
        "--docs-output",
        str(output / "docs"),
        "--runtime-output",
        str(output / "runtime"),
        "--functions-output",
        str(functions),
        "--quiet",
        cwd=tmp_path,
        disable_functions=False,
    )

    assert result.returncode == 0, result.stderr
    assert functions.is_file()
    assert "person->name" in functions.read_text(encoding="utf-8").splitlines()


def test_codegen_command_can_disable_function_list(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    output = tmp_path / "out"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output / "schema"),
        "--data-output",
        str(output / "data"),
        "--docs-output",
        str(output / "docs"),
        "--runtime-output",
        str(output / "runtime"),
        "--no-functions-output",
        "--quiet",
        cwd=tmp_path,
        disable_functions=False,
    )

    assert result.returncode == 0, result.stderr
    assert not (tmp_path / ".vscode" / "codegen_fonctions_autolisp.txt").exists()


def test_codegen_command_reads_functions_output_from_toml(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        functions_output="symbols.txt",
    )

    result = run_cli(
        "codegen",
        "--quiet",
        cwd=tmp_path,
        disable_functions=False,
    )

    assert result.returncode == 0, result.stderr
    names = (tmp_path / "symbols.txt").read_text(encoding="utf-8").splitlines()
    assert "person->name" in names
    assert "jsc_get" in names


def test_codegen_command_without_runtime(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    output = tmp_path / "output"
    docs_output = tmp_path / "docs"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output),
        "--data-output",
        str(output),
        "--docs-output",
        str(docs_output),
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    accessor_text = (output / "person.schema.lsp").read_text(encoding="windows-1252")
    assert "(defun jsc_get" not in accessor_text
    assert not (output / "codegen_runtime.lsp").exists()


def test_codegen_command_reports_invalid_data(tmp_path: Path) -> None:
    project = write_codegen_project(
        tmp_path / "project",
        {"name": "Alice", "age": "old", "active": True},
    )
    schema_output = tmp_path / "schema-output"
    data_output = tmp_path / "data-output"
    docs_output = tmp_path / "docs-output"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--quiet",
    )

    assert result.returncode == 1
    assert "données invalides" in result.stderr
    assert "data1.json" in result.stderr
    assert not schema_output.exists()
    assert not data_output.exists()
    assert not docs_output.exists()


def test_codegen_command_help_lists_options() -> None:
    result = run_cli("codegen", "--help")

    assert result.returncode == 0, result.stderr
    for option in (
        "--schema-output",
        "--data-output",
        "--docs-output",
        "--runtime-output",
        "--config",
        "--no-runtime-output",
        "--global-data",
        "--no-command",
        "--runtime-prefix",
        "--opt-is-none",
        "--opt-is-some",
        "--opt-or",
        "--opt-expect",
        "--functions-output",
        "--no-functions-output",
        "--missing-as-nil",
        "--null-as-nil",
        "--dynamic-accessor-name",
        "--encoding",
        "--data-prefix",
        "--data-list-prefix",
        "--data-dict-prefix",
        "--data-id-field",
        "--no-global-data",
        "--include-schema",
        "--source-date",
        "--generated-at",
        "--quiet",
    ):
        assert option in result.stdout


def write_codegen_config(directory: Path, **values: object) -> Path:
    """Écrit un ``codegen.toml`` minimal pour les tests CLI."""
    lines = []
    for key, value in values.items():
        if isinstance(value, bool):
            rendered = "true" if value else "false"
        else:
            rendered = json.dumps(value)
        lines.append(f"{key} = {rendered}")
    path = directory / "codegen.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_codegen_uses_codegen_toml_from_current_directory(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        prefix="cfg_",
        data_prefix="app:",
        global_data=False,
    )

    result = run_cli("codegen", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    accessor_text = (tmp_path / "out/schema/person.schema.lsp").read_text(
        encoding="windows-1252"
    )
    data_text = (tmp_path / "out/data/data1.lsp").read_text(encoding="windows-1252")
    assert "(defun cfg_person->name" in accessor_text
    assert ";;; Variable : app:data1" in data_text
    assert "@Global" not in data_text
    assert (tmp_path / "out/runtime/codegen_runtime.lsp").is_file()


def test_codegen_cli_overrides_codegen_toml(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        prefix="cfg_",
        data_prefix="app:",
        global_data=False,
    )

    result = run_cli(
        "codegen",
        "--prefix",
        "cli_",
        "--data-prefix",
        "cli:",
        "--global-data",
        "--no-runtime-output",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    accessor_text = (tmp_path / "out/schema/person.schema.lsp").read_text(
        encoding="windows-1252"
    )
    data_text = (tmp_path / "out/data/data1.lsp").read_text(encoding="windows-1252")
    assert "(defun cli_person->name" in accessor_text
    assert ";;; Variable : *cli:data1*" in data_text
    assert not (tmp_path / "out/runtime/codegen_runtime.lsp").exists()


def test_codegen_loads_an_explicit_config_path(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    config = write_codegen_config(
        config_dir,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
    )

    result = run_cli("codegen", "--config", str(config), cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out/schema/person.schema.lsp").is_file()


def test_codegen_cli_source_overrides_config(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="missing-project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
    )

    result = run_cli("codegen", "project", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out/schema/person.schema.lsp").is_file()


def test_codegen_reports_a_missing_config_file(tmp_path: Path) -> None:
    result = run_cli(
        "codegen",
        "--config",
        str(tmp_path / "missing.toml"),
        cwd=tmp_path,
    )

    assert result.returncode == 1
    assert "fichier de configuration introuvable" in result.stderr


def test_codegen_reports_unknown_config_key(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        typo=True,
    )

    result = run_cli("codegen", cwd=tmp_path)

    assert result.returncode == 1
    assert "clé(s) inconnue(s) : typo" in result.stderr


def test_codegen_config_can_leave_outputs_to_the_cli(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(tmp_path, source="project")

    result = run_cli(
        "codegen",
        "--schema-output",
        "out/schema",
        "--data-output",
        "out/data",
        "--docs-output",
        "out/docs",
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "out/data/data1.lsp").is_file()


def test_codegen_reports_missing_required_option(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(tmp_path, source="project")

    result = run_cli("codegen", cwd=tmp_path)

    assert result.returncode == 1
    assert "option requise manquante : --schema-output" in result.stderr


def test_data_command_keeps_utf8_as_default(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text(json.dumps({"city": "Besançon"}), encoding="utf-8")
    output = tmp_path / "data.lsp"

    result = run_cli("data", str(source), "-o", str(output))

    assert result.returncode == 0, result.stderr
    assert "Besançon" in output.read_text(encoding="utf-8")


def test_codegen_command_uses_windows_1252_by_default(tmp_path: Path) -> None:
    project = write_codegen_project(
        tmp_path / "project",
        {"name": "Café €", "age": 42, "active": True},
    )
    output = tmp_path / "output"
    docs_output = tmp_path / "docs"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output),
        "--data-output",
        str(output),
        "--docs-output",
        str(docs_output),
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    assert '(name . "Café €")' in (output / "data1.lsp").read_text(
        encoding="windows-1252"
    )


def test_codegen_command_supports_explicit_utf8(tmp_path: Path) -> None:
    project = write_codegen_project(
        tmp_path / "project",
        {"name": "Café €", "age": 42, "active": True},
    )
    output = tmp_path / "output"
    docs_output = tmp_path / "docs"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output),
        "--data-output",
        str(output),
        "--docs-output",
        str(docs_output),
        "--encoding",
        "utf-8",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    assert '(name . "Café €")' in (output / "data1.lsp").read_text(encoding="utf-8")


def test_data_command_writes_a_global_variable(tmp_path: Path) -> None:
    source = tmp_path / "person.json"
    source.write_text(json.dumps({"name": "Alice"}), encoding="utf-8")
    output = tmp_path / "person.lsp"

    result = run_cli("data", str(source), "-o", str(output))

    assert result.returncode == 0, result.stderr
    text = output.read_text(encoding="utf-8")
    assert ";;; Variable : *donnee:person*" in text
    assert "\n  @Global\n" in text
    assert "(defun *donnee:person* () nil)" in text
    assert "(setq *donnee:person* '(" in text


def test_data_command_supports_custom_non_global_variable(tmp_path: Path) -> None:
    source = tmp_path / "person.json"
    source.write_text(json.dumps({"name": "Alice"}), encoding="utf-8")
    output = tmp_path / "person.lsp"

    result = run_cli(
        "data",
        str(source),
        "-o",
        str(output),
        "--data-prefix",
        "app_",
        "--no-global-data",
    )

    assert result.returncode == 0, result.stderr
    text = output.read_text(encoding="utf-8")
    assert ";;; Variable : app_person" in text
    assert "@Global" not in text
    assert "(setq app_person '(" in text


def test_codegen_command_supports_data_variable_options(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    output = tmp_path / "output"
    docs_output = tmp_path / "docs"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output),
        "--data-output",
        str(output),
        "--docs-output",
        str(docs_output),
        "--data-prefix",
        "app_",
        "--no-global-data",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    text = (output / "data1.lsp").read_text(encoding="windows-1252")
    assert ";;; Variable : app_data1" in text
    assert "@Global" not in text
    assert "(setq app_data1 '(" in text
    assert "--no-global-data" in text


def test_codegen_command_customizes_data_structures(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "schema.json").write_text(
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
    (project / "data1.json").write_text(
        json.dumps({"uuid": "a", "name": "Alice"}),
        encoding="utf-8",
    )
    output = tmp_path / "output"
    docs_output = tmp_path / "docs"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(output),
        "--data-output",
        str(output),
        "--docs-output",
        str(docs_output),
        "--data-list-prefix",
        "liste:",
        "--data-dict-prefix",
        "dico:",
        "--data-id-field",
        "uuid",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    text = (output / "index.lsp").read_text(encoding="windows-1252")
    assert "(setq *liste:person* '(*donnee:data1*))" in text
    assert '(setq *dico:person* \'(("a" . *donnee:data1*)))' in text


def test_codegen_command_can_omit_the_command(tmp_path: Path) -> None:
    project = write_codegen_project(tmp_path / "project")
    schema_output = tmp_path / "schema"
    data_output = tmp_path / "data"
    docs_output = tmp_path / "docs"
    runtime = tmp_path / "runtime"

    result = run_cli(
        "codegen",
        str(project),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--runtime-output",
        str(runtime),
        "--no-command",
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    for path in (
        schema_output / "person.schema.lsp",
        data_output / "data1.lsp",
        runtime / "codegen_runtime.lsp",
        schema_output / "codegen_loader.lsp",
    ):
        assert ";;; Commande :" not in path.read_text(encoding="windows-1252")


def test_codegen_config_can_omit_the_command(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        include_command=False,
    )

    result = run_cli("codegen", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert ";;; Commande :" not in (
        tmp_path / "out" / "schema" / "person.schema.lsp"
    ).read_text(encoding="windows-1252")


def test_codegen_cli_command_overrides_config(tmp_path: Path) -> None:
    write_codegen_project(tmp_path / "project")
    write_codegen_config(
        tmp_path,
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        include_command=False,
    )

    result = run_cli("codegen", "--command", cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert ";;; Commande :" in (
        tmp_path / "out" / "schema" / "person.schema.lsp"
    ).read_text(encoding="windows-1252")


def write_cli_workspace(root: Path) -> Path:
    """Crée un workspace CLI avec deux projets sans collisions."""
    for directory, title, field, data_name in (
        ("clients", "Client", "name", "client1.json"),
        ("invoices", "Invoice", "amount", "invoice1.json"),
    ):
        project = root / directory
        project.mkdir(parents=True)
        (project / f"{directory}.schema.json").write_text(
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
            json.dumps({field: f"value-{field}"}),
            encoding="utf-8",
        )
    return root


def test_codegen_command_generates_a_workspace(tmp_path: Path) -> None:
    workspace = write_cli_workspace(tmp_path / "workspace")
    schema_output = tmp_path / "out" / "schema"
    data_output = tmp_path / "out" / "data"
    docs_output = tmp_path / "out" / "docs"
    runtime = tmp_path / "out" / "runtime"

    result = run_cli(
        "codegen",
        str(workspace),
        "--schema-output",
        str(schema_output),
        "--data-output",
        str(data_output),
        "--docs-output",
        str(docs_output),
        "--runtime-output",
        str(runtime),
        "--quiet",
    )

    assert result.returncode == 0, result.stderr
    assert (schema_output / "clients.schema.lsp").is_file()
    assert (schema_output / "invoices.schema.lsp").is_file()
    assert (schema_output / "codegen_loader.lsp").is_file()
    assert not (schema_output / "clients").exists()
    assert not (schema_output / "invoices").exists()
    assert (data_output / "clients" / "client1.lsp").is_file()
    assert (data_output / "invoices" / "invoice1.lsp").is_file()
    assert (runtime / "codegen_runtime.lsp").is_file()
    assert (docs_output / "index.md").is_file()
    assert (docs_output / "clients.md").is_file()
    assert (docs_output / "invoices.md").is_file()
    assert not (docs_output / "clients").exists()
    assert not (schema_output / "index.md").exists()
