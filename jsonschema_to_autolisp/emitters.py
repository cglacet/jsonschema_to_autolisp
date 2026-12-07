"""Mise en forme AutoLISP du graphe de types."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .model import Field, TypeDef
from .names import (
    ACCESS_SEPARATOR,
    DEFAULT_DATA_PREFIX,
    DEFAULT_DYNAMIC_ACCESSOR_NAME,
    DEFAULT_OPT_EXPECT,
    DEFAULT_OPT_IS_NONE,
    DEFAULT_OPT_IS_SOME,
    DEFAULT_OPT_OR,
    TYPE_SEPARATOR,
    OptNames,
    identifier,
    reserve,
    validate_data_prefix,
    validate_dynamic_accessor_name,
    validate_prefix,
)
from .schema import Schema, is_array_schema, is_object_schema, pointer_append
from .version import __version__, repository_hash

RUNTIME_PATH = Path(__file__).with_name("runtime.lsp")
DEFAULT_RUNTIME_PREFIX = "jsc_"

# Suffixes du runtime. Le préfixe est configurable via ``runtime_prefix``.
RUNTIME_SUFFIXES = {
    "object_p",
    "key_equal",
    "get",
    "nth",
    "string_p",
    "number_p",
    "integer_p",
    "boolean_p",
    "null_p",
    "missing_p",
    "nil_missing",
    "nil_null",
}

DEFAULT_OPT_NAMES = OptNames()


def _validate_opt_names(opt_names: OptNames, runtime_prefix: str) -> None:
    """Valide les noms des helpers optionnels.

    Args:
        opt_names: Noms configurés.
        runtime_prefix: Préfixe des helpers runtime.

    Raises:
        ValueError: Si un nom est invalide ou entre en collision avec le
            runtime préfixé.

    Impact : garantit que les helpers ``opt_*`` restent des symboles globaux
    distincts des helpers runtime.
    """
    opt_names.validate()
    runtime_names = {
        f"{runtime_prefix}{suffix}".casefold() for suffix in RUNTIME_SUFFIXES
    }
    for key, name in opt_names.entries():
        if name.casefold() in runtime_names:
            raise ValueError(f"{key} : collision avec un helper runtime ({name!r})")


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

    Impact : produit les titres et les lignes ``@Param``/``@Returns``.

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
    "object": ["Object (list of pairs)"],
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
        return [f"{ref.display} object (list of pairs)"]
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
        return ["Object (list of pairs)"]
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


def _sentinel_labels(
    *,
    missing_as_nil: bool,
    null_as_nil: bool,
) -> list[str]:
    """Retourne les sentinelles encore possibles dans un type.

    Args:
        missing_as_nil: ``'missing`` est remplacé par ``nil``.
        null_as_nil: ``'null`` est remplacé par ``nil``.

    Returns:
        Les labels à ajouter à un type de retour.
    """
    labels = []
    if not null_as_nil:
        labels.append("'null")
    if not missing_as_nil:
        labels.append("'missing")
    if missing_as_nil or null_as_nil:
        labels.append("nil")
    return labels


def _nil_wrap(
    body: str,
    *,
    runtime_prefix: str,
    missing_as_nil: bool,
    null_as_nil: bool,
) -> str:
    """Enveloppe une lecture avec les conversions de sentinelles.

    Args:
        body: Expression AutoLISP de lecture.
        runtime_prefix: Préfixe des helpers runtime.
        missing_as_nil: Convertir ``'missing`` en ``nil``.
        null_as_nil: Convertir ``'null`` en ``nil``.

    Returns:
        L'expression éventuellement enveloppée.
    """
    if missing_as_nil:
        body = f"({runtime_prefix}nil_missing {body})"
    if null_as_nil:
        body = f"({runtime_prefix}nil_null {body})"
    return body


def _returns_label(
    schema: Schema,
    ref: TypeDef | None = None,
    item_ref: TypeDef | None = None,
    *,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
) -> str:
    """Décrit la valeur retournée par un accesseur.

    Impact : définit la ligne ``@Returns`` de chaque accesseur.

    Args:
        schema: Schéma de la valeur.
        ref: Type nommé éventuellement associé.
        item_ref: Type des éléments pour un tableau.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.

    Returns:
        Un label incluant les sentinelles encore possibles.
    """
    sentinels = _sentinel_labels(
        missing_as_nil=missing_as_nil,
        null_as_nil=null_as_nil,
    )
    labels = _dedupe([*_type_labels(schema, ref, item_ref), *sentinels])
    return ", ".join(labels)


def _argument_prefix(data_prefix: str) -> str:
    """Retourne le préfixe d'argument sans le séparateur final."""
    prefix = data_prefix[:-1] if data_prefix.endswith(":") else data_prefix
    return prefix[:-1] if prefix.endswith("_") else prefix


