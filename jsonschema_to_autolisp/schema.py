"""Helpers d'inspection des nœuds JSON Schema."""

from __future__ import annotations

from typing import Any, TypeGuard

from referencing.jsonschema import (
    DRAFT3,
    DRAFT4,
    DRAFT6,
    DRAFT7,
    DRAFT201909,
    DRAFT202012,
    Specification,
)

Schema = dict[str, Any] | bool


def escape_pointer(value: str) -> str:
    """Échappe un segment de pointeur JSON.

    Args:
        value: Segment brut.

    Returns:
        Le segment compatible avec un pointeur JSON.
    """
    return value.replace("~", "~0").replace("/", "~1")


def pointer_append(base: str, *tokens: str) -> str:
    """Ajoute des segments à un pointeur JSON.

    Args:
        base: Pointeur de départ, par exemple ``#``.
        tokens: Segments à ajouter.

    Returns:
        Le pointeur complet, par exemple ``#/properties/name``.
    """
    return base + "".join(f"/{escape_pointer(token)}" for token in tokens)


_SPECIFICATIONS = (
    ("2020-12", DRAFT202012),
    ("2019-09", DRAFT201909),
    ("draft-07", DRAFT7),
    ("draft/07", DRAFT7),
    ("draft-06", DRAFT6),
    ("draft/06", DRAFT6),
    ("draft-04", DRAFT4),
    ("draft/04", DRAFT4),
    ("draft-03", DRAFT3),
    ("draft/03", DRAFT3),
)


def has_type(schema: Schema, name: str) -> bool:
    """Indique si un schéma déclare explicitement un type donné.

    Impact : guide la détection objet/tableau et donc les accesseurs émis.

    Args:
        schema: Nœud de schéma.
        name: Nom JSON du type recherché.

    Returns:
        ``True`` si ``type`` vaut ``name`` ou contient ``name``.
    """
    if not isinstance(schema, dict):
        return False
    type_ = schema.get("type")
    return type_ == name or (isinstance(type_, list) and name in type_)


def is_object_schema(schema: Any) -> TypeGuard[dict[str, Any]]:
    """Indique si un nœud de schéma décrit un objet JSON.

    Impact : décide si un type produit des accesseurs de propriétés.

    Args:
        schema: Valeur de schéma, éventuellement booléenne.

    Returns:
        ``True`` si le schéma décrit un objet.
    """
    if not isinstance(schema, dict):
        return False
    if schema.get("type") is not None:
        return has_type(schema, "object")
    return isinstance(schema.get("properties"), dict)


def is_array_schema(schema: Any) -> TypeGuard[dict[str, Any]]:
    """Indique si un nœud de schéma décrit un tableau JSON.

    Impact : déclenche la génération du type des éléments.

    Args:
        schema: Valeur de schéma, éventuellement booléenne.

    Returns:
        ``True`` si le schéma décrit un tableau.
    """
    if not isinstance(schema, dict):
        return False
    if schema.get("type") is not None:
        return has_type(schema, "array")
    return "items" in schema


def title(schema: Schema) -> str | None:
    """Retourne le titre nettoyé d'un schéma.

    Impact : alimente les noms de types et les titres de commentaires.

    Args:
        schema: Nœud de schéma.

    Returns:
        Le titre non vide, ou ``None``.
    """
    if isinstance(schema, dict):
        value = schema.get("title")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def description(schema: Schema) -> str | None:
    """Retourne la description nettoyée d'un schéma.

    Impact : alimente les titres et les descriptions générées.

    Args:
        schema: Nœud de schéma.

    Returns:
        La description non vide, ou ``None``.
    """
    if isinstance(schema, dict):
        value = schema.get("description")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def ref_tail(ref: str) -> str:
    """Retourne le dernier composant d'une référence JSON.

    Impact : fournit un nom de repli pour les ``$ref``.

    Args:
        ref: Référence JSON, par exemple ``#/$defs/Address``.

    Returns:
        Le dernier composant de la référence.

    Example:
        ```python
        >>> ref_tail("#/$defs/Address")
        'Address'
        ```
    """
    return ref.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~")


def specification(schema: Schema) -> Specification:
    """Choisit la spécification ``referencing`` correspondant au brouillon.

    Impact : choisit la sémantique de référence utilisée par le compilateur.

    Args:
        schema: Schéma racine, ou booléen.

    Returns:
        La spécification ``referencing`` correspondante.
    """
    uri = str(schema.get("$schema", "")) if isinstance(schema, dict) else ""
    for marker, spec in _SPECIFICATIONS:
        if marker in uri:
            return spec
    return DRAFT202012
