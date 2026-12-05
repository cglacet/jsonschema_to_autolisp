---
icon: lucide/terminal
---

# Ligne de commande

`jsc2lsp` affiche une progression, un résumé des fichiers produits et des
erreurs lisibles sur un terminal. Le code généré va sur `stdout` ; les messages
vont sur `stderr`.

## Générer un fichier

```bash
uv run jsc2lsp person.schema.json -o person.lsp
```

Sans `-o`, le code est écrit sur `stdout` :

```bash
uv run jsc2lsp person.schema.json > person.lsp
```

## Générer un projet complet

`codegen` traite un répertoire contenant un schéma et plusieurs fichiers de
données. Toutes les données sont validées contre le schéma avant la première
écriture.

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
```

- `--schema-output`, `--data-output` et `--docs-output` sont obligatoires.
- `--runtime-output` est optionnel. S'il reçoit un répertoire, le runtime
  s'appelle `codegen_runtime.lsp`.
- Les noms sont conservés : `data1.json` devient `data1.lsp`.
- Chaque donnée devient une variable globale `*donnee:data1*` par défaut.
  `--data-prefix` change le préfixe ; `--no-global-data` retire les étoiles et
  `@Global`.
- Le répertoire des accesseurs reçoit `codegen_loader.lsp`. Les manifestes
  restent dans `--docs-output`.
- Les fichiers `.lsp` sont écrits en `windows-1252` par défaut. Utilisez
  `--encoding utf-8` si nécessaire.
- Chaque en-tête contient le chemin relatif au répertoire courant, la commande
  complète et le hash du dépôt `jsc2lsp` lorsqu'il est disponible.

Un répertoire contenant plusieurs sous-projets est traité comme un workspace :
les sorties reprennent l'arborescence et un manifeste racine indexe les projets.
Les collisions de types, d'accesseurs et de variables de données sont refusées.

Le détail est dans [Générer un projet complet](codegen.md).

## Configuration `codegen.toml`

Si un fichier `codegen.toml` existe dans le répertoire courant, `codegen` le
charge automatiquement. Utilisez `--config` (`-c`) pour choisir un autre
fichier. Les chemins du fichier sont interprétés comme les arguments de la
ligne de commande : relativement au répertoire courant.

```toml
source = "workspace"
schema_output = "autolisp/schema"
data_output = "autolisp/data"
docs_output = "autolisp/docs"
runtime_output = "autolisp/runtime"

prefix = "schme_"
runtime_prefix = "jsc_"
encoding = "windows-1252"
data_prefix = "donnee:"
global_data = true
include_schema = false
source_date = false
generated_at = false
quiet = false
```

L'ordre de priorité est simple :

1. argument passé sur la ligne de commande ;
2. valeur du fichier `codegen.toml` ;
3. valeur par défaut de la CLI.

Ainsi, `--prefix cli_` remplace le préfixe du fichier, et `--global-data` ou
`--no-global-data` remplace `global_data`. Pour désactiver un runtime défini
dans le fichier, utilisez `--no-runtime-output`.

Les clés inconnues sont refusées pour éviter les fautes de frappe. Les clés
acceptées sont `source`, `schema_output`, `data_output`, `docs_output`,
`runtime_output`, `prefix`, `runtime_prefix`, `encoding`, `data_prefix`,
`global_data`, `include_schema`, `source_date`, `generated_at` et `quiet`.

## Options utiles

| Option | Effet |
|---|---|
| `--prefix schme_` | préfixe les accesseurs : `schme_person->name` |
| `--runtime-prefix rt_` | renomme les helpers runtime : `rt_get`, `rt_nth`, etc. |
| `--no-runtime` | ne pas inclure le runtime |
| `--include-schema` | inclure le schéma JSON en commentaire |
| `--source-date` | inclure la date de modification du schéma |
| `--generated-at` | inclure la date de génération |
| `--runtime-at-end` | placer le runtime après les accesseurs |
| `--quiet` | désactiver couleurs, progression et résumé |
| `-o`, `--output` | fichier de sortie |
| `--help`, `--version` | aide et version |

`--source-date` nécessite un fichier source. `--quiet` ne change pas le code
généré.

Un nom d'accesseur se lit comme un chemin : `_` relie les mots, `:` introduit
un type synthétique et `->` sépare les lectures de propriété. Le préfixe
s'applique une seule fois au début de chaque accesseur, y compris pour les types
synthétiques (`schme_person:address->city`).

La sortie par défaut ne contient aucun timestamp : version du paquet, chemin
relatif de la source et empreinte SHA-256 du schéma. Les dates sont opt-in. Le
détail des noms est dans
[Comprendre le code généré](generated-code.md#les-noms).

## Entrée standard

```bash
cat person.schema.json | uv run jsc2lsp - -o person.lsp
```

## Convertir des données JSON

La sous-commande `data` convertit un document JSON en fichier AutoLISP qui
définit une variable. Elle suit les mêmes conventions de flux : `stdout` par
défaut, messages sur `stderr`.

```bash
uv run jsc2lsp data person.json -o person-data.lsp
cat person.json | uv run jsc2lsp data - > person-data.lsp
```

`person.json` définit `*donnee:person*` par défaut. `--data-prefix app_` change
le préfixe, et `--no-global-data` retire les étoiles et la ligne `@Global`.

Le contrat de données et les options sont détaillés dans
[Convertir des données JSON](json-to-lisp.md).

## Aide et version

```bash
uv run jsc2lsp --help
uv run jsc2lsp --version
```

## Redirection et scripts

Quand `stdout` n'est pas un terminal, la progression et le résumé sont
désactivés automatiquement : le code reste propre à rediriger. `--quiet` rend
l'intention explicite.

```bash
uv run jsc2lsp person.schema.json --quiet > person.lsp
```
