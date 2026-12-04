"""Ajoute l'aperçu au survol sur les références croisées mkdocstrings.

Les liens générés par ``mkdocstrings`` ne sont pas présents quand l'extension
``zensical.extensions.preview`` s'exécute. Ce script post-traite le site généré
pour ajouter ``data-preview`` aux liens ``autorefs``.

Args:
    site_dir: Répertoire du site généré, par défaut ``site``.

Returns:
    Le nombre de fichiers modifiés.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

AUTOREF = re.compile(r'<a[^>]*class="[^"]*\bautorefs-internal\b[^"]*"[^>]*>')


def add_preview(html: str) -> tuple[str, int]:
    """Ajoute ``data-preview`` aux liens de références croisées.

    Args:
        html: Contenu HTML d'une page.

    Returns:
        Le HTML transformé et le nombre d'attributs ajoutés.
    """
    count = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal count
        tag = match.group(0)
        if "data-preview" in tag:
            return tag
        count += 1
        return tag.replace("<a ", '<a data-preview="" ', 1)

    return AUTOREF.sub(replace, html), count


def main(site_dir: str = "site") -> int:
    """Parcourt le site généré et ajoute les attributs manquants.

    Args:
        site_dir: Répertoire du site généré.

    Returns:
        Le nombre de fichiers modifiés.
    """
    root = Path(site_dir)
    if not root.is_dir():
        raise SystemExit(f"répertoire introuvable : {root}")

    modified = 0
    for page in root.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        updated, count = add_preview(html)
        if count:
            page.write_text(updated, encoding="utf-8")
            modified += 1
            print(f"{page}: {count} aperçu(s)")
    return modified


if __name__ == "__main__":
    directory = sys.argv[1] if len(sys.argv) > 1 else "site"
    total = main(directory)
    print(f"{total} fichier(s) modifié(s).")
