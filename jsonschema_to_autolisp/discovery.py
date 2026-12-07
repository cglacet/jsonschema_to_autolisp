"""Découverte des projets et des workspaces JSON."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from .errors import ProjectError
from .json_to_lisp import parse_json_data

_SCHEMA_NAMES = {"schema.json", "json-schema.json"}
_SCHEMA_HINTS = {
    "$id",
    "$schema",
    "$defs",
    "additionalProperties",
    "definitions",
    "patternProperties",
    "properties",
    "required",
}
_SCHEMA_TYPES = {
    "array",
    "boolean",
    "integer",
    "null",
    "number",
    "object",
    "string",
}


@dataclass(frozen=True)
class Project:
    """Sources découvertes dans un répertoire de projet.

    Attributes:
        directory: Répertoire d'entrée.
        schema_path: Fichier JSON Schema unique.
        data_paths: Fichiers de données à convertir.
    """

    directory: Path
    schema_path: Path
    data_paths: tuple[Path, ...]


@dataclass(frozen=True)
class Workspace:
    """Projets découverts dans un workspace.

    Attributes:
        root: Répertoire racine.
        projects: Projets à générer.
        single: ``True`` quand la racine est elle-même un projet unique.
    """

    root: Path
    projects: tuple[Project, ...]
    single: bool


def read_json(path: Path) -> object:
    """Lit un fichier JSON en UTF-8 et avec la règle de première occurrence.

    Args:
        path: Fichier JSON à lire.

    Returns:
        La valeur JSON analysée.

    Raises:
        ProjectError: Si le fichier n'est pas lisible, n'est pas en UTF-8 ou
            n'est pas du JSON valide.
    """
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ProjectError(f"{path.name} : le fichier doit être en UTF-8") from exc
    except OSError as exc:
        raise ProjectError(f"{path.name} : {exc}") from exc
    try:
        return parse_json_data(text)
    except json.JSONDecodeError as exc:
        raise ProjectError(f"{path.name} : JSON invalide : {exc}") from exc


def _iter_refs(value: object) -> Iterator[str]:
    """Énumère les valeurs de ``$ref`` dans un document JSON."""
    if isinstance(value, dict):
        ref = value.get("$ref")
        if isinstance(ref, str):
            yield ref
        for item in value.values():
            yield from _iter_refs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_refs(item)


def _ref_path(ref: str, base_dir: Path) -> Path | None:
    """Convertit un ``$ref`` local en chemin de fichier.

    Args:
        ref: Référence JSON.
        base_dir: Répertoire du schéma qui contient la référence.

    Returns:
        Le chemin résolu, ou ``None`` pour une référence interne ou distante.
    """
    file_part = ref.split("#", 1)[0]
    if not file_part:
        return None
    parts = urlsplit(file_part)
    if parts.scheme:
        if parts.scheme != "file":
            return None
        path = Path(url2pathname(unquote(parts.path)))
    else:
        path = Path(file_part)
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve(strict=False)


def _referenced_paths(
    schema_path: Path,
    seen: set[Path] | None = None,
) -> set[Path]:
    """Collecte récursivement les schémas locaux référencés."""
    seen = seen if seen is not None else set()
    current = schema_path.resolve(strict=False)
    if current in seen:
        return set()
    seen.add(current)
    try:
        value = read_json(current)
    except ProjectError:
        return set()
    paths: set[Path] = set()
    for ref in _iter_refs(value):
        target = _ref_path(ref, current.parent)
        if target is None or target == current:
            continue
        paths.add(target)
        if target.is_file():
            paths.update(_referenced_paths(target, seen))
    return paths


def _external_schema_paths(json_files: Iterable[Path]) -> set[Path]:
    """Retourne les fichiers JSON utilisés comme schémas externes."""
    files = list(json_files)
    paths: set[Path] = set()
    for path in files:
        if _has_schema_name(path) or _looks_like_schema(path):
            paths.update(_referenced_paths(path))
    return paths


def _has_schema_name(path: Path) -> bool:
    """Indique si le nom du fichier désigne explicitement un schéma."""
    name = path.name.casefold()
    return name in _SCHEMA_NAMES or name.endswith(".schema.json")


def _looks_like_schema(path: Path) -> bool:
    """Détecte un schéma par quelques mots-clés structurels."""
    value = read_json(path)
    if not isinstance(value, dict):
        return False
    if _SCHEMA_HINTS.intersection(value):
        return True
    type_ = value.get("type")
    if isinstance(type_, str):
        return type_ in _SCHEMA_TYPES
    return isinstance(type_, list) and any(item in _SCHEMA_TYPES for item in type_)


def discover_project(
    directory: str | Path,
    *,
    exclude_paths: Iterable[str | Path] = (),
) -> Project:
    """Trouve le schéma et les données d'un répertoire.

    La priorité va aux noms ``schema.json``, ``json-schema.json`` et
    ``*.schema.json``. Sinon, un unique fichier JSON qui ressemble à un schéma
    est retenu. Les autres fichiers ``.json`` sont des données. Les fichiers
    ciblés par un ``$ref`` local sont ignorés comme données.

    Args:
        directory: Répertoire contenant un schéma et au moins une donnée.
        exclude_paths: Fichiers à ignorer, par exemple les schémas partagés
            découverts au niveau du workspace.

    Returns:
        Les chemins du schéma et des données, triés.

    Raises:
        ProjectError: Si le répertoire est absent, vide, ambigu ou sans donnée.
    """
    root = Path(directory).expanduser()
    if not root.is_dir():
        raise ProjectError(f"répertoire introuvable : {root}")

    excluded = {Path(path).expanduser().resolve(strict=False) for path in exclude_paths}
    json_files = sorted(
        path
        for path in root.iterdir()
        if path.is_file()
        and path.suffix.casefold() == ".json"
        and path.resolve(strict=False) not in excluded
    )
    if not json_files:
        raise ProjectError(f"aucun fichier JSON dans {root}")

    external = _external_schema_paths(json_files)
    json_files = [
        path for path in json_files if path.resolve(strict=False) not in external
    ] or json_files

    named = [path for path in json_files if _has_schema_name(path)]
    if len(named) > 1:
        names = ", ".join(path.name for path in named)
        raise ProjectError(f"plusieurs schémas candidats : {names}")

    if named:
        schema_path = named[0]
    else:
        hints = [path for path in json_files if _looks_like_schema(path)]
        if len(hints) > 1:
            names = ", ".join(path.name for path in hints)
            raise ProjectError(f"plusieurs schémas candidats : {names}")
        if hints:
            schema_path = hints[0]
        elif len(json_files) == 1:
            schema_path = json_files[0]
        else:
            raise ProjectError(
                "impossible d'identifier le schéma ; nommez-le schema.json "
                "ou *.schema.json"
            )

    data_paths = tuple(path for path in json_files if path != schema_path)
    if not data_paths:
        raise ProjectError(f"aucune donnée JSON à côté de {schema_path.name}")

    return Project(root, schema_path, data_paths)


def _walk_directories(
    root: Path,
    excludes: set[Path],
) -> Iterator[tuple[Path, list[str], list[str]]]:
    """Parcourt les répertoires du workspace avec les exclusions standard."""
    for current, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not name.startswith(".")
            and name not in {"__pycache__", "node_modules"}
            and (current_path / name).resolve(strict=False) not in excludes
        )
        yield current_path, dirnames, filenames


def discover_workspace(
    directory: str | Path,
    *,
    exclude_dirs: tuple[str | Path, ...] = (),
) -> Workspace:
    """Découvre un projet unique ou plusieurs projets imbriqués.

    Un répertoire est un projet dès qu'il contient un schéma unique et au moins
    une donnée JSON directe. La recherche ne descend pas dans un projet trouvé.

    Args:
        directory: Racine du workspace.
        exclude_dirs: Répertoires à ignorer, par exemple les sorties.

    Returns:
        Le workspace découvert.

    Raises:
        ProjectError: Si aucun projet ou si un répertoire JSON est ambigu.
    """
    root = Path(directory).expanduser().resolve()
    excludes = {Path(path).expanduser().resolve(strict=False) for path in exclude_dirs}
    all_json = [
        current_path / name
        for current_path, _dirnames, filenames in _walk_directories(root, excludes)
        for name in filenames
        if name.casefold().endswith(".json")
    ]
    external = _external_schema_paths(all_json)
    projects = []
    for current_path, dirnames, filenames in _walk_directories(root, excludes):
        visible = [
            name
            for name in filenames
            if (current_path / name).resolve(strict=False) not in external
        ]
        if not any(name.casefold().endswith(".json") for name in visible):
            continue
        project = discover_project(current_path, exclude_paths=external)
        projects.append(project)
        dirnames[:] = []

    if not projects:
        raise ProjectError(f"aucun projet JSON trouvé dans {root}")
    single = len(projects) == 1 and projects[0].directory == root
    return Workspace(root, tuple(projects), single)
