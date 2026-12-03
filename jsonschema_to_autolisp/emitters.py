"""Mise en forme AutoLISP du graphe de types.

Ce module transforme les objets ``TypeDef`` et ``Field`` produits par
``compiler`` en commentaires de documentation et en fonctions d'accès.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .compiler import Field, TypeDef, is_array_schema, is_object_schema, unique

RUNTIME_PATH = Path(__file__).with_name("runtime.lsp")

# Ces noms sont réservés pour que les accesseurs générés ne masquent jamais
# les fonctions utilitaires du runtime.
RUNTIME_FUNCTIONS = {
    "jsc-object-p",
    "jsc-get",
    "jsc-at",
    "jsc-string-p",
    "jsc-number-p",
    "jsc-integer-p",
    "jsc-boolean-p",
    "jsc-null-p",
    "jsc-missing-p",
}


def _lisp_string(value: str) -> str:
    """Retourne une chaîne Python sous forme de littéral AutoLISP."""
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _comment_text(text: str) -> str:
    """Empêche un texte de fermer prématurément un commentaire bloc."""
    return text.replace("|", "/")


def _inline_text(text: str) -> str:
    """Ramène un texte sur une seule ligne, sans caractères de contrôle."""
    text = _comment_text(text)
    return " ".join(text.replace("\r", " ").replace("\n", " ").split())


def _doc_lines(text: str) -> list[str]:
    """Découpe une description en lignes sûres pour ``;| ... |;``."""
    lines = []
    for line in text.splitlines():
        line = _comment_text(line).rstrip()
        if line.lstrip().startswith("@"):
            line = "- " + line.lstrip()
        lines.append(line)
    return lines or [""]


def _join_or(items: Iterable[str]) -> str:
    """Joint des alternatives avec « or » et une virgule finale."""
    values = list(items)
    if len(values) <= 1:
        return values[0] if values else "Any value"
    if len(values) == 2:
        return f"{values[0]} or {values[1]}"
    return ", ".join(values[:-1]) + ", or " + values[-1]


def _dedupe(items: Iterable[str]) -> list[str]:
    """Supprime les doublons en conservant l'ordre."""
    return list(dict.fromkeys(items))


def _sentence(text: str) -> str:
    """Ajoute un point final si nécessaire."""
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
    """Décrit un tableau et, si possible, le type de ses éléments."""
    if item_ref is not None:
        if item_ref.is_object:
            return f"Array (list of {item_ref.display} object)"
        return f"Array (list of {item_ref.display})"

    items = schema.get("items")
    if isinstance(items, dict) and "$ref" not in items:
        return f"Array (list of {_join_or(_type_labels(items))})"
    return "Array (list)"


def _type_labels(
    schema: Any,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
) -> list[str]:
    """Retourne les types possibles d'une valeur."""
    if ref is not None:
        if ref.is_object:
            return [f"{ref.display} object (alist)"]
        inner = _join_or(_type_labels(ref.schema, item_ref=ref.item_ref))
        return [f"{ref.display} ({inner})"]

    if schema is True:
        return ["Any value"]
    if schema is False:
        return ["Never"]
    if not isinstance(schema, dict):
        return ["Any value"]
    if "$ref" in schema:
        return ["Referenced value"]

    type_ = schema.get("type")
    if type_ is None:
        if is_object_schema(schema):
            return ["Object (alist)"]
        if is_array_schema(schema):
            return [_array_label(schema, item_ref)]
        return ["Any value"]

    types = type_ if isinstance(type_, list) else [type_]
    labels: list[str] = []
    for name in types:
        if name == "array":
            labels.append(_array_label(schema, item_ref))
        else:
            labels.extend(_SCALAR_LABELS.get(name, [str(name)]))
    return _dedupe(labels) or ["Any value"]


def _returns_label(
    schema: Any,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
) -> str:
    """Décrit la valeur retournée par un accesseur."""
    labels = _dedupe([*_type_labels(schema, ref, item_ref), "'null", "'missing"])
    return _join_or(labels)


def _doc_comment(
    *,
    description: str,
    params: list[tuple[str, str]],
    returns: str,
    remark: str,
) -> str:
    """Construit un commentaire de documentation au format AutoLispExt."""
    lines = [";|"]
    description_lines = _doc_lines(description)
    lines.append(f"  @Description {description_lines[0]}")
    lines.extend(f"    {line}" for line in description_lines[1:])
    for name, text in params:
        lines.append(f"  @Param {name} {_sentence(_inline_text(text))}")
    lines.append(f"  @Returns {_sentence(_inline_text(returns))}")
    lines.append(f"  @Remark {_inline_text(remark)}")
    lines.append("|;")
    return "\n".join(lines)


def _emit_accessor(td: TypeDef, field: Field, function_name: str) -> str:
    """Génère un accesseur et sa documentation."""
    display = _inline_text(td.display)
    description = field.description or f'Accès à la propriété "{field.key}".'
    doc = _doc_comment(
        description=description,
        params=[
            ("x", _join_or([f"{display} object (alist)", "'null", "'missing"]))
        ],
        returns=_returns_label(field.schema, field.ref, field.item_ref),
        remark=f"Propriété JSON {_lisp_string(field.key)} de {display}.",
    )
    body = f"(jsc-get x {_lisp_string(field.key)})"
    return f"{doc}\n(defun {function_name} (x)\n  {body})\n"


def _emit_type(td: TypeDef, separator: str, used_names: set[str]) -> str:
    """Génère tous les accesseurs d'un type objet."""
    if not td.is_object:
        return ""

    display = _inline_text(td.display)
    title = f";;; {display}"
    if td.description:
        first_line = _inline_text(td.description.splitlines()[0])
        if first_line:
            title += f": {first_line}"

    chunks = []
    for field in td.fields:
        function_name = unique(
            f"{td.name}{separator}{field.name}",
            used_names,
            separator,
        )
        chunks.append(_emit_accessor(td, field, function_name))

    if not chunks:
        chunks = [f";;; {display} n'a aucune propriété nommée.\n"]

    underline = ";;; " + "-" * max(0, 72 - len(title))
    return "\n".join([title, underline]) + "\n" + "\n".join(chunks)


def emit_document(
    types: list[TypeDef],
    *,
    separator: str,
    source_name: str,
    include_runtime: bool = True,
) -> str:
    """Assemble le fichier AutoLISP final."""
    parts = [
        ";;; Généré par jsonschema-to-autolisp. Ne pas modifier.",
        f";;; Source : {_inline_text(source_name)}",
        f";;; Séparateur : {separator}",
        ";;; Sentinelles : 'true 'false 'null 'missing",
        "",
    ]

    if include_runtime:
        parts.extend([RUNTIME_PATH.read_text(encoding="utf-8").rstrip(), ""])

    used_names = set(RUNTIME_FUNCTIONS)
    chunks = []
    for td in types:
        chunk = _emit_type(td, separator, used_names)
        if chunk:
            chunks.append(chunk.rstrip())

    parts.append("\n\n".join(chunks) if chunks else ";;; Aucun accesseur généré.")
    return "\n".join(parts).rstrip() + "\n"
