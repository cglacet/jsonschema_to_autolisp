---
icon: lucide/folder-tree
---

# Générer un projet complet

La commande `jsc2lsp codegen` traite un répertoire entier : un schéma JSON, une
ou plusieurs données, puis tous les fichiers AutoLISP correspondants. C'est la
commande recommandée pour un projet réel.

## Démarrage immédiat

Un projet se présente ainsi :

```text
mon-projet/
  person.schema.json
  data1.json
  data2.json
```

Sans installer le paquet, lancez :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./mon-projet -o ./autolisp --runtime ./autolisp
```

Le répertoire `autolisp/` est créé si nécessaire et contient :

```text
autolisp/
  person.schema.lsp
  data1.lsp
  data2.lsp
  codegen_runtime.lsp
```

`--runtime` accepte un répertoire : le fichier produit alors s'appelle
`codegen_runtime.lsp`. Il accepte aussi un chemin complet :

```bash
uv run jsc2lsp codegen ./mon-projet -o ./autolisp \
  --runtime ./autolisp/mon-runtime.lsp
```

## Ce que fait la commande

1. Elle trouve le schéma et les données dans le répertoire d'entrée.
2. Elle valide le schéma, puis **toutes les données contre ce schéma** avec
   `jsonschema`.
3. Elle génère les accesseurs, convertit chaque donnée et écrit le runtime,
   séparé si `--runtime` est fourni.
4. Les noms de fichiers sont conservés : `data1.json` devient `data1.lsp`, et
   `person.schema.json` devient `person.schema.lsp`.
5. L'en-tête de chaque fichier contient le chemin complet de sa source.

Rien n'est écrit si une donnée est invalide. Le message d'erreur indique le
fichier, le chemin JSON et la règle violée :

```text
erreur : données invalides :
data1.json : #/age : 'old' is not of type 'integer'
```

## Trouver le schéma

Le schéma est reconnu de préférence par son nom :

- `schema.json` ;
- `json-schema.json` ;
- `*.schema.json`.

Si aucun nom ne correspond, la commande inspecte le contenu des fichiers JSON.
Un fichier unique qui ressemble à un schéma (`$schema`, `properties`, `$defs`,
etc.) est retenu. Les autres fichiers `.json` sont des données. En cas
d'ambiguïté, renommez le schéma en `schema.json` ou `*.schema.json`.

Le répertoire doit contenir au moins un fichier de données. Les fichiers sont
cherchés à la racine, sans récursion, et lus en UTF-8, avec ou sans BOM.

## Runtime séparé

Sans `--runtime`, le runtime est inclus dans le fichier d'accesseurs. C'est
pratique pour un seul projet, mais le runtime est alors dupliqué si plusieurs
projets sont chargés dans la même session.

Avec `--runtime`, le fichier d'accesseurs ne contient plus le runtime. Le
runtime est écrit à part :

```bash
uv run jsc2lsp codegen ./mon-projet -o ./autolisp --runtime ./runtime
```

Ici, `./runtime` est un répertoire, donc le fichier produit est
`./runtime/codegen_runtime.lsp`. Un chemin absent terminé par `.lsp` est traité
comme un fichier ; sinon, c'est un répertoire. Un chemin existant qui est déjà un
fichier est toujours conservé.

## Options

| Option | Effet |
|---|---|
| `-o`, `--output` | répertoire des accesseurs et des données |
| `--runtime` | fichier runtime, ou répertoire pour `codegen_runtime.lsp` |
| `--prefix schme_` | préfixe commun des accesseurs |
| `--runtime-prefix rt_` | préfixe des helpers runtime |
| `--encoding` | encodage des sorties (`windows-1252` par défaut) |
| `--include-schema` | inclure le schéma dans le fichier d'accesseurs |
| `--source-date` | inclure les dates de modification des sources |
| `--generated-at` | inclure la date de génération |
| `--quiet` | désactiver couleurs, progression et résumé |
| `--help`, `--version` | aide et version |

La sortie est en **windows-1252** par défaut, la page de code attendue par de
nombreux environnements AutoCAD. Utilisez `--encoding utf-8` pour des données
contenant des caractères hors de cette page de code. Les bacs à sable et la
commande `data` restent en UTF-8.

Les textes sont encodés avant la création des fichiers : une erreur d'encodage
ne laisse donc pas de sortie partielle.

## Utiliser le résultat

Chargez le runtime une fois, puis les accesseurs :

```lisp
(load "autolisp/codegen_runtime.lsp")
(load "autolisp/person.schema.lsp")
```

Le fichier `data1.lsp` contient une expression de données, pas un programme à
charger directement. Lisez son contenu avec `read` et affectez le résultat à une
variable :

```lisp
; contenu-du-fichier est une chaîne contenant le texte de data1.lsp
(setq data (read contenu-du-fichier))
```

`contenu-du-fichier` représente ici le texte de `data1.lsp`, obtenu avec la
fonction de lecture de fichier de votre application. Les accesseurs générés
peuvent ensuite lire cette valeur :

```lisp
(person->name data)
(person->age data)
```
