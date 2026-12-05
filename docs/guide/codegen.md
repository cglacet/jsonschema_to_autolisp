---
icon: lucide/folder-tree
---

# Générer un projet complet

`jsc2lsp codegen` traite un projet ou un workspace entier : schémas JSON,
données, accesseurs, runtime, chargeur et documentation.

!!! tip "Quand utiliser `codegen`"

    Utilisez `codegen` dès que vous avez plusieurs fichiers de données ou
    plusieurs schémas. Pour générer un seul fichier d'accesseurs, la commande
    directe `jsc2lsp schema.json -o schema.lsp` reste plus simple.

## Démarrage rapide

Prenons un workspace avec deux projets, chacun ayant son schéma et ses données :

```text
workspace/
  clients/
    client.schema.json
    client1.json
  invoices/
    invoice.schema.json
    invoice1.json
```

Sans installer le paquet, lancez :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./workspace \
    --schema-output ./autolisp/schema \
    --data-output ./autolisp/data \
    --docs-output ./autolisp/docs \
    --runtime-output ./autolisp/runtime
```

Les données et la documentation reprennent l’arborescence du workspace. Les accesseurs, eux, sont aplatis à la racine de `schema/` :

```text
autolisp/
  schema/
    codegen_loader.lsp
    client.schema.lsp
    invoice.schema.lsp
  data/
    clients/
      client1.lsp
      index.lsp
    invoices/
      invoice1.lsp
      index.lsp
  docs/
    index.md
    clients.md
    invoices.md
  runtime/
    codegen_runtime.lsp
```

`--schema-output`, `--data-output` et `--docs-output` sont obligatoires.
`--runtime-output` est optionnel : sans lui, aucun runtime n'est produit et le
résumé CLI l'affiche en rouge.

!!! tip "Injecter la documentation dans un projet existant"

    Utilisez directement `--docs-output ./docs/generated` pour que les
    manifestes Zensical arrivent dans l'arborescence documentaire du projet.

## Validation des données

Chaque donnée est validée contre le schéma de son projet avec `jsonschema`
**avant la première écriture**.

Si un fichier ne respecte pas le schéma, la commande s'arrête et indique le
fichier, le chemin JSON et la règle violée :

```text
erreur : données invalides :
client1.json : #/age : 'old' is not of type 'integer'
```

!!! danger "Aucune écriture partielle"

    Les schémas, les données et les collisions sont tous vérifiés avant que le
    premier fichier soit créé. Une erreur de validation ne laisse donc pas un
    workspace à moitié généré.

## Projet unique ou workspace

- Si le répertoire d'entrée est lui-même un projet, les sorties restent à la
  racine des répertoires demandés, sans sous-arborescence.
- Si l'entrée contient plusieurs sous-projets, chaque projet est traité
  indépendamment et son chemin relatif est conservé pour les données et les
  manifestes.
- Les accesseurs sont écrits à la racine de `--schema-output`. Si deux schémas
  portent le même nom, le libellé du projet est ajouté en préfixe
  (`clients_schema.lsp`, `invoices_schema.lsp`).
- Un chargeur unique `codegen_load` est écrit à la racine des accesseurs.
- Le runtime est partagé au niveau du workspace.

!!! warning "Collisions strictes"

    Les titres de schéma doivent produire des noms de types différents. Les
    accesseurs et les variables de données doivent aussi être uniques entre les
    projets. Deux fichiers `data1.json` dans deux projets nécessitent donc des
    noms différents ou un préfixe adapté. Toute collision bloque la génération
    avant écriture.

## Trouver le schéma

Le schéma est reconnu de préférence par son nom :

- `schema.json` ;
- `json-schema.json` ;
- `*.schema.json`.

Si aucun nom ne correspond, la commande inspecte le contenu des fichiers JSON.
Un fichier unique qui ressemble à un schéma (`$schema`, `properties`, `$defs`,
etc.) est retenu. Les autres fichiers `.json` sont des données.

En cas d'ambiguïté, renommez le schéma en `schema.json` ou `*.schema.json`.

Le répertoire d'un projet doit contenir au moins un fichier de données. Les
fichiers sont lus en UTF-8, avec ou sans BOM.

## Chargeur AutoLISP

Le chargeur ne s'exécute pas automatiquement : il définit une fonction qui
reçoit le répertoire racine de codegen.

```lisp
(load "autolisp/schema/codegen_loader.lsp")
(codegen_load "autolisp")
```

Il fonctionne de la même façon pour un projet unique et pour un workspace :

1. il charge les fichiers `.lsp` à la racine, dont le runtime ;
2. il parcourt récursivement tous les dossiers sauf `data` ;
3. il parcourt récursivement `data`.

Le chargeur se reconnaît et ne se recharge jamais lui-même. Seuls les fichiers
`.lsp` sont chargés. Tous les chemins sont construits à partir du paramètre
`dossier_codegen` : le chargeur n'utilise jamais de chemin relatif au fichier
courant.

En workspace, un seul `codegen_load` charge donc tous les projets. Les types,
accesseurs et variables de données restent uniques : `codegen` refuse les
collisions avant écriture.

## Manifestes et Zensical

Les manifestes sont des pages Markdown UTF-8 avec un front matter Zensical. Ils
restent dans `--docs-output`, jamais à côté des fichiers `.lsp`.

- `index.md` est l'index du workspace : chemins depuis la racine du projet,
  commande `uvx` complète et variables de données avec lien vers leur fichier
  JSON source ;
- les projets produisent des pages plates, par exemple `clients.md` ou
  `regles_metier_page_de_garde.md` ;
- chaque page projet utilise les docstrings AutoLISP via `::: fonction`, avec
  `hide_heading: true` et `show_signature: true` ;
- chaque page projet liste aussi ses variables de données, avec
  `show_description: true` pour l'exemple, et lie chaque fichier JSON à sa
  source dans le dépôt Git ;
- chaque projet reçoit un `data/index.lsp` qui liste les variables de données de
  son type racine ;
- l'exemple de chargement de chaque page utilise le chemin réel du loader et de
  la racine des sorties.

Le plus simple est d'écrire directement dans la documentation du projet :

```bash
uv run jsc2lsp codegen ./workspace \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./docs/generated \
  --runtime-output ./autolisp/runtime
