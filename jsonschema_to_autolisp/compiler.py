"""Compilation d'un JSON Schema en graphe de types AutoLISP."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from jsonschema import validators
from jsonschema.exceptions import SchemaError
from referencing import Registry, Resource
from referencing.exceptions import (
    NoSuchAnchor,
    NoSuchResource,
    PointerToNowhere,
    Unresolvable,
    Unretrievable,
)
from referencing.jsonschema import DRAFT202012

from .model import Field, TypeDef
from .names import TYPE_SEPARATOR, identifier, pascal, reserve
from .schema import (
    Schema,
    description,
    is_array_schema,
    is_object_schema,
    pointer_append,
    ref_tail,
)
from .schema import (
    title as schema_title,
)


def _retrieve_local(uri: str) -> Resource:
    """Charge un schéma local référencé par une URI ``file:``.

    Args:
        uri: URI demandée par ``referencing``.

    Returns:
        La ressource chargée et validée.

    Raises:
        Unretrievable: Si le schéma n'est pas un fichier local.
        NoSuchResource: Si le fichier n'existe pas.
        ValueError: Si le JSON est invalide.
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.

    Impact : permet les ``$ref`` vers un autre fichier du projet.
    """
    parts = urlsplit(uri)
    if parts.scheme != "file":
        raise Unretrievable(uri)
    path = Path(url2pathname(unquote(parts.path)))
    if not path.is_file():
        raise NoSuchResource(uri)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise NoSuchResource(uri) from exc
    try:
        contents = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} : JSON invalide : {exc}") from exc
    validators.validator_for(contents).check_schema(contents)
    return Resource.from_contents(contents, default_specification=DRAFT202012)


class SchemaCompiler:
    """Compile un JSON Schema en graphe de ``TypeDef`` et ``Field``.

    Le compilateur valide le schéma, résout les ``$ref`` et produit des types
    prêts à être émis. L'ordre du graphe décide de l'ordre des accesseurs dans
    le fichier AutoLISP final.

    Attributes:
        schema: Schéma racine.
        types: Types découverts, dans l'ordre d'émission.
        pending: Types restant à parcourir.
        by_schema_id: Index des types déjà créés, par identité de schéma.
        used_type_names: Noms de types déjà réservés.
    """

    def __init__(
        self,
        schema: Schema,
        *,
        base_uri: str = "urn:root",
    ) -> None:
        """Valide le schéma et prépare la résolution des références.

        Args:
            schema: Schéma JSON à compiler.
            base_uri: URI de base pour résoudre les références.

        Raises:
            jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        """
        validators.validator_for(schema).check_schema(schema)

        self.schema = schema

        resource = Resource.from_contents(
            schema,
            default_specification=DRAFT202012,
        )
        self.registry = Registry(retrieve=_retrieve_local).with_resource(
            base_uri,
            resource,
        )
        self.resolver = self.registry.resolver(base_uri)

        self.types: list[TypeDef] = []
        self.pending: list[TypeDef] = []
        self.by_schema_id: dict[int, TypeDef] = {}
        self.used_type_names: dict[str, str] = {}

    def build(self) -> list[TypeDef]:
        """Construit le graphe et retourne les types dans l'ordre d'émission.

        Returns:
            La liste des types découverts, racine en premier.
        """
        root_name = self._reserve_root_name()
        self._register_defs()
        self._register_root(root_name)

        while self.pending:
            self._process_type(self.pending.pop(0))

        return self.types

    # -- Découverte des types ------------------------------------------------

    def _reserve_root_name(self) -> str | None:
        """Réserve le nom de la racine avant les définitions.

        Impact : réserve le nom du type racine avant les entrées de ``$defs``.

        Returns:
            Le nom réservé, ou ``None`` si la racine n'est pas un objet/tableau.
        """
        if not isinstance(self.schema, dict):
            return None
        if isinstance(self.schema.get("$ref"), str):
            return None
        if not (is_object_schema(self.schema) or is_array_schema(self.schema)):
            return None

        root_title = schema_title(self.schema)
        path = "#/title" if root_title else "#"
        return reserve(
            identifier(root_title or "root"),
            self.used_type_names,
            path,
        )

    def _iter_defs(self) -> Iterator[tuple[str, str, Schema]]:
        """Énumère les entrées nommées de ``$defs`` et ``definitions``.

        Impact : expose les définitions nommées qui deviendront des types.

        Yields:
            Triplets ``(conteneur, nom, schéma)`` des définitions.
        """
        if not isinstance(self.schema, dict):
            return
        for container in ("$defs", "definitions"):
            defs = self.schema.get(container)
            if isinstance(defs, dict):
                for key, subschema in defs.items():
                    if isinstance(key, str):
                        yield container, key, subschema

    def _register_defs(self) -> None:
        """Enregistre les entrées de ``$defs`` et ``definitions``.

        Impact : crée les types nommés dans ``$defs`` et ``definitions``.
        """
        for container, key, subschema in self._iter_defs():
            path = pointer_append("#", container, key)
            title = schema_title(subschema)
            name = identifier(title) if title else identifier(key)
            self._create_type(
                subschema,
                name=reserve(name, self.used_type_names, path),
                display=self._display_name(subschema, key),
                json_path=path,
            )

    def _register_root(self, root_name: str | None) -> None:
        """Enregistre le schéma racine, ou le type qu'il référence.

        Impact : place le type racine en tête de l'émission.

        Args:
            root_name: Nom réservé pour la racine, éventuellement ``None``.
        """
        if not isinstance(self.schema, dict):
            return

        root_title = schema_title(self.schema)
        ref = self.schema.get("$ref")

        if isinstance(ref, str):
            root = self._type_for_ref(
                ref,
                name_hint=identifier(root_title or ref_tail(ref) or "root"),
                display_hint=root_title,
            )
            self._move_to_front(root)
            return

        if is_object_schema(self.schema) or is_array_schema(self.schema):
            assert root_name is not None
            root = self._create_type(
                self.schema,
                name=root_name,
                display=root_title or "Root",
                json_path="#",
            )
            self._move_to_front(root)

    # -- Traitement des types ------------------------------------------------

    def _process_type(self, td: TypeDef) -> None:
        """Ajoute les champs ou les éléments d'un type.

        Impact : déclenche la création des champs ou du type d'élément.

        Args:
            td: Type à parcourir.
        """
        if not isinstance(td.schema, dict):
            return
        if td.is_object:
            self._process_fields(td)
            self._process_additional(td)
        if is_array_schema(td.schema):
            self._process_items(td)

    def _process_fields(self, td: TypeDef) -> None:
        """Crée les champs d'un type objet.

        Impact : détermine quels accesseurs seront émis pour un objet.

        Args:
            td: Type objet à compléter.
        """
        if not isinstance(td.schema, dict):
            return
        properties = td.schema.get("properties")
        if not isinstance(properties, dict):
            return

        used_field_names: dict[str, str] = {}
        for key, prop in properties.items():
            if not isinstance(key, str):
                continue
            td.fields.append(self._make_field(td, key, prop, used_field_names))

    def _make_field(
        self,
        td: TypeDef,
        key: str,
        prop: Schema,
        used_field_names: dict[str, str],
    ) -> Field:
        """Crée un champ et résout le type associé si nécessaire.

        Impact : fixe le nom, la description et le type cible d'un
        accesseur ([`Field`][jsonschema_to_autolisp.model.Field],
        [`_ensure_type`][jsonschema_to_autolisp.compiler.SchemaCompiler._ensure_type]).

        Args:
            td: Type parent.
            key: Clé JSON de la propriété.
            prop: Schéma de la propriété.
            used_field_names: Noms de champs déjà utilisés dans ce type.

        Returns:
            Le champ construit.
        """
        path = pointer_append(td.json_path, "properties", key)
        field_name = reserve(identifier(key), used_field_names, path)
        field = Field(
            key=key,
            name=field_name,
            schema=prop,
            description=description(prop),
        )
        name_hint = td.name + TYPE_SEPARATOR + field_name

        if isinstance(prop, dict) and isinstance(prop.get("$ref"), str):
            field.ref = self._type_for_ref(
                prop["$ref"],
                name_hint=identifier(ref_tail(prop["$ref"])),
            )
            field.description = description(prop) or field.ref.description
        elif is_object_schema(prop):
            field.ref = self._ensure_type(
                prop,
                name_hint=name_hint,
                display_hint=self._display_name(prop, f"{td.display}{pascal(key)}"),
                path=[*td.path, key],
                parent_display=td.parent_display or td.display,
                json_path=path,
            )
        elif is_array_schema(prop):
            field.item_ref = self._item_ref_for(
                prop.get("items"),
                name_hint=name_hint,
                display_hint=f"{td.display}{pascal(key)}Item",
                json_path=pointer_append(path, "items"),
            )

        return field

    def _process_items(self, td: TypeDef) -> None:
        """Crée le type des éléments d'un tableau nommé.

        Impact : prépare le type utilisé par les éléments de tableau.

        Args:
            td: Type tableau à compléter.
        """
        if not isinstance(td.schema, dict):
            return
        td.item_ref = self._item_ref_for(
            td.schema.get("items"),
            name_hint=td.name + TYPE_SEPARATOR + "item",
            display_hint=f"{td.display}Item",
            json_path=pointer_append(td.json_path, "items"),
        )

    def _process_additional(self, td: TypeDef) -> None:
        """Résout le schéma ``additionalProperties`` d'un type objet.

        Impact : les ``$ref`` de ``additionalProperties`` sont chargés et
        validés, et leur type cible est ajouté au graphe.

        Args:
            td: Type objet à compléter.
        """
        if not isinstance(td.schema, dict):
            return
        additional = td.schema.get("additionalProperties")
        if not isinstance(additional, dict):
            return
        ref = additional.get("$ref")
        if isinstance(ref, str):
            td.additional_ref = self._type_for_ref(
                ref,
                name_hint=identifier(ref_tail(ref)),
            )
            return
        self._validate_refs(additional)

    def _validate_refs(self, schema: Any) -> None:
        """Résout récursivement les ``$ref`` d'un sous-schéma.

        Args:
            schema: Schéma à parcourir.

        Raises:
            ValueError: Si une référence est introuvable ou circulaire.
        """
        if isinstance(schema, dict):
            ref = schema.get("$ref")
            if isinstance(ref, str):
                self._resolve(ref)
            for value in schema.values():
                self._validate_refs(value)
        elif isinstance(schema, list):
            for value in schema:
                self._validate_refs(value)

    def _item_ref_for(
        self,
        items: Any,
        *,
        name_hint: str,
        display_hint: str,
        json_path: str,
    ) -> TypeDef | None:
        """Retourne le type des éléments d'un tableau, si utile.

        Impact : décide si un tableau reçoit un type d'élément nommé.

        Args:
            items: Schéma ``items`` du tableau.
            name_hint: Nom proposé pour un type synthétique.
            display_hint: Nom lisible proposé pour la documentation.
            json_path: Pointeur JSON du schéma ``items``.

        Returns:
            Le type des éléments, ou ``None`` si aucun type n'est nécessaire.
        """
        if not isinstance(items, dict):
            return None
        if isinstance(items.get("$ref"), str):
            return self._type_for_ref(
                items["$ref"],
                name_hint=identifier(ref_tail(items["$ref"])),
            )
        if is_object_schema(items):
            return self._ensure_type(
                items,
                name_hint=name_hint,
                display_hint=self._display_name(items, display_hint),
                json_path=json_path,
            )
        return None

    # -- Utilitaires ---------------------------------------------------------

    def _move_to_front(self, td: TypeDef) -> None:
        """Place un type en tête de la liste d'émission.

        Impact : garantit que la racine précède ses dépendances.

        Args:
            td: Type à déplacer.
        """
        for index, item in enumerate(self.types):
            if item is td:
                del self.types[index]
                break
        self.types.insert(0, td)

    def _existing_type(self, schema: Schema) -> TypeDef | None:
        """Retourne le type déjà associé à un schéma.

        Impact : évite de dupliquer un type pour le même nœud de schéma.

        Args:
            schema: Schéma recherché.

        Returns:
            Le type existant, ou ``None``.
        """
        if not isinstance(schema, dict):
            return None
        return self.by_schema_id.get(id(schema))

    def _create_type(
        self,
        schema: Schema,
        *,
        name: str,
        display: str,
        path: list[str] | None = None,
        parent_display: str | None = None,
        json_path: str = "#",
    ) -> TypeDef:
        """Crée un type, ou retourne celui déjà associé au même schéma.

        Impact : ajoute un type au graphe et à la file d'émission.

        Args:
            schema: Schéma du type.
            name: Nom normalisé du type.
            display: Nom lisible pour la documentation.
            path: Clés JSON depuis l'objet parent.
            parent_display: Nom lisible de l'objet attendu par les accesseurs parent.
            json_path: Pointeur JSON du schéma d'origine.

        Returns:
            Le type créé ou existant.
        """
        existing = self._existing_type(schema)
        if existing is not None:
            return existing

        td = TypeDef(
            name=name,
            display=display,
            schema=schema,
            description=description(schema),
            json_path=json_path,
            path=list(path or []),
            parent_display=parent_display or display,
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
        path: list[str] | None = None,
        parent_display: str | None = None,
        json_path: str = "#",
    ) -> TypeDef:
        """Retourne ou crée un type pour un schéma donné.

        Impact : nomme et enregistre les types synthétiques via
        [`_create_type`][jsonschema_to_autolisp.compiler.SchemaCompiler._create_type]
        et [`reserve`][jsonschema_to_autolisp.names.reserve].

        Args:
            schema: Schéma à enregistrer.
            name_hint: Nom proposé si le type doit être créé.
            display_hint: Nom lisible proposé.
            path: Clés JSON depuis l'objet parent.
            parent_display: Nom lisible de l'objet attendu par les accesseurs parent.
            json_path: Pointeur JSON du schéma d'origine.

        Returns:
            Le type existant ou nouvellement créé.
        """
        existing = self._existing_type(schema)
        if existing is not None:
            return existing

        return self._create_type(
            schema,
            name=reserve(name_hint, self.used_type_names, json_path),
            display=display_hint or self._display_name(schema, name_hint),
            path=path,
            parent_display=parent_display,
            json_path=json_path,
        )

    def _type_for_ref(
        self,
        ref: str,
        *,
        name_hint: str,
        display_hint: str | None = None,
    ) -> TypeDef:
        """Résout une référence puis retourne ou crée son type.

        Impact : relie un ``$ref`` au type via
        [`_resolve`][jsonschema_to_autolisp.compiler.SchemaCompiler._resolve].

        Args:
            ref: Référence JSON à résoudre.
            name_hint: Nom proposé si le type doit être créé.
            display_hint: Nom lisible proposé.

        Returns:
            Le type cible.

        Raises:
            ValueError: Si la référence est introuvable ou circulaire.
        """
        target = self._resolve(ref)
        title = schema_title(target)
        return self._ensure_type(
            target,
            name_hint=identifier(title) if title else name_hint,
            display_hint=display_hint or self._display_name(target, ref_tail(ref)),
            json_path=ref,
        )

    def _resolve(self, ref: str) -> Schema:
        """Suit une chaîne de ``$ref`` et retourne le schéma final.

        Impact : suit les chaînes de références et détecte les cycles.

        Args:
            ref: Référence JSON de départ.

        Returns:
            Le schéma final de la chaîne.

        Raises:
            ValueError: Si la référence est introuvable ou circulaire.
        """
        seen: set[tuple[str, int]] = set()
        current = ref

        while True:
            try:
                target = self.resolver.lookup(current).contents
            except (
                NoSuchAnchor,
                NoSuchResource,
                PointerToNowhere,
                Unresolvable,
                Unretrievable,
            ) as exc:
                cause = exc.__cause__
                while cause is not None:
                    if isinstance(cause, (SchemaError, ValueError)):
                        raise cause from exc
                    cause = cause.__cause__
                detail = " ".join(str(exc).split())
                suffix = f" : {detail}" if detail else ""
                raise ValueError(f"référence introuvable {current!r}{suffix}") from exc

            key = (current, id(target))
            if key in seen:
                raise ValueError(f"référence circulaire : {current!r}")
            seen.add(key)

            if isinstance(target, dict) and isinstance(target.get("$ref"), str):
                current = target["$ref"]
                continue
            return target

    def _display_name(self, schema: Schema, fallback: str) -> str:
        """Choisit un nom lisible pour un type.

        Impact : fournit les noms lisibles des titres et des commentaires.

        Args:
            schema: Schéma du type.
            fallback: Nom de repli.

        Returns:
            Un nom lisible pour la documentation.
        """
        return schema_title(schema) or pascal(fallback) or "Value"
