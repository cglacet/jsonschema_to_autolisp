"""Génération des pages Markdown de documentation."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from .emitters import accessor_groups
from .model import TypeDef
from .names import DEFAULT_DYNAMIC_ACCESSOR_NAME, identifier
from .paths import project_relative, repository_file_url

if TYPE_CHECKING:
    from .codegen import ProjectPlan
    from .discovery import Workspace

ROOT_MANIFEST_NAME = "index.md"


def project_manifest_name(label: str) -> str:
    """Construit le nom plat du manifeste d'un projet.

    Args:
        label: Chemin relatif du projet dans le workspace.

    Returns:
        Un nom de fichier Markdown sans sous-répertoire.
    """
    return identifier(label) + ".md"


def manifest_path(docs_output_dir: Path, label: str) -> Path:
    """Retourne le manifeste racine ou le manifeste plat d'un projet."""
    name = ROOT_MANIFEST_NAME if label in {"", "."} else project_manifest_name(label)
    return docs_output_dir / name


def manifest_text(
    *,
    types: list[TypeDef],
    prefix: str,
    loader_path: Path,
    codegen_root: Path,
    data_variables: list[tuple[str, Path]],
    project_label: str | None = None,
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
) -> str:
    """Produit la page Zensical d'un projet à partir des accesseurs générés.

    Args:
        types: Types compilés du projet.
        prefix: Préfixe commun des accesseurs.
        loader_path: Chargeur commun du projet.
        codegen_root: Racine des sorties, passée à ``codegen_load``.
        data_variables: Variables générées et fichiers JSON source.
        project_label: Libellé du projet, utilisé si aucun type n'est disponible.
        dynamic_accessor_name: Nom de l'accesseur dynamique.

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
        f'(codegen_load "{root_name}")',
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
    groups = accessor_groups(
        types,
        prefix=prefix,
        dynamic_accessor_name=dynamic_accessor_name,
    )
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


def workspace_manifest_text(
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
