"""Génération d'accesseurs et conversion de données JSON en AutoLISP."""

from __future__ import annotations

from .compiler import SchemaCompiler
from .emitters import DEFAULT_RUNTIME_PREFIX, emit_document
from .json_to_lisp import convert_json_data, parse_json_data, to_lisp
from .schema import Schema
from .version import __version__

__all__ = [
    "SchemaCompiler",
    "__version__",
    "convert_json_data",
    "generate",
    "parse_json_data",
    "to_lisp",
]


def generate(
    schema: Schema,
    *,
    source_name: str = "schema.json",
    base_uri: str = "urn:root",
    include_runtime: bool = True,
    include_schema: bool = False,
    generated_at: str | None = None,
    source_modified_at: str | None = None,
    prefix: str = "",
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX,
    runtime_at_end: bool = False,
) -> str:
    """Génère le code AutoLISP correspondant à un schéma JSON.

    Impact : point d'entrée public : il alimente le compilateur puis
    [`emit_document`][jsonschema_to_autolisp.emitters.emit_document].

    Args:
        schema: Schéma JSON à compiler.
        source_name: Nom affiché dans l'en-tête du fichier généré.
        base_uri: URI de base pour résoudre les ``$ref``.
        include_runtime: Inclure le runtime dans la sortie.
        include_schema: Inclure le schéma JSON normalisé dans un commentaire.
        generated_at: Date de génération à afficher, ou ``None``.
        source_modified_at: Date de modification du schéma, ou ``None``.
        prefix: Préfixe commun des accesseurs générés.
        runtime_prefix: Préfixe des helpers du runtime.
        runtime_at_end: Placer le runtime après les accesseurs.

    Returns:
        Le contenu du fichier AutoLISP généré.

    Raises:
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        ValueError: Si une référence est introuvable ou circulaire, ou si un
            préfixe n'est pas un symbole AutoLISP valide.

    Example:
        ```python
        >>> generate({"type": "string"}, include_runtime=False)
        ';;; Généré par jsonschema-to-autolisp. Ne pas modifier.\\n...'
        ```
    """
    compiler = SchemaCompiler(schema, base_uri=base_uri)
    return emit_document(
        compiler.build(),
        schema=schema,
        source_name=source_name,
        include_runtime=include_runtime,
        include_schema=include_schema,
        generated_at=generated_at,
        source_modified_at=source_modified_at,
        prefix=prefix,
        runtime_prefix=runtime_prefix,
        runtime_at_end=runtime_at_end,
    )
