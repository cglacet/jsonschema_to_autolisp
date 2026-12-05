"""Génération d'un projet AutoLISP depuis un répertoire de sources."""

from __future__ import annotations

import json
import os
import shlex
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jsonschema import validators
from jsonschema.exceptions import best_match

from .compiler import SchemaCompiler
from .emitters import (
    DEFAULT_RUNTIME_PREFIX,
    accessor_count,
    emit_document,
    emit_runtime,
)
from .json_to_lisp import (
    DEFAULT_DATA_PREFIX,
    convert_json_data,
    parse_json_data,
)
from .schema import Schema

DEFAULT_RUNTIME_NAME = "codegen_runtime.lsp"
DEFAULT_CODEGEN_ENCODING = "windows-1252"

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


class ProjectError(ValueError):
    """Erreur lisible de découverte, de validation ou de génération."""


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
class CodegenResult:
    """Fichiers produits et options effectives d'un projet.

    Attributes:
        schema_path: Schéma source.
        accessor_path: Fichier AutoLISP des accesseurs.
        data_outputs: Fichiers AutoLISP des données.
        runtime_path: Fichier runtime séparé, ou ``None``.
        accessors: Nombre d'accesseurs générés.
        schema_output_dir: Répertoire des accesseurs.
        data_output_dir: Répertoire des données.
        prefix: Préfixe des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        encoding: Encodage des sorties.
        command_line: Commande complète rappelée dans les en-têtes.
    """

    schema_path: Path
    accessor_path: Path
    data_outputs: tuple[Path, ...]
    runtime_path: Path | None
    accessors: int
    schema_output_dir: Path
    data_output_dir: Path
    prefix: str
    runtime_prefix: str
    encoding: str
    command_line: str


def _read_json(path: Path) -> object:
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


def _has_schema_name(path: Path) -> bool:
    """Indique si le nom du fichier désigne explicitement un schéma."""
    name = path.name.casefold()
    return name in _SCHEMA_NAMES or name.endswith(".schema.json")


def _looks_like_schema(path: Path) -> bool:
    """Détecte un schéma par quelques mots-clés structurels."""
    value = _read_json(path)
    if not isinstance(value, dict):
        return False
    if _SCHEMA_HINTS.intersection(value):
        return True
    type_ = value.get("type")
    if isinstance(type_, str):
        return type_ in _SCHEMA_TYPES
    return isinstance(type_, list) and any(item in _SCHEMA_TYPES for item in type_)


def discover_project(directory: str | Path) -> Project:
    """Trouve le schéma et les données d'un répertoire.

    La priorité va aux noms ``schema.json``, ``json-schema.json`` et
    ``*.schema.json``. Sinon, un unique fichier JSON qui ressemble à un schéma
    est retenu. Les autres fichiers ``.json`` sont des données.

    Args:
        directory: Répertoire contenant un schéma et au moins une donnée.

    Returns:
        Les chemins du schéma et des données, triés.

    Raises:
        ProjectError: Si le répertoire est absent, vide, ambigu ou sans donnée.
    """
    root = Path(directory).expanduser()
    if not root.is_dir():
        raise ProjectError(f"répertoire introuvable : {root}")

    json_files = sorted(
        path
        for path in root.iterdir()
        if path.is_file() and path.suffix.casefold() == ".json"
    )
    if not json_files:
        raise ProjectError(f"aucun fichier JSON dans {root}")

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


def resolve_runtime_path(value: str | Path) -> Path:
    """Résout le chemin du runtime séparé.

    Un chemin existant qui est un fichier est conservé. Un chemin existant qui
    est un répertoire reçoit ``codegen_runtime.lsp``. Un chemin absent est
    traité comme un fichier s'il finit par ``.lsp``, et comme un répertoire
    sinon.

    Args:
        value: Fichier runtime ou répertoire de sortie.

    Returns:
        Le chemin complet du fichier runtime.

    Example:
        ```python
        >>> resolve_runtime_path("build").name
        'codegen_runtime.lsp'
        ```
    """
    raw = str(value)
    path = Path(value).expanduser()
    if path.exists():
        return path / DEFAULT_RUNTIME_NAME if path.is_dir() else path
    if raw.endswith(("/", "\\", os.sep)) or path.suffix.casefold() != ".lsp":
        return path / DEFAULT_RUNTIME_NAME
    return path


