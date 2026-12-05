---
icon: lucide/code
---

# Comprendre le code généré

Le générateur produit un accesseur AutoLISP par propriété d'objet. Un objet
inline en produit deux : un pour son type et un pour son parent. Chaque
fonction est un simple lecteur, jamais un mutateur.

## Anatomie d'un accesseur

```lisp
;| @Global
   Full name.
   @Param donnee_person <Person object (list of pairs), 'null, 'missing> : Objet Person à parcourir. Exemple : `*donnee:person*`.
   @Returns <String, 'null, 'missing> Champ JSON "name" dans Person.
|;
(defun person->name (donnee_person)
  (jsc_get donnee_person "name")
)
```

- `person->name` est le nom public de l'accesseur.
- `donnee_person` est l'objet à lire. Son nom reprend le préfixe des données
  et le type attendu.
- `jsc_get` gère les cas limites.
- Le commentaire `;| ... |;` est compris par AutoLispExt pour l'aide et la
  complétion.

## L'en-tête

Le fichier commence par un en-tête qui identifie précisément la source :

```lisp
;;; Généré par jsonschema-to-autolisp. Ne pas modifier.
;;; Version : 0.1.0
;;; Commit jsc2lsp : a1b2c3d4e5f6...
;;; Source : mon-projet/person.schema.json
;;; Préfixe : (aucun)
;;; Préfixe runtime : jsc_
;;; Schéma SHA-256 : ...
;;; Sentinelles : 'true 'false 'null 'missing
```

Le chemin relatif au répertoire courant figure dans l'en-tête. La ligne
`Commit jsc2lsp` apparaît lorsque le hash du dépôt est accessible. La commande
`codegen` ajoute aussi une ligne `Commande` avec la commande complète, sauf
avec `--no-command` (ou `include_command = false` dans `codegen.toml`).
`--include-schema` ajoute le schéma JSON normalisé en commentaire.
`--source-date` et `--generated-at` ajoutent des dates, mais rendent la sortie
non reproductible ; ils sont donc désactivés par défaut.

## Les sentinelles

| Valeur | Signification |
|---|---|
| `'missing` | clé ou index absent, ou valeur impossible à parcourir |
| `'null` | valeur JSON `null` |
| `'true` / `'false` | booléens JSON |
| `nil` | liste vide |

Un accès imbriqué comme `person->address->city` prend directement l'objet
racine et propage les sentinelles :

```lisp
(person->address->city person)
; "Paris", 'null, ou 'missing
```

La variante `person:address->city` prend directement l'objet adresse.

## Listes de données par type

`codegen` écrit un fichier `data/index.lsp` par projet. Il contient une liste
des symboles de données du type racine :

```lisp
(setq *liste_donnees:person* '(*donnee:data1* *donnee:data2*))
```

Cette liste permet de parcourir les jeux de données sans connaître leurs noms :

```lisp
(mapcar 'eval *liste_donnees:person*)
```

Avec `--no-global-data`, la variable perd ses étoiles :

```lisp
(setq liste_donnees:person '(donnee:data1 donnee:data2))
```

## Clés symboles ou chaînes

Les objets peuvent utiliser des clés symboles, recommandées :

```lisp
((name . "Alice")
 (age . 42)
 (tags . ("lisp" "json")))
```

Les clés chaînes sont aussi acceptées :

```lisp
(("name" . "Alice")
 ("age" . 42))
```

Deux objets différents peuvent utiliser l’une ou l’autre forme. Dans un même
objet, le choix est homogène : dès qu’une clé ne peut pas être un symbole, tout
l’objet passe en clés chaînes. Une clé symbole est comparée sans tenir compte de
la casse ; les clés chaînes sont sensibles à la casse. Deux propriétés dont les
noms ne diffèrent que par la casse ne peuvent donc pas être distinguées avec des
symboles.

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
l'index est entier et dans les bornes, puis propage `'missing` et `'null`.

## Les noms

Un nom d'accesseur se lit comme un chemin :

- `_` relie les mots d'un même nom ;
- `:` introduit un type synthétique ;
- `->` sépare chaque lecture de propriété.

```lisp
(person->name data)             ; lit "name" dans une personne
(person:address->city address)  ; lit "city" dans une adresse
(person->address->city data)    ; lit l'adresse d'une personne, puis sa ville
```

`person:address` est un nom de type, pas une fonction : c'est le type
synthétique de l'adresse inline. `person:address->city` attend donc une adresse,
alors que `person->address->city` attend une personne.

La clé JSON d'origine est conservée telle quelle :

```lisp
(jsc_get donnee_person "deletedAt")
```

Un préfixe optionnel s'applique aux accesseurs. Il est ajouté une seule fois au
début du nom, y compris pour les types synthétiques. Le préfixe du runtime est
aussi configurable :

```bash
uv run jsc2lsp person.schema.json --prefix schme_ --runtime-prefix rt_
```

```lisp
(rt_get donnee_person "deletedAt")
(schme_person->name person)
(schme_person:address->city address)
(schme_person->address->city person)
(schme_address->city address)
```

Le type `person:address` reste inchangé ; seul le nom public de la fonction est
préfixé.

## Ce que le code ne fait pas

Les accesseurs sont **en lecture seule** et ne valident pas les données par
rapport au schéma. La validation est la responsabilité de l'étape Python qui
convertit le JSON en AutoLISP. Cette séparation garde le code généré petit et
prévisible.

## Voir aussi

- [Schémas avancés](advanced-schemas.md)
- [Schéma → AutoLISP](../sandbox.md)