def _argument_name(data_prefix: str, type_name: str) -> str:
    """Construit le nom du paramètre AutoLISP d'un accesseur."""
    suffix = identifier(type_name)
    prefix = _argument_prefix(data_prefix)
    return f"{prefix}_{suffix}" if prefix else suffix


def _example_variable(
    data_prefix: str,
    type_name: str,
    *,
    global_data: bool,
) -> str:
    """Construit un exemple de variable de données pour la documentation."""
    name = f"{data_prefix}{identifier(type_name)}"
    return f"*{name}*" if global_data else name


def _json_path(keys: list[str]) -> str:
    """Met en forme un chemin JSON pour la documentation."""
    return ".".join(_lisp_string(key) for key in keys)


def _parent_type_name(td: TypeDef) -> str | None:
    """Retourne le nom du type parent d'un alias inline."""
    if not td.path or TYPE_SEPARATOR not in td.name:
        return None
    parts = td.name.split(TYPE_SEPARATOR)
    keep = len(parts) - len(td.path)
    if keep < 1:
        return None
    return TYPE_SEPARATOR.join(parts[:keep])


def _doc_comment(
    *,
    description: str,
    param_name: str,
    param_type: str,
    param_description: str,
    returns_type: str,
    returns_description: str,
) -> str:
    """Construit un commentaire de documentation au format AutoLispExt.

    Impact : construit le bloc de documentation placé avant chaque ``defun``.

    Args:
        description: Description principale de la fonction.
        param_name: Nom du paramètre.
        param_type: Types acceptés par le paramètre, entre chevrons.
        param_description: Description du paramètre.
        returns_type: Types retournés, entre chevrons.
        returns_description: Description du retour et correspondance JSON.

    Returns:
        Le bloc ``;| ... |;`` complet.
    """
    lines = [";| @Global"]
    description_lines = _doc_lines(description)
    lines.extend(f"   {line}" for line in description_lines)
    lines.append(
        f"   @Param {param_name} <{_inline_text(param_type)}> : "
        f"{_sentence(_inline_text(param_description))}"
    )
    lines.append(
        f"   @Returns <{_inline_text(returns_type)}> "
        f"{_sentence(_inline_text(returns_description))}"
    )
    lines.append("|;")
    return "\n".join(lines)


def _emit_accessor(  # noqa: PLR0913 - options de l'accesseur
    td: TypeDef,
    field: Field,
    function_name: str,
    runtime_get: str,
    runtime_prefix: str,
    *,
    path: list[str],
    param_display: str,
    param_type_name: str,
    remark_display: str,
    data_prefix: str,
    global_data: bool,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
) -> str:
    """Génère un accesseur et sa documentation.

    Impact : produit un ``defun`` public et sa documentation ; c'est l'unité
    de sortie visible.

    Args:
        td: Type parent.
        field: Propriété lue par l'accesseur.
        function_name: Nom AutoLISP de la fonction.
        runtime_get: Nom préfixé de la fonction runtime de lecture.
        runtime_prefix: Préfixe des helpers runtime.
        path: Clés JSON à traverser avant de lire la propriété.
        param_display: Nom lisible de l'objet attendu.
        param_type_name: Nom du type attendu pour construire l'argument.
        remark_display: Nom lisible du type qui porte la propriété.
        data_prefix: Préfixe des variables de données.
        global_data: Indiquer que les variables de données sont globales.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.

    Returns:
        Le code AutoLISP du ``defun``.
    """
    display = _inline_text(remark_display)
    param_display = _inline_text(param_display)
    field_description = field.description or f'Accès à la propriété "{field.key}".'
    argument = _argument_name(data_prefix, param_type_name)
    example = _example_variable(
        data_prefix,
        param_type_name,
        global_data=global_data,
    )
    owner = _inline_text(td.parent_display) if path and td.parent_display else display
    param_labels = [
        f"{param_display} object (list of pairs)",
        *_sentinel_labels(
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
        ),
    ]
    doc = _doc_comment(
        description=field_description,
        param_name=argument,
        param_type=", ".join(param_labels),
        param_description=f"Objet {param_display} à parcourir. Exemple : `{example}`.",
        returns_type=_returns_label(
            field.schema,
            field.ref,
            field.item_ref,
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
        ),
        returns_description=(
            f"Champ JSON {_json_path([*path, field.key])} dans {owner}."
        ),
    )
    access = argument
    for key in path:
        access = f"({runtime_get} {access} {_lisp_string(key)})"
    body = f"({runtime_get} {access} {_lisp_string(field.key)})"
    body = _nil_wrap(
        body,
        runtime_prefix=runtime_prefix,
        missing_as_nil=missing_as_nil,
        null_as_nil=null_as_nil,
    )
    return f"{doc}\n(defun {function_name} ({argument})\n  {body}\n)\n"


