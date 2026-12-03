"""Compilation d'un schéma JSON en un petit graphe de types.

Ce module ne produit pas de code AutoLISP : il transforme le schéma en objets
``TypeDef`` et ``Field``. Le module ``emitters`` se charge ensuite de les mettre
en forme.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from jsonschema import validators
from referencing import Registry, Resource
from referencing.jsonschema import (
    DRAFT3,
    DRAFT4,
    DRAFT6,
    DRAFT7,
    DRAFT201909,
    DRAFT202012,
)

SEPARATORS = (":", "_", "-")


# ---------------------------------------------------------------------------
# Noms
# ---------------------------------------------------------------------------


def _split_words(value: str) -> list[str]:
    """Découpe un nom JSON en mots minuscules.

    Gère camelCase, PascalCase, les acronymes, les espaces, les accents et les
    caractères de ponctuation.
    """
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", value)
    return [part.lower() for part in re.split(r"[^0-9A-Za-z]+", value) if part]


def identifier(value: str, separator: str = ":") -> str:
    """Transforme un nom JSON en composant de symbole AutoLISP."""
    if separator not in SEPARATORS:
        raise ValueError(f"séparateur non pris en charge : {separator!r}")

    words = _split_words(value) or ["unnamed"]
    result = separator.join(words)
    if result[0].isdigit():
        result = "n" + result
    return result


def pascal(value: str) -> str:
    """Retourne un nom lisible en PascalCase."""
    return "".join(word.capitalize() for word in _split_words(value)) or "Value"


def unique(base: str, used: set[str], separator: str = ":") -> str:
    """Retourne ``base`` ou ``base<sep>2``, ``base<sep>3``, ... si déjà utilisé."""
    candidate = base
    counter = 2
    while candidate in used:
        candidate = f"{base}{separator}{counter}"
        counter += 1
    used.add(candidate)
    return candidate


# ---------------------------------------------------------------------------
# Schéma
# ---------------------------------------------------------------------------


def is_object_schema(schema: Any) -> bool:
    """Indique si un nœud de schéma décrit un objet JSON."""
    if not isinstance(schema, dict):
        return False
    type_ = schema.get("type")
    if type_ is not None:
        return type_ == "object" or (
            isinstance(type_, list) and "object" in type_
        )
    return isinstance(schema.get("properties"), dict)


def is_array_schema(schema: Any) -> bool:
    """Indique si un nœud de schéma décrit un tableau JSON."""
    if not isinstance(schema, dict):
        return False
    type_ = schema.get("type")
    if type_ is not None:
        return type_ == "array" or (
            isinstance(type_, list) and "array" in type_
        )
    return "items" in schema


def _title(schema: Any) -> str | None:
    """Retourne le titre nettoyé d'un schéma, s'il existe."""
    if isinstance(schema, dict):
        title = schema.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
    return None


def _description(schema: Any) -> str | None:
    """Retourne la description nettoyée d'un schéma, si elle existe."""
    if isinstance(schema, dict):
        description = schema.get("description")
        if isinstance(description, str) and description.strip():
            return description.strip()
    return None


def _ref_tail(ref: str) -> str:
    """Retourne le dernier composant d'une référence JSON."""
    return ref.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~")


def _specification(schema: Any):
    """Choisit la spécification ``referencing`` correspondant au brouillon."""
    uri = str(schema.get("$schema", "")) if isinstance(schema, dict) else ""
    if "2020-12" in uri:
        return DRAFT202012
    if "2019-09" in uri:
        return DRAFT201909
    if "draft-07" in uri or "draft/07" in uri:
        return DRAFT7
    if "draft-06" in uri or "draft/06" in uri:
        return DRAFT6
    if "draft-04" in uri or "draft/04" in uri:
        return DRAFT4
    if "draft-03" in uri or "draft/03" in uri:
        return DRAFT3
    return DRAFT202012


# ---------------------------------------------------------------------------
# Modèle intermédiaire
# ---------------------------------------------------------------------------


@dataclass
class Field:
    """Une propriété d'objet, avec ce qu'il faut pour générer un accesseur."""

    key: str
    name: str
    schema: Any
    description: str | None = None
    ref: "TypeDef | None" = None
    item_ref: "TypeDef | None" = None


