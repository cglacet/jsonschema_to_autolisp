"""Génération d'un projet AutoLISP depuis un répertoire de sources."""

from __future__ import annotations

import json
import os
import re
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
    _inline_text,
    _lisp_string,
    accessor_count,
    emit_document,
    emit_runtime,
)
from .json_to_lisp import (
    DEFAULT_DATA_PREFIX,
    convert_json_data,
    data_variable_name,
    parse_json_data,
)
from .paths import project_relative
from .schema import Schema
from .version import __version__, repository_hash

DEFAULT_RUNTIME_NAME = "codegen_runtime.lsp"
LOADER_NAME = "codegen_loader.lsp"
MANIFEST_NAME = "codegen_manifest.md"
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
        label: Chemin relatif affiché dans le workspace.
        schema_output_dir: Répertoire des accesseurs du projet.
        data_output_dir: Répertoire des données du projet.
        docs_output_dir: Répertoire de la documentation du projet.
        accessor_path: Fichier des accesseurs.
        data_outputs: Fichiers de données.
        data_variables: Variables de données indexées par fichier.
        data_variable_sources: Sources des variables, indexées par variable.
        loader_path: Chargeur AutoLISP du projet.
        loader_function: Fonction AutoLISP qui charge le projet.
        codegen_root: Racine commune des sorties codegen.
        manifest_path: Manifeste du projet dans la documentation.
        type_names: Noms de types AutoLISP générés.
        accessor_names: Noms d'accesseurs générés.
        accessors: Nombre d'accesseurs.
    """

    project: Project
    label: str
    schema_output_dir: Path
    data_output_dir: Path
    docs_output_dir: Path
    accessor_path: Path
    data_outputs: tuple[Path, ...]
    data_variables: dict[Path, str]
    data_variable_sources: dict[str, Path]
    loader_path: Path
    loader_function: str
    codegen_root: Path
    manifest_path: Path
    type_names: frozenset[str]
    accessor_names: frozenset[str]
    accessors: int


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
    docs_output_dir: str | Path,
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
        docs_output_dir: Répertoire des manifestes Markdown.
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
        "--docs-output",
        str(docs_output_dir),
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


def _plan_project(  # noqa: PLR0913 - contexte du projet
    project: Project,
    *,
    label: str,
    schema_output_dir: Path,
    data_output_dir: Path,
    docs_output_dir: Path,
    codegen_root: Path,
    loader_path: Path | None = None,
    prefix: str,
    runtime_prefix: str,
    include_schema: bool,
    data_prefix: str,
    global_data: bool,
    command_line: str,
) -> ProjectPlan:
    """Valide un projet et prépare ses chemins et symboles."""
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

    accessor_path = _output_path(schema_output_dir, project.schema_path)
    accessor_text = emit_document(
        types,
        schema=schema,
        source_name=str(project.schema_path.resolve()),
        include_runtime=False,
        include_schema=include_schema,
        generated_at=None,
        source_modified_at=None,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        command_line=command_line,
        data_prefix=data_prefix,
        global_data=global_data,
    )
    accessor_names = frozenset(re.findall(r"(?m)^\(defun\s+([^\s()]+)", accessor_text))
    data_outputs = tuple(
        _output_path(data_output_dir, path) for path in project.data_paths
    )
    data_variables = {}
    variable_entries = []
    for source, output in zip(project.data_paths, data_outputs, strict=True):
        try:
            variable = data_variable_name(
                str(source.resolve()),
                prefix=data_prefix,
                global_data=global_data,
            )
        except ValueError as exc:
            raise ProjectError(f"{source.name} : {exc}") from exc
        data_variables[output] = variable
        variable_entries.append((variable, source.resolve()))
    _check_data_variable_collisions(variable_entries)
    data_variable_sources = dict(variable_entries)
    accessors = sum(accessor_count(td) for td in types if td.is_object and td.fields)
    resolved_loader_path = loader_path or schema_output_dir / LOADER_NAME
    return ProjectPlan(
        project=project,
        label=label,
        schema_output_dir=schema_output_dir,
        data_output_dir=data_output_dir,
        docs_output_dir=docs_output_dir,
        accessor_path=accessor_path,
        data_outputs=data_outputs,
        data_variables=data_variables,
        data_variable_sources=data_variable_sources,
        loader_path=resolved_loader_path,
        loader_function="codegen_load",
        codegen_root=codegen_root,
        manifest_path=docs_output_dir / MANIFEST_NAME,
        type_names=frozenset(td.name for td in types),
        accessor_names=accessor_names,
        accessors=accessors,
    )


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
    command_line: str,
    loader_path: Path,
    function_name: str,
    codegen_root: Path,
    data_dir: Path,
    generated_at: str | None,
) -> str:
    """Produit le chargeur AutoLISP commun aux projets et aux workspaces.

    Le chargeur parcourt récursivement les dossiers, charge tous les fichiers
    ``.lsp`` sauf lui-même, puis charge le dossier de données.

    Args:
        source_name: Nom affiché de la source.
        command_line: Commande complète à rappeler dans l'en-tête.
        loader_path: Fichier du chargeur, utilisé pour s'exclure lui-même.
        function_name: Nom public de la fonction de chargement.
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
    lines.append(f";;; Commande : {_inline_text(command_line)}")
    if generated_at:
        lines.append(f";;; Date de génération : {_inline_text(generated_at)}")
    lines.extend(
        [
            ";;; Chargeur AutoLISP.",
            ";;;",
            ";;; Utilisation :",
            f';;;   (load "{loader_abs}")',
            f';;;   ({function_name} "{root_abs}")',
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
            f"(defun {function_name} "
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
                f"    (if (not (equal (strcase sous_dossier) {data_literal}))",
                '      (if (codegen_load_dir (strcat base "/" sous_dossier))',
                "        (setq charge T)",
                "      )",
                "    )",
                "  )",
            ]
        )
    else:
        lines.extend(
            [
                '    (if (codegen_load_dir (strcat base "/" sous_dossier))',
                "      (setq charge T)",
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


def _manifest_text(  # noqa: PLR0913 - contexte du manifeste
    *,
    source_name: str,
    command_line: str,
    accessor_path: Path,
    data_paths: tuple[Path, ...],
    data_variables: dict[Path, str],
    runtime_path: Path | None,
    loader_path: Path,
    manifest_path: Path,
    docs_output_dir: Path,
    encoding: str,
    accessors: int,
    loader_function: str,
    codegen_root: Path,
    project_label: str | None = None,
) -> str:
    """Produit l'index Markdown des fichiers et variables générés."""
    title = "# Projet AutoLISP généré"
    if project_label and project_label != ".":
        title += f" : {project_label}"
    lines = [
        "---",
        "icon: lucide/file-code-2",
        "---",
        "",
        title,
        "",
        f"- Schéma source : `{source_name}`",
        f"- Commande : `{command_line}`",
    ]
    commit = repository_hash()
    if commit:
        lines.append(f"- Commit jsc2lsp : `{commit}`")
    lines.extend(
        [
            f"- Encodage des fichiers AutoLISP : `{encoding}`",
            "- Encodage du manifeste : `utf-8`",
            f"- Accesseurs : {accessors}",
            f"- Fonction de chargement : `{loader_function}`",
            f"- Runtime : `{_relative_path(runtime_path, docs_output_dir)}`"
            if runtime_path is not None
            else "- Runtime : non généré",
            "",
            "## Chargement",
            "",
            "Depuis la racine du projet :",
            "",
            "```lisp",
            f'(load "{project_relative(loader_path)}")',
            f'({loader_function} "{project_relative(codegen_root)}")',
            "```",
            "",
            "## Fichiers",
            "",
            "| Fichier | Rôle |",
            "|---|---|",
            f"| `{_relative_path(accessor_path, docs_output_dir)}` | accesseurs |",
        ]
    )
    for path in data_paths:
        lines.append(f"| `{_relative_path(path, docs_output_dir)}` | données |")
    if runtime_path is not None:
        lines.append(f"| `{_relative_path(runtime_path, docs_output_dir)}` | runtime |")
    lines.append(f"| `{_relative_path(loader_path, docs_output_dir)}` | chargeur |")
    lines.append(f"| `{manifest_path.name}` | manifeste |")
    lines.extend(
        [
            "",
            "## Variables de données",
            "",
            "| Fichier | Variable |",
            "|---|---|",
        ]
    )
    for path in data_paths:
        variable = data_variables[path]
        lines.append(f"| `{_relative_path(path, docs_output_dir)}` | `{variable}` |")
    return "\n".join(lines).rstrip() + "\n"


def _workspace_manifest_text(
    workspace: Workspace,
    plans: list[ProjectPlan],
    *,
    runtime_path: Path | None,
    docs_output_dir: Path,
    command_line: str,
    encoding: str,
) -> str:
    """Produit l'index Markdown racine d'un workspace Zensical."""
    accessors = sum(plan.accessors for plan in plans)
    data_files = sum(len(plan.data_outputs) for plan in plans)
    lines = [
        "---",
        "icon: lucide/folder-tree",
        "---",
        "",
        "# Workspace AutoLISP généré",
        "",
        f"- Workspace source : `{project_relative(workspace.root)}`",
        f"- Commande : `{command_line}`",
    ]
    commit = repository_hash()
    if commit:
        lines.append(f"- Commit jsc2lsp : `{commit}`")
    lines.extend(
        [
            f"- Encodage des fichiers AutoLISP : `{encoding}`",
            "- Encodage des manifestes : `utf-8`",
            f"- Répertoire codegen : `{project_relative(plans[0].codegen_root)}`",
            f"- Projets : {len(plans)}",
            f"- Accesseurs : {accessors}",
            f"- Fichiers de données : {data_files}",
            "- Fonction de chargement : `codegen_load`",
            f"- Runtime : `{_relative_path(runtime_path, docs_output_dir)}`"
            if runtime_path is not None
            else "- Runtime : non généré",
            "",
            "## Chargement",
            "",
            "Depuis la racine du projet :",
            "",
            "```lisp",
            f'(load "{project_relative(plans[0].loader_path)}")',
            f'(codegen_load "{project_relative(plans[0].codegen_root)}")',
            "```",
            "",
            "## Projets",
            "",
            "| Projet | Schéma | Manifeste |",
            "|---|---|---|",
        ]
    )
    for plan in plans:
        manifest = _relative_path(plan.manifest_path, docs_output_dir)
        accessor = _relative_path(plan.accessor_path, docs_output_dir)
        lines.append(f"| `{plan.label}` | `{accessor}` | [manifeste]({manifest}) |")
    lines.extend(
        [
            "",
            "## Variables de données",
            "",
            "| Projet | Fichier | Variable |",
            "|---|---|---|",
        ]
    )
    for plan in plans:
        for path, variable in plan.data_variables.items():
            lines.append(
                f"| `{plan.label}` | `{_relative_path(path, docs_output_dir)}` "
                f"| `{variable}` |"
            )
    return "\n".join(lines).rstrip() + "\n"


def generate_project(  # noqa: PLR0913, PLR0915 - options de génération
    project: Project,
    *,
    schema_output_dir: str | Path,
    data_output_dir: str | Path,
    docs_output_dir: str | Path,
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
    project_label: str = ".",
    loader_path: str | Path | None = None,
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
        include_schema: Inclure le schéma dans le fichier d'accesseurs.
        source_date: Inclure les dates de modification des sources.
        generated_at: Inclure la date de génération.
        data_prefix: Préfixe des variables de données.
        global_data: Utiliser des variables globales étoilées et ``@Global``.
        command_line: Commande à rappeler dans les en-têtes. Une commande
            équivalente est reconstruite si elle est omise.
        project_label: Libellé du projet dans le manifeste.
        loader_path: Chemin du chargeur commun, ou ``None`` pour le placer
            dans le répertoire des accesseurs.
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
    docs_output_dir = Path(docs_output_dir).expanduser()
    runtime_path = (
        resolve_runtime_path(runtime_output) if runtime_output is not None else None
    )
    _ensure_docs_separate(
        docs_output_dir,
        schema_output_dir,
        data_output_dir,
        runtime_path,
    )
    command = command_line or build_command_line(
        project_dir=project.directory,
        schema_output_dir=schema_output_dir,
        data_output_dir=data_output_dir,
        docs_output_dir=docs_output_dir,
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
    schema_source = project_relative(project.schema_path)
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
        data_prefix=data_prefix,
        global_data=global_data,
    )

    accessor_candidates = re.findall(r"(?m)^\(defun\s+([^\s()]+)", accessor_text)
    link_target = accessor_candidates[0] if accessor_candidates else None
    outputs: list[OutputFile] = [OutputFile(accessor_path, accessor_text, encoding)]
    data_outputs = []
    data_variables: dict[Path, str] = {}
    variable_entries = []
    for path in project.data_paths:
        output_path = _output_path(data_output_dir, path)
        data_outputs.append(output_path)
        try:
            data_text = convert_json_data(
                values[path],
                source_name=project_relative(path),
                source_modified_at=_modified_at(path, source_date),
                generated_at=generated_at_value,
                command_line=command,
                data_prefix=data_prefix,
                global_data=global_data,
                link_target=link_target,
            )
            variable = data_variable_name(
                str(path.resolve()),
                prefix=data_prefix,
                global_data=global_data,
            )
            data_variables[output_path] = variable
            variable_entries.append((variable, path.resolve()))
        except (TypeError, ValueError) as exc:
            raise ProjectError(f"{path.name} : {exc}") from exc
        outputs.append(OutputFile(output_path, data_text, encoding))

    _check_data_variable_collisions(variable_entries)

    if runtime_path is not None:
        outputs.append(
            OutputFile(
                runtime_path,
                emit_runtime(
                    source_name=schema_source,
                    runtime_prefix=runtime_prefix,
                    generated_at=generated_at_value,
                    command_line=command,
                ),
                encoding,
            )
        )

    accessors = sum(accessor_count(td) for td in types if td.is_object and td.fields)
    codegen_paths = [schema_output_dir, data_output_dir]
    if runtime_path is not None:
        codegen_paths.append(runtime_path.parent)
    codegen_root = _common_root(codegen_paths)
    loader_function = "codegen_load"
    resolved_loader_path = (
        Path(loader_path).expanduser()
        if loader_path is not None
        else schema_output_dir / LOADER_NAME
    )
    manifest_path = docs_output_dir / MANIFEST_NAME
    if write_loader:
        outputs.append(
            OutputFile(
                resolved_loader_path,
                _loader_text(
                    source_name=schema_source,
                    command_line=command,
                    loader_path=resolved_loader_path,
                    function_name=loader_function,
                    codegen_root=codegen_root,
                    data_dir=data_output_dir,
                    generated_at=generated_at_value,
                ),
                encoding,
            )
        )
    outputs.append(
        OutputFile(
            manifest_path,
            _manifest_text(
                source_name=schema_source,
                command_line=command,
                accessor_path=accessor_path,
                data_paths=tuple(data_outputs),
                data_variables=data_variables,
                runtime_path=runtime_path,
                loader_path=resolved_loader_path,
                manifest_path=manifest_path,
                docs_output_dir=docs_output_dir,
                encoding=encoding,
                accessors=accessors,
                loader_function=loader_function,
                codegen_root=codegen_root,
                project_label=project_label,
            ),
            "utf-8",
        )
    )

    _check_collisions(outputs)
    encoded = [(item.path, item.text.encode(item.encoding)) for item in outputs]

    schema_output_dir.mkdir(parents=True, exist_ok=True)
    data_output_dir.mkdir(parents=True, exist_ok=True)
    docs_output_dir.mkdir(parents=True, exist_ok=True)
    for path, data in encoded:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    return CodegenResult(
        schema_path=project.schema_path,
        accessor_path=accessor_path,
        data_outputs=tuple(data_outputs),
        runtime_path=runtime_path,
        loader_path=resolved_loader_path,
        manifest_path=manifest_path,
        accessors=accessors,
        schema_output_dir=schema_output_dir,
        data_output_dir=data_output_dir,
        docs_output_dir=docs_output_dir,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        encoding=encoding,
        command_line=command,
        project_label=project_label,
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
    include_schema: bool = False,
    source_date: bool = False,
    generated_at: bool = False,
    data_prefix: str = DEFAULT_DATA_PREFIX,
    global_data: bool = True,
    command_line: str | None = None,
) -> WorkspaceResult:
    """Génère un projet unique ou un workspace de projets.

    En mode workspace, les sorties reproduisent l'arborescence des projets,
    le runtime est partagé et un chargeur unique est écrit à la racine des
    accesseurs.
    """
    schema_root = Path(schema_output_dir).expanduser()
    data_root = Path(data_output_dir).expanduser()
    docs_root = Path(docs_output_dir).expanduser()
    runtime_path = (
        resolve_runtime_path(runtime_output) if runtime_output is not None else None
    )
    _ensure_docs_separate(docs_root, schema_root, data_root, runtime_path)
    codegen_paths = [schema_root, data_root]
    if runtime_path is not None:
        codegen_paths.append(runtime_path.parent)
    codegen_root = _common_root(codegen_paths)
    command = command_line or build_command_line(
        project_dir=workspace.root,
        schema_output_dir=schema_root,
        data_output_dir=data_root,
        docs_output_dir=docs_root,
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
    generated_at_value = (
        datetime.now(UTC).isoformat(timespec="seconds") if generated_at else None
    )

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
            include_schema=include_schema,
            source_date=source_date,
            generated_at=generated_at,
            data_prefix=data_prefix,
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
    plans = []
    for project in workspace.projects:
        relative = project.directory.relative_to(workspace.root)
        plans.append(
            _plan_project(
                project,
                label=relative.as_posix(),
                schema_output_dir=schema_root / relative,
                data_output_dir=data_root / relative,
                docs_output_dir=docs_root / relative,
                codegen_root=codegen_root,
                loader_path=root_loader_path,
                prefix=prefix,
                runtime_prefix=runtime_prefix,
                include_schema=include_schema,
                data_prefix=data_prefix,
                global_data=global_data,
                command_line=command,
            )
        )

    _check_project_collisions(plans)

    root_manifest_path = docs_root / MANIFEST_NAME
    collisions = []
    for plan in plans:
        collisions.extend(
            [
                OutputFile(plan.accessor_path, "", ""),
                *(OutputFile(path, "", "") for path in plan.data_outputs),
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
        command_line=command,
        loader_path=root_loader_path,
        function_name="codegen_load",
        codegen_root=codegen_root,
        data_dir=data_root,
        generated_at=generated_at_value,
    )
    root_loader_data = root_loader_text.encode(encoding)

    results = []
    for plan in plans:
        results.append(
            generate_project(
                plan.project,
                schema_output_dir=plan.schema_output_dir,
                data_output_dir=plan.data_output_dir,
                docs_output_dir=plan.docs_output_dir,
                runtime_output=runtime_path,
                prefix=prefix,
                runtime_prefix=runtime_prefix,
                encoding=encoding,
                include_schema=include_schema,
                source_date=source_date,
                generated_at=generated_at,
                data_prefix=data_prefix,
                global_data=global_data,
                command_line=command,
                project_label=plan.label,
                loader_path=root_loader_path,
                write_loader=False,
            )
        )

    root_loader_path.parent.mkdir(parents=True, exist_ok=True)
    root_loader_path.write_bytes(root_loader_data)
    docs_root.mkdir(parents=True, exist_ok=True)
    root_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    root_manifest_path.write_text(
        _workspace_manifest_text(
            workspace,
            plans,
            runtime_path=runtime_path,
            docs_output_dir=docs_root,
            command_line=command,
            encoding=encoding,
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
