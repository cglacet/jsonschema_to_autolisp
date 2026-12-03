from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from .model import Field, TypeDef, is_array_like, is_object_like
from .naming import unique

RUNTIME_PATH = Path(__file__).with_name("runtime.lsp")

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

# Validation is deliberately not emitted yet. A future validator emitter can walk
# the same TypeDef/Field graph; every node keeps its raw JSON Schema in .schema.


def lisp_string(value: str) -> str:
    """Render a Python string as an AutoLISP string literal."""
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _comment_text(text: str) -> str:
    return text.replace("|", "/")


def _inline_text(text: str) -> str:
    """Collapse text so it cannot escape a single-line comment or doc tag."""
    text = _comment_text(text)
    return " ".join(text.replace("\r", " ").replace("\n", " ").split())


def _clean_doc_lines(text: str) -> list[str]:
    """Make description text safe for an AutoLISP block comment."""
    lines: list[str] = []
    for line in text.splitlines():
        line = _comment_text(line).rstrip()
        if line.lstrip().startswith("@"):
            line = "- " + line.lstrip()
        lines.append(line)
    return lines or [""]


def _dedupe(items: Iterable[str]) -> list[str]:
    result: list[str] = []
    for item in items:
        if item not in result:
            result.append(item)
    return result


def _sentence(text: str) -> str:
    return text if text.endswith((".", "!", "?")) else text + "."


def join_or(items: Iterable[str]) -> str:
    values = list(items)
    if not values:
        return "Any value"
    if len(values) == 1:
        return values[0]
    if len(values) == 2:
        return f"{values[0]} or {values[1]}"
    return ", ".join(values[:-1]) + ", or " + values[-1]


def _scalar_labels(
    schema: Any,
    item_ref: TypeDef | None = None,
) -> list[str]:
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
        if is_object_like(schema):
            return ["Object (alist)"]
        if is_array_like(schema):
            return [_array_label(schema, item_ref)]
        return ["Any value"]

    types = type_ if isinstance(type_, list) else [type_]
    labels: list[str] = []
    for item in types:
        if item == "string":
            labels.append("String")
        elif item == "integer":
            labels.append("Integer")
        elif item == "number":
            labels.append("Number")
        elif item == "boolean":
            labels.extend(["'true", "'false"])
        elif item == "null":
            labels.append("'null")
        elif item == "array":
            labels.append(_array_label(schema, item_ref))
        elif item == "object":
            labels.append("Object (alist)")
        else:
            labels.append(str(item))
    return _dedupe(labels) or ["Any value"]


def _array_label(schema: dict, item_ref: TypeDef | None = None) -> str:
    if item_ref is not None:
        if is_object_like(item_ref.schema):
            return f"Array (list of {item_ref.display} object)"
        return f"Array (list of {item_ref.display})"

    items = schema.get("items")
    if isinstance(items, dict):
        if "$ref" in items:
            return "Array (list of referenced value)"
        item_labels = _scalar_labels(items)
        return f"Array (list of {join_or(item_labels)})"
    return "Array (list)"


def type_labels(
    schema: Any,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
) -> list[str]:
    """Describe the possible value types for an accessor's return value."""
    if ref is not None:
        if is_object_like(ref.schema):
            return [f"{ref.display} object (alist)"]
        inner = _scalar_labels(ref.schema, ref.item_ref)
        return [f"{ref.display} ({join_or(inner)})"]

    return _scalar_labels(schema, item_ref)


def returns_label(
    schema: Any,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
) -> str:
    labels = type_labels(schema, ref, item_ref)
    labels = _dedupe([*labels, "'null", "'missing"])
    return join_or(labels)


def _doc_comment(
    *,
    description: str,
    params: list[tuple[str, str]],
    returns: str,
    remark: str | None = None,
) -> str:
    lines = [";|"]
    description_lines = _clean_doc_lines(description)
    lines.append(f"  @Description {description_lines[0]}")
    for line in description_lines[1:]:
        lines.append(f"    {line}")

    for name, text in params:
        lines.append(f"  @Param {name} {_sentence(_inline_text(text))}")

    lines.append(f"  @Returns {_sentence(_inline_text(returns))}")

    if remark:
        lines.append(f"  @Remark {_inline_text(remark)}")

    lines.append("|;")
    return "\n".join(lines)


def emit_accessor(td: TypeDef, field: Field, function_name: str) -> str:
    display = _inline_text(td.display)
    description = field.description or f'Access the "{field.key}" property of {display}.'
    param = join_or([f"{display} object (alist)", "'null", "'missing"])
    returns = returns_label(field.schema, field.ref, field.item_ref)
    remark = f"JSON property {lisp_string(field.key)} of {display}."

    doc = _doc_comment(
        description=description,
        params=[("x", param)],
        returns=returns,
        remark=remark,
    )
    body = f"(jsc-get x {lisp_string(field.key)})"
    return f"{doc}\n(defun {function_name} (x)\n  {body})\n"


def emit_type(td: TypeDef, separator: str, used_names: set[str]) -> str:
    if not td.is_object:
        return ""

    display = _inline_text(td.display)
    title = f";;; {display}"
    if td.description:
        first_line = _inline_text(td.description.splitlines()[0])
        if first_line:
            title += f": {first_line}"

    lines = [title, ";;; " + "-" * max(0, 72 - len(title))]
    chunks = []
    for field in td.fields:
        base_name = f"{td.name}{separator}{field.name}"
        function_name = unique(base_name, used_names, separator)
        chunks.append(emit_accessor(td, field, function_name))

    if not chunks:
        chunks = [f";;; {display} has no named properties.\n"]

    return "\n".join(lines) + "\n" + "\n".join(chunks)


def emit_document(
    types: list[TypeDef],
    *,
    separator: str,
    source_name: str,
    include_runtime: bool = True,
) -> str:
    parts = [
        ";;; Generated by jsonschema-to-autolisp. Do not edit.",
        f";;; Source: {_inline_text(source_name)}",
        f";;; Accessor separator: {separator}",
        ";;; Sentinels: 'true 'false 'null 'missing",
        "",
    ]

    if include_runtime:
        parts.append(RUNTIME_PATH.read_text(encoding="utf-8").rstrip())
        parts.append("")

    used_names = set(RUNTIME_FUNCTIONS)
    emitted: list[str] = []
    for td in types:
        chunk = emit_type(td, separator, used_names)
        if chunk:
            emitted.append(chunk.rstrip())

    if emitted:
        parts.append("\n\n".join(emitted))
    else:
        parts.append(";;; No object accessors were generated.")

    return "\n".join(parts).rstrip() + "\n"
