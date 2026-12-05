---
icon: lucide/file-code
---

# Émetteurs

Les émetteurs transforment le graphe de types en AutoLISP lisible. Ils gèrent
les noms de fonctions, les collisions, les commentaires de documentation et
l'échappement des textes.

## Point d'entrée

`emit_document` assemble le fichier final : en-tête, runtime optionnel et
groupes d'accesseurs.

::: jsonschema_to_autolisp.emitters.emit_document

## Métadonnées

L'en-tête contient la version du paquet et une empreinte stable du schéma. Le
schéma peut aussi être inclus en commentaire.

::: jsonschema_to_autolisp.emitters._schema_json

::: jsonschema_to_autolisp.emitters._schema_digest

## Texte et commentaires

Ces helpers empêchent les textes du schéma de casser un commentaire ou un
littéral AutoLISP.

::: jsonschema_to_autolisp.emitters._lisp_string

::: jsonschema_to_autolisp.emitters._comment_text

::: jsonschema_to_autolisp.emitters._inline_text

::: jsonschema_to_autolisp.emitters._doc_lines

## Labels de types

Les labels servent uniquement à produire des commentaires `@Param` et
`@Returns` lisibles.

::: jsonschema_to_autolisp.emitters._join_or

::: jsonschema_to_autolisp.emitters._dedupe

::: jsonschema_to_autolisp.emitters._sentence

::: jsonschema_to_autolisp.emitters._array_label

::: jsonschema_to_autolisp.emitters._ref_labels

::: jsonschema_to_autolisp.emitters._untyped_labels

::: jsonschema_to_autolisp.emitters._declared_labels

::: jsonschema_to_autolisp.emitters._type_labels

::: jsonschema_to_autolisp.emitters._returns_label

## Rendu

Le rendu construit les blocs `;| ... |;` et les `defun`, puis réserve les noms
pour éviter les collisions entre accesseurs et avec le runtime.

Un objet inline a deux points de vue : le type synthétique (`person:address`)
et le chemin depuis son parent (`person->address`). `_emit_accessor` produit les
accesseurs correspondants : `person:address->city` lit une adresse, tandis que
`person->address->city` lit une personne puis son adresse, avec des appels
chaînés à `jsc_get`. Le point de vue utilisateur est détaillé dans
[Les noms](../guide/generated-code.md#les-noms).

`accessor_count` compte ces deux points de vue pour le résumé de la CLI.
`accessor_groups` fournit les mêmes noms regroupés par type pour les pages de
documentation générées.

::: jsonschema_to_autolisp.emitters._doc_comment

::: jsonschema_to_autolisp.emitters._emit_accessor

::: jsonschema_to_autolisp.emitters._parent_accessor_prefix

::: jsonschema_to_autolisp.emitters._emit_type

::: jsonschema_to_autolisp.emitters.accessor_count

::: jsonschema_to_autolisp.emitters.accessor_groups
