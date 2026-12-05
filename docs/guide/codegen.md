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
  jsc2lsp codegen ./mon-projet \
    --schema-output ./autolisp/schema \
    --data-output ./autolisp/data \
    --runtime-output ./autolisp/runtime
```

Les sorties sont séparées par nature :

```text
autolisp/
  schema/
    person.schema.lsp
  data/
    data1.lsp
    data2.lsp
  runtime/
    codegen_runtime.lsp
```

Les deux options `--schema-output` et `--data-output` sont obligatoires.
`--runtime-output` est optionnel : si vous l'omettez, aucun runtime n'est
produit et le résumé CLI l'affiche en rouge.

Chaque fichier de données définit une variable globale : `data1.json` produit
`*donnee:data1*`, `data2.json` produit `*donnee:data2*`. Utilisez
`--data-prefix` pour changer le préfixe et `--no-global-data` pour retirer les
étoiles et la ligne `@Global`.

`--runtime-output` accepte un répertoire ou un fichier :

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --runtime-output ./autolisp/mon-runtime.lsp
```

## Ce que fait la commande

1. Elle trouve le schéma et les données dans le répertoire d'entrée.
2. Elle valide le schéma, puis **toutes les données contre ce schéma** avec
   `jsonschema`.
3. Elle génère les accesseurs, convertit chaque donnée et écrit le runtime si
   `--runtime-output` est fourni.
4. Les noms de fichiers sont conservés : `data1.json` devient `data1.lsp`, et
   `person.schema.json` devient `person.schema.lsp`. Chaque donnée est affectée
   à une variable, par exemple `*donnee:data1*`.
5. Chaque en-tête contient le chemin complet de sa source, la commande complète
   et, lorsque le dépôt est disponible, le hash du commit `jsc2lsp`.

Chaque en-tête ressemble à ceci :

```lisp
;;; Version : 0.1.0
;;; Commit jsc2lsp : a1b2c3d4e5f6...
;;; Source : /chemin/vers/mon-projet/data1.json
;;; Commande : jsc2lsp codegen ./mon-projet --schema-output ... --data-output ...
```

Le résumé CLI rappelle les options utilisées, les répertoires de sortie et
l'encodage. Si le runtime n'est pas demandé, `Runtime non généré` apparaît en
rouge.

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

Sans `--runtime-output`, aucun runtime n'est produit et les accesseurs ne
l'incluent pas. C'est le comportement par défaut : chaque fichier reste
spécialisé et le runtime n'est présent que si vous le demandez explicitement.

Avec `--runtime-output`, le runtime est écrit à part :

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --runtime-output ./runtime
```

Ici, `./runtime` est un répertoire, donc le fichier produit est
`./runtime/codegen_runtime.lsp`. Un chemin absent terminé par `.lsp` est traité
comme un fichier ; sinon, c'est un répertoire. Un chemin existant qui est déjà un
fichier est toujours conservé.

## Options

| Option | Effet |
|---|---|
| `--schema-output` | répertoire des accesseurs AutoLISP, obligatoire |
| `--data-output` | répertoire des données AutoLISP, obligatoire |
| `--runtime-output` | fichier runtime, ou répertoire pour `codegen_runtime.lsp` ; optionnel |
| `--prefix schme_` | préfixe commun des accesseurs |
| `--data-prefix app_` | préfixe des variables de données (`donnee:` par défaut) |
| `--no-global-data` | retirer les étoiles et la ligne `@Global` |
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

Chargez le runtime, les accesseurs, puis les données :

```lisp
(load "autolisp/runtime/codegen_runtime.lsp")
(load "autolisp/schema/person.schema.lsp")
(load "autolisp/data/data1.lsp")
```

Le fichier `data1.lsp` définit la variable globale `*donnee:data1*`. Les
accesseurs générés peuvent ensuite lire cette valeur :

```lisp
(person->name *donnee:data1*)
(person->age *donnee:data1*)
```
