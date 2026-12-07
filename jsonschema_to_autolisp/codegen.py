"""Génération d'un projet AutoLISP depuis un répertoire de sources."""

from __future__ import annotations

import os
import re
import shlex
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jsonschema import validators
from jsonschema.exceptions import best_match
from referencing.jsonschema import SchemaRegistry

from .compiler import SchemaCompiler
from .discovery import (
    Project,
    Workspace,
    discover_project,  # noqa: F401 - réexport public
    discover_workspace,  # noqa: F401 - réexport public
    read_json,
)
from .emitters import (
    DEFAULT_RUNTIME_PREFIX,
    RUNTIME_SUFFIXES,
    _inline_text,
    accessor_count,
    emit_document,
    emit_runtime,
)
from .errors import ProjectError
from .json_to_lisp import (
    DEFAULT_DATA_DICT_PREFIX,
    DEFAULT_DATA_ID_FIELD,
    DEFAULT_DATA_LIST_PREFIX,
    DEFAULT_DATA_PREFIX,
    convert_json_data,
    data_dict_variable_name,
    data_list_variable_name,
    data_variable_name,
    to_lisp,
)
from .loader import LOADER_DIR_FUNCTION, LOADER_FUNCTION, LOADER_NAME, loader_text
from .manifest import (
    ROOT_MANIFEST_NAME,
    manifest_text,
    project_manifest_name,
    workspace_manifest_text,
)
from .manifest import (
    manifest_path as default_manifest_path,
)
from .model import TypeDef
from .names import (
    DEFAULT_DYNAMIC_ACCESSOR_NAME,
    DEFAULT_OPT_EXPECT,
    DEFAULT_OPT_IS_NONE,
    DEFAULT_OPT_IS_SOME,
    DEFAULT_OPT_OR,
    OptNames,
    identifier,
)
from .paths import project_relative
from .schema import Schema
from .version import __version__, repository_hash

DEFAULT_RUNTIME_NAME = "codegen_runtime.lsp"
DATA_INDEX_NAME = "index.lsp"
DEFAULT_CODEGEN_ENCODING = "windows-1252"
DEFAULT_FUNCTIONS_OUTPUT = ".vscode/codegen_fonctions_autolisp.txt"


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
        opt_names: Noms des helpers optionnels.
        functions_output: Fichier texte des fonctions générées, ou ``None``.
        missing_as_nil: Remplacer ``'missing`` par ``nil`` dans les accesseurs.
        null_as_nil: Remplacer ``'null`` par ``nil`` dans les accesseurs.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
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
    opt_names: OptNames = field(default_factory=OptNames)
    functions_output: Path | None = None
    missing_as_nil: bool = False
    null_as_nil: bool = False
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME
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
        getter_variable: Fonction de lecture par ID, si le dictionnaire existe.
        dictionary_entries: Couples identifiant et variable du dictionnaire.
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
    getter_variable: str | None
    dictionary_entries: list[tuple[object, str]]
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


def build_command_line(  # noqa: PLR0912 - options de la commande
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
    for option, default, value in (
        ("--opt-is-none", DEFAULT_OPT_IS_NONE, options.opt_names.is_none),
        ("--opt-is-some", DEFAULT_OPT_IS_SOME, options.opt_names.is_some),
        ("--opt-or", DEFAULT_OPT_OR, options.opt_names.or_),
        ("--opt-expect", DEFAULT_OPT_EXPECT, options.opt_names.expect),
    ):
        if value != default:
            parts.extend([option, value])
    parts.extend(["--encoding", options.encoding, "--data-prefix", options.data_prefix])
    if options.data_list_prefix != DEFAULT_DATA_LIST_PREFIX:
        parts.extend(["--data-list-prefix", options.data_list_prefix])
    if options.data_dict_prefix != DEFAULT_DATA_DICT_PREFIX:
        parts.extend(["--data-dict-prefix", options.data_dict_prefix])
    if options.data_id_field != DEFAULT_DATA_ID_FIELD:
        parts.extend(["--data-id-field", options.data_id_field])
    if not options.global_data:
        parts.append("--no-global-data")
    if options.missing_as_nil:
        parts.append("--missing-as-nil")
    if options.null_as_nil:
        parts.append("--null-as-nil")
    if options.dynamic_accessor_name != DEFAULT_DYNAMIC_ACCESSOR_NAME:
        parts.extend(["--dynamic-accessor-name", options.dynamic_accessor_name])
    if not options.include_command:
        parts.append("--no-command")
    if options.include_schema:
        parts.append("--include-schema")
    if options.source_date:
        parts.append("--source-date")
    if options.generated_at:
        parts.append("--generated-at")
    if options.functions_output is not None:
        parts.extend(["--functions-output", str(options.functions_output)])
    else:
        parts.append("--no-functions-output")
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
    *,
    registry: SchemaRegistry,
    resolver: Any,
) -> None:
    """Valide toutes les données avant d'écrire quoi que ce soit.

    Args:
        schema: Schéma de référence.
        data_paths: Fichiers de données.
        values: Valeurs déjà analysées, indexées par chemin.
        registry: Registre ``referencing`` utilisé pour les ``$ref`` locaux.
        resolver: Résolveur initialisé avec l'URI du schéma source.

    Raises:
        ProjectError: Si au moins un fichier ne respecte pas le schéma.
    """
    validator = validators.validator_for(schema)(schema, registry=registry)
    # ``jsonschema`` ne permet pas de fournir le résolveur initial via l'API
    # publique ; on réutilise celui du compilateur pour les $ref locaux.
    validator._resolver = resolver  # ty: ignore[missing-attribute]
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


