"""Normalisation des noms JSON en symboles AutoLISP."""

from __future__ import annotations

import re
import unicodedata

WORD_SEPARATOR = "_"
TYPE_SEPARATOR = ":"
ACCESS_SEPARATOR = "->"

_FORBIDDEN_PREFIX = re.compile(r"""[\s().'";/:<>]""")


def _split_words(value: str) -> list[str]:
    """Découpe un nom JSON en mots minuscules.

    Gère camelCase, PascalCase, les acronymes, les espaces, les accents et les
    caractères de ponctuation.

    Args:
        value: Nom JSON à découper.

    Returns:
        Liste des mots normalisés, sans accents.

    Impact : détermine les mots utilisés dans tous les noms générés.
    """
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", value)
    return [part.lower() for part in re.split(r"[^0-9A-Za-z]+", value) if part]


def identifier(value: str) -> str:
    """Transforme un nom JSON en composant de symbole AutoLISP.

    Args:
        value: Nom JSON d'origine.

    Returns:
        Un composant de symbole compatible avec AutoLISP.

    Impact : produit les composants des noms d'accesseurs et de types
    via [`_split_words`][jsonschema_to_autolisp.names._split_words].

    Example:
        ```python
        >>> identifier("deletedAt")
        'deleted_at'
        ```
    """
    words = _split_words(value) or ["unnamed"]
    result = WORD_SEPARATOR.join(words)
    if result[0].isdigit():
        result = "n" + result
    return result


def pascal(value: str) -> str:
    """Retourne un nom lisible en PascalCase.

    Args:
        value: Nom JSON d'origine.

    Returns:
        Nom en PascalCase, ou ``"Value"`` si le nom est vide.

    Impact : produit les noms lisibles des types synthétiques.

    Example:
        ```python
        >>> pascal("personAddress")
        'PersonAddress'
        ```
    """
    return "".join(word.capitalize() for word in _split_words(value)) or "Value"


def validate_prefix(prefix: str) -> str:
    """Valide un préfixe de fonction AutoLISP.

    Args:
        prefix: Préfixe brut fourni par l'utilisateur.

    Returns:
        Le préfixe inchangé s'il est valide.

    Raises:
        ValueError: Si le préfixe commence par un chiffre ou contient un
            caractère interdit dans un symbole AutoLISP.

    Impact : garantit que le préfixe CLI forme un symbole AutoLISP valide.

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
            "point-virgule, slash, deux-points, chevron, ni signe inférieur"
        )
    return prefix


def unique(base: str, used: set[str]) -> str:
    """Vérifie qu'un nom AutoLISP est unique.

    Args:
        base: Nom souhaité.
        used: Ensemble des noms déjà utilisés. Il est modifié sur place.

    Returns:
        ``base`` si le nom est disponible.

    Raises:
        ValueError: Si le nom est déjà utilisé.

    Impact : empêche deux fonctions ou deux types de porter le même nom.

    Example:
        ```python
        >>> used = {"person"}
        >>> unique("person", used)
        Traceback (most recent call last):
        ...
        ValueError: collision de nom AutoLISP : 'person'
        ```
    """
    if base in used:
        raise ValueError(f"collision de nom AutoLISP : {base!r}")
    used.add(base)
    return base
