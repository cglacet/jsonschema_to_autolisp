---
icon: lucide/folder-tree
---

# Générer un projet complet

`codegen` part d’un répertoire, valide le schéma et les données, puis prépare
tout ce qu’il faut pour lire le JSON depuis AutoCAD : accesseurs, données,
runtime, chargeur et pages de documentation.

!!! tip "Quand utiliser `codegen`"

    Prenez `codegen` dès que vous avez plusieurs fichiers de données, plusieurs
    schémas, ou que vous voulez un projet prêt à charger. Pour un seul schéma,
    la commande directe `jsc2lsp schema.json -o schema.lsp` reste plus simple.

## Démarrage rapide

Imaginons un workspace avec deux projets indépendants :

```text
workspace/
  clients/
    client.schema.json
    client1.json
  invoices/
    invoice.schema.json
    invoice1.json
```

Sans rien installer :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./workspace \
    --schema-output ./autolisp/schema \
    --data-output ./autolisp/data \
    --docs-output ./autolisp/docs \
    --runtime-output ./autolisp/runtime
```

La commande écrit :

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

Les accesseurs sont volontairement aplatis : un schéma produit un fichier à la
racine de `schema/`. Si deux schémas portent le même nom, le projet est ajouté
en préfixe (`clients_schema.lsp`, `invoices_schema.lsp`).

!!! warning "Ne modifiez pas les fichiers générés"

    Les sorties sont remplacées à chaque exécution. Modifiez le schéma, les
    données ou la configuration, puis relancez `codegen`.

!!! tip "Avec un fichier `codegen.toml`"

    Placez les options dans un [`codegen.toml`](configuration.md) à la racine du
    projet. La commande devient alors simplement :

    ```bash
    jsc2lsp codegen
    ```

## Validation avant écriture

Chaque donnée est validée contre le schéma de son projet avec `jsonschema`
**avant la première écriture**. Si un fichier ne respecte pas le schéma, la
commande s’arrête en indiquant le fichier, le chemin JSON et la règle violée :

```text
erreur : données invalides :
client1.json : #/age : 'old' is not of type 'integer'
```

!!! danger "Aucune écriture partielle"

    Schémas, données et collisions sont vérifiés avant que le premier fichier
    soit créé. Une erreur ne laisse donc pas un workspace à moitié généré.

## Comprendre les sorties

| Répertoire | Contenu |
|---|---|
| `schema/` | un fichier d’accesseurs par schéma, plus `codegen_loader.lsp` |
| `data/<projet>/` | les données converties et un `index.lsp` par type |
| `docs/` | un `index.md` et une page plate par projet |
| `runtime/` | le runtime AutoLISP partagé, si demandé |

Le schéma est reconnu par son nom (`schema.json`, `json-schema.json`,
`*.schema.json`). À défaut, `codegen` inspecte le contenu des fichiers JSON.
Un projet doit contenir au moins un fichier de données. Les fichiers sont lus en
UTF-8, avec ou sans BOM. Les fichiers JSON référencés par un `$ref` local sont
considérés comme des schémas et exclus des données.

!!! warning "Collisions"

    Les noms de types, d’accesseurs et de variables de données doivent rester
    uniques dans un workspace. Deux fichiers `data1.json` dans deux projets
    exigent donc des noms différents ou un préfixe adapté. Toute collision
    bloque la génération avant écriture.

## Charger dans AutoCAD

`codegen_loader.lsp` est le point d’entrée. Chargez-le une fois, puis appelez
`codegen_load` avec la racine des sorties :

```lisp
(load "autolisp/schema/codegen_loader.lsp")
(codegen_load "autolisp")
```

Le même appel fonctionne pour un projet unique et pour un workspace. Le
chargeur :

1. charge les fichiers `.lsp` à la racine, dont le runtime ;
2. parcourt récursivement tous les dossiers sauf `data` ;
3. parcourt récursivement `data`.

Dans chaque dossier, `index.lsp` est chargé après les autres fichiers `.lsp`.
Il ignore les fichiers non-`.lsp` et ne se recharge jamais lui-même. Le chemin
passé à `codegen_load` peut être relatif au répertoire courant d’AutoCAD ou
absolu :

```lisp
(codegen_load "C:/Projets/mon-projet/autolisp")
```

!!! tip "Un seul appel suffit"

    Ne chargez pas les accesseurs ou les données un par un. Le chargeur s’en
    occupe et renvoie `T` si au moins un fichier a été chargé.

Le runtime contient aussi les helpers `opt_is_none`, `opt_is_some`, `opt_or` et
`opt_expect`, décrits dans [Valeurs optionnelles](optional-values.md). Leurs
noms peuvent être changés avec `--opt-is-none`, `--opt-is-some`, `--opt-or` et
`--opt-expect`.

`codegen` écrit également `.vscode/codegen_fonctions_autolisp.txt`, la liste des
fonctions générées pour l’autocomplétion VS Code. Voir
[Découverte des fonctions](function-discovery.md).

Le fichier `client1.lsp` définit la variable globale `*donnee:client1*`.
Chaque projet reçoit aussi un `data/<projet>/index.lsp` qui liste les variables
de son type :

```lisp
(setq *liste_donnees:client* '(*donnee:client1*))

(mapcar 'eval *liste_donnees:client*)
```

Si le schéma a un champ `id` à la racine, `index.lsp` ajoute un dictionnaire et
une fonction de lecture par identifiant :

```lisp
(assoc 1 *dico_donnees:client*)  ; *donnee:client1*
(*donnee:client* 1)              ; objet complet
```

Les accesseurs se lisent ensuite naturellement :

```lisp
(client->name *donnee:client1*)
```

## Documentation Zensical

Les manifestes sont des pages Markdown UTF-8 avec un front matter Zensical. Ils
restent dans `--docs-output`, jamais à côté des fichiers `.lsp`.

- `index.md` résume le workspace, les chemins et les variables ;
- chaque projet produit une page plate (`clients.md`) qui utilise les docstrings
  AutoLISP via `::: fonction` ;
- chaque fichier JSON listé renvoie vers sa source dans le dépôt Git.

Pour intégrer ces pages à une documentation existante :

```bash
uv run jsc2lsp codegen ./workspace \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./docs/generated \
  --runtime-output ./autolisp/runtime
```

Puis ajoutez l’index à la navigation :

```toml
nav = [
  { "Code généré" = "generated/index.md" },
]
```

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
| `--dynamic-accessor-name get` | nom de l’accesseur dynamique par type (`get` par défaut) |
| `--data-prefix app_` | préfixe des variables de données (`donnee:` par défaut) |
| `--data-list-prefix liste_app:` | préfixe de la liste par type (`liste_donnees:` par défaut) |
| `--data-dict-prefix dico_app:` | préfixe du dictionnaire par ID (`dico_donnees:` par défaut) |
| `--data-id-field uuid` | champ JSON servant d’identifiant (`id` par défaut) |
| `--no-global-data` | retirer les étoiles et la ligne `@Global` |
| `--missing-as-nil` | remplacer `'missing` par `nil` dans les accesseurs |
| `--null-as-nil` | remplacer `'null` par `nil` dans les accesseurs |
| `--runtime-prefix rt_` | préfixe des helpers runtime |
| `--opt-is-none absent` | nom du helper `opt_is_none` |
| `--opt-is-some present` | nom du helper `opt_is_some` |
| `--opt-or valeur_ou` | nom du helper `opt_or` |
| `--opt-expect exiger` | nom du helper `opt_expect` |
| `--functions-output chemin.txt` | fichier des fonctions pour l’autocomplétion (`.vscode/codegen_fonctions_autolisp.txt` par défaut) |
| `--no-functions-output` | ne pas générer ce fichier |
| `--encoding` | encodage des fichiers `.lsp` (`windows-1252` par défaut) |
| `--no-command` | ne pas écrire la commande dans les en-têtes AutoLISP |
| `--include-schema` | inclure le schéma dans le fichier d’accesseurs |
| `--source-date` | inclure les dates de modification des sources |
| `--generated-at` | inclure la date de génération |
| `--quiet` | désactiver couleurs, progression et résumé |

!!! warning "Encodage"

    La sortie AutoLISP est en `windows-1252` par défaut. Utilisez
    `--encoding utf-8` pour des données contenant des caractères hors de cette
    page de code. Les manifestes restent toujours en UTF-8.

## Aller plus loin

- [Premiers pas](first-steps.md)
- [Comprendre le code généré](generated-code.md)
- [Variantes d’accès aux données](data-access-variants.md)
- [Approches client](client-approaches.md)
- [Convertir des données JSON](json-to-lisp.md)
- [Ligne de commande](cli.md)