def _parent_accessor_prefix(td: TypeDef) -> str | None:
    """Retourne le préfixe d'accès depuis le parent d'un type inline.

    Args:
        td: Type inline.

    Returns:
        Le préfixe ``parent->chemin``, ou ``None`` si le type n'est pas inline.
    """
    if not td.path or TYPE_SEPARATOR not in td.name:
        return None
    parts = td.name.split(TYPE_SEPARATOR)
    keep = len(parts) - len(td.path)
    if keep < 1:
        return None
    parent = TYPE_SEPARATOR.join(parts[:keep])
    return parent + "".join(f"{ACCESS_SEPARATOR}{part}" for part in parts[keep:])


@dataclass(frozen=True)
class _AccessorSpec:
    """Description d'un accesseur avant réservation de son nom."""

    field: Field
    name: str
    path: tuple[str, ...]
    param_display: str
    param_type_name: str
    remark_display: str
    parent_alias: bool = False


def _accessor_specs(td: TypeDef, *, prefix: str) -> list[_AccessorSpec]:
    """Construit les accesseurs d'un type dans l'ordre d'émission.

    Impact : centralise les noms et les paramètres utilisés à la fois par
    l'émetteur et par les pages de documentation.

    Args:
        td: Type objet à parcourir.
        prefix: Préfixe commun des accesseurs.

    Returns:
        Les accesseurs du type, alias de parent compris.
    """
    if not td.is_object or not td.fields:
        return []

    specs = [
        _AccessorSpec(
            field=field,
            name=f"{prefix}{td.name}{ACCESS_SEPARATOR}{field.name}",
            path=(),
            param_display=td.display,
            param_type_name=td.name,
            remark_display=td.display,
        )
        for field in td.fields
    ]
    parent_prefix = _parent_accessor_prefix(td)
    if parent_prefix is not None:
        parent_type = _parent_type_name(td) or td.name
        specs.extend(
            _AccessorSpec(
                field=field,
                name=f"{prefix}{parent_prefix}{ACCESS_SEPARATOR}{field.name}",
                path=tuple(td.path),
                param_display=td.parent_display or td.display,
                param_type_name=parent_type,
                remark_display=td.display,
                parent_alias=True,
            )
            for field in td.fields
        )
    return specs


@dataclass(frozen=True)
class _DynamicAccessorSpec:
    """Description d'un accesseur dynamique avant réservation."""

    name: str
    path: tuple[str, ...]
    param_display: str
    param_type_name: str
    parent_alias: bool = False


def _dynamic_accessor_specs(
    td: TypeDef,
    *,
    prefix: str,
    dynamic_accessor_name: str,
) -> list[_DynamicAccessorSpec]:
    """Construit les accesseurs dynamiques d'un type.

    Args:
        td: Type objet.
        prefix: Préfixe commun des accesseurs.
        dynamic_accessor_name: Suffixe après ``->``.

    Returns:
        L'accesseur du type et, pour un type inline, son alias depuis le parent.
    """
    if not td.is_object:
        return []

    specs = [
        _DynamicAccessorSpec(
            name=(f"{prefix}{td.name}{ACCESS_SEPARATOR}{dynamic_accessor_name}"),
            path=(),
            param_display=td.display,
            param_type_name=td.name,
        )
    ]
    parent_prefix = _parent_accessor_prefix(td)
    if parent_prefix is not None:
        specs.append(
            _DynamicAccessorSpec(
                name=(
                    f"{prefix}{parent_prefix}{ACCESS_SEPARATOR}{dynamic_accessor_name}"
                ),
                path=tuple(td.path),
                param_display=td.parent_display or td.display,
                param_type_name=_parent_type_name(td) or td.name,
                parent_alias=True,
            )
        )
    return specs


