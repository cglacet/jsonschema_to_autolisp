"""Calcul des chemins affichés dans les fichiers générés."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote, urlsplit


def project_relative(path: str | Path) -> str:
    """Retourne un chemin relatif au répertoire courant du projet.

    Args:
        path: Chemin source ou destination.

    Returns:
        Le chemin relatif à ``Path.cwd()``, ou le chemin absolu si les deux
        chemins sont sur des volumes différents.

    Example:
        ```python
        >>> project_relative("data.json").endswith("data.json")
        True
        ```
    """
    target = Path(path).expanduser().resolve(strict=False)
    root = Path.cwd().resolve(strict=False)
    try:
        return os.path.relpath(target, root)
    except ValueError:
        return str(target)


def _git_root(path: Path) -> Path | None:
    """Retourne la racine Git d'un fichier, si elle est trouvable."""
    target = path.resolve(strict=False)
    start = target if target.is_dir() else target.parent
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def _origin_url(root: Path) -> str | None:
    """Lit l'URL du remote ``origin`` dans le fichier de configuration Git."""
    git_dir = root / ".git"
    try:
        if git_dir.is_file():
            content = git_dir.read_text(encoding="utf-8").strip()
            if not content.startswith("gitdir: "):
                return None
            git_dir = (root / content.removeprefix("gitdir: ")).resolve()
        config = (git_dir / "config").read_text(encoding="utf-8")
    except OSError:
        return None

    in_origin = False
    for line in config.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            in_origin = stripped.lower() == '[remote "origin"]'
            continue
        if in_origin and stripped.startswith("url") and "=" in stripped:
            return stripped.split("=", 1)[1].strip()
    return None


def _web_url(url: str) -> str | None:
    """Convertit une URL Git SSH ou HTTP en URL web de dépôt."""
    url = url.strip().rstrip("/")
    if url.startswith("git@") and ":" in url:
        host, repository = url[4:].split(":", 1)
        return f"https://{host}/{repository.removesuffix('.git')}"
    if url.startswith("ssh://"):
        parsed = urlsplit(url)
        if parsed.hostname is None:
            return None
        repository = parsed.path.lstrip("/").removesuffix(".git")
        return f"https://{parsed.hostname}/{repository}"
    if url.startswith(("https://", "http://")):
        return url.removesuffix(".git")
    return None


def repository_file_url(path: str | Path) -> str | None:
    """Retourne un lien web vers un fichier source dans son dépôt Git.

    Args:
        path: Fichier dont on veut le lien.

    Returns:
        Une URL ``blob`` GitHub ou GitLab, ou ``None`` si le dépôt ou le remote
        ``origin`` n'est pas disponible.

    Example:
        ```python
        >>> repository_file_url("data.json") is None
        True
        ```
    """
    target = Path(path).expanduser().resolve(strict=False)
    root = _git_root(target)
    if root is None:
        return None
    url = _origin_url(root)
    if url is None:
        return None
    repository = _web_url(url)
    if repository is None:
        return None
    try:
        relative = target.relative_to(root).as_posix()
    except ValueError:
        return None
    host = urlsplit(repository).hostname or ""
    separator = "/-/blob/HEAD/" if "gitlab" in host else "/blob/HEAD/"
    return f"{repository}{separator}{quote(relative, safe='/')}"


def relative_path(target: str | Path, base: str | Path) -> str:
    """Retourne un chemin relatif portable pour AutoLISP.

    Args:
        target: Chemin à exprimer.
        base: Répertoire de référence.

    Returns:
        Le chemin relatif avec des séparateurs POSIX, ou absolu si les volumes
        diffèrent.
    """
    try:
        relative = os.path.relpath(
            Path(target).resolve(strict=False),
            Path(base).resolve(strict=False),
        )
    except ValueError:
        return Path(target).resolve(strict=False).as_posix()
    return Path(relative).as_posix()
