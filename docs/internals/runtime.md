---
icon: lucide/zap
---

# Runtime AutoLISP

Le runtime est inclus par défaut dans le fichier généré. Il est volontairement
petit et sans dépendance.

## Lecture

| Fonction | Rôle |
|---|---|
| `jsc-get` | lit une clé dans un objet, propage `'missing` et `'null` |
| `jsc-at` | lit un index dans un tableau |
| `jsc-object-p` | reconnaît une alist objet |

```lisp
(jsc-get person "name")        ; valeur, 'null, ou 'missing
(jsc-at (person:tags person) 0) ; premier élément
```

## Prédicats

| Fonction | Test |
|---|---|
| `jsc-string-p` | chaîne |
| `jsc-number-p` | entier ou réel |
| `jsc-integer-p` | entier |
| `jsc-boolean-p` | `'true` ou `'false` |
| `jsc-null-p` | `'null` |
| `jsc-missing-p` | `'missing` |

## Comportement

- `'missing` et `'null` sont propagés par `jsc-get` et `jsc-at`.
- `jsc-at` refuse les index négatifs, non entiers ou hors bornes.
- Une liste vide vaut `nil`, comme un objet vide : le schéma est la source de
  vérité pour distinguer les deux.

Le source complet est dans
[`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp).
