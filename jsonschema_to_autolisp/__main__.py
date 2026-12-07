"""Point d'entrée en ligne de commande de jsonschema-to-autolisp."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter
from jsonschema.exceptions import SchemaError
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table

from .codegen import (
    DEFAULT_CODEGEN_ENCODING,
    DEFAULT_FUNCTIONS_OUTPUT,
    CodegenOptions,
    CodegenResult,
    WorkspaceResult,
    build_command_line,
    discover_workspace,
    generate_project,
    generate_workspace,
    resolve_runtime_path,
)
from .compiler import SchemaCompiler
from .config import (
    CodegenConfig,
    load_codegen_config,
    resolve_config_path,
)
from .emitters import DEFAULT_RUNTIME_PREFIX, accessor_count, emit_document
from .json_to_lisp import (
    DEFAULT_DATA_DICT_PREFIX,
    DEFAULT_DATA_ID_FIELD,
    DEFAULT_DATA_LIST_PREFIX,
    DEFAULT_DATA_PREFIX,
    convert_json_data,
    parse_json_data,
)
from .json_to_lisp import (
    DEFAULT_ENCODING as DEFAULT_DATA_ENCODING,
)
from .model import TypeDef
from .names import (
    DEFAULT_DYNAMIC_ACCESSOR_NAME,
    DEFAULT_OPT_EXPECT,
    DEFAULT_OPT_IS_NONE,
    DEFAULT_OPT_IS_SOME,
    DEFAULT_OPT_OR,
    OptNames,
    validate_dynamic_accessor_name,
)
from .paths import project_relative
from .schema import Schema
from .version import __version__

VERSION = __version__

console = Console(stderr=True)

app = App(
    name="jsc2lsp",
    version=f"jsc2lsp {VERSION}",
    help="Génère des accesseurs, convertit des données ou traite un projet.",
    help_format="rich",
)


@dataclass(frozen=True)
class Generation:
    """Résultat d'une génération réussie.

    Attributes:
        types: Types émis.
        text: Contenu AutoLISP généré.
        source_name: Nom du schéma source.
    """

    types: list[TypeDef]
    text: str
    source_name: str


def _read_schema(path: str) -> tuple[Schema, str, str]:
    """Lit un schéma depuis un fichier ou depuis l'entrée standard.

    Args:
        path: Chemin du fichier, ou ``-`` pour lire ``stdin``.

    Returns:
        Un triplet ``(schéma, nom_source, base_uri)``.

    Raises:
        OSError: Si le fichier ne peut pas être lu.
        json.JSONDecodeError: Si le contenu n'est pas du JSON valide.
    """
    if path == "-":
        return json.load(sys.stdin), "<stdin>", "urn:root"

    schema_path = Path(path).resolve()
    with schema_path.open(encoding="utf-8") as handle:
        schema = json.load(handle)

    return schema, project_relative(schema_path), schema_path.as_uri()


def _progress(quiet: bool) -> Progress:
    """Construit la barre de progression Rich.

    Args:
        quiet: Désactiver l'affichage.

    Returns:
        Une instance ``Progress`` configurée.
    """
    return Progress(
        SpinnerColumn(style="cyan"),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(complete_style="cyan", finished_style="green"),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True,
        disable=quiet or not console.is_terminal,
    )


def _banner(
    quiet: bool,
    subtitle: str = "JSON Schema → accesseurs AutoLISP en lecture seule",
) -> None:
    """Affiche l'en-tête de l'outil sur un terminal.

    Args:
        quiet: Désactiver l'affichage.
        subtitle: Ligne de description affichée sous le nom de l'outil.
    """
    if quiet or not console.is_terminal:
        return
    console.print(
        Panel.fit(
            f"[bold cyan]jsonschema-to-autolisp[/] [dim]v{VERSION}[/]\n"
            f"[dim]{subtitle}[/]",
            border_style="cyan",
            padding=(0, 2),
        )
    )


def _summary(
    generation: Generation,
    output: str | None,
    quiet: bool,
) -> None:
    """Affiche un résumé coloré de la génération.

    Args:
        generation: Résultat de la génération.
        output: Fichier de sortie, ou ``None`` pour ``stdout``.
        quiet: Désactiver l'affichage.
    """
    if quiet or not console.is_terminal:
        return

    table = Table(
        title="[bold]Résumé[/]",
        box=box.ROUNDED,
        header_style="bold cyan",
    )
    table.add_column("Type")
    table.add_column("Accesseurs", justify="right")
    table.add_column("Description", style="dim")

    object_types = [td for td in generation.types if td.is_object]
    for td in object_types:
        description = td.description.splitlines()[0] if td.description else ""
        table.add_row(
            escape(td.display),
            str(accessor_count(td)),
            escape(description),
        )

    destination = output if output and output != "-" else "stdout"
    total = sum(accessor_count(td) for td in object_types)
    console.print(table)
    console.print(f"[dim]Source :[/] {escape(generation.source_name)}")
    console.print(
        f"[green]✓[/] {total} accesseurs, "
        f"{len(object_types)} types, "
        f"{len(generation.text.encode('utf-8'))} octets "
        f"→ [bold]{escape(destination)}[/]"
    )


def _data_summary(
    size: int,
    source_name: str,
    destination: str,
    quiet: bool,
) -> None:
    """Affiche le résumé d'une conversion JSON → AutoLISP.

    Args:
        size: Taille du contenu produit, en octets.
        source_name: Nom de la source.
        destination: Libellé de la destination.
        quiet: Désactiver l'affichage.
    """
    if quiet or not console.is_terminal:
        return
    console.print(f"[dim]Source :[/] {escape(source_name)}")
    console.print(
        f"[green]✓[/] Données converties ({size} octets) "
        f"→ [bold]{escape(destination)}[/]"
    )


def _output_table(rows: list[tuple[str, str]]) -> None:
    """Affiche les sorties et options sous forme de tableau.

    Args:
        rows: Couples libellé/valeur déjà échappés.
    """
    table = Table(
        title="[bold]Sorties et options[/]",
        box=box.ROUNDED,
        header_style="bold cyan",
    )
    table.add_column("Option")
    table.add_column("Valeur")
    for label, value in rows:
        table.add_row(escape(label), value)
    console.print(table)


def _codegen_summary(
    result: CodegenResult,
    quiet: bool,
) -> None:
    """Affiche le résumé et les options d'un projet généré.

    Args:
        result: Fichiers produits et options effectives.
        quiet: Désactiver l'affichage.
    """
    if quiet or not console.is_terminal:
        return

    table = Table(
        title="[bold]Résumé[/]",
        box=box.ROUNDED,
        header_style="bold cyan",
    )
    table.add_column("Fichier")
    table.add_column("Contenu", style="dim")
    table.add_row(
        escape(result.accessor_path.name),
        f"{result.accessors} accesseurs",
    )
    for path in result.data_outputs:
        table.add_row(escape(path.name), "données JSON")
    if result.runtime_path is not None:
        table.add_row(escape(result.runtime_path.name), "runtime AutoLISP")
    table.add_row(escape(result.loader_path.name), "chargeur")
    table.add_row(escape(result.manifest_path.name), "manifeste")

    console.print(table)
    _output_table(
        [
            ("Schéma source", escape(str(result.schema_path))),
            ("Sortie schéma", escape(str(result.schema_output_dir))),
            ("Sortie données", escape(str(result.data_output_dir))),
            ("Sortie docs", escape(str(result.docs_output_dir))),
            (
                "Sortie runtime",
                "[bold red]non généré[/]"
                if result.runtime_path is None
                else escape(str(result.runtime_path)),
            ),
            ("Manifeste", escape(str(result.manifest_path))),
            ("Préfixe", escape(result.prefix or "(aucun)")),
            ("Préfixe runtime", escape(result.runtime_prefix or "(aucun)")),
            ("Encodage", escape(result.encoding)),
        ]
    )
    console.print(f"[dim]Commande :[/] {escape(result.command_line)}")
    console.print(
        f"[green]✓[/] {result.accessors} accesseurs, {len(result.data_outputs)} données"
    )


def _workspace_summary(
    result: WorkspaceResult,
    quiet: bool,
) -> None:
    """Affiche le résumé d'un workspace généré.

    Args:
        result: Projets et options du workspace.
        quiet: Désactiver l'affichage.
    """
    if quiet or not console.is_terminal:
        return

    table = Table(
        title="[bold]Workspace[/]",
        box=box.ROUNDED,
        header_style="bold cyan",
    )
    table.add_column("Projet")
    table.add_column("Accesseurs", justify="right")
    table.add_column("Données", justify="right")
    for project in result.projects:
        table.add_row(
            escape(project.project_label),
            str(project.accessors),
            str(len(project.data_outputs)),
        )

    console.print(table)
    _output_table(
        [
            ("Workspace", escape(str(result.workspace.root))),
            ("Chargeur", escape(str(result.loader_path))),
            ("Sortie schéma", escape(str(result.schema_output_dir))),
            ("Sortie données", escape(str(result.data_output_dir))),
            ("Sortie docs", escape(str(result.docs_output_dir))),
            (
                "Sortie runtime",
                "[bold red]non généré[/]"
                if result.runtime_path is None
                else escape(str(result.runtime_path)),
            ),
            (
                "Manifeste racine",
                escape(str(result.root_manifest_path))
                if result.root_manifest_path is not None
                else "(aucun)",
            ),
            ("Préfixe", escape(result.prefix or "(aucun)")),
            ("Préfixe runtime", escape(result.runtime_prefix or "(aucun)")),
            ("Encodage", escape(result.encoding)),
        ]
    )
    console.print(f"[dim]Commande :[/] {escape(result.command_line)}")
    console.print(
        f"[green]✓[/] {len(result.projects)} projets, "
        f"{result.accessors} accesseurs, {result.data_files} données"
    )


def _error(message: str) -> None:
    """Affiche une erreur sans perdre le code de sortie.

    Args:
        message: Message d'erreur à afficher.
    """
    console.print(f"[bold red]erreur :[/] {escape(message)}")


def _generate(  # noqa: PLR0913 - options de génération
    schema_path: str,
    *,
    output: str | None,
    include_runtime: bool,
    include_schema: bool,
    source_date: bool,
    generated_at: bool,
    prefix: str,
    runtime_prefix: str,
    opt_names: OptNames | None = None,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
    runtime_at_end: bool = False,
    quiet: bool,
) -> Generation:
    """Lit, compile, génère et écrit les accesseurs.

    Args:
        schema_path: Chemin du schéma, ou ``-`` pour ``stdin``.
        output: Fichier de sortie, ou ``None`` pour ``stdout``.
        include_runtime: Inclure le runtime.
        include_schema: Inclure le schéma JSON en commentaire.
        source_date: Inclure la date de modification du fichier source.
        generated_at: Inclure la date de génération.
        prefix: Préfixe commun des accesseurs générés.
        runtime_prefix: Préfixe des helpers du runtime.
        opt_names: Noms des helpers optionnels.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
        runtime_at_end: Placer le runtime après les accesseurs.
        quiet: Désactiver la progression.

    Returns:
        Le résultat de la génération.

    Raises:
        OSError: Si un fichier ne peut pas être lu ou écrit.
        json.JSONDecodeError: Si l'entrée n'est pas du JSON valide.
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        ValueError: Si une référence est introuvable ou circulaire, si un préfixe
            est invalide, ou si un nom entre en collision.
    """
    with _progress(quiet) as progress:
        task = progress.add_task("Lecture du schéma", total=4)

        loaded, source_name, base_uri = _read_schema(schema_path)
        progress.update(task, advance=1, description="Compilation")

        compiler = SchemaCompiler(loaded, base_uri=base_uri)
        types = compiler.build()
        progress.update(task, advance=1, description="Génération AutoLISP")

        source_modified_at = None
        if source_date and schema_path != "-":
            modified = Path(schema_path).stat().st_mtime
            source_modified_at = datetime.fromtimestamp(modified, tz=UTC).isoformat(
                timespec="seconds"
            )

        text = emit_document(
            types,
            schema=loaded,
            source_name=source_name,
            include_runtime=include_runtime,
            include_schema=include_schema,
            generated_at=(
                datetime.now(UTC).isoformat(timespec="seconds")
                if generated_at
                else None
            ),
            source_modified_at=source_modified_at,
            prefix=prefix,
            runtime_prefix=runtime_prefix,
            opt_names=opt_names,
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
            dynamic_accessor_name=dynamic_accessor_name,
            runtime_at_end=runtime_at_end,
        )
        destination = "Écriture" if output and output != "-" else "Sortie"
        progress.update(task, advance=1, description=destination)

        if output and output != "-":
            Path(output).write_text(text, encoding="utf-8")
        else:
            sys.stdout.write(text)
        progress.update(task, advance=1)

    return Generation(types, text, source_name)


@app.default
def run(  # noqa: PLR0913 - options de la CLI
    schema: Annotated[
        str,
        Parameter(
            help="Fichier JSON Schema, ou - pour lire stdin.",
            allow_leading_hyphen=True,
        ),
    ],
    *,
    output: Annotated[
        str | None,
        Parameter(
            name=["-o", "--output"],
            help="Fichier .lsp de sortie.",
            allow_leading_hyphen=True,
        ),
    ] = None,
    prefix: Annotated[
        str,
        Parameter(help="Préfixe commun des accesseurs (ex. schme_)."),
    ] = "",
    runtime_prefix: Annotated[
        str,
        Parameter(help="Préfixe des helpers runtime (défaut : jsc_)."),
    ] = DEFAULT_RUNTIME_PREFIX,
    opt_is_none: Annotated[
        str,
        Parameter(
            name=["--opt-is-none"],
            help="Nom du helper opt_is_none (défaut : opt_is_none).",
        ),
    ] = DEFAULT_OPT_IS_NONE,
    opt_is_some: Annotated[
        str,
        Parameter(
            name=["--opt-is-some"],
            help="Nom du helper opt_is_some (défaut : opt_is_some).",
        ),
    ] = DEFAULT_OPT_IS_SOME,
    opt_or: Annotated[
        str,
        Parameter(
            name=["--opt-or"],
            help="Nom du helper opt_or (défaut : opt_or).",
        ),
    ] = DEFAULT_OPT_OR,
    opt_expect: Annotated[
        str,
        Parameter(
            name=["--opt-expect"],
            help="Nom du helper opt_expect (défaut : opt_expect).",
        ),
    ] = DEFAULT_OPT_EXPECT,
    missing_as_nil: Annotated[
        bool,
        Parameter(
            name=["--missing-as-nil"],
            help="Remplacer 'missing par nil dans les accesseurs.",
            negative="",
        ),
    ] = False,
    null_as_nil: Annotated[
        bool,
        Parameter(
            name=["--null-as-nil"],
            help="Remplacer 'null par nil dans les accesseurs.",
            negative="",
        ),
    ] = False,
    dynamic_accessor_name: Annotated[
        str,
        Parameter(
            name=["--dynamic-accessor-name"],
            help="Nom de l'accesseur dynamique (défaut : get).",
        ),
    ] = DEFAULT_DYNAMIC_ACCESSOR_NAME,
    no_runtime: Annotated[
        bool,
        Parameter(
            help="Ne pas inclure le runtime.",
            negative="",
        ),
    ] = False,
    include_schema: Annotated[
        bool,
        Parameter(
            help="Inclure le schéma JSON en commentaire dans la sortie.",
            negative="",
        ),
    ] = False,
    source_date: Annotated[
        bool,
        Parameter(
            help="Inclure la date de modification du fichier de schéma.",
            negative="",
        ),
    ] = False,
    generated_at: Annotated[
        bool,
        Parameter(
            help="Inclure la date de génération (sortie non reproductible).",
            negative="",
        ),
    ] = False,
    runtime_at_end: Annotated[
        bool,
        Parameter(
            help="Placer le runtime après les accesseurs.",
            negative="",
        ),
    ] = False,
    quiet: Annotated[
        bool,
        Parameter(
            help="Désactiver couleurs, progression et résumé.",
            negative="",
        ),
    ] = False,
) -> int:
    """Génère les accesseurs AutoLISP demandés.

    Args:
        schema: Chemin du schéma, ou ``-`` pour ``stdin``.
        output: Fichier de sortie, ou ``None`` pour ``stdout``.
        prefix: Préfixe commun des accesseurs générés.
        runtime_prefix: Préfixe des helpers du runtime.
        opt_is_none: Nom du helper opt_is_none.
        opt_is_some: Nom du helper opt_is_some.
        opt_or: Nom du helper opt_or.
        opt_expect: Nom du helper opt_expect.
        missing_as_nil: Remplacer 'missing par nil.
        null_as_nil: Remplacer 'null par nil.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
        no_runtime: Ne pas inclure le runtime.
        include_schema: Inclure le schéma JSON en commentaire.
        source_date: Inclure la date de modification du schéma.
        generated_at: Inclure la date de génération.
        runtime_at_end: Placer le runtime après les accesseurs.
        quiet: Désactiver couleurs, progression et résumé.

    Returns:
        ``0`` en cas de succès, ``1`` en cas d'erreur.
    """
    _banner(quiet)

    try:
        opt_names = OptNames(opt_is_none, opt_is_some, opt_or, opt_expect)
        opt_names.validate()
        dynamic_accessor_name = validate_dynamic_accessor_name(dynamic_accessor_name)
        generation = _generate(
            schema,
            output=output,
            include_runtime=not no_runtime,
            include_schema=include_schema,
            source_date=source_date,
            generated_at=generated_at,
            prefix=prefix,
            runtime_prefix=runtime_prefix,
            opt_names=opt_names,
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
            dynamic_accessor_name=dynamic_accessor_name,
            runtime_at_end=runtime_at_end,
            quiet=quiet,
        )
    except OSError as exc:
        _error(str(exc))
        return 1
    except json.JSONDecodeError as exc:
        _error(f"JSON invalide : {exc}")
        return 1
    except SchemaError as exc:
        _error(f"JSON Schema invalide : {exc.message}")
        return 1
    except ValueError as exc:
        _error(str(exc))
        return 1

    _summary(generation, output, quiet)
    return 0


def _choose_value[T](
    command_line: T | None,
    config_file: T | None,
    default: T,
) -> T:
    """Choisit une valeur entre CLI, configuration et défaut.

    Args:
        command_line: Valeur fournie sur la ligne de commande.
        config_file: Valeur lue dans ``codegen.toml``.
        default: Valeur utilisée si les deux précédentes sont absentes.

    Returns:
        La première valeur définie, dans l'ordre CLI, configuration, défaut.
    """
    if command_line is not None:
        return command_line
    if config_file is not None:
        return config_file
    return default


def _required_option(name: str, value: str | None) -> str:
    """Vérifie qu'une option obligatoire est définie.

    Args:
        name: Nom affiché de l'option.
        value: Valeur résolue, ou ``None``.

    Returns:
        La valeur non vide.

    Raises:
        ValueError: Si l'option manque.
    """
    if value is None:
        raise ValueError(
            f"option requise manquante : {name} (ligne de commande ou codegen.toml)"
        )
    return value


@app.command(name="codegen")
def codegen_project(  # noqa: PLR0912, PLR0913, PLR0915 - options de codegen
    source: Annotated[
        str | None,
        Parameter(
            help="Répertoire contenant un schéma et des données JSON.",
            allow_leading_hyphen=True,
        ),
    ] = None,
    *,
    config: Annotated[
        str | None,
        Parameter(
            name=["-c", "--config"],
            help="Fichier codegen.toml à charger (défaut : ./codegen.toml).",
            allow_leading_hyphen=True,
        ),
    ] = None,
    schema_output: Annotated[
        str | None,
        Parameter(
            name=["--schema-output"],
            help="Répertoire où écrire les accesseurs AutoLISP.",
        ),
    ] = None,
    data_output: Annotated[
        str | None,
        Parameter(
            name=["--data-output"],
            help="Répertoire où écrire les données AutoLISP.",
        ),
    ] = None,
    docs_output: Annotated[
        str | None,
        Parameter(
            name=["--docs-output"],
            help="Répertoire où écrire les manifestes Markdown.",
        ),
    ] = None,
    runtime_output: Annotated[
        str | None,
        Parameter(
            name=["--runtime-output"],
            help="Fichier runtime, ou répertoire pour codegen_runtime.lsp.",
            allow_leading_hyphen=True,
        ),
    ] = None,
    no_runtime_output: Annotated[
        bool,
        Parameter(
            name=["--no-runtime-output"],
            help="Ne pas produire de runtime, même si codegen.toml en définit un.",
            negative="",
        ),
    ] = False,
    prefix: Annotated[
        str | None,
        Parameter(help="Préfixe commun des accesseurs (ex. schme_)."),
    ] = None,
    runtime_prefix: Annotated[
        str | None,
        Parameter(help="Préfixe des helpers runtime (défaut : jsc_)."),
    ] = None,
    opt_is_none: Annotated[
        str | None,
        Parameter(
            name=["--opt-is-none"],
            help="Nom du helper opt_is_none (défaut : opt_is_none).",
        ),
    ] = None,
    opt_is_some: Annotated[
        str | None,
        Parameter(
            name=["--opt-is-some"],
            help="Nom du helper opt_is_some (défaut : opt_is_some).",
        ),
    ] = None,
    opt_or: Annotated[
        str | None,
        Parameter(
            name=["--opt-or"],
            help="Nom du helper opt_or (défaut : opt_or).",
        ),
    ] = None,
    opt_expect: Annotated[
        str | None,
        Parameter(
            name=["--opt-expect"],
            help="Nom du helper opt_expect (défaut : opt_expect).",
        ),
    ] = None,
    functions_output: Annotated[
        str | None,
        Parameter(
            name=["--functions-output"],
            help=(
                "Fichier texte des fonctions générées "
                "(défaut : .vscode/codegen_fonctions_autolisp.txt)."
            ),
            allow_leading_hyphen=True,
        ),
    ] = None,
    no_functions_output: Annotated[
        bool,
        Parameter(
            name=["--no-functions-output"],
            help="Ne pas générer le fichier texte des fonctions.",
            negative="",
        ),
    ] = False,
    missing_as_nil: Annotated[
        bool | None,
        Parameter(
            name=["--missing-as-nil"],
            negative="--no-missing-as-nil",
            help="Remplacer 'missing par nil dans les accesseurs (défaut : non).",
        ),
    ] = None,
    null_as_nil: Annotated[
        bool | None,
        Parameter(
            name=["--null-as-nil"],
            negative="--no-null-as-nil",
            help="Remplacer 'null par nil dans les accesseurs (défaut : non).",
        ),
    ] = None,
    dynamic_accessor_name: Annotated[
        str | None,
        Parameter(
            name=["--dynamic-accessor-name"],
            help="Nom de l'accesseur dynamique (défaut : get).",
        ),
    ] = None,
    encoding: Annotated[
        str | None,
        Parameter(help="Encodage des fichiers de sortie (windows-1252 par défaut)."),
    ] = None,
    data_prefix: Annotated[
        str | None,
        Parameter(help="Préfixe des variables de données (défaut : donnee:)."),
    ] = None,
    data_list_prefix: Annotated[
        str | None,
        Parameter(help="Préfixe de la liste des données (défaut : liste_donnees:)."),
    ] = None,
    data_dict_prefix: Annotated[
        str | None,
        Parameter(help="Préfixe du dictionnaire des données (défaut : dico_donnees:)."),
    ] = None,
    data_id_field: Annotated[
        str | None,
        Parameter(help="Champ JSON utilisé comme identifiant (défaut : id)."),
    ] = None,
    global_data: Annotated[
        bool | None,
        Parameter(
            name=["--global-data"],
            negative="--no-global-data",
            help="Créer des variables globales étoilées (défaut : oui).",
        ),
    ] = None,
    include_command: Annotated[
        bool | None,
        Parameter(
            name=["--command"],
            negative="--no-command",
            help="Inclure la commande dans les en-têtes AutoLISP (défaut : oui).",
        ),
    ] = None,
    include_schema: Annotated[
        bool | None,
        Parameter(help="Inclure le schéma JSON dans le fichier d'accesseurs."),
    ] = None,
    source_date: Annotated[
        bool | None,
        Parameter(help="Inclure les dates de modification des fichiers source."),
    ] = None,
    generated_at: Annotated[
        bool | None,
        Parameter(help="Inclure la date de génération (sortie non reproductible)."),
    ] = None,
    quiet: Annotated[
        bool | None,
        Parameter(help="Désactiver couleurs, progression et résumé."),
    ] = None,
) -> int:
    """Génère les accesseurs, les données et le runtime d'un projet.

    Les options viennent d'abord de la ligne de commande, puis de
    ``codegen.toml``, puis des valeurs par défaut.

    Args:
        source: Répertoire contenant un schéma et des données JSON.
        config: Fichier ``codegen.toml`` à charger. Par défaut,
            ``./codegen.toml`` est utilisé s'il existe.
        schema_output: Répertoire où écrire les accesseurs AutoLISP.
        data_output: Répertoire où écrire les données AutoLISP.
        docs_output: Répertoire où écrire les manifestes Markdown.
        runtime_output: Fichier runtime, ou répertoire qui recevra
            ``codegen_runtime.lsp``. Si omis, aucun runtime n'est produit.
        no_runtime_output: Forcer l'absence de runtime.
        prefix: Préfixe commun des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        opt_is_none: Nom du helper opt_is_none.
        opt_is_some: Nom du helper opt_is_some.
        opt_or: Nom du helper opt_or.
        opt_expect: Nom du helper opt_expect.
        functions_output: Fichier texte des fonctions générées.
        no_functions_output: Ne pas générer ce fichier.
        missing_as_nil: Remplacer 'missing par nil.
        null_as_nil: Remplacer 'null par nil.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
        encoding: Encodage des fichiers de sortie.
        data_prefix: Préfixe des variables de données.
        data_list_prefix: Préfixe de la liste des données.
        data_dict_prefix: Préfixe du dictionnaire des données.
        data_id_field: Champ JSON utilisé comme identifiant.
        global_data: Créer des variables globales étoilées.
        include_command: Inclure la commande dans les en-têtes.
        include_schema: Inclure le schéma dans le fichier d'accesseurs.
        source_date: Inclure les dates de modification des sources.
        generated_at: Inclure la date de génération.
        quiet: Désactiver la progression et le résumé.

    Returns:
        ``0`` en cas de succès, ``1`` en cas d'erreur.
    """
    try:
        config_path = resolve_config_path(config)
        config_values = (
            load_codegen_config(config_path)
            if config_path is not None
            else CodegenConfig()
        )
        source = _required_option(
            "source",
            _choose_value(source, config_values.source, None),
        )
        schema_output = _required_option(
            "--schema-output",
            _choose_value(schema_output, config_values.schema_output, None),
        )
        data_output = _required_option(
            "--data-output",
            _choose_value(data_output, config_values.data_output, None),
        )
        docs_output = _required_option(
            "--docs-output",
            _choose_value(docs_output, config_values.docs_output, None),
        )
        runtime_output = _choose_value(
            runtime_output,
            config_values.runtime_output,
            None,
        )
        if no_runtime_output:
            runtime_output = None
        prefix = _choose_value(prefix, config_values.prefix, "")
        runtime_prefix = _choose_value(
            runtime_prefix,
            config_values.runtime_prefix,
            DEFAULT_RUNTIME_PREFIX,
        )
        opt_is_none = _choose_value(
            opt_is_none,
            config_values.opt_is_none,
            DEFAULT_OPT_IS_NONE,
        )
        opt_is_some = _choose_value(
            opt_is_some,
            config_values.opt_is_some,
            DEFAULT_OPT_IS_SOME,
        )
        opt_or = _choose_value(
            opt_or,
            config_values.opt_or,
            DEFAULT_OPT_OR,
        )
        opt_expect = _choose_value(
            opt_expect,
            config_values.opt_expect,
            DEFAULT_OPT_EXPECT,
        )
        opt_names = OptNames(opt_is_none, opt_is_some, opt_or, opt_expect)
        opt_names.validate()
        functions_output = _choose_value(
            functions_output,
            config_values.functions_output,
            DEFAULT_FUNCTIONS_OUTPUT,
        )
        if no_functions_output:
            functions_output = None
        elif functions_output is not None and not functions_output.strip():
            raise ValueError("functions_output ne peut pas être vide")
        encoding = _choose_value(
            encoding,
            config_values.encoding,
            DEFAULT_CODEGEN_ENCODING,
        )
        data_prefix = _choose_value(
            data_prefix,
            config_values.data_prefix,
            DEFAULT_DATA_PREFIX,
        )
        data_list_prefix = _choose_value(
            data_list_prefix,
            config_values.data_list_prefix,
            DEFAULT_DATA_LIST_PREFIX,
        )
        data_dict_prefix = _choose_value(
            data_dict_prefix,
            config_values.data_dict_prefix,
            DEFAULT_DATA_DICT_PREFIX,
        )
        data_id_field = _choose_value(
            data_id_field,
            config_values.data_id_field,
            DEFAULT_DATA_ID_FIELD,
        )
        global_data = _choose_value(
            global_data,
            config_values.global_data,
            True,
        )
        missing_as_nil = _choose_value(
            missing_as_nil,
            config_values.missing_as_nil,
            False,
        )
        null_as_nil = _choose_value(
            null_as_nil,
            config_values.null_as_nil,
            False,
        )
        dynamic_accessor_name = _choose_value(
            dynamic_accessor_name,
            config_values.dynamic_accessor_name,
            DEFAULT_DYNAMIC_ACCESSOR_NAME,
        )
        dynamic_accessor_name = validate_dynamic_accessor_name(dynamic_accessor_name)
        include_command = _choose_value(
            include_command,
            config_values.include_command,
            True,
        )
        include_schema = _choose_value(
            include_schema,
            config_values.include_schema,
            False,
        )
        source_date = _choose_value(
            source_date,
            config_values.source_date,
            False,
        )
        generated_at = _choose_value(
            generated_at,
            config_values.generated_at,
            False,
        )
        quiet = _choose_value(quiet, config_values.quiet, False)
    except (OSError, ValueError) as exc:
        _error(str(exc))
        return 1

    _banner(
        quiet,
        subtitle="Projet complet → accesseurs, données et runtime AutoLISP",
    )

    try:
        with _progress(quiet) as progress:
            task = progress.add_task("Lecture du workspace", total=3)
            excluded = [schema_output, data_output, docs_output]
            if runtime_output is not None:
                excluded.append(str(resolve_runtime_path(runtime_output).parent))
            workspace = discover_workspace(source, exclude_dirs=tuple(excluded))
            progress.update(
                task,
                advance=1,
                description="Validation et génération",
            )
            command_line = build_command_line(
                source,
                CodegenOptions(
                    schema_output_dir=Path(schema_output),
                    data_output_dir=Path(data_output),
                    docs_output_dir=Path(docs_output),
                    runtime_output=runtime_output,
                    prefix=prefix,
                    runtime_prefix=runtime_prefix,
                    opt_names=opt_names,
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
                    quiet=quiet,
                ),
            )
            if workspace.single:
                result = generate_project(
                    workspace.projects[0],
                    schema_output_dir=schema_output,
                    data_output_dir=data_output,
                    docs_output_dir=docs_output,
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
                    command_line=command_line,
                )
                workspace_result = None
            else:
                workspace_result = generate_workspace(
                    workspace,
                    schema_output_dir=schema_output,
                    data_output_dir=data_output,
                    docs_output_dir=docs_output,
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
                    command_line=command_line,
                )
                result = None
            progress.update(task, advance=2)
    except SchemaError as exc:
        _error(f"JSON Schema invalide : {exc.message}")
        return 1
    except UnicodeEncodeError as exc:
        _error(
            f"encodage impossible avec {encoding!r} : {exc}. Utilisez --encoding utf-8."
        )
        return 1
    except LookupError:
        _error(f"encodage inconnu : {encoding!r}")
        return 1
    except (OSError, ValueError) as exc:
        _error(str(exc))
        return 1

    if workspace_result is not None:
        _workspace_summary(workspace_result, quiet)
    elif result is not None:
        _codegen_summary(result, quiet)
    return 0


@app.command(name="data")
def convert_data(
    source: Annotated[
        str,
        Parameter(
            help="Fichier JSON de données, ou - pour lire stdin.",
            allow_leading_hyphen=True,
        ),
    ],
    *,
    output: Annotated[
        str | None,
        Parameter(
            name=["-o", "--output"],
            help="Fichier .lsp de sortie (défaut : stdout).",
            allow_leading_hyphen=True,
        ),
    ] = None,
    encoding: Annotated[
        str,
        Parameter(help="Encodage du fichier de sortie (utf-8 par défaut)."),
    ] = DEFAULT_DATA_ENCODING,
    data_prefix: Annotated[
        str,
        Parameter(help="Préfixe des variables de données (défaut : donnee:)."),
    ] = DEFAULT_DATA_PREFIX,
    no_global_data: Annotated[
        bool,
        Parameter(
            help="Ne pas créer de variable globale étoilée ni de @Global.",
            negative="",
        ),
    ] = False,
    source_date: Annotated[
        bool,
        Parameter(
            help="Inclure la date de modification du fichier JSON.",
            negative="",
        ),
    ] = False,
    generated_at: Annotated[
        bool,
        Parameter(
            help="Inclure la date de génération (sortie non reproductible).",
            negative="",
        ),
    ] = False,
    quiet: Annotated[
        bool,
        Parameter(help="Désactiver couleurs, progression et résumé.", negative=""),
    ] = False,
) -> int:
    """Convertit des données JSON en variable AutoLISP.

    Args:
        source: Chemin du fichier JSON, ou ``-`` pour ``stdin``.
        output: Fichier de sortie, ou ``None`` pour ``stdout``.
        encoding: Encodage du fichier de sortie.
        data_prefix: Préfixe de la variable de données.
        no_global_data: Ne pas créer de variable globale étoilée.
        source_date: Inclure la date de modification du JSON.
        generated_at: Inclure la date de génération.
        quiet: Désactiver la progression et le résumé.

    Returns:
        ``0`` en cas de succès, ``1`` en cas d'erreur.
    """
    destination = output if output is not None else "-"
    _banner(quiet, subtitle="Données JSON → variables AutoLISP en lecture seule")

    try:
        with _progress(quiet) as progress:
            task = progress.add_task("Lecture du JSON", total=3)

            if source == "-":
                raw = sys.stdin.read()
                source_name = "<stdin>"
                source_modified_at = None
            else:
                path = Path(source).resolve()
                raw = path.read_text(encoding="utf-8-sig")
                source_name = project_relative(path)
                source_modified_at = (
                    datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).isoformat(
                        timespec="seconds"
                    )
                    if source_date
                    else None
                )

            progress.update(task, advance=1, description="Conversion")
            value = parse_json_data(raw)
            text = convert_json_data(
                value,
                source_name=source_name,
                source_modified_at=source_modified_at,
                generated_at=(
                    datetime.now(UTC).isoformat(timespec="seconds")
                    if generated_at
                    else None
                ),
                data_prefix=data_prefix,
                global_data=not no_global_data,
            )

            target = "Sortie" if destination == "-" else "Écriture"
            progress.update(task, advance=1, description=target)
            if destination == "-":
                sys.stdout.write(text)
                destination_label = "stdout"
                size = len(text.encode("utf-8"))
            else:
                data = text.encode(encoding)
                Path(destination).write_bytes(data)
                destination_label = destination
                size = len(data)
            progress.update(task, advance=1)

        _data_summary(size, source_name, destination_label, quiet)
        return 0
    except json.JSONDecodeError as exc:
        _error(f"JSON invalide : {exc}")
        return 1
    except UnicodeDecodeError as exc:
        _error(f"le fichier JSON doit être en UTF-8 : {exc}")
        return 1
    except UnicodeEncodeError as exc:
        if destination == "-":
            _error(f"écriture sur stdout impossible : {exc}")
        else:
            _error(
                f"encodage impossible avec {encoding!r} : {exc}. "
                "Utilisez --encoding utf-8."
            )
        return 1
    except LookupError:
        _error(f"encodage inconnu : {encoding!r}")
        return 1
    except (OSError, TypeError, ValueError) as exc:
        _error(str(exc))
        return 1


if __name__ == "__main__":
    app()
