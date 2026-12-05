"""Génération d'un projet AutoLISP depuis un répertoire de sources."""

from __future__ import annotations

import json
import os
import re
import shlex
from collections import Counter
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jsonschema import validators
from jsonschema.exceptions import best_match

from .compiler import SchemaCompiler
from .emitters import (
    DEFAULT_RUNTIME_PREFIX,
    _inline_text,
    _lisp_string,
    accessor_count,
    accessor_groups,
    emit_document,
    emit_runtime,
)
from .json_to_lisp import (
    DEFAULT_DATA_DICT_PREFIX,
    DEFAULT_DATA_ID_FIELD,
    DEFAULT_DATA_LIST_PREFIX,
    DEFAULT_DATA_PREFIX,
    convert_json_data,
    data_dict_variable_name,
    data_list_variable_name,
    data_variable_name,
    parse_json_data,
    to_lisp,
)
from .model import TypeDef
from .names import identifier
from .paths import project_relative, repository_file_url
from .schema import Schema
from .version import __version__, repository_hash

DEFAULT_RUNTIME_NAME = "codegen_runtime.lsp"
LOADER_NAME = "codegen_loader.lsp"
LOADER_FUNCTION = "codegen_load"
DATA_INDEX_NAME = "index.lsp"
ROOT_MANIFEST_NAME = "index.md"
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
class CodegenOptions:
    """Options internes d'une génération ``codegen``.

    Impact : évite de faire transiter les mêmes options dans toutes les
    fonctions internes.

    Attributes:
        schema_output_dir: Répertoire des accesseurs.
        data_output_dir: Répertoire des données.
        docs_output_dir: Répertoire des manifestes.
        runtime_output: Fichier ou répertoire du runtime.
        prefix: Préfixe des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        encoding: Encodage des fichiers AutoLISP.
        include_command: Inclure la commande dans les en-têtes.
        include_schema: Inclure le schéma dans les accesseurs.
        source_date: Inclure les dates de modification.
        generated_at: Inclure la date de génération.
        data_prefix: Préfixe des variables de données.
        data_list_prefix: Préfixe de la liste par type.
        data_dict_prefix: Préfixe du dictionnaire par ID.
        data_id_field: Champ JSON utilisé comme identifiant.
        global_data: Utiliser des variables globales étoilées.
        quiet: Désactiver les messages.
        command_line: Commande complète à rappeler dans les en-têtes.
        generated_at_value: Date de génération calculée, ou ``None``.
    """

    schema_output_dir: Path
    data_output_dir: Path
    docs_output_dir: Path
    runtime_output: str | Path | None = None
    prefix: str = ""
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX
    encoding: str = DEFAULT_CODEGEN_ENCODING
    include_command: bool = True
    include_schema: bool = False
    source_date: bool = False
    generated_at: bool = False
    data_prefix: str = DEFAULT_DATA_PREFIX
    data_list_prefix: str = DEFAULT_DATA_LIST_PREFIX
    data_dict_prefix: str = DEFAULT_DATA_DICT_PREFIX
    data_id_field: str = DEFAULT_DATA_ID_FIELD
    global_data: bool = True
    quiet: bool = False
    command_line: str | None = None
    generated_at_value: str | None = None

    @property
    def header_command(self) -> str | None:
        """Retourne la commande à écrire dans les en-têtes."""
        return self.command_line if self.include_command else None


@dataclass(frozen=True)
class PreparedProject:
    """Sources lues, compilées et validées d'un projet."""

    project: Project
    schema: Schema
    types: list[TypeDef]
    values: dict[Path, Any]


@dataclass(frozen=True)
class WorkspaceResult:
    """Résultat complet d'un workspace.

    Attributes:
        workspace: Workspace traité.
        projects: Résultats de chaque projet.
        root_manifest_path: Manifeste racine, ou ``None`` pour un projet seul.
        loader_path: Chargeur AutoLISP commun.
        runtime_path: Runtime partagé, ou ``None``.
        schema_output_dir: Racine des accesseurs.
        data_output_dir: Racine des données.
        docs_output_dir: Racine de la documentation.
        prefix: Préfixe des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        encoding: Encodage des fichiers AutoLISP.
        command_line: Commande complète.
        accessors: Nombre total d'accesseurs.
        data_files: Nombre total de fichiers de données.
    """

    workspace: Workspace
    projects: tuple[CodegenResult, ...]
    root_manifest_path: Path | None
    loader_path: Path
    runtime_path: Path | None
    schema_output_dir: Path
    data_output_dir: Path
    docs_output_dir: Path
    prefix: str
    runtime_prefix: str
    encoding: str
    command_line: str
    accessors: int
    data_files: int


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


@dataclass(frozen=True)
class ProjectPlan:
    """Métadonnées validées d'un projet avant écriture.

    Attributes:
        project: Sources du projet.
        prepared: Sources lues, compilées et validées.
        label: Chemin relatif affiché dans le workspace.
        schema_output_dir: Répertoire des accesseurs du projet.
        data_output_dir: Répertoire des données du projet.
        accessor_path: Fichier des accesseurs.
        accessor_text: Contenu du fichier des accesseurs.
        link_target: Premier accesseur, utilisé dans les docstrings de données.
        data_outputs: Fichiers de données.
        data_variables: Variables de données indexées par fichier.
        data_variable_sources: Sources des variables, indexées par variable.
        list_variable: Variable qui liste les données du type racine.
        dict_variable: Variable du dictionnaire par ID, si le schéma en définit un.
        root_type: Nom AutoLISP du type racine.
        codegen_root: Racine commune des sorties codegen.
        manifest_path: Manifeste du projet dans la documentation.
        type_names: Noms de types AutoLISP générés.
        accessor_names: Noms d'accesseurs générés.
    """

    project: Project
    prepared: PreparedProject
    label: str
    schema_output_dir: Path
    data_output_dir: Path
    accessor_path: Path
    accessor_text: str
    link_target: str | None
    data_outputs: tuple[Path, ...]
    data_variables: dict[Path, str]
    data_variable_sources: dict[str, Path]
    list_variable: str
    dict_variable: str | None
    root_type: str
    codegen_root: Path
    manifest_path: Path
    type_names: frozenset[str]
    accessor_names: frozenset[str]


