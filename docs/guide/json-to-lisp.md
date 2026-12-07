---
icon: lucide/braces
---

# Convertir des données JSON

`jsc2lsp data` transforme un document JSON en fichier AutoLISP qui définit une
variable. C’est la dernière étape avant de lire les données avec les accesseurs.

Le JSON n’est jamais analysé par AutoLISP : la conversion a lieu en Python.

!!! warning "`data` ne valide rien"

    Cette commande applique uniquement le contrat de représentation. Pour
    valider les données contre un schéma et générer les accesseurs, utilisez
    [`codegen`](codegen.md).

## Conversion simple

```bash
uv run jsc2lsp data data.json -o data.lsp
```

Sans `-o`, le résultat part sur `stdout` :

```bash
uv run jsc2lsp data data.json > data.lsp
```

L’entrée standard est acceptée :

```bash
cat data.json | uv run jsc2lsp data - -o data.lsp
```

Pour ce document :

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

Le nom de variable vient du nom du fichier : `data.json` donne
`*donnee:data*`, `person.json` donne `*donnee:person*`.

Lorsque le fichier est produit par `codegen`, la docstring ajoute un lien
`{@link accesseur}` vers un accesseur du projet.

## Préfixe et variable globale

`--data-prefix` change le préfixe de la variable. Sa valeur par défaut est
`donnee:`.

```bash
uv run jsc2lsp data data.json -o data.lsp --data-prefix app_
```

Le fichier définit alors `*app_data*`.

Par défaut, la variable est globale : elle est entourée d’étoiles et la
docstring contient `@Global`. `--no-global-data` retire les étoiles et la ligne
`@Global` :

```bash
uv run jsc2lsp data data.json -o data.lsp --no-global-data
```

La variable devient `donnee:data`.

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne échappée |
| nombre | entier ou réel |
| `true` / `false` | symboles `true` / `false` (notés `'true` / `'false` en code) |
| `null` | symbole `null` (noté `'null` en code) |

Un objet et un tableau vides produisent tous les deux `()`. Le runtime ne peut
pas les distinguer : c’est le schéma qui fait foi.

Les tabulations, retours à la ligne et retours chariot sont échappés. Les autres
caractères de contrôle échouent avec un message explicite.

### Clés symboles et clés chaînes

Une clé sans espace ni ponctuation incompatible devient un symbole. C’est la
forme recommandée, plus lisible et plus rapide :

```lisp
((name . "Alice")
 (deletedAt . null))
```

Si une clé ne peut pas être un symbole, tout l’objet utilise des clés chaînes.
C’est aussi le cas lorsque deux clés ne diffèrent que par la casse, car les
symboles AutoLISP sont insensibles à la casse :

```lisp
(("first name" . "Alice")
 ("name" . "Alice")
 ("Name" . "Bob"))
```

Les clés `nil` et `t` sont réservées et passent également en chaînes. Si un nom
apparaît plusieurs fois dans le JSON, la première occurrence gagne.

## Utiliser les données avec les accesseurs

Le choix des clés ne change pas l’appel des accesseurs : `jsc_get` compare les
deux formes. Avec le schéma `Person` :

```lisp
(load "data.lsp")

(person->name *donnee:data*)             ; "Alice"
(person->active *donnee:data*)           ; 'true (symbole true)
(person->location->city *donnee:data*)   ; "Paris"
```

Une clé absente produit `'missing`. `'null` et `'missing` se propagent dans les
accès imbriqués.

!!! note "Listes et dictionnaires par type"

    La commande `data` ne connaît pas le schéma et ne génère donc pas de liste
    par type. `codegen` écrit un `data/index.lsp` par projet, avec une liste
    `*liste_donnees:person*` et, si le schéma a un champ `id`, un dictionnaire
    `*dico_donnees:person*` ainsi qu’une fonction de lecture
    `*donnee:person*` par identifiant. Les deux modèles de client sont comparés
    dans [Variantes d’accès aux données](data-access-variants.md).

## Options

| Option | Effet |
|---|---|
| `-o`, `--output` | fichier `.lsp` de sortie ; `stdout` par défaut |
| `--data-prefix` | préfixe des variables (`donnee:` par défaut) |
| `--no-global-data` | retirer les étoiles et la ligne `@Global` |
| `--encoding` | encodage de sortie (`utf-8` par défaut) |
| `--source-date` | inclure la date de modification du JSON |
| `--generated-at` | inclure la date de génération |
| `--quiet` | désactiver couleurs, progression et résumé |
| `--help`, `--version` | aide et version |

!!! warning "Encodages"

    Le fichier JSON est lu en UTF-8, avec ou sans BOM. La sortie est en UTF-8
    par défaut. Pour AutoCAD, précisez `--encoding cp1252` si nécessaire.
    `codegen`, lui, utilise `windows-1252` par défaut.

## Vérifier dans le navigateur

Le [bac à sable JSON → AutoLISP](../sandbox/json.md) exécute la même conversion
avec Pyodide. Vous pouvez modifier le JSON, comparer le résultat et copier la
commande équivalente sans quitter la documentation.
