"""Conversion de données JSON en littéraux AutoLISP."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

from .emitters import _inline_text, _lisp_string
from .names import DEFAULT_DATA_PREFIX, identifier, validate_data_prefix
from .version import __version__, repository_hash

DEFAULT_ENCODING = "utf-8"
DEFAULT_DATA_LIST_PREFIX = "liste_donnees:"
DEFAULT_DATA_DICT_PREFIX = "dico_donnees:"
DEFAULT_DATA_ID_FIELD = "id"

# Les symboles AutoLISP acceptent beaucoup de ponctuation, mais pas les
# séparateurs de liste, les espaces ni les caractères de contrôle.
_SYMBOL_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_:<>*+/%=!$-]*$")
_RESERVED_KEYS = {"nil", "t"}
_ESCAPABLE_CONTROLS = {"\t", "\n", "\r"}


def _is_symbol_key(key: str) -> bool:
    """Indique si une clé JSON peut être écrite comme symbole AutoLISP."""
    return bool(_SYMBOL_KEY.fullmatch(key)) and key.casefold() not in _RESERVED_KEYS


def _object_uses_symbols(value: dict[str, Any]) -> bool:
    """Décide si toutes les clés d'un objet peuvent être des symboles.

    Les symboles AutoLISP sont insensibles à la casse. Si deux clés ne diffèrent
    que par la casse, l'objet utilise des clés chaînes pour préserver les
    données.
    """
    keys = list(value)
    return all(_is_symbol_key(key) for key in keys) and len(
        {key.casefold() for key in keys}
    ) == len(keys)


def _string_literal(value: str) -> str:
    """Échappe une chaîne et refuse les caractères non représentables.

    Args:
        value: Chaîne JSON.

    Returns:
        Le littéral AutoLISP correspondant.

    Raises:
        ValueError: Si la chaîne contient un caractère de contrôle ou un
            surrogat non représentable.
    """
    if any(
        unicodedata.category(char) in {"Cc", "Cs"} and char not in _ESCAPABLE_CONTROLS
        for char in value
    ):
        raise ValueError(
            "une chaîne JSON contient un caractère de contrôle ou un "
            "surrogat non représentable en AutoLISP"
        )
    return _lisp_string(value)


def _key_to_lisp(key: str, symbols: bool) -> str:
    """Retourne une clé sous forme de symbole ou de chaîne AutoLISP."""
    return key if symbols else _string_literal(key)


def data_variable_name(
    source_name: str,
    *,
    prefix: str = DEFAULT_DATA_PREFIX,
    global_data: bool = True,
) -> str:
    """Construit le nom de variable d'un fichier de données.

    Args:
        source_name: Nom ou chemin du fichier source.
        prefix: Préfixe de la variable.
        global_data: Ajouter les étoiles des variables globales AutoLISP.

    Returns:
        Le nom de variable AutoLISP.

    Raises:
        ValueError: Si le préfixe est invalide.

    Example:
        ```python
        >>> data_variable_name("x.json")
        '*donnee:x*'
        ```
    """
    prefix = validate_data_prefix(prefix)
    stem = Path(source_name).stem or "data"
    variable = f"{prefix}{identifier(stem)}"
    if global_data:
        return f"*{variable}*"
    if variable.casefold() in _RESERVED_KEYS:
        return "n" + variable
    return variable


def data_list_variable_name(
    type_name: str,
    *,
    prefix: str = DEFAULT_DATA_LIST_PREFIX,
    global_data: bool = True,
) -> str:
    """Construit le nom de la liste des données d'un type.

    Args:
        type_name: Nom AutoLISP du type racine.
        prefix: Préfixe de la liste.
        global_data: Ajouter les étoiles des variables globales AutoLISP.

    Returns:
        Le nom de variable AutoLISP.

    Raises:
        ValueError: Si le préfixe est invalide.

    Example:
        ```python
        >>> data_list_variable_name("person")
        '*liste_donnees:person*'
        ```
    """
    prefix = validate_data_prefix(prefix)
    variable = f"{prefix}{identifier(type_name)}"
    if global_data:
        return f"*{variable}*"
    if variable.casefold() in _RESERVED_KEYS:
        return "n" + variable
    return variable


def data_dict_variable_name(
    type_name: str,
    *,
    prefix: str = DEFAULT_DATA_DICT_PREFIX,
    global_data: bool = True,
) -> str:
    """Construit le nom du dictionnaire des données d'un type.

    Args:
        type_name: Nom AutoLISP du type racine.
        prefix: Préfixe du dictionnaire.
        global_data: Ajouter les étoiles des variables globales AutoLISP.

    Returns:
        Le nom de variable AutoLISP.

    Raises:
        ValueError: Si le préfixe est invalide.

    Example:
        ```python
        >>> data_dict_variable_name("person")
        '*dico_donnees:person*'
        ```
    """
    prefix = validate_data_prefix(prefix)
    variable = f"{prefix}{identifier(type_name)}"
    if global_data:
        return f"*{variable}*"
    if variable.casefold() in _RESERVED_KEYS:
        return "n" + variable
    return variable


def _first_pair_wins(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Construit un objet JSON en conservant la première clé rencontrée.

    Args:
        pairs: Paires ``(clé, valeur)`` lues par :mod:`json`.

    Returns:
        Un dictionnaire sans doublon, où la première occurrence gagne.

    Example:
        ```python
        >>> _first_pair_wins([("a", 1), ("a", 2)])
        {'a': 1}
        ```
    """
    value: dict[str, object] = {}
    for key, item in pairs:
        value.setdefault(key, item)
    return value


