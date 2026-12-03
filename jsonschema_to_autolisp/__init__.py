"""Génération d'accesseurs AutoLISP en lecture seule depuis un JSON Schema."""

from __future__ import annotations

from .compiler import Schema, SchemaCompiler
from .emitters import emit_document

__all__ = ["SchemaCompiler", "generate"]


def generate(
    schema: Schema,
    *,
    separator: str = ":",
    source_name: str = "schema.json",
    base_uri: str = "urn:root",
    include_runtime: bool = True,
) -> str:
    """Génère le code AutoLISP correspondant à un schéma JSON."""
    compiler = SchemaCompiler(schema, separator=separator, base_uri=base_uri)
    return emit_document(
        compiler.build(),
        separator=separator,
        source_name=source_name,
        include_runtime=include_runtime,
    )