@dataclass(frozen=True)
class OutputFile:
    """Fichier à écrire avec son texte et son encodage."""

    path: Path
    text: str
    encoding: str


@dataclass(frozen=True)
class CodegenResult:
    """Fichiers produits et options effectives d'un projet.

    Attributes:
        schema_path: Schéma source.
        accessor_path: Fichier AutoLISP des accesseurs.
        data_outputs: Fichiers AutoLISP des données.
        runtime_path: Fichier runtime séparé, ou ``None``.
        loader_path: Chargeur AutoLISP du projet.
        manifest_path: Manifeste Markdown du projet.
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
    loader_path: Path
    manifest_path: Path
    accessors: int
    schema_output_dir: Path
    data_output_dir: Path
    docs_output_dir: Path
    prefix: str
    runtime_prefix: str
    encoding: str
    command_line: str
    project_label: str = "."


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
    projects = []
    for current, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not name.startswith(".")
            and name not in {"__pycache__", "node_modules"}
            and (current_path / name).resolve(strict=False) not in excludes
        )
        if not any(name.casefold().endswith(".json") for name in filenames):
            continue
        project = discover_project(current_path)
        projects.append(project)
        dirnames[:] = []

    if not projects:
        raise ProjectError(f"aucun projet JSON trouvé dans {root}")
    single = len(projects) == 1 and projects[0].directory == root
    return Workspace(root, tuple(projects), single)


def resolve_runtime_path(value: str | Path) -> Path:
    """Résout le chemin du runtime séparé.

    Un chemin existant qui est un fichier est conservé. Un chemin existant qui
    est un répertoire reçoit ``codegen_runtime.lsp``. Un chemin absent est
    traité comme un fichier s'il finit par ``.lsp``, et comme un répertoire
    sinon.

    Args:
        value: Fichier runtime ou répertoire de sortie.

    Returns:
        Le chemin résolu du fichier runtime.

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


def build_command_line(
    project_dir: str | Path,
    options: CodegenOptions,
) -> str:
    """Reconstruit la commande équivalente à une exécution de ``codegen``.

    Args:
        project_dir: Répertoire des sources.
        options: Options effectives de la génération.

    Returns:
        Une ligne de commande complète, prête pour un commentaire AutoLISP.
    """
    parts = [
        "jsc2lsp",
        "codegen",
        str(project_dir),
        "--schema-output",
        str(options.schema_output_dir),
        "--data-output",
        str(options.data_output_dir),
        "--docs-output",
        str(options.docs_output_dir),
    ]
    if options.runtime_output is not None:
        parts.extend(["--runtime-output", str(options.runtime_output)])
    if options.prefix:
        parts.extend(["--prefix", options.prefix])
    if options.runtime_prefix != DEFAULT_RUNTIME_PREFIX:
        parts.extend(["--runtime-prefix", options.runtime_prefix])
    parts.extend(["--encoding", options.encoding, "--data-prefix", options.data_prefix])
    if options.data_list_prefix != DEFAULT_DATA_LIST_PREFIX:
        parts.extend(["--data-list-prefix", options.data_list_prefix])
    if options.data_dict_prefix != DEFAULT_DATA_DICT_PREFIX:
        parts.extend(["--data-dict-prefix", options.data_dict_prefix])
    if options.data_id_field != DEFAULT_DATA_ID_FIELD:
        parts.extend(["--data-id-field", options.data_id_field])
    if not options.global_data:
        parts.append("--no-global-data")
    if not options.include_command:
        parts.append("--no-command")
    if options.include_schema:
        parts.append("--include-schema")
    if options.source_date:
        parts.append("--source-date")
    if options.generated_at:
        parts.append("--generated-at")
    if options.quiet:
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


def _check_collisions(outputs: list[OutputFile]) -> None:
    """Refuse deux sorties qui écriraient le même fichier."""
    targets = [item.path.resolve(strict=False) for item in outputs]
    if len(set(targets)) == len(targets):
        return
    duplicates = sorted({str(path) for path in targets if targets.count(path) > 1})
    raise ProjectError("collision de fichiers de sortie : " + ", ".join(duplicates))


def _check_data_variable_collisions(
    entries: list[tuple[str, Path]],
) -> None:
    """Refuse deux fichiers qui produisent la même variable de données."""
    owners: dict[str, Path] = {}
    errors = []
    for variable, source in entries:
        previous = owners.get(variable)
        if previous is None:
            owners[variable] = source
        elif previous != source:
            errors.append(
                f"variable de données {variable!r} définie dans "
                f"{previous.resolve(strict=False)} et "
                f"{source.resolve(strict=False)}"
            )
    if errors:
        raise ProjectError("collisions de variables de données :\n" + "\n".join(errors))


