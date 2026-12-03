from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def is_object_like(schema: Any) -> bool:
    """Return True when a JSON Schema node describes an object."""
    if not isinstance(schema, dict):
        return False
    type_ = schema.get("type")
    if type_ is not None:
        return type_ == "object" or (
            isinstance(type_, list) and "object" in type_
        )
    return isinstance(schema.get("properties"), dict)


def is_array_like(schema: Any) -> bool:
    """Return True when a JSON Schema node describes an array."""
    if not isinstance(schema, dict):
        return False
    type_ = schema.get("type")
    if type_ is not None:
        return type_ == "array" or (
            isinstance(type_, list) and "array" in type_
        )
    return "items" in schema


@dataclass
class Field:
    """A single object property, with enough information to emit an accessor."""

    key: str
    name: str
    schema: Any
    description: str | None = None
    ref: "TypeDef | None" = None
    item_ref: "TypeDef | None" = None


@dataclass
class TypeDef:
    """A named schema (root, $defs entry, or a synthetic inline type)."""

    name: str
    display: str
    schema: Any
    description: str | None = None
    fields: list[Field] = field(default_factory=list)
    item_ref: "TypeDef | None" = None
    resolver: Any = None

    @property
    def is_object(self) -> bool:
        return is_object_like(self.schema)
