---
icon: lucide/code
---

# Comprendre le code généré

Le générateur produit un lecteur AutoLISP par propriété d’objet. Un objet inline
en produit deux : un pour son type, un pour son parent. Aucune fonction
n’écrit : tout est en lecture seule.

!!! info "Le code généré n’est pas du code à maintenir"

    Les fichiers sont régénérés depuis le schéma. Modifiez le schéma ou la
    configuration, pas les `.lsp`.

## Anatomie d’un accesseur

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

- `person->name` est le nom public de l’accesseur.
- `donnee_person` est l’objet lu. Son nom reprend le préfixe des données et le
  type attendu.
- `jsc_get` gère les cas limites.
- Le bloc `;| ... |;` est compris par AutoLispExt pour l’aide et la complétion.

## En-tête

Chaque fichier commence par un en-tête reproductible :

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

Le chemin est relatif au répertoire courant. La ligne `Commit jsc2lsp`
apparaît lorsque le dépôt est accessible. `codegen` ajoute aussi la commande
complète, sauf avec `--no-command`.

!!! tip "Sortie reproductible"

    `--source-date` et `--generated-at` ajoutent des dates, mais rendent la
    sortie non reproductible. Ils sont désactivés par défaut.

## Sentinelles

| Valeur | Signification |
|---|---|
| `'missing` | clé ou index absent, ou valeur impossible à parcourir |
| `'null` | valeur JSON `null` |
| `'true` / `'false'` | booléens JSON |
| `nil` | liste vide |

Un accès imbriqué comme `person->address->city` part de l’objet racine et
propage les sentinelles :

```lisp
(person->address->city person)
; "Paris", 'null, ou 'missing
```

La variante `person:address->city` part directement d’une adresse.

!!! tip "Tester proprement"

    Utilisez `(eq valeur 'missing)` pour distinguer une clé absente d’un `null`,
    d’un booléen ou d’une liste vide.

Pour remplacer une valeur absente sans répéter `setq` et `if`, utilisez les
helpers `opt_*` décrits dans
[Valeurs optionnelles](optional-values.md) :

```lisp
(opt_or (person->deletedAt person) nil)
(opt_expect (person->name person) "nom obligatoire")
```

