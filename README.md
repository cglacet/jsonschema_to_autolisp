# jsonschema-to-autolisp

**Documentation : <https://cglacet.github.io/jsonschema_to_autolisp/>**

!!! tip "Lire la documentation en ligne"

    Pour une meilleure mise en page, consultez la documentation publiée sur
    GitHub Pages plutôt que ce fichier directement dans le dépôt.

!!! warning "Avertissement IA"

    Ce projet a été codé par **DeepSeek V4.1 Flash**
    (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
    avec `uv`, `pytest` et VeLisp.

Génère des accesseurs AutoLISP en lecture seule depuis un JSON Schema, convertit
des données JSON en variables AutoLISP, et produit des workspaces complets avec
chargeurs, manifestes de documentation et runtime optionnel.

## Démarrage rapide

Prenons un workspace avec deux projets indépendants :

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
    --schema-output ./out/schema \
    --data-output ./out/data \
    --docs-output ./out/docs \
    --runtime-output ./out/runtime
```

La commande écrit :

```text
out/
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

!!! danger "Validation avant écriture"

    Toutes les données sont validées contre leur schéma avec `jsonschema` avant
    la première écriture. Si un fichier ne respecte pas le schéma, rien n'est
    généré.

Exemple d'erreur :

```text
erreur : données invalides :
client1.json : #/age : 'old' is not of type 'integer'
```

!!! tip "Documentation du projet"

    Pour injecter directement l'arborescence documentaire dans la documentation
    existante d'un projet, utilisez `--docs-output ./docs/generated`.

Le détail du workspace, des collisions et des manifestes est dans
[Générer un projet complet](https://cglacet.github.io/jsonschema_to_autolisp/guide/codegen/).

## Installation

```bash
uv tool install jsonschema-to-autolisp
# ou
pip install jsonschema-to-autolisp
```

Depuis GitHub, tant que la première release PyPI n'est pas publiée :

```bash
uv tool install "git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

Pour l'ajouter comme dépendance d'un projet :

```bash
uv add "jsonschema-to-autolisp @ git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

## CLI

```bash
uv run jsc2lsp --help
uv run jsc2lsp codegen ./workspace \
  --schema-output ./out/schema \
  --data-output ./out/data \
  --docs-output ./out/docs \
  --runtime-output ./out/runtime
uv run jsc2lsp person.schema.json -o person.lsp
uv run jsc2lsp data person.json -o person-data.lsp
```

La génération directe d'accesseurs utilise notamment `--prefix`,
`--runtime-prefix`, `--no-runtime`, `--include-schema`, `--source-date`,
`--generated-at`, `--runtime-at-end` et `--quiet`. Toutes ces options sont
détaillées dans le [guide CLI](https://cglacet.github.io/jsonschema_to_autolisp/guide/cli/).

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` / `false` | symboles `true` / `false` |
| `null` | symbole `null` |

Les clés symboles sont comparées sans tenir compte de la casse. Les clés
incompatibles passent en chaînes. Les accesseurs retournent `'missing` quand une
clé ou un index manque, ou que la valeur ne peut pas être parcourue.

Le contrat complet et les cas imbriqués sont expliqués dans
[Comprendre le code généré](https://cglacet.github.io/jsonschema_to_autolisp/guide/generated-code/).

## Exemple d'accesseur

```lisp
;|
  @Description Full name.
  @Param x Person object (list of pairs), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person->name (x)
  (jsc_get x "name")
)
```

Un nom se lit comme un chemin : `_` relie les mots, `:` introduit un type
synthétique et `->` sépare les lectures de propriété.

```lisp
(person->name data)
(person->address->city data)
```

## Documentation

- [Vue d'ensemble](https://cglacet.github.io/jsonschema_to_autolisp/presentation/) : cette page dans la documentation.
- [Premiers pas](https://cglacet.github.io/jsonschema_to_autolisp/guide/first-steps/)
- [Générer un projet complet](https://cglacet.github.io/jsonschema_to_autolisp/guide/codegen/)
- [Code généré](https://cglacet.github.io/jsonschema_to_autolisp/guide/generated-code/)
- [Schémas avancés](https://cglacet.github.io/jsonschema_to_autolisp/guide/advanced-schemas/)
- [Ligne de commande](https://cglacet.github.io/jsonschema_to_autolisp/guide/cli/)
- [Convertir des données JSON](https://cglacet.github.io/jsonschema_to_autolisp/guide/json-to-lisp/)
- [Bac à sable JSON Schema → AutoLISP](https://cglacet.github.io/jsonschema_to_autolisp/sandbox/)
- [Bac à sable JSON → AutoLISP](https://cglacet.github.io/jsonschema_to_autolisp/data-sandbox/)
- [Internals](https://cglacet.github.io/jsonschema_to_autolisp/internals/)
- [Contribuer](https://cglacet.github.io/jsonschema_to_autolisp/contribuer/)

## Développement

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
./test.sh
```

Le script exécute `pytest` avec couverture et les tests VeLisp lorsqu'un binaire
local est disponible. La CI ajoute Ruff, `ty`, `prek` et la construction
Zensical. Les commandes de contribution sont détaillées dans
[Contribuer](https://cglacet.github.io/jsonschema_to_autolisp/contribuer/).

## Licence

Distribué sous **GNU General Public License v3.0 seulement**
(`GPL-3.0-only`). Voir [LICENSE](LICENSE).

Le bundle VeLisp du bac à sable provient du fork
[`cglacet/velisp`](https://github.com/cglacet/velisp), lui-même fork de
[`ten0s/velisp`](https://github.com/ten0s/velisp). Il est distribué sous
GPL-3.0-or-later ; voir [`docs/assets/velisp.LICENSE.txt`](docs/assets/velisp.LICENSE.txt).