def _function_names(
    plans: list[ProjectPlan],
    *,
    options: CodegenOptions,
    runtime_path: Path | None,
    loader_written: bool,
) -> list[str]:
    """Collecte les fonctions AutoLISP générées pour l'autocomplétion.

    Args:
        plans: Projets générés.
        options: Options effectives.
        runtime_path: Runtime séparé écrit, ou ``None``.
        loader_written: Un chargeur commun a été écrit.

    Returns:
        Les noms triés, sans doublon.

    Impact : produit le fichier texte utilisé par les extensions VS Code.
    """
    names: set[str] = set()
    for plan in plans:
        names.update(plan.accessor_names)
        if plan.getter_variable is not None:
            names.add(plan.getter_variable)
    if runtime_path is not None:
        names.update(f"{options.runtime_prefix}{suffix}" for suffix in RUNTIME_SUFFIXES)
        names.update(name for _, name in options.opt_names.entries())
    if loader_written:
        names.add(LOADER_FUNCTION)
    return sorted(names)


def _write_functions_file(path: Path, names: list[str]) -> None:
    """Écrit un nom de fonction par ligne.

    Args:
        path: Fichier texte de sortie.
        names: Noms triés à écrire.

    Impact : fournit une liste lisible par les extensions d'autocomplétion.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{name}\n" for name in names), encoding="utf-8")


def _check_opt_name_collisions(
    opt_names: OptNames,
    accessor_names: frozenset[str],
    label: str,
) -> None:
    """Refuse un helper optionnel qui masque une fonction générée.

    Args:
        opt_names: Noms configurés des helpers optionnels.
        accessor_names: Noms des accesseurs du projet.
        label: Libellé du projet pour le message d'erreur.

    Raises:
        ProjectError: Si un helper entre en collision avec un accesseur ou un
            chargeur.

    Impact : les helpers optionnels sont globaux, comme les accesseurs et les
    fonctions du chargeur.
    """
    reserved = {name.casefold() for name in accessor_names}
    reserved.update({LOADER_FUNCTION.casefold(), LOADER_DIR_FUNCTION.casefold()})
    for key, name in opt_names.entries():
        if name.casefold() in reserved:
            raise ProjectError(
                f"{label} : {key} {name!r} entre en collision avec une fonction générée"
            )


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
    schema = read_json(project.schema_path)
    if not isinstance(schema, (dict, bool)):
        raise ProjectError(
            f"{project.schema_path.name} : le schéma doit être un objet ou "
            "un booléen JSON"
        )
    values = {path: read_json(path) for path in project.data_paths}
    compiler = SchemaCompiler(
        schema,
        base_uri=project.schema_path.resolve().as_uri(),
    )
    types = compiler.build()
    _validate_data(
        schema,
        project.data_paths,
        values,
        registry=compiler.registry,
        resolver=compiler.resolver,
    )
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
        opt_names=options.opt_names,
        missing_as_nil=options.missing_as_nil,
        null_as_nil=options.null_as_nil,
        dynamic_accessor_name=options.dynamic_accessor_name,
        command_line=options.header_command,
        data_prefix=options.data_prefix,
        global_data=options.global_data,
    )
    accessor_names = frozenset(re.findall(r"(?m)^\(defun\s+([^\s()]+)", accessor_text))
    _check_opt_name_collisions(options.opt_names, accessor_names, label)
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

    if not options.data_id_field.strip():
        raise ProjectError("data_id_field ne peut pas être vide")
    fallback = label if label not in {"", "."} else "root"
    root_type = types[0].name if types else identifier(fallback)
    root_schema = types[0].schema if types else schema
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
        if _root_has_field(root_schema, options.data_id_field)
        else None
    )
    if dict_variable is not None and list_variable == dict_variable:
        raise ProjectError(
            f"{list_variable} : collision entre la liste et le dictionnaire de données"
        )
    for reserved in (list_variable, dict_variable):
        if reserved is not None and reserved in data_variable_sources:
            raise ProjectError(
                f"{reserved} : collision entre une structure de données et une "
                "variable de données"
            )

    getter_variable = _data_getter_name(
        root_type,
        data_prefix=options.data_prefix,
        global_data=options.global_data,
        list_variable=list_variable,
        dict_variable=dict_variable,
    )

    dictionary_entries: list[tuple[object, str]] = []
    if dict_variable is not None:
        seen_ids: dict[str, str] = {}
        for path, output in zip(project.data_paths, data_outputs, strict=True):
            value = prepared.values[path]
            if not isinstance(value, dict) or options.data_id_field not in value:
                continue
            identifier_lisp = to_lisp(value[options.data_id_field])
            variable = data_variables[output]
            previous = seen_ids.get(identifier_lisp)
            if previous is not None:
                raise ProjectError(
                    f"{options.data_id_field} {identifier_lisp} défini dans "
                    f"{previous} et {variable}"
                )
            seen_ids[identifier_lisp] = variable
            dictionary_entries.append((value[options.data_id_field], variable))

    resolved_manifest_path = manifest_path or default_manifest_path(
        docs_output_dir, label
    )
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
        getter_variable=getter_variable,
        dictionary_entries=dictionary_entries,
        root_type=root_type,
        codegen_root=codegen_root,
        manifest_path=resolved_manifest_path,
        type_names=frozenset(td.name for td in types),
        accessor_names=accessor_names,
    )


def _data_getter_name(
    root_type: str,
    *,
    data_prefix: str,
    global_data: bool,
    list_variable: str,
    dict_variable: str | None,
) -> str | None:
    """Choisit le nom de la fonction de lecture par identifiant.

    Args:
        root_type: Nom AutoLISP du type racine.
        data_prefix: Préfixe des variables de données.
        global_data: Ajouter les étoiles des variables globales.
        list_variable: Variable qui liste les données du type racine.
        dict_variable: Variable du dictionnaire par ID, ou ``None``.

    Returns:
        Le nom de la fonction, ou ``None`` sans dictionnaire.

    Raises:
        ProjectError: Si le nom entre en collision avec la liste ou le
            dictionnaire de données.

    Example:
        ```python
        >>> _data_getter_name(
        ...     "person",
        ...     data_prefix="donnee:",
        ...     global_data=True,
        ...     list_variable="*liste_donnees:person*",
        ...     dict_variable="*dico_donnees:person*",
        ... )
        '*donnee:person*'
        ```
    """
    if dict_variable is None:
        return None
    getter = data_variable_name(
        root_type,
        prefix=data_prefix,
        global_data=global_data,
    )
    for reserved, kind in (
        (list_variable, "la liste"),
        (dict_variable, "le dictionnaire"),
    ):
        if getter == reserved:
            raise ProjectError(
                f"{getter} : collision entre la fonction de lecture "
                f"par ID et {kind} de données"
            )
    return getter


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


def _data_index_text(  # noqa: PLR0913 - options de l'index de données
    *,
    source_name: str,
    command_line: str | None,
    type_name: str,
    type_display: str,
    variable: str,
    variables: list[str],
    dictionary: str | None,
    getter: str | None,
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
        type_display: Nom lisible du type racine.
        variable: Nom de la variable qui contient la liste.
        variables: Variables de données à référencer.
        dictionary: Nom du dictionnaire, ou ``None`` si le schéma n'a pas d'ID.
        getter: Nom de la fonction de lecture par ID, ou ``None``.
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
    if dictionary is not None and getter is not None:
        lines.extend(["", ""])
        getter_description = (
            "Retourne la donnée du type "
            f"`{_inline_text(type_display)}` associée à un identifiant."
        )
        returns = f"{_inline_text(type_display)} object (list of pairs), nil"
        lines.extend(
            [
                ";| @Global",
                f"   {getter_description}",
                "   @Param id <Integer, String> : Identifiant présent dans le "
                "dictionnaire.",
                f"   @Returns <{returns}> : Donnée associée à `id`, ou nil.",
                "|;",
                f"(defun {getter} (id / entree)",
                f"  (if (setq entree (assoc id {dictionary}))",
                "    (vl-symbol-value (cdr entree))",
                "  )",
                ")",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def _write_project(
    plan: ProjectPlan,
    *,
    options: CodegenOptions,
    loader_path: Path,
    write_loader: bool,
    write_runtime: bool = True,
) -> CodegenResult:
    """Écrit les fichiers d'un projet déjà préparé et planifié.

    Args:
        plan: Plan validé du projet.
        options: Options effectives de génération.
        loader_path: Chemin du chargeur commun.
        write_loader: Écrire le chargeur depuis ce projet.
        write_runtime: Écrire le runtime depuis ce projet.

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

    outputs.append(
        OutputFile(
            plan.data_output_dir / DATA_INDEX_NAME,
            _data_index_text(
                source_name=schema_source,
                command_line=header_command,
                type_name=plan.root_type,
                type_display=(
                    prepared.types[0].display if prepared.types else plan.root_type
                ),
                variable=plan.list_variable,
                variables=[variable for variable, _ in data_variable_manifest],
                dictionary=plan.dict_variable,
                getter=plan.getter_variable,
                dictionary_entries=plan.dictionary_entries,
                id_field=options.data_id_field,
                global_data=options.global_data,
                generated_at=generated_at_value,
            ),
            options.encoding,
        )
    )

    if runtime_path is not None and write_runtime:
        outputs.append(
            OutputFile(
                runtime_path,
                emit_runtime(
                    source_name=schema_source,
                    runtime_prefix=options.runtime_prefix,
                    opt_names=options.opt_names,
                    missing_as_nil=options.missing_as_nil,
                    null_as_nil=options.null_as_nil,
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
                loader_text(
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
            manifest_text(
                types=prepared.types,
                prefix=options.prefix,
                loader_path=loader_path,
                codegen_root=plan.codegen_root,
                data_variables=data_variable_manifest,
                project_label=plan.label,
                dynamic_accessor_name=options.dynamic_accessor_name,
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
        accessors=sum(accessor_count(td) for td in prepared.types if td.is_object),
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
    opt_names: OptNames | None = None,
    functions_output: str | Path | None = None,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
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
        opt_names: Noms des helpers optionnels.
        functions_output: Fichier texte des fonctions générées, ou ``None``.
        missing_as_nil: Remplacer ``'missing`` par ``nil`` dans les accesseurs.
        null_as_nil: Remplacer ``'null`` par ``nil`` dans les accesseurs.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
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
        opt_names=opt_names or OptNames(),
        functions_output=(
            Path(functions_output).expanduser()
            if functions_output is not None
            else None
        ),
        missing_as_nil=missing_as_nil,
        null_as_nil=null_as_nil,
        dynamic_accessor_name=dynamic_accessor_name,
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
    result = _write_project(
        plan,
        options=options,
        loader_path=resolved_loader_path,
        write_loader=write_loader,
    )
    if write_loader and options.functions_output is not None:
        _write_functions_file(
            options.functions_output,
            _function_names(
                [plan],
                options=options,
                runtime_path=runtime_path,
                loader_written=True,
            ),
        )
    return result


def generate_workspace(  # noqa: PLR0913 - options du workspace
    workspace: Workspace,
    *,
    schema_output_dir: str | Path,
    data_output_dir: str | Path,
    docs_output_dir: str | Path,
    runtime_output: str | Path | None = None,
    prefix: str = "",
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX,
    opt_names: OptNames | None = None,
    functions_output: str | Path | None = None,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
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
        opt_names=opt_names or OptNames(),
        functions_output=(
            Path(functions_output).expanduser()
            if functions_output is not None
            else None
        ),
        missing_as_nil=missing_as_nil,
        null_as_nil=null_as_nil,
        dynamic_accessor_name=dynamic_accessor_name,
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
            opt_names=opt_names,
            functions_output=functions_output,
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
            dynamic_accessor_name=dynamic_accessor_name,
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
                manifest_path=docs_root / project_manifest_name(label),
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

    root_loader_text = loader_text(
        source_name=project_relative(workspace.root),
        command_line=options.header_command,
        loader_path=root_loader_path,
        codegen_root=codegen_root,
        data_dir=data_root,
        generated_at=options.generated_at_value,
    )
    root_loader_data = root_loader_text.encode(encoding)
    runtime_data = (
        emit_runtime(
            source_name=project_relative(workspace.root),
            runtime_prefix=options.runtime_prefix,
            opt_names=options.opt_names,
            missing_as_nil=options.missing_as_nil,
            null_as_nil=options.null_as_nil,
            generated_at=options.generated_at_value,
            command_line=options.header_command,
        ).encode(options.encoding)
        if runtime_path is not None
        else None
    )

    results = [
        _write_project(
            plan,
            options=options,
            loader_path=root_loader_path,
            write_loader=False,
            write_runtime=False,
        )
        for plan in plans
    ]
    if runtime_path is not None and runtime_data is not None:
        runtime_path.parent.mkdir(parents=True, exist_ok=True)
        runtime_path.write_bytes(runtime_data)

    root_loader_path.parent.mkdir(parents=True, exist_ok=True)
    root_loader_path.write_bytes(root_loader_data)
    docs_root.mkdir(parents=True, exist_ok=True)
    root_manifest_path.parent.mkdir(parents=True, exist_ok=True)
    root_manifest_path.write_text(
        workspace_manifest_text(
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

    if options.functions_output is not None:
        _write_functions_file(
            options.functions_output,
            _function_names(
                plans,
                options=options,
                runtime_path=runtime_path,
                loader_written=True,
            ),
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
