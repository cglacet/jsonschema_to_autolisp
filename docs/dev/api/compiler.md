---
icon: lucide/cpu
---

# Compilation

Le compilateur transforme un JSON Schema en un graphe de `TypeDef` et `Field`.
C’est ici que les `$ref` sont résolus et que les noms AutoLISP prennent forme.
Les `$ref` vers un fichier JSON Schema local sont chargés et validés par
`_retrieve_local`. Voir
[Schémas avancés](../../guide/advanced-schemas.md#references-vers-un-fichier-local).

## Compilateur

`SchemaCompiler.build` est la méthode publique. Les méthodes listées ensuite
sont les points d’entrée internes les plus utiles pour comprendre la résolution
des références, des objets inline et des tableaux.

::: jsonschema_to_autolisp.compiler.SchemaCompiler
    options:
      members:
        - build
        - _register_defs
        - _register_root
        - _process_fields
        - _process_items
        - _resolve
        - _type_for_ref

## Modèle intermédiaire

`TypeDef` représente un schéma nommé : racine, entrée de `$defs` ou type
synthétique. `Field` représente une propriété et son type éventuel.

::: jsonschema_to_autolisp.model.TypeDef

::: jsonschema_to_autolisp.model.Field

## Noms AutoLISP

Les noms sont normalisés avant d’être réservés. `_` relie les mots, `:` introduit
un type synthétique et `->` sépare les lectures de propriété.

::: jsonschema_to_autolisp.names.identifier

::: jsonschema_to_autolisp.names.pascal

::: jsonschema_to_autolisp.names.reserve

::: jsonschema_to_autolisp.names.validate_prefix

::: jsonschema_to_autolisp.names.validate_data_prefix

## Inspection des schémas

Ces helpers répondent aux questions structurelles utilisées par le compilateur.
La détection de dialecte est déléguée à
`referencing.Resource.from_contents`.

::: jsonschema_to_autolisp.schema.is_object_schema

::: jsonschema_to_autolisp.schema.is_array_schema

::: jsonschema_to_autolisp.schema.ref_tail
