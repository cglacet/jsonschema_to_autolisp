---
icon: lucide/braces
---

# Convertir des données JSON

La commande `jsc2lsp data` transforme un document JSON en fichier AutoLISP qui
définit une variable. Elle sert à préparer les données lues par les accesseurs
générés depuis un JSON Schema. Le JSON n'est jamais analysé par AutoLISP : la
conversion a lieu en Python, avant l'exécution du code AutoLISP. Elle ne valide
pas les données contre le schéma ; elle applique uniquement le contrat de
représentation.

## Conversion simple

```bash
uv run jsc2lsp data data.json -o data.lsp
```

Sans `-o`, le résultat est écrit sur `stdout` :

```bash
uv run jsc2lsp data data.json > data.lsp
```

L'entrée standard est acceptée :

```bash
cat data.json | uv run jsc2lsp data - -o data.lsp
```

Pour un document :

```json
{
  "name": "Alice",
  "active": true,
  "deletedAt": null,
  "tags": ["lisp", "json"],
  "location": {"city": "Paris"}
}
```

la sortie contient un en-tête, une docstring et une affectation :

```lisp
;;; Généré par jsonschema-to-autolisp. Ne pas modifier.
;;; Version : 0.1.0
;;; Commit jsc2lsp : a1b2c3d4e5f6...
;;; Source : mon-projet/data.json
;;; Données JSON converties en AutoLISP.
;;; Variable : *donnee:data*

;|
  @Global
  Données JSON issues de `mon-projet/data.json`.
|;
(defun *donnee:data* () nil)


(setq *donnee:data* '(
  (name . "Alice")
  (active . true)
  (deletedAt . null)
  (tags . ("lisp" "json"))
  (location . (
    (city . "Paris")
  ))
))
```

Le nom de variable est construit à partir du nom du fichier :
`data.json` donne `*donnee:data*`, `person.json` donne `*donnee:person*`.

Lorsque le fichier est produit par `codegen`, la docstring ajoute aussi un lien
`{@link accesseur}` vers un accesseur du projet, pour rendre la variable
découvrable dans l'outil de documentation AutoLISP.

Le fichier produit peut être chargé directement :

```lisp
(load "data.lsp")
(person->name *donnee:data*)
(person->location->city *donnee:data*)
```

## Préfixe et variable globale

L'option `--data-prefix` change le préfixe de la variable. Sa valeur par défaut
est `donnee:`.

```bash
uv run jsc2lsp data data.json -o data.lsp --data-prefix app_
```

Le fichier définit alors `*app_data*`.

Par défaut, la variable est globale : elle est entourée d'étoiles et la docstring
contient une ligne `@Global`. L'option `--no-global-data` retire les étoiles et
la ligne `@Global` :

```bash
uv run jsc2lsp data data.json -o data.lsp --no-global-data
```

La variable devient `donnee:data`, sans `@Global`.

## Options

| Option | Effet |
|---|---|
| `-o`, `--output` | fichier `.lsp` de sortie ; `stdout` par défaut |
| `--data-prefix` | préfixe des variables de données (`donnee:` par défaut) |
| `--no-global-data` | retirer les étoiles et la ligne `@Global` |
| `--encoding` | encodage du fichier de sortie (`utf-8` par défaut) |
| `--source-date` | inclure la date de modification du JSON |
| `--generated-at` | inclure la date de génération |
| `--quiet` | désactiver couleurs, progression et résumé |
| `--help`, `--version` | aide et version |

La sortie par défaut ne contient aucun timestamp. Elle inclut la version du
paquet, le chemin relatif de la source et, lorsque disponible, le hash du dépôt
`jsc2lsp`. Les dates sont optionnelles. `--source-date` nécessite un fichier
source.

Le fichier JSON est lu en UTF-8, avec ou sans BOM. La sortie est écrite en UTF-8
par défaut. Pour un environnement AutoCAD qui attend une page de code locale,
précisez par exemple `--encoding cp1252`. La commande `codegen`, elle, utilise
`windows-1252` par défaut. Si un caractère ne peut pas être représenté, la
commande échoue sans écrire de fichier partiel.

## Contrat de données

La conversion suit exactement le contrat utilisé par le runtime et les
accesseurs :

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne échappée |
| nombre | entier ou réel |
| `true` / `false` | symboles `true` / `false` (notés `'true` / `'false` en code) |
| `null` | symbole `null` (noté `'null` en code) |

Un objet et un tableau vides produisent tous les deux `()`. Le runtime ne peut
pas les distinguer, comme le prévoit le contrat.

Les tabulations, retours à la ligne et retours chariot sont échappés. Les autres
caractères de contrôle ne peuvent pas être représentés dans un littéral
AutoLISP : la conversion échoue avec un message explicite plutôt que de produire
un fichier invalide.

### Clés symboles et clés chaînes

Une clé sans espace ni ponctuation incompatible avec un symbole AutoLISP devient
un symbole. C'est la forme recommandée, plus lisible et plus rapide :

```lisp
((name . "Alice")
 (deletedAt . null))
```

Si une clé ne peut pas être un symbole, tout l'objet utilise des clés chaînes.
C'est aussi le cas lorsque deux clés ne diffèrent que par la casse, car les
symboles AutoLISP sont insensibles à la casse :

```lisp
(("first name" . "Alice")
 ("name" . "Alice")
 ("Name" . "Bob"))
```

Les clés `nil` et `t` sont réservées et passent également en chaînes. Si le même
nom de clé apparaît plusieurs fois dans le JSON, la première occurrence gagne.

## Utiliser les données avec les accesseurs

Le choix des clés symboles ou chaînes ne change pas l'appel des accesseurs :
`jsc_get` compare les deux formes. Par exemple, avec le schéma `Person` :

```lisp
(load "data.lsp")

(person->name *donnee:data*)             ; "Alice"
(person->active *donnee:data*)           ; 'true (symbole true)
(person->location->city *donnee:data*)   ; "Paris"
```

Une clé absente produit `'missing`. `'null` et `'missing` se propagent dans les
accès imbriqués.

!!! note "Listes par type"

    La commande `data` ne connaît pas le schéma et ne génère donc pas de liste
    par type. `codegen` écrit en revanche un `data/index.lsp` par projet, par
    exemple `*liste_donnees:person*`, qui liste les variables de données de son
    type racine.

## Vérifier dans le navigateur

Le [bac à sable JSON → AutoLISP](../data-sandbox.md) exécute la même conversion
avec Pyodide. Il permet de modifier le JSON, de comparer le résultat et de
copier la commande équivalente sans quitter la documentation.
