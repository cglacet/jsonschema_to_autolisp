---
icon: lucide/rocket
---

# jsonschema-to-autolisp

Génère une bibliothèque d'accesseurs AutoLISP en lecture seule à partir d'un
JSON Schema.

!!! warning "Avertissement IA"

    Ce projet a été codé par **DeepSeek V4.1 Flash**
    (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
    avec `uv`, `pytest` et VeLisp.

Le JSON n'est pas analysé en AutoLISP : une autre étape Python convertit le JSON
en structures AutoLISP, et ce projet génère les accesseurs typés au-dessus de
ces données.

## Démarrage rapide

```bash
uv sync
uv run jsc2lsp person.schema.json -o person.lsp
```

Exemple d'accesseur généré :

```lisp
;|
  @Description Full name.
  @Param x Person object (alist), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person:name (x)
  (jsc-get x "name"))
```

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | alist pointée : `(("name" . "Alice") ("age" . 42))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` | `'true` |
| `false` | `'false` |
| `null` | `'null` |

Les accesseurs ajoutent `'missing` lorsque la clé est absente ou que la valeur
ne peut pas être parcourue. `'null` et `'missing` se propagent dans les accès
imbriqués.

## CLI

La commande utilise Cyclopts et Rich : aide colorée, barre de progression,
résumé des types générés et messages d'erreur lisibles.

```bash
uv run jsc2lsp --help
uv run jsc2lsp person.schema.json --separator=- -o person.lsp
```

`--quiet` désactive couleurs et progression.

## Pour aller plus loin

- [Guide de maintenance](maintenance.md)
- [README du dépôt](https://github.com/cglacet/jsonschema_to_autolisp#readme)
- [Code source](https://github.com/cglacet/jsonschema_to_autolisp)

## Licence

Distribué sous **GPL-3.0-only**. Voir
[LICENSE](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/LICENSE).
