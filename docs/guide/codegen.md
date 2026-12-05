---
icon: lucide/folder-tree
---

# Générer un projet complet

`jsc2lsp codegen` traite un projet ou un workspace entier : schémas JSON,
données, accesseurs, runtime, chargeurs et documentation.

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

La structure produite reprend celle du workspace :

```text
autolisp/
  schema/
    clients/
      client.schema.lsp
      codegen_loader.lsp
    invoices/
      invoice.schema.lsp
      codegen_loader.lsp
  data/
    clients/client1.lsp
    invoices/invoice1.lsp
  docs/
    clients/codegen_manifest.md
    invoices/codegen_manifest.md
    codegen_manifest.md
  runtime/
    codegen_runtime.lsp
```

!!! note "Options obligatoires et optionnelles"

    `--schema-output`, `--data-output` et `--docs-output` sont obligatoires.
    `--runtime-output` est optionnel : sans lui, aucun runtime n'est produit et
    le résumé CLI l'affiche en rouge.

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

## Structure des sorties

| Option | Contenu |
|---|---|
| `--schema-output` | accesseurs `.lsp` et chargeurs `codegen_loader.lsp` |
| `--data-output` | données `.lsp`, une variable par fichier source |
| `--docs-output` | manifestes Markdown UTF-8 pour Zensical |
| `--runtime-output` | runtime AutoLISP optionnel, partagé dans un workspace |

Les manifestes ne sont **jamais** écrits à côté des fichiers `.lsp`.

## Projet unique ou workspace

- Si le répertoire d'entrée est lui-même un projet, les sorties restent à la
  racine des répertoires demandés, sans sous-arborescence.
- Si l'entrée contient plusieurs sous-projets, chaque projet est traité
  indépendamment et son chemin relatif est conservé dans les sorties.
- Chaque projet garde un chargeur isolé : `codegen_load` pour un projet unique,
  `codegen_load_<projet>` dans un workspace.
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
(load "C:/chemin/absolu/vers/autolisp/schema/codegen_loader.lsp")
(codegen_load "C:/chemin/absolu/vers/autolisp")
```

`dossier_codegen` doit contenir les sous-répertoires `schema`, `data` et
`runtime`. Pour un projet unique, la fonction parcourt tous les sous-répertoires
sauf `data`, charge leurs fichiers `.lsp`, puis parcourt tous les `.lsp` du
dossier `data`.

En workspace, chaque projet a sa fonction :

```lisp
(load "C:/chemin/absolu/vers/autolisp/schema/clients/codegen_loader.lsp")
(codegen_load_clients "C:/chemin/absolu/vers/autolisp")
```

!!! info "Pas de chemins relatifs"

    Tous les chemins sont construits à partir du paramètre `dossier_codegen`.
    Le chargeur n'utilise jamais de chemin relatif au fichier courant.

## Manifestes et Zensical

Les manifestes sont des pages Markdown UTF-8 avec un front matter Zensical. Ils
listent les fichiers, les variables de données, la fonction de chargement, la
commande, l'encodage et le hash du dépôt.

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
  { "Code généré" = "generated/codegen_manifest.md" },
]
```

Le manifeste racine pointe vers les manifestes des projets. Les liens relatifs
restent valides tant que l'arborescence `generated/` est conservée.

## Options

| Option | Effet |
|---|---|
| `--schema-output` | répertoire des accesseurs et chargeurs, obligatoire |
| `--data-output` | répertoire des données, obligatoire |
| `--docs-output` | répertoire des manifestes, obligatoire |
| `--runtime-output` | fichier runtime, ou répertoire pour `codegen_runtime.lsp` ; optionnel |
| `--prefix schme_` | préfixe commun des accesseurs |
| `--data-prefix app_` | préfixe des variables de données (`donnee:` par défaut) |
| `--no-global-data` | retirer les étoiles et la ligne `@Global` |
| `--runtime-prefix rt_` | préfixe des helpers runtime |
| `--encoding` | encodage des fichiers `.lsp` (`windows-1252` par défaut) |
| `--include-schema` | inclure le schéma dans le fichier d'accesseurs |
| `--source-date` | inclure les dates de modification des sources |
| `--generated-at` | inclure la date de génération |
| `--quiet` | désactiver couleurs, progression et résumé |

La sortie AutoLISP est en `windows-1252` par défaut. Utilisez `--encoding utf-8`
pour des données contenant des caractères hors de cette page de code. Les
manifestes restent toujours en UTF-8, et `data` comme les bacs à sable restent
en UTF-8.

## Utiliser le résultat

Chargez le runtime, les accesseurs et les données avec la fonction générée :

```lisp
(load "C:/chemin/absolu/vers/autolisp/schema/clients/codegen_loader.lsp")
(codegen_load_clients "C:/chemin/absolu/vers/autolisp")
```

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
