# Compilateur

Le compilateur transforme un JSON Schema en un graphe de `TypeDef` et `Field`.
C'est l'endroit où les références sont résolues et où les noms AutoLISP sont
choisis.

## Le modèle

`TypeDef` représente un schéma nommé : racine, entrée de `$defs`, ou type
synthétique pour un objet inline. `Field` représente une propriété et pointe
éventuellement vers un autre type.

::: jsonschema_to_autolisp.compiler.TypeDef
    options:
      members: [is_object]

::: jsonschema_to_autolisp.compiler.Field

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

Les noms JSON sont découpés en mots, translittérés, puis assemblés avec le
séparateur choisi. Les collisions reçoivent un suffixe numérique.

::: jsonschema_to_autolisp.compiler.identifier

::: jsonschema_to_autolisp.compiler.pascal

::: jsonschema_to_autolisp.compiler.unique

## Détection et métadonnées

Ces helpers répondent à des questions simples sur un schéma. Ils sont
documentés pour les mainteneurs.

::: jsonschema_to_autolisp.compiler.is_object_schema

::: jsonschema_to_autolisp.compiler.is_array_schema

::: jsonschema_to_autolisp.compiler._has_type

::: jsonschema_to_autolisp.compiler._title

::: jsonschema_to_autolisp.compiler._description

::: jsonschema_to_autolisp.compiler._ref_tail

::: jsonschema_to_autolisp.compiler._specification

::: jsonschema_to_autolisp.compiler._split_words
