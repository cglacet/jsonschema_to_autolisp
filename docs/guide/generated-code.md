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
  @Param x Person object (list of pairs), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person->name (x)
  (jsc_get x "name")
)
```

- `person->name` est le nom public de l'accesseur.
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
;;; Runtime : jsc_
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

Les accès imbriqués prennent directement l’objet racine et propagent les
sentinelles :

```lisp
(person->address->city person)
; "Paris", 'null, ou 'missing
```

## Clés symboles ou chaînes

Les objets peuvent utiliser des clés symboles, recommandées :

```lisp
((name . "Alice")
 (age . 42)
 (tags . ("lisp" "json")))
```

Les clés chaînes restent acceptées pour compatibilité :

```lisp
(("name" . "Alice")
 ("age" . 42))
```

Les deux formes peuvent être mélangées. Une clé symbole est comparée sans tenir
compte de la casse ; les clés chaînes restent sensibles à la casse. Deux
propriétés dont les noms ne diffèrent que par la casse ne peuvent donc pas être
distinguées avec des symboles.

Si une clé est présente plusieurs fois, la **première occurrence gagne** et les
suivantes sont ignorées. C'est le comportement d'une recherche linéaire dans une
liste de paires, comme `assoc`.

## Les tableaux

Un tableau est une liste AutoLISP. Utilisez `jsc_nth` pour un accès sûr :

```lisp
(jsc_nth (person->tags person) 0) ; premier tag
(jsc_nth (person->tags person) 10) ; 'missing
```

`jsc_nth` est un `nth` protégé : il vérifie que la valeur est une liste, que
l’index est entier et dans les bornes, puis propage `'missing` et `'null`.

## Les noms

Les noms suivent une règle fixe :

- `_` sépare les mots ;
- `:` construit un nom de sous-type ;
- `->` sépare les propriétés.

```lisp
(person->name data)
(person:address->city address)
(person->address->city data)
```

La clé JSON d'origine reste toujours intacte :

```lisp
(jsc_get x "deletedAt")
```

Un préfixe optionnel s'applique aux accesseurs. Le préfixe du runtime est aussi
configurable :

```bash
uv run jsc2lsp person.schema.json --prefix schme_ --runtime-prefix rt_
```

```lisp
(rt_get x "deletedAt")
(schme_person->name person)
```

## Ce que le code ne fait pas

Les accesseurs sont **en lecture seule** et ne valident pas les données. La
validation est la responsabilité de l'étape Python qui convertit le JSON en
AutoLISP. Cette séparation garde le code généré petit et prévisible.

## Voir aussi

- [Schémas avancés](advanced-schemas.md)
- [Bac à sable](../sandbox.md)
