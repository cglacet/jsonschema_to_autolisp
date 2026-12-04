---
icon: lucide/cpu
---

# Compilateur

Le compilateur transforme un JSON Schema en un graphe de `TypeDef` et `Field`.
C'est l'endroit où les références sont résolues et où les noms AutoLISP sont
construits.

## Le modèle

`TypeDef` représente un schéma nommé : racine, entrée de `$defs`, ou type
synthétique pour un objet inline. `Field` représente une propriété et pointe
éventuellement vers un autre type.

::: jsonschema_to_autolisp.model.TypeDef
    options:
      members: [is_object]

::: jsonschema_to_autolisp.model.Field

## Le compilateur

`SchemaCompiler` orchestre la validation, la résolution des références et la
construction du graphe. La méthode publique `build` retourne les types dans
l'ordre d'émission ; les méthodes `_...` sont internes.

::: jsonschema_to_autolisp.compiler.SchemaCompiler
    options:
      members:
        - build
        - _create_type
        - _display_name
        - _ensure_type
        - _existing_type
        - _item_ref_for
        - _iter_defs
        - _make_field
        - _move_to_front
        - _process_fields
        - _process_items
        - _process_type
        - _register_defs
        - _register_root
        - _reserve_root_name
        - _resolve
        - _type_for_ref
      show_source: false

## Les noms

Les noms JSON sont découpés en mots et translittérés. `_` relie les mots d'un
même nom, `:` introduit un type synthétique et `->` marque une lecture de
propriété. Une collision de noms lève une erreur.

::: jsonschema_to_autolisp.names.identifier

::: jsonschema_to_autolisp.names.pascal

::: jsonschema_to_autolisp.names.reserve

## Détection et métadonnées

Ces helpers répondent à des questions simples sur un schéma. Ils sont
documentés pour les mainteneurs.

::: jsonschema_to_autolisp.schema.is_object_schema

::: jsonschema_to_autolisp.schema.is_array_schema

::: jsonschema_to_autolisp.schema.has_type

::: jsonschema_to_autolisp.schema.title

::: jsonschema_to_autolisp.schema.description

::: jsonschema_to_autolisp.schema.ref_tail

::: jsonschema_to_autolisp.schema.specification

::: jsonschema_to_autolisp.names._split_words