def _prepare_project(project: Project) -> PreparedProject:
    """Lit, compile et valide une seule fois les sources d'un projet.

    Args:
        project: Sources découvertes.

    Returns:
        Les artefacts nécessaires à la planification et à l'écriture.

    Raises:
        ProjectError: Si le schéma ou les données sont invalides.
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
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
    return PreparedProject(
        project=project,
        schema=schema,
        types=types,
        values=values,
    )


def _plan_project(
    prepared: PreparedProject,
    *,
    label: str,
    schema_output_dir: Path,
    data_output_dir: Path,
    docs_output_dir: Path,
    codegen_root: Path,
    options: CodegenOptions,
    accessor_name: str | None = None,
    manifest_path: Path | None = None,
) -> ProjectPlan:
    """Prépare les chemins et les symboles d'un projet déjà validé."""
    project = prepared.project
    schema = prepared.schema
    types = prepared.types

    accessor_path = (
        schema_output_dir / accessor_name
        if accessor_name is not None
        else _output_path(schema_output_dir, project.schema_path)
    )
    accessor_text = emit_document(
        types,
        schema=schema,
        source_name=project_relative(project.schema_path),
        include_runtime=False,
        include_schema=options.include_schema,
        generated_at=options.generated_at_value,
        source_modified_at=_modified_at(project.schema_path, options.source_date),
        prefix=options.prefix,
        runtime_prefix=options.runtime_prefix,
        command_line=options.header_command,
        data_prefix=options.data_prefix,
        global_data=options.global_data,
    )
    accessor_names = frozenset(re.findall(r"(?m)^\(defun\s+([^\s()]+)", accessor_text))
    accessor_candidates = re.findall(r"(?m)^\(defun\s+([^\s()]+)", accessor_text)
    link_target = accessor_candidates[0] if accessor_candidates else None

    data_outputs = tuple(
        _output_path(data_output_dir, path) for path in project.data_paths
    )
    data_variables = {}
    variable_entries = []
    for source, output in zip(project.data_paths, data_outputs, strict=True):
        try:
            variable = data_variable_name(
                str(source.resolve()),
                prefix=options.data_prefix,
                global_data=options.global_data,
            )
        except ValueError as exc:
            raise ProjectError(f"{source.name} : {exc}") from exc
        data_variables[output] = variable
        variable_entries.append((variable, source.resolve()))
    _check_data_variable_collisions(variable_entries)
    data_variable_sources = dict(variable_entries)

    fallback = label if label not in {"", "."} else "root"
    root_type = types[0].name if types else identifier(fallback)
    list_variable = data_list_variable_name(
        root_type,
        prefix=options.data_list_prefix,
        global_data=options.global_data,
    )
    dict_variable = (
        data_dict_variable_name(
            root_type,
            prefix=options.data_dict_prefix,
            global_data=options.global_data,
        )
        if _root_has_field(schema, options.data_id_field)
        else None
    )
    for reserved in (list_variable, dict_variable):
        if reserved is not None and reserved in data_variable_sources:
            raise ProjectError(
                f"{reserved} : collision entre une structure de données et une "
                "variable de données"
            )

    resolved_manifest_path = manifest_path or _manifest_path(docs_output_dir, label)
    return ProjectPlan(
        project=project,
        prepared=prepared,
        label=label,
        schema_output_dir=schema_output_dir,
        data_output_dir=data_output_dir,
        accessor_path=accessor_path,
        accessor_text=accessor_text,
        link_target=link_target,
        data_outputs=data_outputs,
        data_variables=data_variables,
        data_variable_sources=data_variable_sources,
        list_variable=list_variable,
        dict_variable=dict_variable,
        root_type=root_type,
        codegen_root=codegen_root,
        manifest_path=resolved_manifest_path,
        type_names=frozenset(td.name for td in types),
        accessor_names=accessor_names,
    )


def _root_has_field(schema: Schema, field: str) -> bool:
    """Indique si un schéma objet définit un champ à la racine."""
    if not isinstance(schema, dict):
        return False
    properties = schema.get("properties")
    return isinstance(properties, dict) and field in properties


def _check_project_collisions(plans: list[ProjectPlan]) -> None:
    """Échoue si deux projets produisent les mêmes symboles AutoLISP."""
    errors = []
    type_owners: dict[str, str] = {}
    accessor_owners: dict[str, str] = {}
    variable_owners: dict[str, Path] = {}

    def register(
        owners: dict[str, str],
        name: str,
        label: str,
        kind: str,
    ) -> None:
        previous = owners.get(name)
        if previous is None:
            owners[name] = label
        elif previous != label:
            errors.append(f"{kind} {name!r} défini dans {previous} et {label}")

    for plan in plans:
        for name in plan.type_names:
            register(type_owners, name, plan.label, "type AutoLISP")
        for name in plan.accessor_names:
            register(accessor_owners, name, plan.label, "accesseur")
        for name, source in plan.data_variable_sources.items():
            previous = variable_owners.get(name)
            if previous is None:
                variable_owners[name] = source
            elif previous != source:
                errors.append(
                    f"variable de données {name!r} définie dans "
                    f"{previous.resolve(strict=False)} et "
                    f"{source.resolve(strict=False)}"
                )
        source = plan.project.schema_path.resolve(strict=False)
        for name, kind in (
            (plan.list_variable, "liste de données"),
            (plan.dict_variable, "dictionnaire de données"),
        ):
            if name is None:
                continue
            previous = variable_owners.get(name)
            if previous is None:
                variable_owners[name] = source
            elif previous != source:
                errors.append(
                    f"{kind} {name!r} défini dans "
                    f"{previous.resolve(strict=False)} et "
                    f"{source.resolve(strict=False)}"
                )

    if errors:
        raise ProjectError("collisions entre projets :\n" + "\n".join(errors))


def _ensure_docs_separate(
    docs_output_dir: Path,
    schema_output_dir: Path,
    data_output_dir: Path,
    runtime_path: Path | None,
) -> None:
    """Refuse une documentation mélangée aux fichiers AutoLISP."""
    docs = docs_output_dir.resolve(strict=False)
    for label, other in (
        ("--schema-output", schema_output_dir),
        ("--data-output", data_output_dir),
    ):
        target = other.resolve(strict=False)
        if docs == target or docs.is_relative_to(target):
            raise ProjectError(f"--docs-output doit être séparé de {label}")
    if runtime_path is not None:
        runtime = runtime_path.resolve(strict=False)
        if runtime.is_relative_to(docs):
            raise ProjectError("--runtime-output ne doit pas être dans --docs-output")


def _common_root(paths: list[Path]) -> Path:
    """Retourne la racine commune de plusieurs sorties."""
    try:
        common = os.path.commonpath([str(path.resolve(strict=False)) for path in paths])
    except ValueError as exc:
        raise ProjectError(
            "les sorties doivent partager une racine commune pour le chargeur"
        ) from exc
    return Path(common)


def _project_manifest_name(label: str) -> str:
    """Construit le nom plat du manifeste d'un projet.

    Args:
        label: Chemin relatif du projet dans le workspace.

    Returns:
        Un nom de fichier Markdown sans sous-répertoire.
    """
    return identifier(label) + ".md"


def _manifest_path(docs_output_dir: Path, label: str) -> Path:
    """Retourne le manifeste racine ou le manifeste plat d'un projet."""
    name = ROOT_MANIFEST_NAME if label in {"", "."} else _project_manifest_name(label)
    return docs_output_dir / name