def _key_mapping(fields: list[Field], *, variable: str = "cle") -> str:
    """Construit la conversion clé normalisée vers clé JSON d'origine.

    Args:
        fields: Champs du type.
        variable: Nom de la variable AutoLISP contenant la clé.

    Returns:
        Une expression AutoLISP qui préserve les clés inconnues.
    """
    clauses = " ".join(
        f"((equal {variable} {_lisp_string(field.name)}) {_lisp_string(field.key)})"
        for field in fields
        if field.name != field.key
    )
    if not clauses:
        return variable
    return f"(cond {clauses} (T {variable}))"


def _emit_dynamic_accessor(
    td: TypeDef,
    spec: _DynamicAccessorSpec,
    runtime_get: str,
    runtime_prefix: str,
    *,
    data_prefix: str,
    global_data: bool,
    missing_as_nil: bool,
    null_as_nil: bool,
) -> str:
    """Génère un accesseur dynamique et sa documentation.

    Args:
        td: Type objet porteur des propriétés.
        spec: Description de l'accesseur dynamique.
        runtime_get: Helper de lecture runtime.
        runtime_prefix: Préfixe des helpers runtime.
        data_prefix: Préfixe des variables de données.
        global_data: Variables de données globales.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.

    Returns:
        Le code AutoLISP du ``defun``.
    """
    argument = _argument_name(data_prefix, spec.param_type_name)
    example = _example_variable(
        data_prefix,
        spec.param_type_name,
        global_data=global_data,
    )
    display = _inline_text(spec.param_display) or _inline_text(td.display)
    access = argument
    for key in spec.path:
        access = f"({runtime_get} {access} {_lisp_string(key)})"
    body = f"({runtime_get} {access} {_key_mapping(td.fields)})"
    body = _nil_wrap(
        body,
        runtime_prefix=runtime_prefix,
        missing_as_nil=missing_as_nil,
        null_as_nil=null_as_nil,
    )
    param_labels = [
        f"{display} object (list of pairs)",
        *_sentinel_labels(
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
        ),
    ]
    returns = ", ".join(
        [
            "R",
            *_sentinel_labels(
                missing_as_nil=missing_as_nil,
                null_as_nil=null_as_nil,
            ),
        ]
    )
    doc = "\n".join(
        [
            ";| @Global",
            "   Lit une propriété par sa clé normalisée.",
            "   @Param cle \\<String\\> : Clé normalisée ; la clé JSON d'origine "
            "reste acceptée.",
            f"   @Param {argument} \\<{_inline_text(', '.join(param_labels))}\\> : "
            f"Objet {display} à parcourir. Exemple : `{example}`.",
            f"   @Returns \\<{_inline_text(returns)}\\> Valeur JSON associée à la clé.",
            "|;",
        ]
    )
    return f"{doc}\n(defun {spec.name} (cle {argument})\n  {body}\n)\n"


def accessor_count(td: TypeDef) -> int:
    """Compte les accesseurs générés pour un type objet.

    Impact : fournit le nombre affiché par le résumé CLI pour un type, alias
    compris.

    Args:
        td: Type à compter.

    Returns:
        Le nombre de fonctions ``defun`` produites pour ce type.
    """
    return len(_accessor_specs(td, prefix="")) + len(
        _dynamic_accessor_specs(
            td,
            prefix="",
            dynamic_accessor_name=DEFAULT_DYNAMIC_ACCESSOR_NAME,
        )
    )


