"""Tests des chemins affichés dans les fichiers générés."""

from __future__ import annotations

from pathlib import Path

from jsonschema_to_autolisp.paths import project_relative


def test_project_relative_uses_current_directory(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "SCHMEPLUS" / "Data" / "page_de_garde.json"
    source.parent.mkdir(parents=True)
    source.write_text("{}", encoding="utf-8")

    assert (
        Path(project_relative(source))
        == Path("SCHMEPLUS") / "Data" / "page_de_garde.json"
    )