def _workspace_accessor_names(workspace: Workspace) -> dict[Path, str]:
    """Choisit un nom d'accesseur unique pour chaque projet du workspace.

    Le nom du schéma est conservé lorsqu'il est unique. En cas de collision,
    le libellé du projet est ajouté en préfixe.

    Args:
        workspace: Workspace découvert.

    Returns:
        Les noms de fichiers d'accesseurs indexés par répertoire source.

    Raises:
        ProjectError: Si les noms de repli entrent encore en collision.
    """
    preferred = {
        project.directory: project.schema_path.with_suffix(".lsp").name
        for project in workspace.projects
    }
    counts = Counter(preferred.values())
    names: dict[Path, str] = {}
    for project in workspace.projects:
        name = preferred[project.directory]
        if counts[name] > 1 or name == LOADER_NAME:
            label = project.directory.relative_to(workspace.root).as_posix()
            name = f"{identifier(label)}_{name}"
        names[project.directory] = name

    owners: dict[str, Path] = {}
    for project, name in names.items():
        previous = owners.get(name)
        if previous is not None and previous != project:
            raise ProjectError(f"collision de fichiers de sortie : {name}")
        owners[name] = project
    return names


def _relative_path(target: Path, base: Path) -> str:
    """Retourne un chemin relatif portable pour AutoLISP."""
    try:
        relative = os.path.relpath(
            target.resolve(strict=False),
            base.resolve(strict=False),
        )
    except ValueError:
        return target.resolve(strict=False).as_posix()
    return Path(relative).as_posix()


def _loader_text(
    *,
    source_name: str,
    command_line: str | None,
    loader_path: Path,
    codegen_root: Path,
    data_dir: Path,
    generated_at: str | None,
) -> str:
    """Produit le chargeur AutoLISP commun aux projets et aux workspaces.

    Le chargeur parcourt récursivement les dossiers, charge tous les fichiers
    ``.lsp`` sauf lui-même, puis charge le dossier de données.

    Args:
        source_name: Nom affiché de la source.
        command_line: Commande à rappeler dans l'en-tête, ou ``None``.
        loader_path: Fichier du chargeur, utilisé pour s'exclure lui-même.
        codegen_root: Racine commune des sorties.
        data_dir: Répertoire racine des données.
        generated_at: Date de génération, ou ``None``.

    Returns:
        Le contenu du fichier ``codegen_loader.lsp``.
    """
    loader_name = loader_path.name.upper()
    loader_abs = project_relative(loader_path)
    root_abs = project_relative(codegen_root)
    data_relative = _relative_path(data_dir, codegen_root)
    data_name: str | None = None
    data_suffix: str | None = None
    if data_relative not in {"", "."}:
        parts = Path(data_relative).parts
        data_name = parts[-1]
        data_suffix = "/" + data_relative

    lines = [
        ";;; Généré par jsonschema-to-autolisp. Ne pas modifier.",
        f";;; Version : {__version__}",
    ]
    commit = repository_hash()
    if commit:
        lines.append(f";;; Commit jsc2lsp : {commit}")
    lines.append(f";;; Source : {_inline_text(source_name)}")
    if command_line:
        lines.append(f";;; Commande : {_inline_text(command_line)}")
    if generated_at:
        lines.append(f";;; Date de génération : {_inline_text(generated_at)}")
    lines.extend(
        [
            ";;; Chargeur AutoLISP.",
            ";;;",
            ";;; Utilisation :",
            f';;;   (load "{loader_abs}")',
            f';;;   ({LOADER_FUNCTION} "{root_abs}")',
            "",
            ";| @Global",
            "   Charge récursivement tous les fichiers AutoLISP générés.",
            "   @Param dossier <String> : Dossier à parcourir.",
            "   @Returns <T, nil> T si au moins un fichier a été chargé, nil sinon.",
            "|;",
            "(defun codegen_load_dir (dossier / charge sous_dossier fichier)",
            "  (setq charge nil)",
            '  (foreach fichier (vl-directory-files dossier "*.lsp" 1)',
            f'    (if (not (equal (strcase fichier) "{loader_name}"))',
            "      (progn",
            '        (load (strcat dossier "/" fichier))',
            "        (setq charge T)",
            "      )",
            "    )",
            "  )",
            "  (foreach sous_dossier (vl-directory-files dossier nil -1)",
            '    (if (not (member (strcase sous_dossier) \'("." "..")))',
            '      (if (codegen_load_dir (strcat dossier "/" sous_dossier))',
            "        (setq charge T)",
            "      )",
            "    )",
            "  )",
            "  charge",
            ")",
            "",
            ";| @Global",
            "   Charge le runtime, les accesseurs et les données.",
            "   @Param dossier_codegen <String> : Répertoire racine de codegen.",
            "   @Returns <T, nil> T si au moins un fichier a été chargé, nil sinon.",
            "|;",
            f"(defun {LOADER_FUNCTION} "
            "(dossier_codegen / base charge sous_dossier fichier)",
            '  (setq base (vl-string-right-trim "\\\\/" dossier_codegen))',
            "  (setq charge nil)",
            '  (foreach fichier (vl-directory-files base "*.lsp" 1)',
            f'    (if (not (equal (strcase fichier) "{loader_name}"))',
            "      (progn",
            '        (load (strcat base "/" fichier))',
            "        (setq charge T)",
            "      )",
            "    )",
            "  )",
            "  (foreach sous_dossier (vl-directory-files base nil -1)",
        ]
    )
    if data_name is not None:
        data_literal = _lisp_string(data_name.upper())
        lines.extend(
            [
                '    (if (not (member (strcase sous_dossier) \'("." "..")))',
                f"      (if (not (equal (strcase sous_dossier) {data_literal}))",
                '        (if (codegen_load_dir (strcat base "/" sous_dossier))',
                "          (setq charge T)",
                "        )",
                "      )",
                "    )",
                "  )",
            ]
        )
    else:
        lines.extend(
            [
                '    (if (not (member (strcase sous_dossier) \'("." "..")))',
                '      (if (codegen_load_dir (strcat base "/" sous_dossier))',
                "        (setq charge T)",
                "      )",
                "    )",
                "  )",
            ]
        )
    if data_suffix is not None:
        data_suffix_literal = _lisp_string(data_suffix)
        lines.extend(
            [
                f"  (if (vl-file-directory-p (strcat base {data_suffix_literal}))",
                f"    (if (codegen_load_dir (strcat base {data_suffix_literal}))",
                "      (setq charge T)",
                "    )",
                "  )",
            ]
        )
    lines.extend(["  charge", ")"])
    return "\n".join(lines).rstrip() + "\n"


