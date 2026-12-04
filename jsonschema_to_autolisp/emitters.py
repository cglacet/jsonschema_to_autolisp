"""Mise en forme AutoLISP du graphe de types."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

from .model import Field, TypeDef
from .names import unique, validate_prefix
from .schema import Schema, is_array_schema, is_object_schema
from .version import __version__

RUNTIME_PATH = Path(__file__).with_name("runtime.lsp")

# Ces noms sont réservés pour que les accesseurs générés ne masquent jamais
# les fonctions utilitaires du runtime.
RUNTIME_FUNCTIONS = {
    "jsc_object_p",
    "jsc_key_equal",
    "jsc_get",
    "jsc_at",
    "jsc_string_p",
    "jsc_number_p",
    "jsc_integer_p",
    "jsc_boolean_p",
    "jsc_null_p",
    "jsc_missing_p",
}


def _lisp_string(value: str) -> str:
    """Retourne une chaîne Python sous forme de littéral AutoLISP.

    Impact : sécurise les clés et textes insérés dans les ``defun`` et les commentaires.

    Args:
        value: Texte à échapper.

    Returns:
        Le littéral AutoLISP entouré de guillemets.

    Example:
        ```python
        >>> _lisp_string('a"b')
        '"a\\\\"b"'
        ```
    """
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _comment_text(text: str) -> str:
    """Empêche un texte de fermer prématurément un commentaire bloc.

    Impact : évite qu'une description de schéma casse un bloc ``;| ... |;``.

    Args:
        text: Texte à sécuriser.

    Returns:
        Le texte sans caractère ``|``.
    """
    return text.replace("|", "/")


def _inline_text(text: str) -> str:
    """Ramène un texte sur une seule ligne, sans caractères de contrôle.

    Impact : produit les titres et les lignes ``@Param``/``@Remark``.

    Args:
        text: Texte à aplatir.

    Returns:
        Le texte aplati et nettoyé.
    """
    text = _comment_text(text)
    return " ".join(text.replace("\r", " ").replace("\n", " ").split())


def _doc_lines(text: str) -> list[str]:
    """Découpe une description en lignes sûres pour ``;| ... |;``.

    Impact : découpe les descriptions multi-lignes des commentaires générés.

    Args:
        text: Description multi-ligne.

    Returns:
        Les lignes prêtes pour un commentaire AutoLISP.
    """
    lines = []
    for raw_line in text.splitlines():
        line = _comment_text(raw_line).rstrip()
        if line.lstrip().startswith("@"):
            line = "- " + line.lstrip()
        lines.append(line)
    return lines or [""]


def _join_or(items: Iterable[str]) -> str:
    """Joint des alternatives avec « or » et une virgule finale.

    Impact : met en forme les alternatives de types dans ``@Param`` et ``@Returns``.

    Args:
        items: Alternatives à joindre.

    Returns:
        Une énumération lisible.

    Example:
        ```python
        >>> _join_or(["A", "B", "C"])
        'A, B, or C'
        ```
    """
    values = list(items)
    if not values:
        return "Any value"
    first, *rest = values
    if not rest:
        return first
    if rest[1:]:
        return ", ".join(values[:-1]) + ", or " + values[-1]
    return f"{first} or {rest[0]}"


def _dedupe(items: Iterable[str]) -> list[str]:
    """Supprime les doublons en conservant l'ordre.

    Impact : évite les répétitions dans les labels de types.

    Args:
        items: Éléments à dédupliquer.

    Returns:
        Les éléments uniques, dans leur ordre initial.
    """
    return list(dict.fromkeys(items))


def _sentence(text: str) -> str:
    """Ajoute un point final si nécessaire.

    Impact : normalise la ponctuation des commentaires AutoLispExt.

    Args:
        text: Texte à terminer.

    Returns:
        Le texte terminé par une ponctuation finale.
    """
    return text if text.endswith((".", "!", "?")) else text + "."


_SCALAR_LABELS = {
    "string": ["String"],
    "integer": ["Integer"],
    "number": ["Number"],
    "boolean": ["'true", "'false"],
    "null": ["'null"],
    "object": ["Object (alist)"],
}


def _array_label(schema: dict, item_ref: TypeDef | None) -> str:
    """Décrit un tableau et, si possible, le type de ses éléments.

    Impact : décrit les tableaux dans la ligne ``@Returns``.

    Args:
        schema: Schéma du tableau.
        item_ref: Type des éléments, ou ``None``.

    Returns:
        Un label lisible pour ``@Returns``.
    """
    if item_ref is not None:
        if item_ref.is_object:
            return f"Array (list of {item_ref.display} object)"
        return f"Array (list of {item_ref.display})"

    items = schema.get("items")
    if isinstance(items, dict) and "$ref" not in items:
        return f"Array (list of {_join_or(_type_labels(items))})"
    return "Array (list)"


def _ref_labels(ref: TypeDef) -> list[str]:
    """Décrit un type nommé référencé.

    Impact : nomme les types référencés dans les commentaires.

    Args:
        ref: Type référencé.

    Returns:
        Les labels possibles pour ce type.
    """
    if ref.is_object:
        return [f"{ref.display} object (alist)"]
    inner = _join_or(_type_labels(ref.schema, item_ref=ref.item_ref))
    return [f"{ref.display} ({inner})"]


def _untyped_labels(schema: dict, item_ref: TypeDef | None) -> list[str]:
    """Décrit un schéma sans mot-clé ``type`` explicite.

    Impact : couvre les schémas sans ``type`` explicite dans la documentation générée.

    Args:
        schema: Schéma sans ``type``.
        item_ref: Type des éléments pour un tableau.

    Returns:
        Les labels possibles.
    """
    if is_object_schema(schema):
        return ["Object (alist)"]
    if is_array_schema(schema):
        return [_array_label(schema, item_ref)]
    return ["Any value"]


def _declared_labels(
    schema: dict,
    type_: str | list[str],
    item_ref: TypeDef | None,
) -> list[str]:
    """Décrit les types déclarés par le mot-clé ``type``.

    Impact : traduit les types JSON déclarés en labels AutoLISP.

    Args:
        schema: Schéma source.
        type_: Valeur de ``type`` (chaîne ou liste).
        item_ref: Type des éléments pour un tableau.

    Returns:
        Les labels correspondant aux types déclarés.
    """
    types = type_ if isinstance(type_, list) else [type_]
    labels: list[str] = []
    for name in types:
        if name == "array":
            labels.append(_array_label(schema, item_ref))
        else:
            labels.extend(_SCALAR_LABELS.get(name, [str(name)]))
    return _dedupe(labels) or ["Any value"]


def _type_labels(
    schema: Schema,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
) -> list[str]:
    """Retourne les types possibles d'une valeur.

    Impact : alimente
    [`_returns_label`][jsonschema_to_autolisp.emitters._returns_label]
    et tous les ``@Returns``.

    Args:
        schema: Schéma de la valeur.
        ref: Type nommé éventuellement associé.
        item_ref: Type des éléments pour un tableau.

    Returns:
        Les labels de types possibles.
    """
    if ref is not None:
        return _ref_labels(ref)
    if schema is True or not isinstance(schema, dict):
        return ["Any value"]
    if schema is False:
        return ["Never"]
    if "$ref" in schema:
        return ["Referenced value"]
    if schema.get("type") is None:
        return _untyped_labels(schema, item_ref)
    return _declared_labels(schema, schema["type"], item_ref)


def _returns_label(
    schema: Schema,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
) -> str:
    """Décrit la valeur retournée par un accesseur.

    Impact : définit la ligne ``@Returns`` de chaque accesseur.

    Args:
        schema: Schéma de la valeur.
        ref: Type nommé éventuellement associé.
        item_ref: Type des éléments pour un tableau.

    Returns:
        Un label incluant ``'null`` et ``'missing``.
    """
    labels = _dedupe([*_type_labels(schema, ref, item_ref), "'null", "'missing"])
    return _join_or(labels)


def _doc_comment(
    *,
    description: str,
    param: str,
    returns: str,
    remark: str,
) -> str:
    """Construit un commentaire de documentation au format AutoLispExt.

    Impact : construit le bloc de documentation placé avant chaque ``defun``.

    Args:
        description: Description principale.
        param: Description du paramètre ``x``.
        returns: Description de la valeur retournée.
        remark: Remarque complémentaire.

    Returns:
        Le bloc ``;| ... |;`` complet.
    """
    lines = [";|"]
    description_lines = _doc_lines(description)
    lines.append(f"  @Description {description_lines[0]}")
    lines.extend(f"    {line}" for line in description_lines[1:])
    lines.append(f"  @Param x {_sentence(_inline_text(param))}")
    lines.append(f"  @Returns {_sentence(_inline_text(returns))}")
    lines.append(f"  @Remark {_inline_text(remark)}")
    lines.append("|;")
    return "\n".join(lines)


def _emit_accessor(
    td: TypeDef,
    field: Field,
    function_name: str,
    runtime_get: str,
) -> str:
    """Génère un accesseur et sa documentation.

    Impact : produit un ``defun`` public et sa documentation ; c'est l'unité
    de sortie visible.

    Args:
        td: Type parent.
        field: Propriété lue par l'accesseur.
        function_name: Nom AutoLISP de la fonction.
        runtime_get: Nom préfixé de la fonction runtime de lecture.

    Returns:
        Le code AutoLISP du ``defun``.
    """
    display = _inline_text(td.display)
    param_display = _inline_text(td.root_display or td.display)
    field_description = field.description or f'Accès à la propriété "{field.key}".'
    doc = _doc_comment(
        description=field_description,
        param=_join_or([f"{param_display} object (alist)", "'null", "'missing"]),
        returns=_returns_label(field.schema, field.ref, field.item_ref),
        remark=f"Propriété JSON {_lisp_string(field.key)} de {display}.",
    )
    access = "x"
    for key in td.path:
        access = f"({runtime_get} {access} {_lisp_string(key)})"
    body = f"({runtime_get} {access} {_lisp_string(field.key)})"
    return f"{doc}\n(defun {function_name} (x)\n  {body}\n)\n"


def _emit_type(
    td: TypeDef,
    separator: str,
    used_names: set[str],
    prefix: str,
) -> str:
    """Génère tous les accesseurs d'un type objet.

    Impact : fixe l'ordre, les noms et les collisions des accesseurs
    d'un type via
    [`_emit_accessor`][jsonschema_to_autolisp.emitters._emit_accessor]
    et [`unique`][jsonschema_to_autolisp.names.unique].

    Args:
        td: Type à émettre.
        separator: Séparateur des noms.
        used_names: Noms de fonctions déjà réservés. Modifié sur place.
        prefix: Préfixe commun des accesseurs générés. Le runtime ``jsc_*``
            conserve un nom prévisible.

    Returns:
        Le groupe d'accesseurs, ou une chaîne vide si le type n'est pas objet.
    """
    if not td.is_object:
        return ""

    display = _inline_text(td.display)
    title = f";;; {display}"
    if td.description:
        first_line = _inline_text(td.description.splitlines()[0])
        if first_line:
            title += f": {first_line}"

    chunks = []
    runtime_get = "jsc_get"
    for field in td.fields:
        function_name = unique(
            f"{prefix}{td.name}{separator}{field.name}",
            used_names,
            separator,
        )
        chunks.append(_emit_accessor(td, field, function_name, runtime_get))

    if not chunks:
        chunks = [f";;; {display} n'a aucune propriété nommée.\n"]

    underline = ";;; " + "-" * max(0, 72 - len(title))
    return f"{title}\n{underline}\n" + "\n".join(chunks)


def _schema_json(schema: Schema) -> str:
    """Sérialise un schéma de manière stable.

    Impact : fixe le commentaire ``--include-schema`` et l'empreinte du schéma.

    Args:
        schema: Schéma JSON à sérialiser.

    Returns:
        Une représentation JSON triée et indentée.
    """
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True)


def _schema_digest(schema: Schema) -> str:
    """Calcule une empreinte stable du schéma.

    Impact : alimente l'en-tête reproductible (``Schéma SHA-256``).

    Args:
        schema: Schéma JSON à hacher.

    Returns:
        L'empreinte SHA-256 en hexadécimal.
    """
    return hashlib.sha256(_schema_json(schema).encode("utf-8")).hexdigest()


def emit_document(
    types: list[TypeDef],
    *,
    schema: Schema,
    separator: str,
    source_name: str,
    include_runtime: bool = True,
    include_schema: bool = False,
    generated_at: str | None = None,
    source_modified_at: str | None = None,
    prefix: str = "",
    runtime_at_end: bool = False,
) -> str:
    """Assemble le fichier AutoLISP final.

    Impact : assemble l'en-tête, le runtime et tous les accesseurs via
    [`_emit_type`][jsonschema_to_autolisp.emitters._emit_type] ; c'est
    la sortie finale.

    Args:
        types: Types à émettre.
        schema: Schéma source, utilisé pour l'empreinte et l'inclusion.
        separator: Séparateur des noms d'accesseurs.
        source_name: Nom du schéma source pour l'en-tête.
        include_runtime: Inclure le runtime ``jsc_*`` dans la sortie.
        include_schema: Inclure le schéma JSON en commentaire.
        generated_at: Date de génération à afficher, ou ``None``.
        source_modified_at: Date de modification du schéma, ou ``None``.
        prefix: Préfixe commun des accesseurs générés. Le runtime ``jsc_*``
            conserve un nom prévisible.
        runtime_at_end: Placer le runtime après les accesseurs.

    Returns:
        Le contenu complet du fichier AutoLISP.

    Raises:
        ValueError: Si le préfixe n'est pas un symbole AutoLISP valide.

    Example:
        ```python
        >>> emit_document(
        ...     [], schema={}, separator=":", source_name="empty.json"
        ... )
        ';;; Généré par jsonschema-to-autolisp. Ne pas modifier.\\n...'
        ```
    """
    prefix = validate_prefix(prefix)
    parts = [
        ";;; Généré par jsonschema-to-autolisp. Ne pas modifier.",
        f";;; Version : {__version__}",
        f";;; Source : {_inline_text(source_name)}",
        f";;; Préfixe : {_inline_text(prefix) or '(aucun)'}",
    ]
    if source_modified_at:
        parts.append(f";;; Date du schéma : {_inline_text(source_modified_at)}")
    if generated_at:
        parts.append(f";;; Date de génération : {_inline_text(generated_at)}")
    parts.extend(
        [
            f";;; Séparateur : {separator}",
            f";;; Schéma SHA-256 : {_schema_digest(schema)}",
            ";;; Sentinelles : 'true 'false 'null 'missing",
            "",
        ]
    )

    if include_schema:
        parts.append(";;; --- Schéma JSON ---")
        parts.extend(f";;; {line}" for line in _schema_json(schema).splitlines())
        parts.append("")

    runtime = None
    if include_runtime:
        runtime = RUNTIME_PATH.read_text(encoding="utf-8").rstrip()
        if not runtime_at_end:
            parts.extend([runtime, ""])

    used_names = set(RUNTIME_FUNCTIONS)
    chunks = []
    for td in types:
        chunk = _emit_type(td, separator, used_names, prefix)
        if chunk:
            chunks.append(chunk.rstrip())

    parts.append("\n\n".join(chunks) if chunks else ";;; Aucun accesseur généré.")
    if runtime is not None and runtime_at_end:
        parts.extend(["", runtime])
    return "\n".join(parts).rstrip() + "\n"
