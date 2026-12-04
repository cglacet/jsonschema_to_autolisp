"""Normalisation des noms JSON en symboles AutoLISP."""

from __future__ import annotations

import re
import unicodedata
from typing import Literal, get_args

Separator = Literal[":", "->", "_", "-"]
SEPARATORS = get_args(Separator)

_FORBIDDEN_PREFIX = re.compile(r"""[\s().'";/]""")


def _split_words(value: str) -> list[str]:
    """Découpe un nom JSON en mots minuscules.

    Impact : détermine les mots utilisés dans tous les noms générés.

    Gère camelCase, PascalCase, les acronymes, les espaces, les accents et les
    caractères de ponctuation.

    Args:
        value: Nom JSON à découper.

    Returns:
        Liste des mots normalisés, sans accents.
    """
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", value)
    return [part.lower() for part in re.split(r"[^0-9A-Za-z]+", value) if part]


def identifier(value: str, separator: str = ":") -> str:
    """Transforme un nom JSON en composant de symbole AutoLISP.

    Impact : produit les composants des noms d'accesseurs et de types
    via [`_split_words`][jsonschema_to_autolisp.names._split_words].

    Args:
        value: Nom JSON d'origine.
        separator: Séparateur utilisé entre les mots.

    Returns:
        Un composant de symbole compatible avec AutoLISP.

    Raises:
        ValueError: Si le séparateur n'est pas pris en charge.

    Example:
        ```python
        >>> identifier("deletedAt", ":")
        'deleted:at'
        ```
    """
    if separator not in SEPARATORS:
        raise ValueError(f"séparateur non pris en charge : {separator!r}")

    words = _split_words(value) or ["unnamed"]
    result = separator.join(words)
    if result[0].isdigit():
        result = "n" + result
    return result


def pascal(value: str) -> str:
    """Retourne un nom lisible en PascalCase.

    Impact : produit les noms lisibles des types synthétiques.

    Args:
        value: Nom JSON d'origine.

    Returns:
        Nom en PascalCase, ou ``"Value"`` si le nom est vide.

    Example:
        ```python
        >>> pascal("personAddress")
        'PersonAddress'
        ```
    """
    return "".join(word.capitalize() for word in _split_words(value)) or "Value"


def validate_prefix(prefix: str) -> str:
    """Valide un préfixe de fonction AutoLISP.

    Impact : garantit que le préfixe CLI forme un symbole AutoLISP valide.

    Args:
        prefix: Préfixe brut fourni par l'utilisateur.

    Returns:
        Le préfixe inchangé s'il est valide.

    Raises:
        ValueError: Si le préfixe commence par un chiffre ou contient un
            caractère interdit dans un symbole AutoLISP.

    Example:
        ```python
        >>> validate_prefix("schme_")
        'schme_'
        ```
    """
    if not prefix:
        return prefix
    if prefix[0].isdigit() or _FORBIDDEN_PREFIX.search(prefix):
        raise ValueError(
            "préfixe invalide : utiliser un nom de symbole AutoLISP "
            "sans espace, point, parenthèse, guillemet, apostrophe, "
            "point-virgule ni slash"
        )
    return prefix


def unique(base: str, used: set[str], separator: str = ":") -> str:
    """Retourne un nom unique en ajoutant un suffixe numérique si nécessaire.

    Impact : suffixe les collisions au lieu d'écraser un accesseur
    produit par [`identifier`][jsonschema_to_autolisp.names.identifier].

    Args:
        base: Nom souhaité.
        used: Ensemble des noms déjà utilisés. Il est modifié sur place.
        separator: Séparateur utilisé avant le numéro.

    Returns:
        ``base`` ou ``base<sep>2``, ``base<sep>3``, etc.

    Example:
        ```python
        >>> used = {"person"}
        >>> unique("person", used, ":")
        'person:2'
        ```
    """
    candidate = base
    counter = 2
    while candidate in used:
        candidate = f"{base}{separator}{counter}"
        counter += 1
    used.add(candidate)
    return candidate
