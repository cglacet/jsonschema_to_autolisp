from __future__ import annotations

from typing import Any

from .compiler import Compiler
from .emitters import emit_document

__all__ = ["generate", "Compiler"]


def generate(
    schema: Any,
    *,
    separator: str = ":",
    source_name: str = "schema.json",
    base_uri: str = "urn:root",
    include_runtime: bool = True,
) -> str:
    """Generate AutoLISP accessors for a JSON Schema document."""
    compiler = Compiler(
        schema,
        separator=separator,
        source_name=source_name,
        base_uri=base_uri,
    )
    types = compiler.build()
    return emit_document(
        types,
        separator=separator,
        source_name=source_name,
        include_runtime=include_runtime,
    )
