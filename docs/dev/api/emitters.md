---
icon: lucide/file-code
---

# Émission AutoLISP

Les émetteurs transforment le graphe compilé en code AutoLISP lisible. Ils
s’occupent des noms, des collisions, des docstrings et de l’échappement.

## Assemblage d’un document

`emit_document` produit le fichier final : en-tête, runtime optionnel et groupes
d’accesseurs.

::: jsonschema_to_autolisp.emitters.emit_document

## Runtime séparé

`emit_runtime` produit le fichier runtime autonome utilisé par `codegen`.

::: jsonschema_to_autolisp.emitters.emit_runtime

## Noms des helpers optionnels

`OptNames` regroupe les quatre noms globaux `opt_*`, indépendants du préfixe
runtime.

::: jsonschema_to_autolisp.names.OptNames

## Accesseurs et documentation

`_emit_accessor` génère un `defun` et sa docstring. `_doc_comment` construit le
bloc AutoLispExt.

::: jsonschema_to_autolisp.emitters._emit_accessor

::: jsonschema_to_autolisp.emitters._doc_comment

## Groupes et comptage

`accessor_groups` fournit les mêmes noms regroupés par type pour les pages de
documentation générées. `accessor_count` alimente les résumés de la CLI.

::: jsonschema_to_autolisp.emitters.accessor_groups

::: jsonschema_to_autolisp.emitters.accessor_count
