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
    --docs-output ./autolisp/docs \
    --runtime-output ./autolisp/runtime
```

Les sorties sont séparées par nature :

```text
autolisp/
  schema/
    person.schema.lsp
    codegen_loader.lsp
  data/
    data1.lsp
    data2.lsp
  docs/
    codegen_manifest.md
  runtime/
    codegen_runtime.lsp
```

Les options `--schema-output`, `--data-output` et `--docs-output` sont
obligatoires. `--runtime-output` est optionnel : si vous l'omettez, aucun runtime
n'est produit et le résumé CLI l'affiche en rouge.

Chaque fichier de données définit une variable globale : `data1.json` produit
`*donnee:data1*`, `data2.json` produit `*donnee:data2*`. Utilisez
`--data-prefix` pour changer le préfixe et `--no-global-data` pour retirer les
étoiles et la ligne `@Global`.

Le chargeur reste avec les accesseurs, mais les manifestes sont séparés :

- `schema/codegen_loader.lsp` charge le runtime, les accesseurs et toutes les
  données dans le bon ordre ;
- `docs/codegen_manifest.md` liste les fichiers générés et les variables de
  données. Ce fichier n'est jamais écrit à côté des `.lsp`.

`--runtime-output` accepte un répertoire ou un fichier :

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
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
6. Un chargeur reste dans le répertoire des accesseurs et les manifestes
   Markdown sont écrits dans `--docs-output`.

Chaque en-tête ressemble à ceci :

```lisp
;;; Version : 0.1.0
;;; Commit jsc2lsp : a1b2c3d4e5f6...
;;; Source : /chemin/vers/mon-projet/data1.json
;;; Commande : jsc2lsp codegen ./mon-projet --schema-output ... --data-output ... --docs-output ...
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

## Workspace de plusieurs projets

La même commande accepte un workspace composé de plusieurs sous-projets :

```text
workspace/
  clients/
    client.schema.json
    client1.json
  factures/
    facture.schema.json
    facture1.json
```

```bash
uv run jsc2lsp codegen ./workspace \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
```

Les sorties reprennent l'arborescence :

```text
autolisp/
  schema/
    clients/
      client.schema.lsp
      codegen_loader.lsp
    factures/
      facture.schema.lsp
      codegen_loader.lsp
  data/
    clients/
      client1.lsp
    factures/
      facture1.lsp
  docs/
    clients/
      codegen_manifest.md
    factures/
      codegen_manifest.md
    codegen_manifest.md
  runtime/
    codegen_runtime.lsp
```

Chaque projet garde un loader isolé dans `--schema-output`. Il n'y a pas de
loader racine global. Les fonctions se nomment `codegen-load-clients`,
`codegen-load-factures`, etc. L'arborescence des manifestes est reproduite dans
`--docs-output` : un manifeste par projet et un manifeste racine qui pointe vers
les autres.

Le runtime est partagé au niveau du workspace.

Les collisions sont strictes et bloquent toute écriture :

- les titres de schéma doivent produire des noms de types différents ;
- les accesseurs générés doivent être uniques ;
- les variables de données doivent être uniques, donc deux fichiers `data1.json`
  dans deux projets nécessitent des noms différents ou un préfixe adapté.

Si le répertoire d'entrée est lui-même un projet, la structure de sortie reste
celle d'un projet unique, sans sous-arborescence.

## Intégrer les manifestes à Zensical

Les manifestes sont des pages Markdown UTF-8 avec un front matter Zensical. Le
plus simple est d'écrire directement l'arborescence documentaire dans le dossier
de documentation :

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./docs/generated \
  --runtime-output ./autolisp/runtime
```

Sinon, copiez le répertoire de documentation généré :

```bash
cp -r autolisp/docs docs/generated
```

Puis ajoutez une entrée de navigation dans `zensical.toml` :

```toml
nav = [
  { "Code généré" = "generated/codegen_manifest.md" },
]
```

Le manifeste racine pointe vers les manifestes des projets. Les liens relatifs
restent valides tant que l'arborescence `generated/` est conservée.

## Chargeur et manifeste

Le fichier `schema/codegen_loader.lsp` définit une fonction, il ne charge rien
automatiquement. La fonction reçoit le répertoire racine de codegen :

```lisp
(load "C:/chemin/absolu/vers/autolisp/schema/codegen_loader.lsp")
(codegen-load "C:/chemin/absolu/vers/autolisp")
```

`dossier_codegen` doit contenir les sous-répertoires `schema`, `data` et
`runtime`. La fonction charge le runtime, puis les accesseurs et les données avec
`vl-directory-files`. Aucun chemin relatif au fichier loader n'est utilisé.

En workspace, chaque projet a sa fonction :

```lisp
(load "C:/chemin/absolu/vers/autolisp/schema/clients/codegen_loader.lsp")
(codegen-load-clients "C:/chemin/absolu/vers/autolisp")

(load "C:/chemin/absolu/vers/autolisp/schema/factures/codegen_loader.lsp")
(codegen-load-factures "C:/chemin/absolu/vers/autolisp")
```

Le manifeste `docs/codegen_manifest.md` sert d'index : chemins des fichiers,
variables de données, fonction de chargement, commande, encodage et hash du
dépôt. Il est toujours encodé en UTF-8, indépendamment de l'encodage des fichiers
AutoLISP, pour rester directement compatible avec Zensical.

## Runtime séparé

Sans `--runtime-output`, aucun runtime n'est produit et les accesseurs ne
l'incluent pas. C'est le comportement par défaut : chaque fichier reste
spécialisé et le runtime n'est présent que si vous le demandez explicitement.

Avec `--runtime-output`, le runtime est écrit à part :

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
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

Chargez le chargeur généré, qui importe le runtime, les accesseurs et les
données :

```lisp
(load "C:/chemin/absolu/vers/autolisp/schema/codegen_loader.lsp")
(codegen-load "C:/chemin/absolu/vers/autolisp")
```

Le fichier `data1.lsp` définit la variable globale `*donnee:data1*`. Les
accesseurs générés peuvent ensuite lire cette valeur :

```lisp
(person->name *donnee:data1*)
(person->age *donnee:data1*)
```