def build_command_line(  # noqa: PLR0913 - commande complète
    *,
    project_dir: str | Path,
    schema_output_dir: str | Path,
    data_output_dir: str | Path,
    runtime_output: str | Path | None,
    prefix: str,
    runtime_prefix: str,
    encoding: str,
    include_schema: bool,
    source_date: bool,
    generated_at: bool,
    data_prefix: str,
    global_data: bool,
    quiet: bool,
) -> str:
    """Reconstruit la commande équivalente à une exécution de ``codegen``.

    Args:
        project_dir: Répertoire des sources.
        schema_output_dir: Répertoire des accesseurs.
        data_output_dir: Répertoire des données.
        runtime_output: Fichier runtime, répertoire ou ``None``.
        prefix: Préfixe des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        encoding: Encodage des sorties.
        include_schema: Inclure le schéma dans les accesseurs.
        source_date: Inclure les dates de modification.
        generated_at: Inclure la date de génération.
        data_prefix: Préfixe des variables de données.
        global_data: Utiliser des variables globales étoilées.
        quiet: Désactiver les messages.

    Returns:
        Une ligne de commande complète, prête pour un commentaire AutoLISP.
    """
    parts = [
        "jsc2lsp",
        "codegen",
        str(project_dir),
        "--schema-output",
        str(schema_output_dir),
        "--data-output",
        str(data_output_dir),
    ]
    if runtime_output is not None:
        parts.extend(["--runtime-output", str(runtime_output)])
    if prefix:
        parts.extend(["--prefix", prefix])
    if runtime_prefix != DEFAULT_RUNTIME_PREFIX:
        parts.extend(["--runtime-prefix", runtime_prefix])
    parts.extend(["--encoding", encoding, "--data-prefix", data_prefix])
    if not global_data:
        parts.append("--no-global-data")
    if include_schema:
        parts.append("--include-schema")
    if source_date:
        parts.append("--source-date")
    if generated_at:
        parts.append("--generated-at")
    if quiet:
        parts.append("--quiet")
    return shlex.join(parts)


def _modified_at(path: Path, enabled: bool) -> str | None:
    """Retourne la date de modification ISO d'un fichier, si demandée."""
    if not enabled:
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).isoformat(
        timespec="seconds"
    )


def _json_path(parts: tuple[Any, ...]) -> str:
    """Met en forme un chemin d'erreur JSON Schema."""
    if not parts:
        return "#"
    tokens = [str(part).replace("~", "~0").replace("/", "~1") for part in parts]
    return "#/" + "/".join(tokens)


def _validate_data(
    schema: Schema,
    data_paths: tuple[Path, ...],
    values: dict[Path, object],
) -> None:
    """Valide toutes les données avant d'écrire quoi que ce soit.

    Args:
        schema: Schéma de référence.
        data_paths: Fichiers de données.
        values: Valeurs déjà analysées, indexées par chemin.

    Raises:
        ProjectError: Si au moins un fichier ne respecte pas le schéma.
    """
    validator = validators.validator_for(schema)(schema)
    errors = []
    for path in data_paths:
        error = best_match(validator.iter_errors(values[path]))
        if error is not None:
            errors.append(
                f"{path.name} : {_json_path(tuple(error.absolute_path))} : "
                f"{error.message}"
            )
    if errors:
        raise ProjectError("données invalides :\n" + "\n".join(errors))


def _output_path(output_dir: Path, source: Path) -> Path:
    """Remplace l'extension JSON par ``.lsp`` en conservant le nom."""
    return output_dir / source.with_suffix(".lsp").name


def _check_collisions(outputs: list[tuple[Path, str]]) -> None:
    """Refuse deux sorties qui écriraient le même fichier."""
    targets = [path.resolve(strict=False) for path, _ in outputs]
    if len(set(targets)) == len(targets):
        return
    duplicates = sorted({str(path) for path in targets if targets.count(path) > 1})
    raise ProjectError("collision de fichiers de sortie : " + ", ".join(duplicates))


