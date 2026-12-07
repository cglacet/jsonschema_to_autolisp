"""Tests du chargement de ``codegen.toml``."""

from __future__ import annotations

from pathlib import Path

import pytest

from jsonschema_to_autolisp.config import (
    CodegenConfig,
    load_codegen_config,
    resolve_config_path,
)


def write_config(path: Path, text: str) -> Path:
    """Écrit un fichier de configuration de test."""
    path.write_text(text, encoding="utf-8")
    return path


def test_load_codegen_config_reads_all_fields(tmp_path: Path) -> None:
    path = write_config(
        tmp_path / "codegen.toml",
        """
source = "project"
schema_output = "out/schema"
data_output = "out/data"
docs_output = "out/docs"
runtime_output = "out/runtime"
prefix = "schme_"
runtime_prefix = "rt_"
encoding = "utf-8"
data_prefix = "app:"
data_list_prefix = "liste_app:"
data_dict_prefix = "dico_app:"
data_id_field = "uuid"
global_data = false
include_command = false
include_schema = true
source_date = true
generated_at = true
quiet = true
""",
    )

    config = load_codegen_config(path)

    assert config == CodegenConfig(
        source="project",
        schema_output="out/schema",
        data_output="out/data",
        docs_output="out/docs",
        runtime_output="out/runtime",
        prefix="schme_",
        runtime_prefix="rt_",
        encoding="utf-8",
        data_prefix="app:",
        data_list_prefix="liste_app:",
        data_dict_prefix="dico_app:",
        data_id_field="uuid",
        global_data=False,
        include_command=False,
        include_schema=True,
        source_date=True,
        generated_at=True,
        quiet=True,
    )


def test_load_codegen_config_rejects_unknown_key(tmp_path: Path) -> None:
    path = write_config(tmp_path / "codegen.toml", "unknown = 1\n")

    with pytest.raises(ValueError, match="clé\\(s\\) inconnue\\(s\\) : unknown"):
        load_codegen_config(path)


def test_load_codegen_config_rejects_wrong_type(tmp_path: Path) -> None:
    path = write_config(tmp_path / "codegen.toml", "include_schema = 'yes'\n")

    with pytest.raises(ValueError, match="include_schema doit être un booléen"):
        load_codegen_config(path)


def test_load_codegen_config_rejects_empty_required_path(tmp_path: Path) -> None:
    path = write_config(tmp_path / "codegen.toml", 'source = "  "\n')

    with pytest.raises(ValueError, match="source ne peut pas être vide"):
        load_codegen_config(path)


def test_load_codegen_config_rejects_empty_id_field(tmp_path: Path) -> None:
    path = write_config(tmp_path / "codegen.toml", 'data_id_field = "  "\n')

    with pytest.raises(ValueError, match="data_id_field ne peut pas être vide"):
        load_codegen_config(path)


def test_load_codegen_config_reports_invalid_toml(tmp_path: Path) -> None:
    path = write_config(tmp_path / "codegen.toml", "source = [\n")

    with pytest.raises(ValueError, match="TOML invalide"):
        load_codegen_config(path)


def test_resolve_config_path_prefers_explicit_file(tmp_path: Path) -> None:
    path = write_config(tmp_path / "custom.toml", "")

    assert resolve_config_path(str(path)) == path


def test_resolve_config_path_rejects_missing_explicit_file(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="fichier de configuration introuvable"):
        resolve_config_path(str(tmp_path / "missing.toml"))


def test_resolve_config_path_uses_current_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_config(tmp_path / "codegen.toml", "")
    monkeypatch.chdir(tmp_path)

    assert resolve_config_path(None) == Path("codegen.toml")


def test_resolve_config_path_returns_none_without_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    assert resolve_config_path(None) is None


def test_example_configuration_is_complete() -> None:
    path = Path(__file__).resolve().parents[1] / "examples" / "codegen.toml"

    config = load_codegen_config(path)

    assert config == CodegenConfig(
        source="workspace",
        schema_output="autolisp/schema",
        data_output="autolisp/data",
        docs_output="autolisp/docs",
        runtime_output="autolisp/runtime",
        functions_output=".vscode/codegen_fonctions_autolisp.txt",
        prefix="schme_",
        dynamic_accessor_name="get",
        runtime_prefix="jsc_",
        opt_is_none="opt_is_none",
        opt_is_some="opt_is_some",
        opt_or="opt_or",
        opt_expect="opt_expect",
        encoding="windows-1252",
        data_prefix="donnee:",
        data_list_prefix="liste_donnees:",
        data_dict_prefix="dico_donnees:",
        data_id_field="id",
        global_data=True,
        missing_as_nil=False,
        null_as_nil=False,
        include_command=True,
        include_schema=False,
        source_date=False,
        generated_at=False,
        quiet=False,
    )
