"""Compilation d'un schéma JSON en un petit graphe de types.

Ce module ne produit pas de code AutoLISP : il transforme le schéma en objets
``TypeDef`` et ``Field``. Le module ``emitters`` se charge ensuite de les mettre
en forme.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Literal, TypeGuard, get_args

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

Separator = Literal[":", "_", "-"]
SEPARATORS = get_args(Separator)

Schema = dict[str, Any] | bool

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


def _has_type(schema: Schema, name: str) -> bool:
    """Indique si un schéma déclare explicitement un type donné."""
    if not isinstance(schema, dict):
        return False
    type_ = schema.get("type")
    return type_ == name or (isinstance(type_, list) and name in type_)


def is_object_schema(schema: Any) -> TypeGuard[dict[str, Any]]:
    """Indique si un nœud de schéma décrit un objet JSON."""
    if not isinstance(schema, dict):
        return False
    if schema.get("type") is not None:
        return _has_type(schema, "object")
    return isinstance(schema.get("properties"), dict)


def is_array_schema(schema: Any) -> TypeGuard[dict[str, Any]]:
    """Indique si un nœud de schéma décrit un tableau JSON."""
    if not isinstance(schema, dict):
        return False
    if schema.get("type") is not None:
        return _has_type(schema, "array")
    return "items" in schema


def _title(schema: Schema) -> str | None:
    """Retourne le titre nettoyé d'un schéma, s'il existe."""
    if isinstance(schema, dict):
        title = schema.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
    return None


def _description(schema: Schema) -> str | None:
    """Retourne la description nettoyée d'un schéma, si elle existe."""
    if isinstance(schema, dict):
        description = schema.get("description")
        if isinstance(description, str) and description.strip():
            return description.strip()
    return None


def _ref_tail(ref: str) -> str:
    """Retourne le dernier composant d'une référence JSON."""
    return ref.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~")


def _specification(schema: Schema):
    """Choisit la spécification ``referencing`` correspondant au brouillon."""
    uri = str(schema.get("$schema", "")) if isinstance(schema, dict) else ""
    for marker, specification in _SPECIFICATIONS:
        if marker in uri:
            return specification
    return DRAFT202012


# ---------------------------------------------------------------------------
# Modèle intermédiaire
# ---------------------------------------------------------------------------


@dataclass
class Field:
    """Une propriété d'objet, avec ce qu'il faut pour générer un accesseur."""

    key: str
    name: str
    schema: Schema
    description: str | None = None
    ref: TypeDef | None = None
    item_ref: TypeDef | None = None


