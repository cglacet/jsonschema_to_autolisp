---
icon: lucide/zap
---

# Runtime AutoLISP

Le runtime est inclus par défaut dans le fichier généré. Il est volontairement
petit et sans dépendance.

## Lecture

| Fonction | Rôle |
|---|---|
| `jsc_get` | lit une clé dans un objet, propage `'missing` et `'null` |
| `jsc_key_equal` | compare une clé chaîne et une clé symbole |
| `jsc_nth` | lit un index dans un tableau |
| `jsc_object_p` | reconnaît une liste de paires |

```lisp
(jsc_get person "name")         ; clé chaîne
(jsc_get person 'name)          ; clé symbole
(jsc_nth (person->tags person) 0)  ; premier élément
```

Les objets acceptent des clés symboles (`((name . "Alice"))`, recommandé) ou
des clés chaînes (`(("name" . "Alice"))`). Les clés symboles sont comparées
sans tenir compte de la casse. En cas de doublon, la première occurrence
gagne.

## Prédicats

| Fonction | Test |
|---|---|
| `jsc_string_p` | chaîne |
| `jsc_number_p` | entier ou réel |
| `jsc_integer_p` | entier |
| `jsc_boolean_p` | `'true` ou `'false` |
| `jsc_null_p` | `'null` |
| `jsc_missing_p` | `'missing` |

## Comportement

- `'missing` et `'null` sont propagés par `jsc_get` et `jsc_nth`.
- `jsc_nth` est un `nth` protégé : il vérifie la liste, l'index entier et les
  bornes, puis propage `'missing` et `'null`.
- Une liste vide vaut `nil`, comme un objet vide : le schéma est la source de
  vérité pour distinguer les deux.

!!! warning "`nil` est ambigu"

    AutoLISP ne distingue pas un objet vide d’un tableau vide. Si cette
    différence compte pour votre application, gardez l’information dans le
    schéma ou dans une donnée annexe.

Le préfixe des helpers est configurable avec `--runtime-prefix` ; `jsc_` est la
valeur par défaut.

Le source complet est dans
[`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp).