def _data_index_text(
    *,
    source_name: str,
    command_line: str | None,
    type_name: str,
    variable: str,
    variables: list[str],
    dictionary: str | None,
    dictionary_entries: list[tuple[object, str]],
    id_field: str,
    global_data: bool,
    generated_at: str | None,
) -> str:
    """Produit le fichier qui liste les variables de données d'un type.

    Args:
        source_name: Nom affiché du schéma source.
        command_line: Commande à rappeler dans l'en-tête, ou ``None``.
        type_name: Nom AutoLISP du type racine.
        variable: Nom de la variable qui contient la liste.
        variables: Variables de données à référencer.
        dictionary: Nom du dictionnaire, ou ``None`` si le schéma n'a pas d'ID.
        dictionary_entries: Couples identifiant et variable de données.
        id_field: Nom du champ JSON utilisé comme identifiant.
        global_data: Utiliser des variables globales étoilées.
        generated_at: Date de génération, ou ``None``.

    Returns:
        Le contenu du fichier ``index.lsp``.
    """
    lines = [
        ";;; Généré par jsonschema-to-autolisp. Ne pas modifier.",
        f";;; Version : {__version__}",
    ]
    commit = repository_hash()
    if commit:
        lines.append(f";;; Commit jsc2lsp : {commit}")
    lines.append(f";;; Source : {_inline_text(source_name)}")
    if command_line:
        lines.append(f";;; Commande : {_inline_text(command_line)}")
    if generated_at:
        lines.append(f";;; Date de génération : {_inline_text(generated_at)}")
    lines.extend(
        [
            ";;; Liste des variables de données.",
            f";;; Type : {_inline_text(type_name)}",
            f";;; Variable : {variable}",
        ]
    )
    if dictionary is not None:
        lines.append(f";;; Dictionnaire : {dictionary}")
    lines.append("")
    description = (
        "Liste des variables de données générées pour le type "
        f"`{_inline_text(type_name)}`."
    )
    if global_data:
        lines.extend(
            [
                ";| @Global",
                f"   {description}",
                "|;",
                f"(defun {variable} () nil)",
                "",
                "",
            ]
        )
    else:
        lines.extend([";|", f"   {description}", "|;"])
    symbols = " ".join(variables)
    lines.append(f"(setq {variable} '({symbols}))")
    if dictionary is not None:
        lines.extend(["", ""])
        dictionary_description = (
            "Dictionnaire des variables de données du type "
            f"`{_inline_text(type_name)}`, indexé par "
            f"`{_inline_text(id_field)}`."
        )
        if global_data:
            lines.extend(
                [
                    ";| @Global",
                    f"   {dictionary_description}",
                    "|;",
                    f"(defun {dictionary} () nil)",
                    "",
                    "",
                ]
            )
        else:
            lines.extend([";|", f"   {dictionary_description}", "|;"])
        entries = " ".join(
            f"({to_lisp(key)} . {entry_variable})"
            for key, entry_variable in dictionary_entries
        )
        lines.append(f"(setq {dictionary} '({entries}))")
    return "\n".join(lines).rstrip() + "\n"


def _manifest_text(
    *,
    types: list[TypeDef],
    prefix: str,
    loader_path: Path,
    codegen_root: Path,
    data_variables: list[tuple[str, Path]],
    project_label: str | None = None,
) -> str:
    """Produit la page Zensical d'un projet à partir des accesseurs générés.

    Args:
        types: Types compilés du projet.
        prefix: Préfixe commun des accesseurs.
        loader_path: Chargeur commun du projet.
        codegen_root: Racine des sorties, passée à ``codegen_load``.
        data_variables: Variables générées et fichiers JSON source.
        project_label: Libellé du projet, utilisé si aucun type n'est disponible.

    Returns:
        Le contenu Markdown du manifeste du projet.
    """
    fallback = project_label if project_label not in {None, "", "."} else "code"
    root_type = types[0].name if types else identifier(fallback)
    loader_name = project_relative(loader_path)
    root_name = project_relative(codegen_root)
    lines = [
        "---",
        "icon: lucide/file-code-2",
        "---",
        "",
        f"# Code autogénéré type `{root_type}`",
        "",
        "Ces fonctions et données peuvent être chargées via la commande :",
        "",
        "```lisp",
        ";;; Utilisation :",
        f'(load "{loader_name}")',
        f'({LOADER_FUNCTION} "{root_name}")',
        "```",
        "",
        "## Variables de données générés",
        "",
    ]
    if data_variables:
        lines.extend(
            [
                "Par exemple :",
                "",
                f"::: {data_variables[0][0]}",
                "    options:",
                "        heading_level: 3",
                "        show_description: true",
                "",
                "### Liste complète",
                "",
                "| Variable | Fichier JSON |",
                "|---|---|",
            ]
        )
        for variable, source in data_variables:
            link = repository_file_url(source)
            filename = f"`{source.name}`"
            cell = f"[{filename}]({link})" if link is not None else filename
            lines.append(f"| `{variable}` | {cell} |")
    else:
        lines.append("Aucune variable de données générée.")
    lines.extend(
        [
            "",
            "## Fonctions pour lire les données",
            "",
            "Le plus simple pour retrouver des commandes de lecture de données",
            f"est d'utiliser l'auto-complete vscode, écrivez `{root_type}->`",
            f"ou `{root_type}:` pour trouver respectivement un accesseur ou un type.",
        ]
    )
    groups = accessor_groups(types, prefix=prefix)
    if not groups:
        lines.extend(["", "Aucun accesseur généré."])
    for td, names in groups:
        lines.extend(["", f"### Type `{td.name}`", ""])
        for name in names:
            lines.extend(
                [
                    f"::: {name}",
                    "    options:",
                    "        hide_heading: true",
                    "        show_signature: true",
                    "",
                ]
            )
    return "\n".join(lines).replace("\n\n\n", "\n\n").rstrip() + "\n"


