---
icon: lucide/terminal
---

# Ligne de commande

`jsc2lsp` fait trois choses : générer les accesseurs d’un schéma, traiter un
projet complet, ou convertir un fichier JSON en données AutoLISP.

Le code généré part sur `stdout`, les messages sur `stderr`. Vous pouvez donc
rediriger la sortie sans polluer le fichier produit.

!!! tip "Sans installation"

    Pour un essai immédiat :

    ```bash
    uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
      jsc2lsp --help
    ```

## Générer un schéma seul

```bash
uv run jsc2lsp person.schema.json -o person.lsp
```

Sans `-o`, le code part sur `stdout` :

```bash
uv run jsc2lsp person.schema.json > person.lsp
```

L’entrée standard est aussi acceptée :

```bash
cat person.schema.json | uv run jsc2lsp - -o person.lsp
```

## Générer un projet complet

`codegen` valide le schéma et toutes les données avant d’écrire quoi que ce
soit, puis produit les accesseurs, les données, le runtime, le chargeur et la
documentation.

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
```

Le détail des sorties et du chargeur est dans
[Générer un projet complet](codegen.md).

!!! tip "La commande la plus courte"

    Avec un [`codegen.toml`](configuration.md) dans le répertoire courant,
    toutes les options sont déjà renseignées :

    ```bash
    jsc2lsp codegen
    ```

## Convertir des données JSON

La commande `data` transforme un document JSON en variable AutoLISP :

```bash
uv run jsc2lsp data person.json -o person-data.lsp
cat person.json | uv run jsc2lsp data - > person-data.lsp
```

`person.json` devient `*donnee:person*` par défaut. Le contrat complet, les
préfixes et les options sont dans
[Convertir des données JSON](json-to-lisp.md).

## Options utiles

### Génération directe

| Option | Effet |
|---|---|
| `-o`, `--output` | fichier de sortie |
| `--prefix schme_` | préfixe les accesseurs : `schme_person->name` |
| `--runtime-prefix rt_` | renomme les helpers runtime : `rt_get`, `rt_nth`, etc. |
| `--dynamic-accessor-name get` | nomme l’accesseur dynamique par type (`get` par défaut) |
| `--missing-as-nil` | remplacer `'missing` par `nil` dans les accesseurs |
| `--null-as-nil` | remplacer `'null` par `nil` dans les accesseurs |
| `--opt-is-none absent` | renomme le helper `opt_is_none` |
| `--opt-is-some present` | renomme le helper `opt_is_some` |
| `--opt-or valeur_ou` | renomme le helper `opt_or` |
| `--opt-expect exiger` | renomme le helper `opt_expect` |
| `--no-runtime` | ne pas inclure le runtime |
| `--include-schema` | inclure le schéma JSON en commentaire |
| `--source-date` | inclure la date de modification du schéma |
| `--generated-at` | inclure la date de génération |
| `--runtime-at-end` | placer le runtime après les accesseurs |
| `--quiet` | désactiver couleurs, progression et résumé |
| `--help`, `--version` | aide et version |

### Projet complet

Les options de `codegen` sont listées dans
[Générer un projet complet](codegen.md#options). Elles acceptent toutes une
valeur équivalente dans [`codegen.toml`](configuration.md).

`--command` et `--no-command` contrôlent uniquement la présence de la commande
dans les en-têtes AutoLISP générés.

`codegen` écrit aussi `.vscode/codegen_fonctions_autolisp.txt` pour
l’autocomplétion VS Code. Utilisez `--functions-output` pour changer le chemin
ou `--no-functions-output` pour désactiver. Voir
[Découverte des fonctions](function-discovery.md).

## Entrées et sorties

Quand `stdout` n’est pas un terminal, la progression et le résumé disparaissent
automatiquement. Le code reste propre à rediriger.

```bash
uv run jsc2lsp person.schema.json --quiet > person.lsp
```

!!! note "Aucun timestamp par défaut"

    La sortie contient la version du paquet, le chemin relatif de la source et
    l’empreinte SHA-256 du schéma. Les dates sont optionnelles avec
    `--source-date` et `--generated-at`.

Le détail des noms d’accesseurs est dans
[Comprendre le code généré](generated-code.md#les-noms).
