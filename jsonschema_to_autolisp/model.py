"""Modèle intermédiaire produit par le compilateur."""

from __future__ import annotations

from dataclasses import dataclass, field

from .schema import Schema, is_object_schema


@dataclass
class Field:
    """Une propriété d'objet et le type qu'elle référence.

    Impact : chaque ``Field`` produit un accesseur dans
    [`_emit_accessor`][jsonschema_to_autolisp.emitters._emit_accessor].

    Attributes:
        key: Clé JSON d'origine.
        name: Nom normalisé utilisé dans le symbole AutoLISP.
        schema: Nœud de schéma de la propriété.
        description: Description destinée à la documentation.
        ref: Type de la propriété, si elle référence un objet.
        item_ref: Type des éléments, si la propriété est un tableau.
    """

    key: str
    name: str
    schema: Schema
    description: str | None = None
    ref: TypeDef | None = None
    item_ref: TypeDef | None = None


@dataclass
class TypeDef:
    """Un schéma nommé : racine, entrée de ``$defs`` ou type synthétique.

    Impact : chaque ``TypeDef`` produit un groupe d'accesseurs via
    [`_emit_type`][jsonschema_to_autolisp.emitters._emit_type].

    Attributes:
        name: Nom normalisé utilisé dans les symboles AutoLISP.
        display: Nom lisible pour la documentation.
        schema: Nœud de schéma d'origine.
        description: Description destinée à la documentation.
        json_path: Pointeur JSON du schéma d'origine.
        path: Clés JSON à traverser depuis l'objet parent.
        parent_display: Nom lisible de l'objet attendu par les accesseurs parent.
        fields: Propriétés du type lorsqu'il décrit un objet.
        item_ref: Type des éléments lorsqu'il décrit un tableau.
        additional_ref: Type des valeurs de ``additionalProperties``, si connu.
    """

    name: str
    display: str
    schema: Schema
    description: str | None = None
    json_path: str = "#"
    path: list[str] = field(default_factory=list)
    parent_display: str = ""
    fields: list[Field] = field(default_factory=list)
    item_ref: TypeDef | None = None
    additional_ref: TypeDef | None = None

    @property
    def is_object(self) -> bool:
        """Indique si ce type doit produire des accesseurs de propriétés.

        Returns:
            ``True`` si le schéma sous-jacent décrit un objet.
        """
        return is_object_schema(self.schema)