def _workspace_manifest_text(
    workspace: Workspace,
    plans: list[ProjectPlan],
    *,
    schema_output_dir: Path,
    data_output_dir: Path,
    docs_output_dir: Path,
    runtime_path: Path | None,
    command_line: str,
) -> str:
    """Produit l'index Markdown racine d'un workspace Zensical.

    Args:
        workspace: Workspace traité.
        plans: Plans des projets générés.
        schema_output_dir: Racine des accesseurs.
        data_output_dir: Racine des données.
        docs_output_dir: Racine des manifestes.
        runtime_path: Runtime partagé, ou ``None``.
        command_line: Commande complète de génération.

    Returns:
        Le contenu Markdown de l'index du workspace.
    """
    uvx_command = command_line.replace(
        "jsc2lsp",
        'uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" '
        "jsc2lsp",
        1,
    )
    lines = [
        "---",
        "icon: lucide/folder-tree",
        "---",
        "",
        "# Workspace AutoLISP généré",
        "",
        "| Élément | Chemin |",
        "|---|---|",
        f"| Workspace source | `{project_relative(workspace.root)}` |",
        f"| Accesseurs | `{project_relative(schema_output_dir)}` |",
        f"| Données | `{project_relative(data_output_dir)}` |",
        f"| Documentation | `{project_relative(docs_output_dir)}` |",
        (
            f"| Runtime | `{project_relative(runtime_path)}` |"
            if runtime_path is not None
            else "| Runtime | non généré |"
        ),
        "",
        "## Commande",
        "",
        "```bash",
        uvx_command,
        "```",
        "",
        "## Variables de données",
        "",
        "| Projet | Variable | Fichier JSON |",
        "|---|---|---|",
    ]
    for plan in plans:
        for variable, source in plan.data_variable_sources.items():
            link = repository_file_url(source)
            filename = f"`{source.name}`"
            cell = f"[{filename}]({link})" if link is not None else filename
            lines.append(f"| `{plan.label}` | `{variable}` | {cell} |")
    return "\n".join(lines).rstrip() + "\n"


def _write_project(
    plan: ProjectPlan,
    *,
    options: CodegenOptions,
    loader_path: Path,
    write_loader: bool,
) -> CodegenResult:
    """Écrit les fichiers d'un projet déjà préparé et planifié.

    Args:
        plan: Plan validé du projet.
        options: Options effectives de génération.
        loader_path: Chemin du chargeur commun.
        write_loader: Écrire le chargeur depuis ce projet.

    Returns:
        Les chemins produits et les options effectives.

    Raises:
        UnicodeEncodeError: Si un texte ne peut pas être encodé.
        OSError: Si un fichier ne peut pas être écrit.
        ProjectError: Si deux sorties ciblent le même fichier.
    """
    project = plan.project
    prepared = plan.prepared
    schema_source = project_relative(project.schema_path)
    runtime_path = (
        resolve_runtime_path(options.runtime_output)
        if options.runtime_output is not None
        else None
    )
    _ensure_docs_separate(
        options.docs_output_dir,
        options.schema_output_dir,
        options.data_output_dir,
        runtime_path,
    )
    header_command = options.header_command
    generated_at_value = options.generated_at_value

    outputs: list[OutputFile] = [
        OutputFile(plan.accessor_path, plan.accessor_text, options.encoding)
    ]
    data_variable_manifest: list[tuple[str, Path]] = []
    for path, output_path in zip(project.data_paths, plan.data_outputs, strict=True):
        variable = plan.data_variables[output_path]
        data_variable_manifest.append((variable, path))
        try:
            data_text = convert_json_data(
                prepared.values[path],
                source_name=project_relative(path),
                source_modified_at=_modified_at(path, options.source_date),
                generated_at=generated_at_value,
                command_line=header_command,
                data_prefix=options.data_prefix,
                global_data=options.global_data,
                link_target=plan.link_target,
            )
        except (TypeError, ValueError) as exc:
            raise ProjectError(f"{path.name} : {exc}") from exc
        outputs.append(
            OutputFile(
                output_path,
                data_text,
                options.encoding,
            )
        )

    dictionary_entries: list[tuple[object, str]] = []
    if plan.dict_variable is not None:
        for path, output_path in zip(
            project.data_paths, plan.data_outputs, strict=True
        ):
            value = prepared.values[path]
            if isinstance(value, dict) and options.data_id_field in value:
                dictionary_entries.append(
                    (value[options.data_id_field], plan.data_variables[output_path])
                )

    outputs.append(
        OutputFile(
            plan.data_output_dir / DATA_INDEX_NAME,
            _data_index_text(
                source_name=schema_source,
                command_line=header_command,
                type_name=plan.root_type,
                variable=plan.list_variable,
                variables=[variable for variable, _ in data_variable_manifest],
                dictionary=plan.dict_variable,
                dictionary_entries=dictionary_entries,
                id_field=options.data_id_field,
                global_data=options.global_data,
                generated_at=generated_at_value,
            ),
            options.encoding,
        )
    )

    if runtime_path is not None:
        outputs.append(
            OutputFile(
                runtime_path,
                emit_runtime(
                    source_name=schema_source,
                    runtime_prefix=options.runtime_prefix,
                    generated_at=generated_at_value,
                    command_line=header_command,
                ),
                options.encoding,
            )
        )

    if write_loader:
        outputs.append(
            OutputFile(
                loader_path,
                _loader_text(
                    source_name=schema_source,
                    command_line=header_command,
                    loader_path=loader_path,
                    codegen_root=plan.codegen_root,
                    data_dir=options.data_output_dir,
                    generated_at=generated_at_value,
                ),
                options.encoding,
            )
        )
    outputs.append(
        OutputFile(
            plan.manifest_path,
            _manifest_text(
                types=prepared.types,
                prefix=options.prefix,
                loader_path=loader_path,
                codegen_root=plan.codegen_root,
                data_variables=data_variable_manifest,
                project_label=plan.label,
            ),
            "utf-8",
        )
    )

    _check_collisions(outputs)
    encoded = [(item.path, item.text.encode(item.encoding)) for item in outputs]

    options.schema_output_dir.mkdir(parents=True, exist_ok=True)
    options.data_output_dir.mkdir(parents=True, exist_ok=True)
    options.docs_output_dir.mkdir(parents=True, exist_ok=True)
    for path, data in encoded:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    return CodegenResult(
        schema_path=project.schema_path,
        accessor_path=plan.accessor_path,
        data_outputs=plan.data_outputs,
        runtime_path=runtime_path,
        loader_path=loader_path,
        manifest_path=plan.manifest_path,
        accessors=sum(
            accessor_count(td) for td in prepared.types if td.is_object and td.fields
        ),
        schema_output_dir=options.schema_output_dir,
        data_output_dir=plan.data_output_dir,
        docs_output_dir=options.docs_output_dir,
        prefix=options.prefix,
        runtime_prefix=options.runtime_prefix,
        encoding=options.encoding,
        command_line=options.command_line or "",
        project_label=plan.label,
    )


