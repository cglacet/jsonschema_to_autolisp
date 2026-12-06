"""Génération du chargeur AutoLISP."""

from __future__ import annotations

from pathlib import Path

from .emitters import _inline_text, _lisp_string
from .paths import project_relative, relative_path
from .version import __version__, repository_hash

LOADER_NAME = "codegen_loader.lsp"
LOADER_FUNCTION = "codegen_load"
LOADER_DIR_FUNCTION = "codegen_load_dir"


def loader_text(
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
    ``.lsp`` sauf lui-même, puis charge le dossier de données. Dans chaque
    dossier, ``index.lsp`` est chargé en dernier : ses fonctions de lecture par
    ID remplacent ainsi les définitions factices des fichiers de données.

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
    data_relative = relative_path(data_dir, codegen_root)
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
            f"(defun {LOADER_DIR_FUNCTION} "
            "(dossier / charge sous_dossier fichier index_fichier)",
            "  (setq charge nil)",
            "  (setq index_fichier nil)",
            '  (foreach fichier (vl-directory-files dossier "*.lsp" 1)',
            '    (if (equal (strcase fichier) "INDEX.LSP")',
            "      (setq index_fichier fichier)",
            f'      (if (not (equal (strcase fichier) "{loader_name}"))',
            "        (progn",
            '          (load (strcat dossier "/" fichier))',
            "          (setq charge T)",
            "        )",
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
            "  (if index_fichier",
            "    (progn",
            '      (load (strcat dossier "/" index_fichier))',
            "      (setq charge T)",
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
