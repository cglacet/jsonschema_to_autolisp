---
icon: lucide/home
---

# jsonschema-to-autolisp

Générez des accesseurs AutoLISP typés depuis un JSON Schema, convertissez des
données JSON en variables AutoLISP et produisez un workspace complet en une
commande.

Avec un [`codegen.toml`](guide/configuration.md) dans le répertoire courant,
la commande complète se réduit à :

```bash
jsc2lsp codegen
```

!!! tip "Documentation en ligne"

    Pour une mise en page plus confortable, lisez cette documentation sur
    <https://cglacet.github.io/jsonschema_to_autolisp/> plutôt que directement
    dans le dépôt GitHub.

!!! warning "Avertissement IA"

    Ce projet a été codé par **DeepSeek V4.1 Flash**
    (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
    avec `uv`, `pytest` et VeLisp.

## Commencer

- [Installer définitivement](installer.md) : installation permanente et
  commandes disponibles.
- [Premiers pas](guide/first-steps.md) : un schéma, un fichier, des accesseurs.
- [Générer un projet complet](guide/codegen.md) : workspace, validation,
  chargeur et manifestes.
- [Schéma → AutoLISP](sandbox.md) et [JSON → AutoLISP](data-sandbox.md) :
  essayer dans le navigateur, sans installation.

## Explorer

- [Vue d'ensemble](presentation.md) : contrat de données et démarrage rapide.
- [Code généré](guide/generated-code.md) : noms, sentinelles et structure.
- [Schémas avancés](guide/advanced-schemas.md) : `$defs`, objets inline et
  limites.
- [Convertir des données JSON](guide/json-to-lisp.md) : variables et préfixes.
- [Ligne de commande](guide/cli.md) : toutes les options.
- [Internals](internals/index.md) : architecture et docstrings.
- [Contribuer](contribuer.md) : tests, qualité et publication.

## Développement

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
./test.sh
```

Le script exécute `pytest` avec couverture et les tests VeLisp lorsqu'un binaire
local est disponible. La CI ajoute Ruff, `ty`, `prek` et la construction
Zensical. Les commandes détaillées sont dans [Contribuer](contribuer.md).

## Licence

Distribué sous **GNU General Public License v3.0 seulement**
(`GPL-3.0-only`). Voir
[LICENSE](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/LICENSE).

Le bundle VeLisp du bac à sable provient du fork
[`cglacet/velisp`](https://github.com/cglacet/velisp), lui-même fork de
[`ten0s/velisp`](https://github.com/ten0s/velisp). Il est distribué sous
GPL-3.0-or-later ; voir
[`velisp.LICENSE.txt`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/docs/assets/velisp.LICENSE.txt).
