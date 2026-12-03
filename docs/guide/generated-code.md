---
icon: lucide/code
---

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
  (jsc_get x "name"))
```

- `person:name` est le nom public de l'accesseur.
- `x` est l'objet à lire.
- `jsc_get` gère les cas limites.
- Le commentaire `;| ... |;` est compris par AutoLispExt pour l'aide et la
  complétion.

## L'en-tête

Le fichier commence par un en-tête stable :

```lisp
;;; Généré par jsonschema-to-autolisp. Ne pas modifier.
;;; Version : 0.1.0
;;; Source : person.schema.json
;;; Préfixe : (aucun)
;;; Séparateur : :
;;; Schéma SHA-256 : ...
;;; Sentinelles : 'true 'false 'null 'missing
```

`--include-schema` ajoute le schéma JSON normalisé en commentaire.
`--source-date` et `--generated-at` ajoutent des dates, mais rendent la sortie
non reproductible ; ils sont donc désactivés par défaut.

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

Un tableau est une liste AutoLISP. Utilisez `jsc_at` pour un accès sûr :

```lisp
(jsc_at (person:tags person) 0) ; premier tag
(jsc_at (person:tags person) 10) ; 'missing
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
(jsc_get x "deletedAt")
```

Un préfixe optionnel s'applique à toutes les fonctions générées, y compris le
runtime :

```bash
uv run jsc2lsp person.schema.json --prefix schme_
```

```lisp
(schme_jsc_get x "deletedAt")
(schme_person:name person)
```

## Ce que le code ne fait pas

Les accesseurs sont **en lecture seule** et ne valident pas les données. La
validation est la responsabilité de l'étape Python qui convertit le JSON en
AutoLISP. Cette séparation garde le code généré petit et prévisible.

## Voir aussi

- [Schémas avancés](advanced-schemas.md)
- [Bac à sable](../sandbox.md)
