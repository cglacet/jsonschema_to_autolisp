---
icon: lucide/home
---

# jsonschema-to-autolisp

Générez des accesseurs AutoLISP typés depuis un JSON Schema, convertissez des
données JSON en variables AutoLISP, ou produisez tout un workspace de code et de
documentation en une commande.

!!! tip "Documentation en ligne"

    Pour une mise en page plus confortable, lisez cette documentation sur
    <https://cglacet.github.io/jsonschema_to_autolisp/> plutôt que directement
    dans le dépôt GitHub.

!!! warning "Avertissement IA"

    Ce projet a été codé par **DeepSeek V4.1 Flash**
    (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
    avec `uv`, `pytest` et VeLisp.

## Parcours rapides

- [Installer définitivement](installer.md) : installation permanente et
  commandes disponibles.
- [Premiers pas](guide/first-steps.md) : première génération.
- [Générer un projet complet](guide/codegen.md) : workspace, validation,
  chargeurs, manifestes et intégration Zensical.
- [Convertir des données JSON](guide/json-to-lisp.md) : variables, préfixes,
  variables globales et docstrings.
- [JSON Schema → AutoLISP](sandbox.md) : tester le générateur dans le navigateur.
- [JSON → AutoLISP](data-sandbox.md) : tester la conversion de données.

!!! note "Version complète"

    La présentation détaillée du projet, avec le contrat de données, le
    démarrage rapide et les exemples, est disponible dans
    [Vue d'ensemble](presentation.md).

## Documentation

- [Vue d'ensemble](presentation.md)
- [Premiers pas](guide/first-steps.md)
- [Générer un projet complet](guide/codegen.md)
- [Code généré](guide/generated-code.md)
- [Schémas avancés](guide/advanced-schemas.md)
- [Ligne de commande](guide/cli.md)
- [Convertir des données JSON](guide/json-to-lisp.md)
- [JSON Schema → AutoLISP](sandbox.md)
- [JSON → AutoLISP](data-sandbox.md)
- [Internals](internals/index.md)
- [Contribuer](contribuer.md)

## Développement

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
./test.sh
```

Le script exécute `pytest` avec couverture et les tests VeLisp lorsqu'un binaire
local est disponible. La CI ajoute Ruff, `ty`, `prek` et la construction
Zensical. Les commandes de contribution sont détaillées dans
[Contribuer](contribuer.md).

## Licence

Distribué sous **GNU General Public License v3.0 seulement**
(`GPL-3.0-only`). Voir [LICENSE](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/LICENSE).

Le bundle VeLisp du bac à sable provient du fork
[`cglacet/velisp`](https://github.com/cglacet/velisp), lui-même fork de
[`ten0s/velisp`](https://github.com/ten0s/velisp). Il est distribué sous
GPL-3.0-or-later ; voir
[`velisp.LICENSE.txt`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/docs/assets/velisp.LICENSE.txt).
