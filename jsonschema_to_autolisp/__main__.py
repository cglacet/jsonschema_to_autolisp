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

from .compiler import SchemaCompiler
from .emitters import emit_document
from .model import TypeDef
from .names import Separator
from .schema import Schema
from .version import __version__

VERSION = __version__

console = Console(stderr=True)

app = App(
    name="jsc2lsp",
    version=f"jsc2lsp {VERSION}",
    help="Génère des accesseurs AutoLISP en lecture seule depuis un JSON Schema.",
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

    schema_path = Path(path)
    with schema_path.open(encoding="utf-8") as handle:
        schema = json.load(handle)

    return schema, schema_path.name, schema_path.resolve().as_uri()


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


def _banner(quiet: bool) -> None:
    """Affiche l'en-tête de l'outil sur un terminal.

    Args:
        quiet: Désactiver l'affichage.
    """
    if quiet or not console.is_terminal:
        return
    console.print(
        Panel.fit(
            f"[bold cyan]jsonschema-to-autolisp[/] [dim]v{VERSION}[/]\n"
            "[dim]JSON Schema → accesseurs AutoLISP en lecture seule[/]",
            border_style="cyan",
            padding=(0, 2),
        )
    )


def _summary(
    generation: Generation,
    separator: Separator,
    output: str | None,
    quiet: bool,
) -> None:
    """Affiche un résumé coloré de la génération.

    Args:
        generation: Résultat de la génération.
        separator: Séparateur utilisé.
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

    object_types = [td for td in generation.types if td.is_object and td.fields]
    for td in object_types:
        description = td.description.splitlines()[0] if td.description else ""
        table.add_row(
            escape(td.display),
            str(len(td.fields)),
            escape(description),
        )

    destination = output if output and output != "-" else "stdout"
    accessor_count = sum(len(td.fields) for td in object_types)
    console.print(table)
    console.print(
        f"[dim]Source :[/] {escape(generation.source_name)}   "
        f"[dim]Séparateur :[/] [bold]{separator}[/]"
    )
    console.print(
        f"[green]✓[/] {accessor_count} accesseurs, "
        f"{len(object_types)} types, "
        f"{len(generation.text.encode('utf-8'))} octets "
        f"→ [bold]{escape(destination)}[/]"
    )


def _error(message: str) -> None:
    """Affiche une erreur sans perdre le code de sortie.

    Args:
        message: Message d'erreur à afficher.
    """
    console.print(f"[bold red]erreur :[/] {escape(message)}")


def _generate(
    schema_path: str,
    *,
    separator: Separator,
    output: str | None,
    include_runtime: bool,
    include_schema: bool,
    source_date: bool,
    generated_at: bool,
    prefix: str,
    runtime_at_end: bool,
    quiet: bool,
) -> Generation:
    """Lit, compile, génère et écrit les accesseurs.

    Args:
        schema_path: Chemin du schéma, ou ``-`` pour ``stdin``.
        separator: Séparateur des noms.
        output: Fichier de sortie, ou ``None`` pour ``stdout``.
        include_runtime: Inclure les helpers ``jsc_*``.
        include_schema: Inclure le schéma JSON en commentaire.
        source_date: Inclure la date de modification du fichier source.
        generated_at: Inclure la date de génération.
        prefix: Préfixe commun des accesseurs générés. Le runtime ``jsc_*``
            conserve un nom prévisible.
        runtime_at_end: Placer le runtime après les accesseurs.
        quiet: Désactiver la progression.

    Returns:
        Le résultat de la génération.

    Raises:
        OSError: Si un fichier ne peut pas être lu ou écrit.
        json.JSONDecodeError: Si l'entrée n'est pas du JSON valide.
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        ValueError: Si une référence est introuvable ou circulaire.
    """
    with _progress(quiet) as progress:
        task = progress.add_task("Lecture du schéma", total=4)

        loaded, source_name, base_uri = _read_schema(schema_path)
        progress.update(task, advance=1, description="Compilation")

        compiler = SchemaCompiler(loaded, separator=separator, base_uri=base_uri)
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
            separator=separator,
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
def run(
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
        Parameter(name=["-o", "--output"], help="Fichier .lsp de sortie."),
    ] = None,
    separator: Annotated[
        Separator,
        Parameter(help="Séparateur des noms (défaut : ':')."),
    ] = ":",
    prefix: Annotated[
        str,
        Parameter(
            help="Préfixe commun des accesseurs (ex. schme_). Le runtime reste jsc_*."
        ),
    ] = "",
    no_runtime: Annotated[
        bool,
        Parameter(
            help="Ne pas inclure les helpers jsc_* du runtime.",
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
            help="Désactiver les couleurs et la progression.",
            negative="",
        ),
    ] = False,
) -> int:
    """Génère les accesseurs AutoLISP demandés.

    Args:
        schema: Chemin du schéma, ou ``-`` pour ``stdin``.
        output: Fichier de sortie, ou ``None`` pour ``stdout``.
        separator: Séparateur des noms.
        prefix: Préfixe commun des accesseurs générés.
        no_runtime: Ne pas inclure le runtime ``jsc_*``.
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
        generation = _generate(
            schema,
            separator=separator,
            output=output,
            include_runtime=not no_runtime,
            include_schema=include_schema,
            source_date=source_date,
            generated_at=generated_at,
            prefix=prefix,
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

    _summary(generation, separator, output, quiet)
    return 0


if __name__ == "__main__":
    app()
