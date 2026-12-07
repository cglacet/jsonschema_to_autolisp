"""Normalisation des noms JSON en symboles AutoLISP."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

WORD_SEPARATOR = "_"
TYPE_SEPARATOR = ":"
ACCESS_SEPARATOR = "->"
DEFAULT_DATA_PREFIX = "donnee:"
DEFAULT_OPT_IS_NONE = "opt_is_none"
DEFAULT_OPT_IS_SOME = "opt_is_some"
DEFAULT_OPT_OR = "opt_or"
DEFAULT_OPT_EXPECT = "opt_expect"
DEFAULT_DYNAMIC_ACCESSOR_NAME = "get"

_FORBIDDEN_PREFIX = re.compile(r"""[\s().'";/:<>]""")
_DATA_PREFIX = re.compile(r"^[A-Za-z_][A-Za-z0-9_:<>+/%=!$-]*$")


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
            "point-virgule, slash, deux-points ni chevrons"
        )
    return prefix


def validate_dynamic_accessor_name(name: str) -> str:
    """Valide le nom d'un accesseur dynamique.

    Args:
        name: Nom brut, par exemple ``get``.

    Returns:
        Le nom inchangé s'il est valide.

    Raises:
        ValueError: Si le nom est vide, en majuscules ou mal formé.

    Impact : garantit que ``type->nom`` reste un symbole AutoLISP valide.
    """
    if not name:
        raise ValueError("le nom de l'accesseur dynamique ne peut pas être vide")
    if name != name.lower():
        raise ValueError("le nom de l'accesseur dynamique doit être en minuscules")
    return validate_prefix(name)


def validate_data_prefix(prefix: str) -> str:
    """Valide le préfixe des variables de données générées.

    Args:
        prefix: Préfixe brut, par exemple ``donnee:``.

    Returns:
        Le préfixe inchangé s'il est valide.

    Raises:
        ValueError: Si le préfixe ne forme pas un symbole AutoLISP valide.

    Example:
        ```python
        >>> validate_data_prefix("donnee:")
        'donnee:'
        ```
    """
    if not prefix:
        return prefix
    if not _DATA_PREFIX.fullmatch(prefix):
        raise ValueError(
            "préfixe de données invalide : utiliser un nom de symbole "
            "AutoLISP sans espace, astérisque, point, parenthèse, guillemet, "
            "apostrophe, point-virgule, slash ni chevrons"
        )
    return prefix


def reserve(base: str, used: dict[str, str], path: str) -> str:
    """Réserve un nom AutoLISP en refusant les collisions.

    Args:
        base: Nom souhaité.
        used: Noms déjà utilisés et pointeur JSON de leur origine. Modifié sur
            place.
        path: Pointeur JSON du nom demandé.

    Returns:
        ``base`` si le nom est disponible.

    Raises:
        ValueError: Si le nom est déjà utilisé.

    Impact : empêche deux fonctions ou deux types de porter le même nom.

    Example:
        ```python
        >>> used = {"person": "#/title"}
        >>> reserve("person", used, "#/$defs/Person")
        Traceback (most recent call last):
        ...
        ValueError: collision de nom AutoLISP : 'person' entre #/title et #/$defs/Person
        ```
    """
    if base in used:
        raise ValueError(
            f"collision de nom AutoLISP : {base!r} entre {used[base]} et {path}"
        )
    used[base] = path
    return base


@dataclass(frozen=True)
class OptNames:
    """Noms des helpers ``opt_*`` du runtime.

    Attributes:
        is_none: Nom du test d'absence.
        is_some: Nom du test de présence.
        or_: Nom du helper valeur ou défaut.
        expect: Nom du helper valeur ou erreur.

    Impact : ces noms sont globaux et ne reçoivent pas le préfixe runtime ;
    ils sont donc configurables séparément.
    """

    is_none: str = DEFAULT_OPT_IS_NONE
    is_some: str = DEFAULT_OPT_IS_SOME
    or_: str = DEFAULT_OPT_OR
    expect: str = DEFAULT_OPT_EXPECT

    def entries(self) -> tuple[tuple[str, str], ...]:
        """Retourne les noms avec leur clé de configuration.

        Returns:
            Des couples ``(clé, nom)`` dans l'ordre de déclaration.
        """
        return (
            ("opt_is_none", self.is_none),
            ("opt_is_some", self.is_some),
            ("opt_or", self.or_),
            ("opt_expect", self.expect),
        )

    def validate(self) -> None:
        """Vérifie la syntaxe et l'unicité des quatre noms.

        Raises:
            ValueError: Si un nom est vide, mal formé, réservé ou dupliqué.

        Impact : empêche deux helpers de porter le même symbole AutoLISP et
        réserve les noms au code généré.
        """
        seen: dict[str, str] = {}
        for key, name in self.entries():
            if not name:
                raise ValueError(f"{key} : le nom de fonction ne peut pas être vide")
            if name != name.lower():
                raise ValueError(f"{key} : le nom de fonction doit être en minuscules")
            validate_prefix(name)
            folded = name.casefold()
            if folded in {"nil", "t"}:
                raise ValueError(f"{key} : {name!r} est un symbole AutoLISP réservé")
            previous = seen.get(folded)
            if previous is not None:
                raise ValueError(
                    f"collision entre les helpers optionnels : {previous} et {key}"
                )
            seen[folded] = key