def accessor_groups(
    types: list[TypeDef],
    *,
    prefix: str = "",
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
) -> list[tuple[TypeDef, list[str]]]:
    """Regroupe les accesseurs générés par type.

    Impact : fournit les fonctions utilisées par les pages de documentation
    générées, sans reparcourir le texte AutoLISP.

    Args:
        types: Types compilés dans l'ordre d'émission.
        prefix: Préfixe commun des accesseurs.
        dynamic_accessor_name: Nom de l'accesseur dynamique.

    Returns:
        Les types objet avec la liste de leurs noms d'accesseurs, alias de
        parent compris.
    """
    dynamic_accessor_name = validate_dynamic_accessor_name(dynamic_accessor_name)
    groups: list[tuple[TypeDef, list[str]]] = []
    by_name: dict[str, list[str]] = {}
    for td in types:
        if not td.is_object:
            continue
        names: list[str] = []
        groups.append((td, names))
        by_name[td.name] = names

    for td in types:
        for spec in _accessor_specs(td, prefix=prefix):
            target = by_name.get(td.name)
            if spec.parent_alias and spec.param_type_name in by_name:
                target = by_name[spec.param_type_name]
            if target is not None:
                target.append(spec.name)
    for td in types:
        for spec in _dynamic_accessor_specs(
            td,
            prefix=prefix,
            dynamic_accessor_name=dynamic_accessor_name,
        ):
            target = by_name.get(td.name)
            if spec.parent_alias and spec.param_type_name in by_name:
                target = by_name[spec.param_type_name]
            if target is not None:
                target.append(spec.name)
    return groups