def generate_project(  # noqa: PLR0913 - options de génération
    project: Project,
    *,
    schema_output_dir: str | Path,
    data_output_dir: str | Path,
    docs_output_dir: str | Path,
    runtime_output: str | Path | None = None,
    prefix: str = "",
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX,
    encoding: str = DEFAULT_CODEGEN_ENCODING,
    include_command: bool = True,
    include_schema: bool = False,
    source_date: bool = False,
    generated_at: bool = False,
    data_prefix: str = DEFAULT_DATA_PREFIX,
    data_list_prefix: str = DEFAULT_DATA_LIST_PREFIX,
    data_dict_prefix: str = DEFAULT_DATA_DICT_PREFIX,
    data_id_field: str = DEFAULT_DATA_ID_FIELD,
    global_data: bool = True,
    command_line: str | None = None,
    project_label: str = ".",
    accessor_name: str | None = None,
    loader_path: str | Path | None = None,
    manifest_path: str | Path | None = None,
    write_loader: bool = True,
) -> CodegenResult:
    """Génère les accesseurs, les données et le runtime d'un projet.

    Toutes les données sont validées contre le schéma avant la première
    écriture. Les fichiers sont encodés avant d'être créés, afin qu'une erreur
    d'encodage ne laisse pas de sortie partielle.

    Args:
        project: Sources découvertes.
        schema_output_dir: Répertoire des accesseurs.
        data_output_dir: Répertoire des données.
        docs_output_dir: Répertoire des manifestes Markdown.
        runtime_output: Fichier runtime, répertoire, ou ``None`` pour ne pas
            produire de runtime.
        prefix: Préfixe commun des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        encoding: Encodage de tous les fichiers de sortie (windows-1252 par
            défaut).
        include_command: Inclure la commande dans les en-têtes.
        include_schema: Inclure le schéma dans le fichier d'accesseurs.
        source_date: Inclure les dates de modification des sources.
        generated_at: Inclure la date de génération.
        data_prefix: Préfixe des variables de données.
        data_list_prefix: Préfixe de la liste des données du type.
        data_dict_prefix: Préfixe du dictionnaire des données du type.
        data_id_field: Champ JSON utilisé comme identifiant.
        global_data: Utiliser des variables globales étoilées et ``@Global``.
        command_line: Commande à rappeler dans les en-têtes. Une commande
            équivalente est reconstruite si elle est omise.
        project_label: Libellé du projet dans le manifeste.
        accessor_name: Nom du fichier d'accesseurs, ou ``None`` pour reprendre
            le nom du schéma.
        loader_path: Chemin du chargeur commun, ou ``None`` pour le placer
            dans le répertoire des accesseurs.
        manifest_path: Chemin du manifeste, ou ``None`` pour le nommer d'après
            le projet.
        write_loader: Écrire le chargeur. Un workspace écrit un seul chargeur
            racine et désactive celui de chaque projet.

    Returns:
        Les chemins produits et le nombre d'accesseurs.

    Raises:
        ProjectError: Si les sources ou les données sont invalides.
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        LookupError: Si l'encodage est inconnu.
        UnicodeEncodeError: Si un texte ne peut pas être encodé.
        OSError: Si un fichier ne peut pas être écrit.
    """
    options = CodegenOptions(
        schema_output_dir=Path(schema_output_dir).expanduser(),
        data_output_dir=Path(data_output_dir).expanduser(),
        docs_output_dir=Path(docs_output_dir).expanduser(),
        runtime_output=runtime_output,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        encoding=encoding,
        include_command=include_command,
        include_schema=include_schema,
        source_date=source_date,
        generated_at=generated_at,
        data_prefix=data_prefix,
        data_list_prefix=data_list_prefix,
        data_dict_prefix=data_dict_prefix,
        data_id_field=data_id_field,
        global_data=global_data,
    )
    runtime_path = (
        resolve_runtime_path(runtime_output) if runtime_output is not None else None
    )
    _ensure_docs_separate(
        options.docs_output_dir,
        options.schema_output_dir,
        options.data_output_dir,
        runtime_path,
    )
    command = command_line or build_command_line(project.directory, options)
    options = replace(
        options,
        command_line=command,
        generated_at_value=(
            datetime.now(UTC).isoformat(timespec="seconds") if generated_at else None
        ),
    )

    prepared = _prepare_project(project)
    codegen_paths = [options.schema_output_dir, options.data_output_dir]
    if runtime_path is not None:
        codegen_paths.append(runtime_path.parent)
    codegen_root = _common_root(codegen_paths)
    resolved_loader_path = (
        Path(loader_path).expanduser()
        if loader_path is not None
        else options.schema_output_dir / LOADER_NAME
    )
    plan = _plan_project(
        prepared,
        label=project_label,
        schema_output_dir=options.schema_output_dir,
        data_output_dir=options.data_output_dir,
        docs_output_dir=options.docs_output_dir,
        codegen_root=codegen_root,
        options=options,
        accessor_name=accessor_name,
        manifest_path=(
            Path(manifest_path).expanduser() if manifest_path is not None else None
        ),
    )
    return _write_project(
        plan,
        options=options,
        loader_path=resolved_loader_path,
        write_loader=write_loader,
    )


