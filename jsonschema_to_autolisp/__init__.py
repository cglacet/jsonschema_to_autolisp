"""Génération d'accesseurs AutoLISP en lecture seule depuis un JSON Schema."""

from __future__ import annotations

from typing import Any

from .compiler import SchemaCompiler
from .emitters import emit_document

__all__ = ["generate", "SchemaCompiler"]


def generate(
    schema: Any,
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
