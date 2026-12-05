"""Tests de la version et du hash du dépôt."""

from __future__ import annotations

from pathlib import Path

from jsonschema_to_autolisp.version import (
    _git_directory,
    _read_ref,
    repository_hash,
)

HASH_LENGTH = 40


def test_git_directory_from_directory(tmp_path: Path) -> None:
    git_dir = tmp_path / ".git"
    git_dir.mkdir()

    assert _git_directory(tmp_path) == git_dir


def test_git_directory_from_file(tmp_path: Path) -> None:
    actual = tmp_path / "actual-git"
    actual.mkdir()
    (tmp_path / ".git").write_text("gitdir: actual-git\n", encoding="utf-8")

    assert _git_directory(tmp_path) == actual


def test_git_directory_is_missing(tmp_path: Path) -> None:
    assert _git_directory(tmp_path) is None


def test_read_ref_direct(tmp_path: Path) -> None:
    ref = tmp_path / "refs" / "heads" / "main"
    ref.parent.mkdir(parents=True)
    ref.write_text("a" * 40, encoding="utf-8")

    assert _read_ref(tmp_path, "refs/heads/main") == "a" * 40


def test_read_ref_packed(tmp_path: Path) -> None:
    (tmp_path / "packed-refs").write_text(
        "# pack-refs with: peeled fully-peeled sorted\n"
        + "b" * 40
        + " refs/heads/main\n",
        encoding="utf-8",
    )

    assert _read_ref(tmp_path, "refs/heads/main") == "b" * 40


def test_read_ref_is_missing(tmp_path: Path) -> None:
    assert _read_ref(tmp_path, "refs/heads/main") is None


def test_repository_hash_has_a_valid_shape() -> None:
    value = repository_hash()

    assert value is None or (
        len(value) == HASH_LENGTH and set(value) <= set("0123456789abcdef")
    )