def _emit_type(
    td: TypeDef,
    used_names: dict[str, str],
    prefix: str,
    runtime_get: str,
    runtime_prefix: str,
    data_prefix: str,
    global_data: bool,
    *,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
    dynamic_accessor_name: str = DEFAULT_DYNAMIC_ACCESSOR_NAME,
) -> str:
    """Génère tous les accesseurs d'un type objet.

    Impact : fixe l'ordre, les noms et les collisions des accesseurs
    d'un type via
    [`_emit_accessor`][jsonschema_to_autolisp.emitters._emit_accessor]
    et [`reserve`][jsonschema_to_autolisp.names.reserve].

    Args:
        td: Type à émettre.
        used_names: Noms de fonctions déjà réservés et pointeur JSON de leur
            origine. Modifié sur place.
        prefix: Préfixe commun des accesseurs générés.
        runtime_get: Nom du helper de lecture du runtime.
        runtime_prefix: Préfixe des helpers runtime.
        data_prefix: Préfixe des variables de données.
        global_data: Indiquer que les variables de données sont globales.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.
        dynamic_accessor_name: Nom de l'accesseur dynamique.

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

    specs = _accessor_specs(td, prefix=prefix)
    dynamic_specs = _dynamic_accessor_specs(
        td,
        prefix=prefix,
        dynamic_accessor_name=dynamic_accessor_name,
    )
    fields_by_function = {spec.name: spec.field for spec in specs}
    for dynamic_spec in dynamic_specs:
        field = fields_by_function.get(dynamic_spec.name)
        if field is not None:
            raise ValueError(
                f"la propriété {field.key!r} de {display} entre en collision "
                f"avec l'accesseur dynamique {dynamic_spec.name!r}"
            )
    for dynamic_spec in dynamic_specs:
        reserve(
            dynamic_spec.name,
            used_names,
            pointer_append(td.json_path, "accesseur-dynamique"),
        )

    chunks = []
    for spec in specs:
        path = pointer_append(td.json_path, "properties", spec.field.key)
        function_name = reserve(spec.name, used_names, path)
        chunks.append(
            _emit_accessor(
                td,
                spec.field,
                function_name,
                runtime_get,
                runtime_prefix,
                path=list(spec.path),
                param_display=spec.param_display,
                param_type_name=spec.param_type_name,
                remark_display=spec.remark_display,
                data_prefix=data_prefix,
                global_data=global_data,
                missing_as_nil=missing_as_nil,
                null_as_nil=null_as_nil,
            )
        )

    if not chunks:
        chunks = [f";;; {display} n'a aucune propriété nommée.\n"]

    for dynamic_spec in dynamic_specs:
        chunks.append(
            _emit_dynamic_accessor(
                td,
                dynamic_spec,
                runtime_get,
                runtime_prefix,
                data_prefix=data_prefix,
                global_data=global_data,
                missing_as_nil=missing_as_nil,
                null_as_nil=null_as_nil,
            )
        )

    underline = ";;; " + "-" * max(0, 72 - len(title))
    return f"{title}\n{underline}\n" + "\n".join(chunks)


def _runtime_text(
    runtime_prefix: str,
    opt_names: OptNames,
    *,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
) -> str:
    """Charge le runtime et applique les préfixes configurés.

    Impact : fournit le même bloc runtime aux accesseurs et au fichier séparé.

    Args:
        runtime_prefix: Préfixe des helpers, déjà validé.
        opt_names: Noms des helpers optionnels.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.

    Returns:
        Le contenu du runtime, sans ligne vide finale.
    """
    runtime = RUNTIME_PATH.read_text(encoding="utf-8").rstrip()
    if runtime_prefix != DEFAULT_RUNTIME_PREFIX:
        runtime = runtime.replace(DEFAULT_RUNTIME_PREFIX, runtime_prefix)
    replacements = {
        DEFAULT_OPT_IS_NONE: opt_names.is_none,
        DEFAULT_OPT_IS_SOME: opt_names.is_some,
        DEFAULT_OPT_OR: opt_names.or_,
        DEFAULT_OPT_EXPECT: opt_names.expect,
    }
    changed = {
        source: target for source, target in replacements.items() if source != target
    }
    if changed:
        pattern = re.compile(
            "|".join(
                re.escape(source) for source in sorted(changed, key=len, reverse=True)
            )
        )
        runtime = pattern.sub(lambda match: changed[match.group(0)], runtime)
    if missing_as_nil or null_as_nil:
        runtime = runtime.replace(
            "  (or (eq valeur 'missing) (eq valeur 'null))",
            "  (or (eq valeur 'missing) (eq valeur 'null) (null valeur))",
        )
    return runtime


def emit_runtime(
    *,
    source_name: str = "runtime.lsp",
    runtime_prefix: str = DEFAULT_RUNTIME_PREFIX,
    opt_names: OptNames | None = None,
    missing_as_nil: bool = False,
    null_as_nil: bool = False,
    generated_at: str | None = None,
    command_line: str | None = None,
) -> str:
    """Produit un fichier runtime AutoLISP autonome.

    Impact : permet à ``jsc2lsp codegen`` de séparer le runtime des accesseurs
    tout en conservant l'en-tête reproductible du projet.

    Args:
        source_name: Nom affiché dans l'en-tête.
        runtime_prefix: Préfixe des helpers du runtime.
        opt_names: Noms des helpers optionnels, ou ``None`` pour les défauts.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.
        generated_at: Date de génération à afficher, ou ``None``.
        command_line: Commande complète à rappeler dans l'en-tête.

    Returns:
        Le contenu complet du fichier runtime.

    Raises:
        ValueError: Si un préfixe ou un nom de helper n'est pas un symbole
            AutoLISP valide, ou si deux noms entrent en collision.

    Example:
        ```python
        >>> emit_runtime().splitlines()[0]
        ';;; Généré par jsonschema-to-autolisp. Ne pas modifier.'
        ```
    """
    runtime_prefix = validate_prefix(runtime_prefix)
    opt_names = opt_names or DEFAULT_OPT_NAMES
    _validate_opt_names(opt_names, runtime_prefix)
    parts = [
        ";;; Généré par jsonschema-to-autolisp. Ne pas modifier.",
        f";;; Version : {__version__}",
    ]
    commit = repository_hash()
    if commit:
        parts.append(f";;; Commit jsc2lsp : {commit}")
    parts.extend(
        [
            f";;; Source : {_inline_text(source_name)}",
        ]
    )
    if command_line:
        parts.append(f";;; Commande : {_inline_text(command_line)}")
    parts.extend(
        [
            f";;; Préfixe runtime : {_inline_text(runtime_prefix) or '(aucun)'}",
            ";;; Runtime AutoLISP.",
            ";;; Sentinelles : 'true 'false 'null 'missing",
        ]
    )
    if generated_at:
        parts.append(f";;; Date de génération : {_inline_text(generated_at)}")
    parts.extend(
        [
            "",
            _runtime_text(
                runtime_prefix,
                opt_names,
                missing_as_nil=missing_as_nil,
                null_as_nil=null_as_nil,
            ),
        ]
    )
    return "\n".join(parts).rstrip() + "\n"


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


def emit_document(  # noqa: PLR0913 - options d'en-tete
    types: list[TypeDef],
    *,
    schema: Schema,
    source_name: str,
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
    command_line: str | None = None,
    data_prefix: str = DEFAULT_DATA_PREFIX,
    global_data: bool = True,
) -> str:
    """Assemble le fichier AutoLISP final.

    La fonction réunit l'en-tête, le runtime optionnel et les groupes
    d'accesseurs produits par
    [`_emit_type`][jsonschema_to_autolisp.emitters._emit_type].

    Args:
        types: Types à émettre.
        schema: Schéma source, utilisé pour l'empreinte et l'inclusion.
        source_name: Nom du schéma source pour l'en-tête.
        include_runtime: Inclure le runtime dans la sortie.
        include_schema: Inclure le schéma JSON en commentaire.
        generated_at: Date de génération à afficher, ou ``None``.
        source_modified_at: Date de modification du schéma, ou ``None``.
        prefix: Préfixe commun des accesseurs générés.
        runtime_prefix: Préfixe des helpers du runtime.
        opt_names: Noms des helpers optionnels, ou ``None`` pour les défauts.
        missing_as_nil: Remplacer ``'missing`` par ``nil``.
        null_as_nil: Remplacer ``'null`` par ``nil``.
        dynamic_accessor_name: Nom de l'accesseur dynamique.
        runtime_at_end: Placer le runtime après les accesseurs.
        command_line: Commande complète à rappeler dans l'en-tête.
        data_prefix: Préfixe des variables de données.
        global_data: Indiquer que les variables de données sont globales.

    Returns:
        Le contenu complet du fichier AutoLISP.

    Raises:
        ValueError: Si un préfixe ou un nom de helper n'est pas un symbole
            AutoLISP valide, ou si deux noms entrent en collision.

    Example:
        ```python
        >>> emit_document([], schema={}, source_name="empty.json")
        ';;; Généré par jsonschema-to-autolisp. Ne pas modifier.\\n...'
        ```
    """
    prefix = validate_prefix(prefix)
    runtime_prefix = validate_prefix(runtime_prefix)
    opt_names = opt_names or DEFAULT_OPT_NAMES
    _validate_opt_names(opt_names, runtime_prefix)
    dynamic_accessor_name = validate_dynamic_accessor_name(dynamic_accessor_name)
    data_prefix = validate_data_prefix(data_prefix)
    parts = [
        ";;; Généré par jsonschema-to-autolisp. Ne pas modifier.",
        f";;; Version : {__version__}",
    ]
    commit = repository_hash()
    if commit:
        parts.append(f";;; Commit jsc2lsp : {commit}")
    parts.extend(
        [
            f";;; Source : {_inline_text(source_name)}",
        ]
    )
    if command_line:
        parts.append(f";;; Commande : {_inline_text(command_line)}")
    parts.extend(
        [
            f";;; Préfixe : {_inline_text(prefix) or '(aucun)'}",
            f";;; Préfixe runtime : {_inline_text(runtime_prefix) or '(aucun)'}",
        ]
    )
    if source_modified_at:
        parts.append(f";;; Date du schéma : {_inline_text(source_modified_at)}")
    if generated_at:
        parts.append(f";;; Date de génération : {_inline_text(generated_at)}")
    parts.extend(
        [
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
        runtime = _runtime_text(
            runtime_prefix,
            opt_names,
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
        )
        if not runtime_at_end:
            parts.extend([runtime, ""])

    used_names = {f"{runtime_prefix}{suffix}": "runtime" for suffix in RUNTIME_SUFFIXES}
    for key, name in opt_names.entries():
        used_names[name] = f"helper {key}"
    chunks = []
    runtime_get = f"{runtime_prefix}get"
    for td in types:
        chunk = _emit_type(
            td,
            used_names,
            prefix,
            runtime_get,
            runtime_prefix,
            data_prefix,
            global_data,
            missing_as_nil=missing_as_nil,
            null_as_nil=null_as_nil,
            dynamic_accessor_name=dynamic_accessor_name,
        )
        if chunk:
            chunks.append(chunk.rstrip())

    parts.append("\n\n".join(chunks) if chunks else ";;; Aucun accesseur généré.")
    if runtime is not None and runtime_at_end:
        parts.extend(["", runtime])
    return "\n".join(parts).rstrip() + "\n"