def generate_workspace(  # noqa: PLR0913 - options du workspace
    workspace: Workspace,
    *,
    schema_output_dir: str | Path,
    data_output_dir: str | Path,
    docs_output_dir: str | Path,
    runtime_output: str | Path | None = None,
    prefix: str = "",
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX,
    encoding: str = DEFAULT_CODEGEN_ENCODING,
    include_command: bool = True,
    include_schema: bool = False,
    source_date: bool = False,
    generated_at: bool = False,
    data_prefix: str = DEFAULT_DATA_PREFIX,
    data_list_prefix: str = DEFAULT_DATA_LIST_PREFIX,
    data_dict_prefix: str = DEFAULT_DATA_DICT_PREFIX,
    data_id_field: str = DEFAULT_DATA_ID_FIELD,
    global_data: bool = True,
    command_line: str | None = None,
) -> WorkspaceResult:
    """Génère un projet unique ou un workspace de projets.

    En mode workspace, les données et les manifestes reproduisent l'arborescence
    des projets, les accesseurs sont aplatis à la racine de ``--schema-output``,
    le runtime est partagé et un chargeur unique est écrit à la racine des
    accesseurs.
    """
    options = CodegenOptions(
        schema_output_dir=Path(schema_output_dir).expanduser(),
        data_output_dir=Path(data_output_dir).expanduser(),
        docs_output_dir=Path(docs_output_dir).expanduser(),
        runtime_output=runtime_output,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        encoding=encoding,
        include_command=include_command,
        include_schema=include_schema,
        source_date=source_date,
        generated_at=generated_at,
        data_prefix=data_prefix,
        data_list_prefix=data_list_prefix,
        data_dict_prefix=data_dict_prefix,
        data_id_field=data_id_field,
        global_data=global_data,
    )
    runtime_path = (
        resolve_runtime_path(runtime_output) if runtime_output is not None else None
    )
    _ensure_docs_separate(
        options.docs_output_dir,
        options.schema_output_dir,
        options.data_output_dir,
        runtime_path,
    )
    command = command_line or build_command_line(workspace.root, options)
    options = replace(
        options,
        command_line=command,
        generated_at_value=(
            datetime.now(UTC).isoformat(timespec="seconds") if generated_at else None
        ),
    )
    schema_root = options.schema_output_dir
    data_root = options.data_output_dir
    docs_root = options.docs_output_dir
    codegen_paths = [schema_root, data_root]
    if runtime_path is not None:
        codegen_paths.append(runtime_path.parent)
    codegen_root = _common_root(codegen_paths)

    if workspace.single:
        result = generate_project(
            workspace.projects[0],
            schema_output_dir=schema_root,
            data_output_dir=data_root,
            docs_output_dir=docs_root,
            runtime_output=runtime_output,
            prefix=prefix,
            runtime_prefix=runtime_prefix,
            encoding=encoding,
            include_command=include_command,
            include_schema=include_schema,
            source_date=source_date,
            generated_at=generated_at,
            data_prefix=data_prefix,
            data_list_prefix=data_list_prefix,
            data_dict_prefix=data_dict_prefix,
            data_id_field=data_id_field,
            global_data=global_data,
            command_line=command,
        )
        return WorkspaceResult(
            workspace=workspace,
            projects=(result,),
            root_manifest_path=None,
            loader_path=result.loader_path,
            runtime_path=result.runtime_path,
            schema_output_dir=schema_root,
            data_output_dir=data_root,
            docs_output_dir=docs_root,
            prefix=prefix,
            runtime_prefix=runtime_prefix,
            encoding=encoding,
            command_line=command,
            accessors=result.accessors,
            data_files=len(result.data_outputs),
        )

    root_loader_path = schema_root / LOADER_NAME
    accessor_names = _workspace_accessor_names(workspace)
    plans = []
    for project in workspace.projects:
        relative = project.directory.relative_to(workspace.root)
        label = relative.as_posix()
        prepared = _prepare_project(project)
        plans.append(
            _plan_project(
                prepared,
                label=label,
                schema_output_dir=schema_root,
                data_output_dir=data_root / relative,
                docs_output_dir=docs_root,
                codegen_root=codegen_root,
                options=options,
                accessor_name=accessor_names[project.directory],
                manifest_path=docs_root / _project_manifest_name(label),
            )
        )

    _check_project_collisions(plans)

    root_manifest_path = docs_root / ROOT_MANIFEST_NAME
    collisions = []
    for plan in plans:
        collisions.extend(
            [
                OutputFile(plan.accessor_path, "", ""),
                *(OutputFile(path, "", "") for path in plan.data_outputs),
                OutputFile(plan.data_output_dir / DATA_INDEX_NAME, "", ""),
                OutputFile(plan.manifest_path, "", ""),
            ]
        )
    collisions.append(OutputFile(root_loader_path, "", ""))
    if runtime_path is not None:
        collisions.append(OutputFile(runtime_path, "", ""))
    collisions.append(OutputFile(root_manifest_path, "", ""))
    _check_collisions(collisions)

    root_loader_text = _loader_text(
        source_name=project_relative(workspace.root),
        command_line=options.header_command,
        loader_path=root_loader_path,
        codegen_root=codegen_root,
        data_dir=data_root,
        generated_at=options.generated_at_value,
    )
    root_loader_data = root_loader_text.encode(encoding)

    results = [
        _write_project(
            plan,
            options=options,
            loader_path=root_loader_path,
            write_loader=False,
        )
        for plan in plans
    ]

    root_loader_path.parent.mkdir(parents=True, exist_ok=True)
    root_loader_path.write_bytes(root_loader_data)
    docs_root.mkdir(parents=True, exist_ok=True)
    root_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    root_manifest_path.write_text(
        _workspace_manifest_text(
            workspace,
            plans,
            schema_output_dir=schema_root,
            data_output_dir=data_root,
            docs_output_dir=docs_root,
            runtime_path=runtime_path,
            command_line=command,
        ),
        encoding="utf-8",
    )

    return WorkspaceResult(
        workspace=workspace,
        projects=tuple(results),
        root_manifest_path=root_manifest_path,
        loader_path=root_loader_path,
        runtime_path=runtime_path,
        schema_output_dir=schema_root,
        data_output_dir=data_root,
        docs_output_dir=docs_root,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        encoding=encoding,
        command_line=command,
        accessors=sum(result.accessors for result in results),
        data_files=sum(len(result.data_outputs) for result in results),
    )