def parse_json_data(text: str) -> object:
    """Lit une donnée JSON en respectant le contrat du projet.

    Args:
        text: Contenu JSON.

    Returns:
        La valeur JSON analysée.

    Raises:
        json.JSONDecodeError: Si le contenu n'est pas du JSON valide.

    Example:
        ```python
        >>> parse_json_data('{"a": 1, "a": 2}')
        {'a': 1}
        ```
    """
    return json.loads(text, object_pairs_hook=_first_pair_wins)


def to_lisp(value: object, depth: int = 0) -> str:
    """Convertit une valeur JSON en littéral AutoLISP.

    Args:
        value: Valeur issue de ``json.loads``.
        depth: Profondeur d'indentation courante.

    Returns:
        Une expression AutoLISP lisible.

    Raises:
        TypeError: Si la valeur n'est pas un type JSON.
        ValueError: Si un nombre flottant n'est pas fini, ou si une chaîne
            contient un caractère de contrôle ou un surrogat non représentable.

    Example:
        ```python
        >>> to_lisp({"name": "Alice", "active": True})
        '(\\n  (name . "Alice")\\n  (active . true)\\n)'
        ```
    """
    if isinstance(value, dict):
        if not value:
            return "()"
        symbols = _object_uses_symbols(value)
        indent = " " * depth
        child = " " * (depth + 2)
        pairs = []
        for key, item in value.items():
            rendered = to_lisp(item, depth + 2)
            pairs.append(f"{child}({_key_to_lisp(key, symbols)} . {rendered})")
        return "(\n" + "\n".join(pairs) + f"\n{indent})"

    if isinstance(value, list):
        if not value:
            return "()"
        rendered = [to_lisp(item, depth + 2) for item in value]
        if any("\n" in item for item in rendered):
            child = " " * (depth + 2)
            indent = " " * depth
            return (
                "(\n"
                + "\n".join(f"{child}{item}" for item in rendered)
                + f"\n{indent})"
            )
        return "(" + " ".join(rendered) + ")"

    return _atom_to_lisp(value)


def _atom_to_lisp(value: object) -> str:
    """Convertit un atome JSON en littéral AutoLISP."""
    if isinstance(value, str):
        return _string_literal(value)
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "null"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("les nombres JSON doivent être finis")
        return repr(value)
    raise TypeError(f"type JSON non pris en charge : {type(value).__name__}")


def convert_json_data(
    value: object,
    *,
    source_name: str = "data.json",
    source_modified_at: str | None = None,
    generated_at: str | None = None,
    command_line: str | None = None,
    data_prefix: str = DEFAULT_DATA_PREFIX,
    global_data: bool = True,
    link_target: str | None = None,
) -> str:
    """Convertit une valeur JSON en fichier AutoLISP complet.

    Args:
        value: Valeur issue de ``json.loads``.
        source_name: Nom affiché dans l'en-tête.
        source_modified_at: Date de modification de la source, ou ``None``.
        generated_at: Date de génération, ou ``None``.
        command_line: Commande complète à rappeler dans l'en-tête.
        data_prefix: Préfixe de la variable générée.
        global_data: Ajouter les étoiles et la ligne ``@Global``.
        link_target: Fonction exemple à référencer avec ``{@link ...}``.

    Returns:
        Le contenu du fichier AutoLISP, en-tête compris.

    Example:
        ```python
        >>> convert_json_data({"name": "Alice"}).splitlines()[0]
        ';;; Généré par jsonschema-to-autolisp. Ne pas modifier.'
        ```
    """
    variable = data_variable_name(
        source_name,
        prefix=data_prefix,
        global_data=global_data,
    )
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
    lines.extend(
        [
            ";;; Données JSON converties en AutoLISP.",
            f";;; Variable : {variable}",
        ]
    )
    if source_modified_at:
        lines.append(f";;; Date du JSON : {_inline_text(source_modified_at)}")
    if generated_at:
        lines.append(f";;; Date de génération : {_inline_text(generated_at)}")
    source = _inline_text(source_name)
    description = f"Données JSON issues de `{source}`."
    if link_target:
        description += (
            " Vous pouvez lire le contenu de cette variable grâce aux "
            f"fonctions de la forme {{@link {_inline_text(link_target)}}}"
        )
    if global_data:
        docstring = [";|", "  @Global", f"  {description}", "|;"]
        definition = f"(defun {variable} () nil)"
        assignment = f"(setq {variable} '{to_lisp(value)})"
        body = [*docstring, definition, "", "", assignment]
    else:
        docstring = [";|", f"  {description}", "|;"]
        assignment = f"(setq {variable} '{to_lisp(value)})"
        body = [*docstring, assignment]
    return "\n".join([*lines, "", *body]) + "\n"
