"""Génération d'accesseurs et conversion de données JSON en AutoLISP."""

from __future__ import annotations

from .compiler import SchemaCompiler
from .emitters import DEFAULT_RUNTIME_PREFIX, emit_document
from .json_to_lisp import convert_json_data, parse_json_data, to_lisp
from .names import DEFAULT_DYNAMIC_ACCESSOR_NAME, OptNames
from .schema import Schema
from .version import __version__

__all__ = [
    "OptNames",
    "SchemaCompiler",
    "__version__",
    "convert_json_data",
    "generate",
    "parse_json_data",
    "to_lisp",
]


def generate(  # noqa: PLR0913 - options publiques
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
    opt_names: OptNames | None = None,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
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
        opt_names: Noms des helpers optionnels, ou ``None`` pour les défauts.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
        runtime_at_end: Placer le runtime après les accesseurs.

    Returns:
        Le contenu du fichier AutoLISP généré.

    Raises:
        jsonschema.exceptions.SchemaError: Si le schéma est invalide.
        ValueError: Si une référence est introuvable ou circulaire, ou si un
            préfixe ou un nom de helper n'est pas un symbole AutoLISP valide.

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
        opt_names=opt_names,
        missing_as_nil=missing_as_nil,
        null_as_nil=null_as_nil,
        dynamic_accessor_name=dynamic_accessor_name,
        runtime_at_end=runtime_at_end,
    )
