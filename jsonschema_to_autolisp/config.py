"""Chargement de la configuration ``codegen.toml``."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CONFIG_NAME = "codegen.toml"

_STRING_KEYS = {
    "source",
    "schema_output",
    "data_output",
    "docs_output",
    "runtime_output",
    "prefix",
    "runtime_prefix",
    "opt_is_none",
    "opt_is_some",
    "opt_or",
    "opt_expect",
    "functions_output",
    "dynamic_accessor_name",
    "encoding",
    "data_prefix",
    "data_list_prefix",
    "data_dict_prefix",
    "data_id_field",
}
_BOOL_KEYS = {
    "global_data",
    "missing_as_nil",
    "null_as_nil",
    "include_command",
    "include_schema",
    "source_date",
    "generated_at",
    "quiet",
}
_KEYS = _STRING_KEYS | _BOOL_KEYS


@dataclass(frozen=True)
class CodegenConfig:
    """Options lues dans ``codegen.toml``.

    Tous les champs sont optionnels : ``None`` signifie que la clé est absente
    et que la valeur par défaut de la CLI s'applique.

    Attributes:
        source: Répertoire du projet ou du workspace.
        schema_output: Répertoire des accesseurs.
        data_output: Répertoire des données.
        docs_output: Répertoire des manifestes.
        runtime_output: Fichier ou répertoire du runtime.
        prefix: Préfixe des accesseurs.
        runtime_prefix: Préfixe des helpers runtime.
        opt_is_none: Nom du helper qui teste l'absence.
        opt_is_some: Nom du helper qui teste la présence.
        opt_or: Nom du helper valeur ou défaut.
        opt_expect: Nom du helper valeur ou erreur.
        functions_output: Fichier texte des fonctions générées.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
        encoding: Encodage des fichiers AutoLISP.
        data_prefix: Préfixe des variables de données.
        data_list_prefix: Préfixe de la liste des données.
        data_dict_prefix: Préfixe du dictionnaire des données.
        data_id_field: Champ JSON utilisé comme identifiant.
        global_data: Utiliser des variables globales étoilées.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.
        include_command: Inclure la commande dans les fichiers générés.
        include_schema: Inclure le schéma dans les accesseurs.
        source_date: Inclure les dates de modification.
        generated_at: Inclure la date de génération.
        quiet: Désactiver la progression et le résumé.
    """

    source: str | None = None
    schema_output: str | None = None
    data_output: str | None = None
    docs_output: str | None = None
    runtime_output: str | None = None
    prefix: str | None = None
    runtime_prefix: str | None = None
    opt_is_none: str | None = None
    opt_is_some: str | None = None
    opt_or: str | None = None
    opt_expect: str | None = None
    functions_output: str | None = None
    dynamic_accessor_name: str | None = None
    encoding: str | None = None
    data_prefix: str | None = None
    data_list_prefix: str | None = None
    data_dict_prefix: str | None = None
    data_id_field: str | None = None
    global_data: bool | None = None
    missing_as_nil: bool | None = None
    null_as_nil: bool | None = None
    include_command: bool | None = None
    include_schema: bool | None = None
    source_date: bool | None = None
    generated_at: bool | None = None
    quiet: bool | None = None


def resolve_config_path(explicit: str | None) -> Path | None:
    """Retourne le fichier de configuration à charger.

    Args:
        explicit: Chemin fourni avec ``--config``, ou ``None``.

    Returns:
        Le chemin du fichier à lire, ou ``None`` si aucun fichier n'est présent.

    Raises:
        ValueError: Si le fichier demandé explicitement est introuvable.
    """
    if explicit is not None:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise ValueError(f"fichier de configuration introuvable : {path}")
        return path

    default = Path(CONFIG_NAME)
    return default if default.is_file() else None


def load_codegen_config(path: Path) -> CodegenConfig:
    """Lit et valide un fichier ``codegen.toml``.

    Les chemins sont interprétés comme les arguments de la CLI : relativement au
    répertoire courant, pas au fichier de configuration.

    Args:
        path: Fichier TOML à lire.

    Returns:
        Les options présentes dans le fichier.

    Raises:
        ValueError: Si le fichier est invalide, contient une clé inconnue ou une
            valeur du mauvais type.
    """
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{path} : TOML invalide : {exc}") from exc
    except OSError as exc:
        raise ValueError(f"{path} : lecture impossible : {exc}") from exc

    unknown = sorted(set(data) - _KEYS)
    if unknown:
        names = ", ".join(unknown)
        raise ValueError(f"{path} : clé(s) inconnue(s) : {names}")

    values: dict[str, Any] = {}
    for key, value in data.items():
        if key in _STRING_KEYS:
            if not isinstance(value, str):
                raise ValueError(f"{path} : {key} doit être une chaîne")
            if (
                key
                in {
                    "source",
                    "schema_output",
                    "data_output",
                    "docs_output",
                    "runtime_output",
                    "data_id_field",
                    "opt_is_none",
                    "opt_is_some",
                    "opt_or",
                    "opt_expect",
                    "functions_output",
                    "dynamic_accessor_name",
                }
                and not value.strip()
            ):
                raise ValueError(f"{path} : {key} ne peut pas être vide")
            values[key] = value
        elif key in _BOOL_KEYS:
            if not isinstance(value, bool):
                raise ValueError(f"{path} : {key} doit être un booléen")
            values[key] = value

    return CodegenConfig(**values)