@dataclass
class TypeDef:
    """Un schéma nommé : racine, entrée de ``$defs`` ou type synthétique."""

    name: str
    display: str
    schema: Any
    description: str | None = None
    fields: list[Field] = field(default_factory=list)
    item_ref: "TypeDef | None" = None

    @property
    def is_object(self) -> bool:
        """Indique si ce type doit produire des accesseurs de propriétés."""
        return is_object_schema(self.schema)


# ---------------------------------------------------------------------------
# Compilation
# ---------------------------------------------------------------------------


class SchemaCompiler:
    """Construit le graphe de types à partir d'un document JSON Schema."""

    def __init__(
        self,
        schema: Any,
        *,
        separator: str = ":",
        base_uri: str = "urn:root",
    ) -> None:
        """Valide le schéma et prépare la résolution des références."""
        validators.validator_for(schema).check_schema(schema)

        self.schema = schema
        self.separator = separator

        resource = Resource.from_contents(
            schema,
            default_specification=_specification(schema),
        )
        self.resolver = Registry().with_resource(base_uri, resource).resolver(base_uri)

        self.types: list[TypeDef] = []
        self.pending: list[TypeDef] = []
        self.by_schema_id: dict[int, TypeDef] = {}
        self.used_type_names: set[str] = set()
        self.root: TypeDef | None = None
        self.root_name: str | None = None

    def build(self) -> list[TypeDef]:
        """Retourne les types dans l'ordre d'émission."""
        self._reserve_root_name()
        self._register_defs()
        self._register_root()

        index = 0
        while index < len(self.pending):
            self._process_type(self.pending[index])
            index += 1

        return self.types

    # -- Découverte des types ------------------------------------------------

    def _reserve_root_name(self) -> None:
        """Réserve le nom de la racine avant les définitions."""
        if not isinstance(self.schema, dict):
            return
        if isinstance(self.schema.get("$ref"), str):
            return
        if not (is_object_schema(self.schema) or is_array_schema(self.schema)):
            return

        title = _title(self.schema)
        self.root_name = unique(
            identifier(title or "root", self.separator),
            self.used_type_names,
            self.separator,
        )

    def _register_defs(self) -> None:
        """Enregistre les entrées de ``$defs`` et ``definitions``."""
        if not isinstance(self.schema, dict):
            return

        for container in ("$defs", "definitions"):
            defs = self.schema.get(container)
            if not isinstance(defs, dict):
                continue

            for key, subschema in defs.items():
                if not isinstance(key, str):
                    continue
                self._create_type(
                    subschema,
                    name=unique(
                        identifier(key, self.separator),
                        self.used_type_names,
                        self.separator,
                    ),
                    display=self._display_name(subschema, key),
                )

    def _register_root(self) -> None:
        """Enregistre le schéma racine, ou le type qu'il référence."""
        if not isinstance(self.schema, dict):
            return

        title = _title(self.schema)
        ref = self.schema.get("$ref")

        if isinstance(ref, str):
            target = self._resolve(ref)
            self.root = self._ensure_type(
                target,
                name_hint=title or _ref_tail(ref) or "root",
                display_hint=title or self._display_name(target, _ref_tail(ref)),
            )
            self._move_to_front(self.root)
            return

        if is_object_schema(self.schema) or is_array_schema(self.schema):
            self.root = self._create_type(
                self.schema,
                name=self.root_name
                or unique(
                    identifier(title or "root", self.separator),
                    self.used_type_names,
                    self.separator,
                ),
                display=title or "Root",
            )
            self._move_to_front(self.root)

    # -- Traitement des types ------------------------------------------------

    def _process_type(self, td: TypeDef) -> None:
        """Ajoute les champs ou les éléments d'un type."""
        if not isinstance(td.schema, dict):
            return
        if td.is_object:
            self._process_fields(td)
        if is_array_schema(td.schema):
            self._process_items(td)

    def _process_fields(self, td: TypeDef) -> None:
        """Crée les champs d'un type objet."""
        properties = td.schema.get("properties")
        if not isinstance(properties, dict):
            return

        used_field_names: set[str] = set()
        for key, prop in properties.items():
            if not isinstance(key, str):
                continue

            field_name = unique(
                identifier(key, self.separator),
                used_field_names,
                self.separator,
            )
            field = Field(
                key=key,
                name=field_name,
                schema=prop,
                description=_description(prop),
            )

            if isinstance(prop, dict) and isinstance(prop.get("$ref"), str):
                ref = prop["$ref"]
                target = self._resolve(ref)
                field.ref = self._ensure_type(
                    target,
                    name_hint=td.name + self.separator + field_name,
                    display_hint=self._display_name(target, _ref_tail(ref)),
                )
                field.description = _description(prop) or _description(target)
            elif is_object_schema(prop):
                field.ref = self._ensure_type(
                    prop,
                    name_hint=td.name + self.separator + field_name,
                    display_hint=self._display_name(
                        prop, f"{td.display}{pascal(key)}"
                    ),
                )
            elif is_array_schema(prop) and isinstance(prop, dict):
                field.item_ref = self._item_ref_for(
                    prop.get("items"),
                    name_hint=(
                        td.name
                        + self.separator
                        + field_name
                        + self.separator
                        + "item"
                    ),
                    display_hint=f"{td.display}{pascal(key)}Item",
                )

            td.fields.append(field)

    def _process_items(self, td: TypeDef) -> None:
        """Crée le type des éléments d'un tableau nommé."""
        td.item_ref = self._item_ref_for(
            td.schema.get("items"),
            name_hint=td.name + self.separator + "item",
            display_hint=f"{td.display}Item",
        )

    def _item_ref_for(
        self,
        items: Any,
        *,
        name_hint: str,
        display_hint: str,
    ) -> TypeDef | None:
        """Retourne le type des éléments d'un tableau, si utile."""
        if not isinstance(items, dict):
            return None

        if isinstance(items.get("$ref"), str):
            ref = items["$ref"]
            target = self._resolve(ref)
            return self._ensure_type(
                target,
                name_hint=name_hint,
                display_hint=self._display_name(target, _ref_tail(ref)),
            )

        if is_object_schema(items):
            return self._ensure_type(
                items,
                name_hint=name_hint,
                display_hint=self._display_name(items, display_hint),
            )

        return None

    # -- Utilitaires ---------------------------------------------------------

    def _move_to_front(self, td: TypeDef) -> None:
        """Place un type en tête de la liste d'émission."""
        for index, item in enumerate(self.types):
            if item is td:
                del self.types[index]
                break
        self.types.insert(0, td)

    def _create_type(self, schema: Any, *, name: str, display: str) -> TypeDef:
        """Crée un type, ou retourne celui déjà associé au même schéma."""
        if isinstance(schema, dict):
            existing = self.by_schema_id.get(id(schema))
            if existing is not None:
                return existing

        td = TypeDef(
            name=name,
            display=display,
            schema=schema,
            description=_description(schema),
        )
        if isinstance(schema, dict):
            self.by_schema_id[id(schema)] = td
        self.types.append(td)
        self.pending.append(td)
        return td

    def _ensure_type(
        self,
        schema: Any,
        *,
        name_hint: str,
        display_hint: str | None = None,
    ) -> TypeDef:
        """Retourne ou crée un type pour un schéma donné."""
        if isinstance(schema, dict):
            existing = self.by_schema_id.get(id(schema))
            if existing is not None:
                return existing

        return self._create_type(
            schema,
            name=unique(
                identifier(name_hint, self.separator),
                self.used_type_names,
                self.separator,
            ),
            display=display_hint or self._display_name(schema, name_hint),
        )

    def _resolve(self, ref: str) -> Any:
        """Suit une chaîne de ``$ref`` et retourne le schéma final."""
        seen: set[tuple[str, int]] = set()
        current = ref

        while True:
            try:
                target = self.resolver.lookup(current).contents
            except Exception as exc:  # pragma: no cover - message de la librairie
                raise ValueError(f"référence introuvable {current!r} : {exc}") from exc

            key = (current, id(target))
            if key in seen:
                raise ValueError(f"référence circulaire : {current!r}")
            seen.add(key)

            if isinstance(target, dict) and isinstance(target.get("$ref"), str):
                current = target["$ref"]
                continue
            return target

    def _display_name(self, schema: Any, fallback: str) -> str:
        """Choisit un nom lisible pour un type."""
        return _title(schema) or pascal(fallback) or "Value"
