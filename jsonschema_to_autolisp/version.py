"""Version installée du paquet et provenance du dépôt."""

from __future__ import annotations

import re
from functools import cache
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    __version__ = version("jsonschema-to-autolisp")
except PackageNotFoundError:  # pragma: no cover - source tree non installé
    __version__ = "0.1.0"

_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def _git_directory(root: Path) -> Path | None:
    """Retourne le répertoire Git d'un checkout, s'il est lisible."""
    dot_git = root / ".git"
    try:
        if dot_git.is_dir():
            return dot_git
        if dot_git.is_file():
            content = dot_git.read_text(encoding="utf-8").strip()
            if content.startswith("gitdir: "):
                return (root / content.removeprefix("gitdir: ")).resolve()
    except OSError:
        return None
    return None


def _read_ref(git_dir: Path, ref: str) -> str | None:
    """Lit une référence Git directe ou empaquetée."""
    try:
        ref_file = git_dir / ref
        if ref_file.is_file():
            return ref_file.read_text(encoding="utf-8").strip()
        packed = git_dir / "packed-refs"
        if not packed.is_file():
            return None
        for line in packed.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith(("#", "^")):
                continue
            value, _, name = line.partition(" ")
            if name == ref:
                return value
    except OSError:
        return None
    return None


@cache
def repository_hash() -> str | None:
    """Retourne le hash Git du dépôt source, s'il est disponible.

    Le hash est utile dans les fichiers générés pour identifier la version
    exacte de ``jsc2lsp``. Il reste absent lorsque le paquet est installé
    depuis une roue ou exécuté dans Pyodide.

    Returns:
        Le hash complet du commit, ou ``None`` si Git ou le dépôt est
        indisponible.

    Example:
        ```python
        >>> value = repository_hash()
        >>> value is None or len(value) == 40
        True
        ```
    """
    root = Path(__file__).resolve().parent.parent
    git_dir = _git_directory(root)
    if git_dir is None:
        return None
    try:
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if head.startswith("ref: "):
        value = _read_ref(git_dir, head.removeprefix("ref: "))
    else:
        value = head
    return value if value is not None and _COMMIT.fullmatch(value) else None
