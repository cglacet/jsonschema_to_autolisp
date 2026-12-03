# Comprendre le code généré

Le générateur produit une fonction AutoLISP par propriété d'objet. Chaque
fonction est un simple lecteur, jamais un mutateur.

## Anatomie d'un accesseur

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

- `person:name` est le nom public de l'accesseur.
- `x` est l'objet à lire.
- `jsc-get` gère les cas limites.
- Le commentaire `;| ... |;` est compris par AutoLispExt pour l'aide et la
  complétion.

## Les sentinelles

| Valeur | Signification |
|---|---|
| `'missing` | clé absente ou valeur impossible à parcourir |
| `'null` | valeur JSON `null` |
| `'true` / `'false` | booléens JSON |
| `nil` | liste vide |

Les accès imbriqués propagent les sentinelles :

```lisp
(address:city (person:address person))
; "Paris", 'null, ou 'missing
```

## Les tableaux

Un tableau est une liste AutoLISP. Utilisez `jsc-at` pour un accès sûr :

```lisp
(jsc-at (person:tags person) 0) ; premier tag
(jsc-at (person:tags person) 10) ; 'missing
```

## Les noms

Le séparateur est configurable. Il s'applique aux frontières camelCase et entre
les niveaux de type.

=== ":"

    ```lisp
    (person:address:city person)
    ```

=== "_"

    ```lisp
    (person_address_city person)
    ```

=== "-"

    ```lisp
    (person-address-city person)
    ```

La clé JSON d'origine reste toujours intacte :

```lisp
(jsc-get x "deletedAt")
```

## Ce que le code ne fait pas

Les accesseurs sont **en lecture seule** et ne valident pas les données. La
validation est la responsabilité de l'étape Python qui convertit le JSON en
AutoLISP. Cette séparation garde le code généré petit et prévisible.

## Voir aussi

- [Schémas avancés](advanced-schemas.md)
- [Bac à sable](../sandbox.md)