@dataclass
class TypeDef:
    """Un schéma nommé : racine, entrée de ``$defs`` ou type synthétique."""

    name: str
    display: str
    schema: Schema
    description: str | None = None
    fields: list[Field] = field(default_factory=list)
    item_ref: TypeDef | None = None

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
        schema: Schema,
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

    def build(self) -> list[TypeDef]:
        """Retourne les types dans l'ordre d'émission."""
        root_name = self._reserve_root_name()
        self._register_defs()
        self._register_root(root_name)

        while self.pending:
            self._process_type(self.pending.pop(0))

        return self.types

    # -- Découverte des types ------------------------------------------------

    def _reserve_root_name(self) -> str | None:
        """Réserve le nom de la racine avant les définitions."""
        if not isinstance(self.schema, dict):
            return None
        if isinstance(self.schema.get("$ref"), str):
            return None
        if not (is_object_schema(self.schema) or is_array_schema(self.schema)):
            return None

        title = _title(self.schema)
        return unique(
            identifier(title or "root", self.separator),
            self.used_type_names,
            self.separator,
        )

    def _iter_defs(self) -> Iterator[tuple[str, Schema]]:
        """Énumère les entrées nommées de ``$defs`` et ``definitions``."""
        if not isinstance(self.schema, dict):
            return
        for container in ("$defs", "definitions"):
            defs = self.schema.get(container)
            if isinstance(defs, dict):
                for key, subschema in defs.items():
                    if isinstance(key, str):
                        yield key, subschema

    def _register_defs(self) -> None:
        """Enregistre les entrées de ``$defs`` et ``definitions``."""
        for key, subschema in self._iter_defs():
            self._create_type(
                subschema,
                name=unique(
                    identifier(key, self.separator),
                    self.used_type_names,
                    self.separator,
                ),
                display=self._display_name(subschema, key),
            )

    def _register_root(self, root_name: str | None) -> None:
        """Enregistre le schéma racine, ou le type qu'il référence."""
        if not isinstance(self.schema, dict):
            return

        title = _title(self.schema)
        ref = self.schema.get("$ref")

        if isinstance(ref, str):
            root = self._type_for_ref(
                ref,
                name_hint=title or _ref_tail(ref) or "root",
                display_hint=title,
            )
            self._move_to_front(root)
            return

        if is_object_schema(self.schema) or is_array_schema(self.schema):
            assert root_name is not None
            root = self._create_type(
                self.schema,
                name=root_name,
                display=title or "Root",
            )
            self._move_to_front(root)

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
        if not isinstance(td.schema, dict):
            return
        properties = td.schema.get("properties")
        if not isinstance(properties, dict):
            return

        used_field_names: set[str] = set()
        for key, prop in properties.items():
            if not isinstance(key, str):
                continue
            td.fields.append(self._make_field(td, key, prop, used_field_names))

    def _make_field(
        self,
        td: TypeDef,
        key: str,
        prop: Schema,
        used_field_names: set[str],
    ) -> Field:
        """Crée un champ et résout le type associé si nécessaire."""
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
        name_hint = td.name + self.separator + field_name

        if isinstance(prop, dict) and isinstance(prop.get("$ref"), str):
            field.ref = self._type_for_ref(prop["$ref"], name_hint=name_hint)
            field.description = _description(prop) or field.ref.description
        elif is_object_schema(prop):
            field.ref = self._ensure_type(
                prop,
                name_hint=name_hint,
                display_hint=self._display_name(prop, f"{td.display}{pascal(key)}"),
            )
        elif is_array_schema(prop):
            field.item_ref = self._item_ref_for(
                prop.get("items"),
                name_hint=name_hint + self.separator + "item",
                display_hint=f"{td.display}{pascal(key)}Item",
            )

        return field

    def _process_items(self, td: TypeDef) -> None:
        """Crée le type des éléments d'un tableau nommé."""
        if not isinstance(td.schema, dict):
            return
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
            return self._type_for_ref(items["$ref"], name_hint=name_hint)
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

    def _existing_type(self, schema: Schema) -> TypeDef | None:
        """Retourne le type déjà associé à un schéma, s'il existe."""
        if not isinstance(schema, dict):
            return None
        return self.by_schema_id.get(id(schema))

    def _create_type(self, schema: Schema, *, name: str, display: str) -> TypeDef:
        """Crée un type, ou retourne celui déjà associé au même schéma."""
        existing = self._existing_type(schema)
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
        schema: Schema,
        *,
        name_hint: str,
        display_hint: str | None = None,
    ) -> TypeDef:
        """Retourne ou crée un type pour un schéma donné."""
        existing = self._existing_type(schema)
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

    def _type_for_ref(
        self,
        ref: str,
        *,
        name_hint: str,
        display_hint: str | None = None,
    ) -> TypeDef:
        """Résout une référence puis retourne ou crée son type."""
        target = self._resolve(ref)
        return self._ensure_type(
            target,
            name_hint=name_hint,
            display_hint=display_hint or self._display_name(target, _ref_tail(ref)),
        )

    def _resolve(self, ref: str) -> Schema:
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

    def _display_name(self, schema: Schema, fallback: str) -> str:
        """Choisit un nom lisible pour un type."""
        return _title(schema) or pascal(fallback) or "Value"