```

Puis ajoutez l'index à la navigation Zensical :

```toml
nav = [
  { "Code généré" = "generated/index.md" },
]
```

Les pages projet sont des fichiers plats dans le même répertoire. Par exemple,
`generated/index.md` peut être complété par `generated/clients.md` et
`generated/invoices.md`.

## Options

Toutes ces options peuvent venir de la ligne de commande ou de
[`codegen.toml`](configuration.md).

| Option | Effet |
|---|---|
| `--schema-output` | répertoire des accesseurs et du chargeur, obligatoire |
| `--data-output` | répertoire des données, obligatoire |
| `--docs-output` | répertoire des manifestes, obligatoire |
| `--runtime-output` | fichier runtime, ou répertoire pour `codegen_runtime.lsp` ; optionnel |
| `--prefix schme_` | préfixe commun des accesseurs |
| `--data-prefix app_` | préfixe des variables de données (`donnee:` par défaut) |
| `--no-global-data` | retirer les étoiles et la ligne `@Global` |
| `--runtime-prefix rt_` | préfixe des helpers runtime |
| `--encoding` | encodage des fichiers `.lsp` (`windows-1252` par défaut) |
| `--no-command` | ne pas écrire la commande dans les en-têtes AutoLISP |
| `--include-schema` | inclure le schéma dans le fichier d'accesseurs |
| `--source-date` | inclure les dates de modification des sources |
| `--generated-at` | inclure la date de génération |
| `--quiet` | désactiver couleurs, progression et résumé |

La sortie AutoLISP est en `windows-1252` par défaut. Utilisez `--encoding utf-8`
pour des données contenant des caractères hors de cette page de code. Les
manifestes restent toujours en UTF-8, et `data` comme les bacs à sable restent
en UTF-8.

## Charger dans un projet

`codegen_loader.lsp` est le point d'entrée. Chargez-le une fois, puis appelez
`codegen_load` avec le répertoire racine des sorties :

```lisp
(load "autolisp/schema/codegen_loader.lsp")
(codegen_load "autolisp")
```

Le même appel fonctionne pour un projet unique et pour un workspace. Le
chargeur :

- charge le runtime et tous les accesseurs ;
- charge toutes les données ;
- renvoie `T` si au moins un fichier a été chargé.

Le chemin passé à `codegen_load` peut être relatif au répertoire courant
d'AutoCAD ou absolu :

```lisp
(codegen_load "C:/Projets/mon-projet/autolisp")
```

Aucun chemin de fichier n'est codé en dur dans les accesseurs. Déplacer le
dossier généré ne demande donc que de changer l'argument de `codegen_load`.

Ne chargez pas les accesseurs ou les données individuellement : le chargeur
parcourt récursivement les sorties et évite de se recharger lui-même.

Le fichier `client1.lsp` définit la variable globale `*donnee:client1*`. Les
accesseurs générés lisent ensuite cette valeur :

```lisp
(client->name *donnee:client1*)
```

## Aller plus loin

- [Premiers pas](first-steps.md)
- [Code généré](generated-code.md)
- [Convertir des données JSON](json-to-lisp.md)
- [Ligne de commande](cli.md)
