"""Tests des chemins affichés dans les fichiers générés."""

from __future__ import annotations

from pathlib import Path

from jsonschema_to_autolisp.paths import project_relative, repository_file_url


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


def write_git_config(root: Path, remote: str) -> None:
    """Crée un faux dépôt Git avec un remote ``origin``."""
    git_dir = root / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text(
        f'[remote "origin"]\n    url = {remote}\n',
        encoding="utf-8",
    )


def test_repository_file_url_builds_github_link(tmp_path: Path) -> None:
    write_git_config(tmp_path, "git@github.com:owner/repo.git")
    source = tmp_path / "Data" / "page de garde.json"
    source.parent.mkdir()
    source.write_text("{}", encoding="utf-8")

    assert repository_file_url(source) == (
        "https://github.com/owner/repo/blob/HEAD/Data/page%20de%20garde.json"
    )


def test_repository_file_url_builds_gitlab_link(tmp_path: Path) -> None:
    write_git_config(tmp_path, "https://gitlab.com/group/repo.git")
    source = tmp_path / "data.json"
    source.write_text("{}", encoding="utf-8")

    assert repository_file_url(source) == (
        "https://gitlab.com/group/repo/-/blob/HEAD/data.json"
    )


def test_repository_file_url_returns_none_without_git(tmp_path: Path) -> None:
    source = tmp_path / "data.json"
    source.write_text("{}", encoding="utf-8")

    assert repository_file_url(source) is None


def test_repository_file_url_converts_ssh_url(tmp_path: Path) -> None:
    write_git_config(tmp_path, "ssh://git@github.com/owner/repo.git")
    source = tmp_path / "data.json"
    source.write_text("{}", encoding="utf-8")

    assert repository_file_url(source) == (
        "https://github.com/owner/repo/blob/HEAD/data.json"
    )


def test_repository_file_url_returns_none_without_origin(tmp_path: Path) -> None:
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text("[core]\n    repositoryformatversion = 0\n")
    source = tmp_path / "data.json"
    source.write_text("{}", encoding="utf-8")

    assert repository_file_url(source) is None


def test_repository_file_url_supports_a_gitdir_file(tmp_path: Path) -> None:
    git_dir = tmp_path / "git-data"
    git_dir.mkdir()
    (git_dir / "config").write_text(
        '[remote "origin"]\n    url = git@github.com:owner/repo.git\n',
        encoding="utf-8",
    )
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (worktree / ".git").write_text("gitdir: ../git-data\n", encoding="utf-8")
    source = worktree / "data.json"
    source.write_text("{}", encoding="utf-8")

    assert repository_file_url(source) == (
        "https://github.com/owner/repo/blob/HEAD/data.json"
    )