Les options `--missing-as-nil` et `--null-as-nil` peuvent aussi faire retourner
`nil` directement aux accesseurs. Voir
[Valeurs optionnelles](optional-values.md#remplacer-les-sentinelles-par-nil).

## Listes et dictionnaires de données

`codegen` écrit un `data/index.lsp` par projet. Il contient les symboles des
variables de données du type racine :

```lisp
(setq *liste_donnees:person* '(*donnee:data1* *donnee:data2*))
```

Pour parcourir les jeux de données sans connaître leurs noms :

```lisp
(mapcar 'eval *liste_donnees:person*)
```

Si le schéma définit un champ `id` à la racine, un dictionnaire indexé par cet
identifiant est ajouté :

```lisp
(setq *dico_donnees:person* '((1 . *donnee:data1*) ("abc" . *donnee:data2*)))

(assoc 1 *dico_donnees:person*) ; *donnee:data1*
```

Lorsque le dictionnaire existe, `index.lsp` définit aussi une fonction de lecture
par identifiant. Son nom suit le préfixe des données et le type racine :

```lisp
(*donnee:person* 1)                    ; objet de *donnee:data1*
(person->name (*donnee:person* 1))     ; "Alice"
(*donnee:person* 99)                   ; nil
```

Les fichiers qui n’ont pas d’identifiant restent dans la liste mais sont absents
du dictionnaire.

Avec `--no-global-data`, les variables perdent leurs étoiles :

```lisp
(setq liste_donnees:person '(donnee:data1 donnee:data2))
(setq dico_donnees:person '((1 . donnee:data1)))
(donnee:person 1)
```

Les préfixes et le nom du champ se configurent avec `--data-prefix`,
`--data-list-prefix`, `--data-dict-prefix` et `--data-id-field`, ou leurs clés
équivalentes dans `codegen.toml`.

## Clés symboles ou chaînes

Les objets acceptent les deux formes :

```lisp
((name . "Alice")
 (age . 42)
 (tags . ("lisp" "json")))
```

```lisp
(("name" . "Alice")
 ("age" . 42))
```

!!! warning "Une forme par objet"

    Deux objets différents peuvent choisir des formes différentes. Dans un même
    objet, le choix est homogène : dès qu’une clé ne peut pas être un symbole,
    tout l’objet passe en clés chaînes.

Une clé symbole est comparée sans tenir compte de la casse ; une clé chaîne y
est sensible. Deux propriétés qui ne diffèrent que par la casse ne peuvent donc
pas être distinguées avec des symboles.

Si une clé apparaît plusieurs fois, la **première occurrence gagne**. C’est le
comportement d’une recherche linéaire dans une liste de paires, comme `assoc`.

## Tableaux

Un tableau est une liste AutoLISP. Utilisez `jsc_nth` pour un accès sûr :

```lisp
(jsc_nth (person->tags person) 0) ; premier tag
(jsc_nth (person->tags person) 10) ; 'missing
```

`jsc_nth` vérifie la liste, l’index entier et les bornes, puis propage
`'missing` et `'null`.

## Les noms

Un nom d’accesseur se lit comme un chemin :

- `_` relie les mots d’un même nom ;
- `:` introduit un type synthétique ;
- `->` sépare chaque lecture de propriété.

```lisp
(person->name data)             ; lit "name" dans une personne
(person:address->city address)  ; lit "city" dans une adresse
(person->address->city data)    ; lit l'adresse d'une personne, puis sa ville
```

!!! warning "Type ou fonction ?"

    `person:address` est un type, pas une fonction. `person:address->city`
    attend une adresse, tandis que `person->address->city` attend une personne.

Le nom d’un type référencé vient de son `title` lorsqu’il en a un, comme pour
le type racine ; sinon il vient de la clé `$defs` ou du nom de fichier.

La clé JSON d’origine est conservée telle quelle :

```lisp
(jsc_get donnee_person "deletedAt")
```

Un préfixe optionnel s’applique aux accesseurs. Il est ajouté une seule fois au
début du nom, y compris pour les types synthétiques. Le préfixe du runtime se
configure séparément :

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

## Accesseur dynamique

Chaque type objet reçoit un accesseur dynamique qui lit une propriété à partir
de son nom normalisé :

```lisp
(person->get "nom" *donnee:person*)
```

Il est équivalent à :

```lisp
(person->nom *donnee:person*)
```

La clé attendue est le nom normalisé en snake_case :

```lisp
(person->get "deleted_at" person)   ; lit la propriété deletedAt
(person->get "deletedAt" person)    ; la clé d'origine reste acceptée
```

Les types synthétiques ont leur propre accesseur, ainsi qu'un alias depuis le
parent :

```lisp
(person:address->get "ville" adresse)
(person->address->get "ville" person)
```

Une clé inconnue retourne `'missing`, ou `nil` si les options
`--missing-as-nil` / `--null-as-nil` sont actives.

Le nom par défaut est `get`. Il est configurable avec
`--dynamic-accessor-name` ou `dynamic_accessor_name` dans `codegen.toml` :

```bash
jsc2lsp codegen ./projet ... --dynamic-accessor-name champ
```

donne `person->champ`. Si un objet possède une propriété nommée `get`, la
génération échoue : l’accesseur statique et l’accesseur dynamique porteraient le
même nom. Il suffit alors de choisir un autre nom.

## Ce que le code ne fait pas

!!! danger "Aucune validation dans AutoLISP"

    Les accesseurs ne valident pas les données par rapport au schéma. La
    validation est faite en Python, avant la conversion. Le code généré reste
    petit, prévisible et sans dépendance.

## Voir aussi

- [Schémas avancés](advanced-schemas.md)
- [Variantes d’accès aux données](data-access-variants.md)
- [Approches client](client-approaches.md)
- [Schéma → AutoLISP](../sandbox/schema.md)
