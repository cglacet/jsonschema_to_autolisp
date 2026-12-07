---
icon: lucide/braces
---

# Valeurs optionnelles

Les accesseurs ne lèvent pas d’erreur quand une clé manque : ils retournent
`'missing`. Une valeur JSON explicitement nulle retourne `'null`. Ces deux
sentinelles jouent le rôle de `None` dans l’`Option` de Rust ou le `Maybe` de
Haskell.

Quatre helpers permettent de les traiter sans répéter `setq` et `if`.

## Les quatre helpers

| Fonction | Rôle | Équivalent Rust |
|---|---|---|
| `opt_is_none` | `T` pour `'missing` ou `'null` | `is_none()` |
| `opt_is_some` | `T` pour toute autre valeur | `is_some()` |
| `opt_or` | valeur présente, sinon défaut | `unwrap_or()` |
| `opt_expect` | valeur présente, sinon erreur | `expect()` |

`'false`, `0`, `""` et `nil` sont des valeurs **présentes**. Seuls `'missing`
et `'null` sont absents.

## Exemples qui passent

```lisp
(opt_is_none 'missing)                 ; T
(opt_is_none 'null)                    ; T
(opt_is_none 'false)                   ; nil
(opt_is_none nil)                      ; nil

(opt_is_some 'false)                   ; T
(opt_is_some nil)                      ; T
(opt_is_some 'missing)                 ; nil

(opt_or 'missing "valeur par défaut")  ; "valeur par défaut"
(opt_or 'null 0)                       ; 0
(opt_or "Alice" "inconnu")             ; "Alice"

(opt_expect "Alice" "nom obligatoire") ; "Alice"
```

Dans une fonction client :

```lisp
(defun deriver_nom_logo_xref (hauteur_schema)
  (opt_or
    (page_de_garde->logo_xref (*donnee:page_de_garde* hauteur_schema))
    nil
  )
)
```

## Exemples qui échouent

`opt_expect` déclenche une erreur quand la valeur est absente :

```lisp
(opt_expect 'missing "nom obligatoire")
; erreur : nom obligatoire

(opt_expect 'null "nom obligatoire")
; erreur : nom obligatoire
```

L’erreur passe par `vl-exit-with-error` et reste catchable avec
`vl-catch-all-apply` :

```lisp
(vl-catch-all-apply
  '(lambda ()
     (opt_expect (client->name client) "nom obligatoire")
   )
)
```

!!! warning "Visual LISP"

    `opt_expect` utilise `vl-exit-with-error`, disponible dans AutoCAD via
    Visual LISP. Sur un interpréteur AutoLISP minimal, prévoyez une fonction
    équivalente ou utilisez `opt_or`.

## Piège : le défaut de `opt_or` est évalué

`opt_or` est une fonction AutoLISP : ses arguments sont évalués avant l’appel.
Un défaut coûteux est donc calculé même quand la valeur est présente.

```lisp
(opt_or "Alice" (progn (princ "calculé") "inconnu"))
; affiche "calculé", puis retourne "Alice"
```

Pour un défaut paresseux, il faudrait un helper `opt_or_else` ; il n’est pas
encore généré.

## Remplacer les sentinelles par nil

Deux options remplacent automatiquement les sentinelles dans les accesseurs
générés :

| Option CLI | Clé TOML | Effet |
|---|---|---|
| `--missing-as-nil` | `missing_as_nil` | `'missing` devient `nil` |
| `--null-as-nil` | `null_as_nil` | `'null` devient `nil` |

```bash
jsc2lsp codegen ./projet ... --missing-as-nil --null-as-nil
```

```toml
missing_as_nil = true
null_as_nil = true
```

Une fois activées :

```lisp
(person->name '((age . 42)))  ; nil au lieu de 'missing
(person->name 'null)          ; nil au lieu de 'null
(opt_is_none nil)             ; T
(opt_is_some nil)             ; nil
(opt_is_some 'false)          ; T
```

Les accesseurs utilisent les helpers `jsc_nil_missing` et `jsc_nil_null` (ou
leur équivalent avec `--runtime-prefix`). Les annotations `@Returns` sont
ajustées : `nil` remplace les sentinelles concernées.

!!! warning "nil est aussi une liste vide"

    Le contrat représente déjà les tableaux et objets vides par `nil`. En
    remplaçant `'missing` ou `'null`, vous ne pouvez plus distinguer une valeur
    absente d’une liste vide. Laissez les options désactivées si cette
    distinction compte.

Ces options s’appliquent aux accesseurs générés. Les helpers runtime
`jsc_get` et `jsc_nth` continuent de retourner les sentinelles lorsqu’ils sont
appelés directement.

## Configurer les noms

Les quatre noms sont configurés séparément, en CLI ou dans `codegen.toml`.

| Option CLI | Clé TOML | Défaut |
|---|---|---|
| `--opt-is-none` | `opt_is_none` | `opt_is_none` |
| `--opt-is-some` | `opt_is_some` | `opt_is_some` |
| `--opt-or` | `opt_or` | `opt_or` |
| `--opt-expect` | `opt_expect` | `opt_expect` |

```toml
opt_or = "valeur_ou"
opt_expect = "exiger"
```

Les noms doivent être des symboles AutoLISP valides, en minuscules, et ne pas
entrer en collision avec les autres helpers, les accesseurs ou le chargeur.

!!! warning "Portée dynamique"

    AutoLISP ne sépare pas toujours les variables locales des fonctions. Une
    variable locale nommée `opt_or` masque la fonction `opt_or` dans la portée
    courante. Gardez un préfixe distinct pour éviter ce piège.
