from __future__ import annotations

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

from .model import Field, TypeDef, is_array_like, is_object_like
from .naming import identifier, pascal, unique


def _specification_for(schema: Any):
    """Pick the referencing specification for the schema's declared draft."""
    uri = schema.get("$schema", "") if isinstance(schema, dict) else ""
    uri = str(uri)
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


def _ref_tail(ref: str) -> str:
    """Return the last path component of a JSON reference."""
    return ref.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~")


def _title(schema: Any) -> str | None:
    if isinstance(schema, dict):
        title = schema.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
    return None


class Compiler:
    """Build a small type graph from a JSON Schema document."""

    def __init__(
        self,
        schema: Any,
        *,
        separator: str = ":",
        source_name: str = "schema.json",
        base_uri: str = "urn:root",
    ) -> None:
        validator_cls = validators.validator_for(schema)
        validator_cls.check_schema(schema)

        self.schema = schema
        self.separator = separator
        self.source_name = source_name
        self.base_uri = base_uri
        self.specification = _specification_for(schema)

        resource = Resource.from_contents(
            schema, default_specification=self.specification
        )
        self.registry = Registry().with_resource(base_uri, resource)
        self.resolver = self.registry.resolver(base_uri)
        self.root_resolver = self._subresource_resolver(self.resolver, schema)

        self.types: list[TypeDef] = []
        self.pending: list[TypeDef] = []
        self.by_schema_id: dict[int, TypeDef] = {}
        self.used_type_names: set[str] = set()
        self.root: TypeDef | None = None
        self.root_name: str | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def build(self) -> list[TypeDef]:
        self._reserve_root_name()
        self._register_defs()
        self._register_root()

        index = 0
        while index < len(self.pending):
            self._process_type(self.pending[index])
            index += 1

        return self.types

    # ------------------------------------------------------------------
    # Type discovery
    # ------------------------------------------------------------------
    def _reserve_root_name(self) -> None:
        if not isinstance(self.schema, dict):
            return
        if isinstance(self.schema.get("$ref"), str):
            return
        if not (is_object_like(self.schema) or is_array_like(self.schema)):
            return

        title = _title(self.schema)
        base_name = identifier(title or "root", self.separator)
        self.root_name = unique(base_name, self.used_type_names, self.separator)

    def _register_defs(self) -> None:
        if not isinstance(self.schema, dict):
            return

        for container in ("$defs", "definitions"):
            defs = self.schema.get(container)
            if not isinstance(defs, dict):
                continue

            for key, subschema in defs.items():
                if not isinstance(key, str):
                    continue

                base_name = identifier(key, self.separator)
                name = unique(base_name, self.used_type_names, self.separator)
                display = self._display_name(subschema, key)
                resolver = self._subresource_resolver(self.root_resolver, subschema)
                self._create_type(
                    subschema,
                    name=name,
                    display=display,
                    resolver=resolver,
                )

    def _register_root(self) -> None:
        if not isinstance(self.schema, dict):
            return

        title = _title(self.schema)
        ref = self.schema.get("$ref")

        if isinstance(ref, str):
            target, target_resolver = self._resolve(ref, self.root_resolver)
            display = title or self._display_name(target, _ref_tail(ref))
            self.root = self._ensure_type(
                target,
                name_hint=title or _ref_tail(ref) or "root",
                display_hint=display,
                resolver=target_resolver,
            )
            self._move_to_front(self.root)
            return

        if is_object_like(self.schema) or is_array_like(self.schema):
            self.root = self._create_type(
                self.schema,
                name=self.root_name
                or unique(
                    identifier(title or "root", self.separator),
                    self.used_type_names,
                    self.separator,
                ),
                display=title or "Root",
                resolver=self.root_resolver,
            )
            self._move_to_front(self.root)

    def _process_type(self, td: TypeDef) -> None:
        if not isinstance(td.schema, dict):
            return

        if td.is_object:
            self._process_object_fields(td)

        if is_array_like(td.schema):
            self._process_type_items(td)

    def _process_object_fields(self, td: TypeDef) -> None:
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
                description=self._description(prop),
            )
            prop_resolver = self._subresource_resolver(td.resolver, prop)

            if isinstance(prop, dict) and isinstance(prop.get("$ref"), str):
                ref = prop["$ref"]
                target, target_resolver = self._resolve(ref, prop_resolver)
                field.ref = self._ensure_type(
                    target,
                    name_hint=td.name + self.separator + field_name,
                    display_hint=self._display_name(target, _ref_tail(ref)),
                    resolver=target_resolver,
                )
                field.description = self._description(prop) or self._description(target)
            elif is_object_like(prop):
                field.ref = self._ensure_type(
                    prop,
                    name_hint=td.name + self.separator + field_name,
                    display_hint=self._display_name(
                        prop, f"{td.display}{pascal(key)}"
                    ),
                    resolver=prop_resolver,
                )
            elif is_array_like(prop) and isinstance(prop, dict):
                self._process_array_items(td, field, prop, prop_resolver)

            td.fields.append(field)

    def _process_array_items(
        self,
        td: TypeDef,
        field: Field,
        schema: dict,
        parent_resolver: Any,
    ) -> None:
        items = schema.get("items")
        items_resolver = self._subresource_resolver(parent_resolver, items)
        name_hint = (
            td.name
            + self.separator
            + field.name
            + self.separator
            + identifier("item", self.separator)
        )
        field.item_ref = self._item_ref_for(
            items,
            name_hint=name_hint,
            display_hint=f"{td.display}{pascal(field.key)}Item",
            resolver=items_resolver,
        )

    def _process_type_items(self, td: TypeDef) -> None:
        items = td.schema.get("items")
        items_resolver = self._subresource_resolver(td.resolver, items)
        name_hint = td.name + self.separator + identifier("item", self.separator)
        td.item_ref = self._item_ref_for(
            items,
            name_hint=name_hint,
            display_hint=f"{td.display}Item",
            resolver=items_resolver,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _item_ref_for(
        self,
        items: Any,
        *,
        name_hint: str,
        display_hint: str,
        resolver: Any,
    ) -> TypeDef | None:
        if not isinstance(items, dict):
            return None

        if isinstance(items.get("$ref"), str):
            ref = items["$ref"]
            target, target_resolver = self._resolve(ref, resolver)
            return self._ensure_type(
                target,
                name_hint=name_hint,
                display_hint=self._display_name(target, _ref_tail(ref)),
                resolver=target_resolver,
            )

        if is_object_like(items):
            return self._ensure_type(
                items,
                name_hint=name_hint,
                display_hint=self._display_name(items, display_hint),
                resolver=resolver,
            )

        return None

    def _subresource_resolver(self, resolver: Any, schema: Any) -> Any:
        """Return the resolver for a subschema, honoring its local $id."""
        if not isinstance(schema, dict):
            return resolver
        identifier_ = schema.get("$id")
        if not isinstance(identifier_, str) or not identifier_:
            return resolver

        specification = self.specification
        if "$schema" in schema:
            specification = _specification_for(schema)
        resource = Resource.from_contents(
            schema, default_specification=specification
        )
        return resolver.in_subresource(resource)

    def _move_to_front(self, td: TypeDef) -> None:
        for index, item in enumerate(self.types):
            if item is td:
                del self.types[index]
                break
        self.types.insert(0, td)

    def _create_type(
        self,
        schema: Any,
        *,
        name: str,
        display: str,
        resolver: Any,
    ) -> TypeDef:
        if isinstance(schema, dict):
            existing = self.by_schema_id.get(id(schema))
            if existing is not None:
                return existing

        td = TypeDef(
            name=name,
            display=display,
            schema=schema,
            description=self._description(schema),
            resolver=resolver or self.resolver,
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
        resolver: Any,
    ) -> TypeDef:
        if isinstance(schema, dict):
            existing = self.by_schema_id.get(id(schema))
            if existing is not None:
                return existing

        name = unique(
            identifier(name_hint, self.separator),
            self.used_type_names,
            self.separator,
        )
        display = display_hint or self._display_name(schema, name)
        return self._create_type(
            schema,
            name=name,
            display=display,
            resolver=resolver,
        )

    def _resolve(self, ref: str, resolver: Any) -> tuple[Any, Any]:
        """Resolve a $ref chain and return (target, target_resolver)."""
        seen: set[tuple[str, int]] = set()
        current_ref = ref
        current_resolver = resolver

        while True:
            try:
                resolved = current_resolver.lookup(current_ref)
            except Exception as exc:  # pragma: no cover - library error text
                raise ValueError(f"cannot resolve $ref {current_ref!r}: {exc}") from exc

            target = resolved.contents
            key = (current_ref, id(target))
            if key in seen:
                raise ValueError(f"circular $ref: {current_ref!r}")
            seen.add(key)

            current_resolver = resolved.resolver

            if isinstance(target, dict) and isinstance(target.get("$ref"), str):
                current_ref = target["$ref"]
                continue

            return target, current_resolver

    @staticmethod
    def _description(schema: Any) -> str | None:
        if isinstance(schema, dict):
            description = schema.get("description")
            if isinstance(description, str) and description.strip():
                return description.strip()
        return None

    @staticmethod
    def _display_name(schema: Any, fallback: str) -> str:
        return _title(schema) or pascal(fallback) or "Value"
