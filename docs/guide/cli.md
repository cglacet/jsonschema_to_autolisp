---
icon: lucide/terminal
---

# Ligne de commande

La commande `jsc2lsp` est construite avec Cyclopts et Rich. Elle affiche une
progression, un résumé des types générés, des données converties ou du projet
complet, et des erreurs lisibles sur un terminal.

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
données. Les données sont validées contre le schéma avant toute écriture.

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
```

Les noms sont conservés : `data1.json` devient `data1.lsp`.
`--schema-output`, `--data-output` et `--docs-output` sont obligatoires.
`--runtime-output` est optionnel ; sans lui, aucun runtime n'est produit.
S'il reçoit un répertoire, le runtime s'appelle `codegen_runtime.lsp`. Chaque
donnée est affectée à une variable globale `*donnee:data1*` par défaut,
configurable avec `--data-prefix` ; `--no-global-data` retire les étoiles et
`@Global`. Le répertoire des accesseurs reçoit `codegen_loader.lsp` ; les
manifestes sont écrits séparément dans `--docs-output`. Les fichiers sont écrits
en `windows-1252` par défaut ; utilisez `--encoding utf-8` pour changer
d'encodage. Chaque en-tête contient le chemin complet de la source, la commande
complète et le hash du dépôt `jsc2lsp` lorsqu'il est disponible.

Sans installer le paquet :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./mon-projet \
    --schema-output ./autolisp/schema \
    --data-output ./autolisp/data \
    --docs-output ./autolisp/docs \
    --runtime-output ./autolisp/runtime
```

Un répertoire contenant plusieurs sous-projets est traité comme un workspace :
les sorties reprennent l'arborescence et l'arborescence des manifestes est
reproduite dans `--docs-output`, avec un manifeste racine.
Les collisions de types, d'accesseurs et de variables de données sont refusées.

Le détail est dans [Générer un projet complet](codegen.md).

## Options utiles

| Option | Effet |
|---|---|
| `--prefix schme_` | `schme_person->name` |
| `--runtime-prefix rt_` | helpers `rt_get`, `rt_nth`, etc. |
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
un type synthétique et `->` sépare les lectures de propriété. Le détail est
dans [Comprendre le code généré](generated-code.md#les-noms).

Le préfixe s'applique une seule fois au début de chaque accesseur, y compris
pour les types synthétiques (`schme_person:address->city`). Le préfixe du
runtime est configurable (`jsc_` par défaut).

La sortie par défaut ne contient aucun timestamp : version du paquet, chemin
complet de la source et empreinte SHA-256 du schéma. Les dates sont opt-in.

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

Le détail des options et du contrat de données est dans
[Convertir des données JSON](json-to-lisp.md).

## Aide et version

```bash
uv run jsc2lsp --help
uv run jsc2lsp --version
```

## Scripts et CI

Quand `stdout` n'est pas un terminal, la progression et le résumé sont
désactivés automatiquement : le code reste propre à rediriger. `--quiet` rend
l'intention explicite.

```bash
uv run jsc2lsp person.schema.json --quiet > person.lsp
```
