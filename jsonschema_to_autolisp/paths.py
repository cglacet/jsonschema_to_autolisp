"""Calcul des chemins affichés dans les fichiers générés."""

from __future__ import annotations

import os
from pathlib import Path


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
