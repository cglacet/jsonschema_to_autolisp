---
icon: lucide/package
---

# API publique

Le paquet expose quelques fonctions stables pour générer du code sans passer par
la CLI.

## Générer un document AutoLISP

`generate` compile un schéma et retourne le fichier AutoLISP complet.

::: jsonschema_to_autolisp.generate

## Convertir des données JSON

Ces fonctions sont utilisées par la commande `data` et par `codegen`.

::: jsonschema_to_autolisp.convert_json_data

::: jsonschema_to_autolisp.parse_json_data

::: jsonschema_to_autolisp.to_lisp

## Personnaliser les helpers optionnels

`OptNames` regroupe les noms des quatre helpers `opt_*` transmis à `generate`.

::: jsonschema_to_autolisp.OptNames

## Compiler un schéma

`SchemaCompiler` est le point d’entrée bas niveau : il construit le graphe de
types, puis `emit_document` le transforme en AutoLISP.

::: jsonschema_to_autolisp.SchemaCompiler
    options:
      members:
        - build