def generate_project(  # noqa: PLR0913 - options de génération
    project: Project,
    *,
    schema_output_dir: str | Path,
    data_output_dir: str | Path,
    runtime_output: str | Path | None = None,
    prefix: str = "",
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX,
    encoding: str = DEFAULT_CODEGEN_ENCODING,
    include_schema: bool = False,
    source_date: bool = False,
    generated_at: bool = False,
    data_prefix: str = DEFAULT_DATA_PREFIX,
    global_data: bool = True,
    command_line: str | None = None,
) -> CodegenResult:
    """Génère les accesseurs, les données et le runtime d'un projet.

    Toutes les données sont validées contre le schéma avant la première
    écriture. Les fichiers sont encodés avant d'être créés, afin qu'une erreur
    d'encodage ne laisse pas de sortie partielle.

    Args:
        project: Sources découvertes.
        schema_output_dir: Répertoire des accesseurs.
        data_output_dir: Répertoire des données.
        runtime_output: Fichier runtime, répertoire, ou ``None`` pour ne pas
            produire de runtime.
        prefix: Préfixe commun des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        encoding: Encodage de tous les fichiers de sortie (windows-1252 par
            défaut).
        include_schema: Inclure le schéma dans le fichier d'accesseurs.
        source_date: Inclure les dates de modification des sources.
        generated_at: Inclure la date de génération.
        data_prefix: Préfixe des variables de données.
        global_data: Utiliser des variables globales étoilées et ``@Global``.
        command_line: Commande à rappeler dans les en-têtes. Une commande
            équivalente est reconstruite si elle est omise.

    Returns:
        Les chemins produits et le nombre d'accesseurs.

    Raises:
        ProjectError: Si les sources ou les données sont invalides.
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        LookupError: Si l'encodage est inconnu.
        UnicodeEncodeError: Si un texte ne peut pas être encodé.
        OSError: Si un fichier ne peut pas être écrit.
    """
    schema = _read_json(project.schema_path)
    if not isinstance(schema, (dict, bool)):
        raise ProjectError(
            f"{project.schema_path.name} : le schéma doit être un objet ou "
            "un booléen JSON"
        )

    values = {path: _read_json(path) for path in project.data_paths}

    compiler = SchemaCompiler(
        schema,
        base_uri=project.schema_path.resolve().as_uri(),
    )
    types = compiler.build()
    _validate_data(schema, project.data_paths, values)

    generated_at_value = (
        datetime.now(UTC).isoformat(timespec="seconds") if generated_at else None
    )
    schema_output_dir = Path(schema_output_dir).expanduser()
    data_output_dir = Path(data_output_dir).expanduser()
    runtime_path = (
        resolve_runtime_path(runtime_output) if runtime_output is not None else None
    )
    command = command_line or build_command_line(
        project_dir=project.directory,
        schema_output_dir=schema_output_dir,
        data_output_dir=data_output_dir,
        runtime_output=runtime_output,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        encoding=encoding,
        include_schema=include_schema,
        source_date=source_date,
        generated_at=generated_at,
        data_prefix=data_prefix,
        global_data=global_data,
        quiet=False,
    )

    accessor_path = _output_path(schema_output_dir, project.schema_path)
    schema_source = str(project.schema_path.resolve())
    accessor_text = emit_document(
        types,
        schema=schema,
        source_name=schema_source,
        include_runtime=False,
        include_schema=include_schema,
        generated_at=generated_at_value,
        source_modified_at=_modified_at(project.schema_path, source_date),
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        command_line=command,
    )

    outputs: list[tuple[Path, str]] = [(accessor_path, accessor_text)]
    data_outputs = []
    for path in project.data_paths:
        output_path = _output_path(data_output_dir, path)
        data_outputs.append(output_path)
        try:
            data_text = convert_json_data(
                values[path],
                source_name=str(path.resolve()),
                source_modified_at=_modified_at(path, source_date),
                generated_at=generated_at_value,
                command_line=command,
                data_prefix=data_prefix,
                global_data=global_data,
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError(f"{path.name} : {exc}") from exc
        outputs.append((output_path, data_text))

    if runtime_path is not None:
        outputs.append(
            (
                runtime_path,
                emit_runtime(
                    source_name=schema_source,
                    runtime_prefix=runtime_prefix,
                    generated_at=generated_at_value,
                    command_line=command,
                ),
            )
        )

    _check_collisions(outputs)
    encoded = [(path, text.encode(encoding)) for path, text in outputs]

    schema_output_dir.mkdir(parents=True, exist_ok=True)
    data_output_dir.mkdir(parents=True, exist_ok=True)
    for path, data in encoded:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    accessors = sum(accessor_count(td) for td in types if td.is_object and td.fields)
    return CodegenResult(
        schema_path=project.schema_path,
        accessor_path=accessor_path,
        data_outputs=tuple(data_outputs),
        runtime_path=runtime_path,
        accessors=accessors,
        schema_output_dir=schema_output_dir,
        data_output_dir=data_output_dir,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        encoding=encoding,
        command_line=command,
    )
