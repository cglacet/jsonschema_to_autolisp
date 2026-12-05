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

- [Premiers pas](guide/first-steps.md) : installation et première génération.
- [Générer un projet complet](guide/codegen.md) : workspace, validation,
  chargeurs, manifestes et intégration Zensical.
- [Convertir des données JSON](guide/json-to-lisp.md) : variables, préfixes,
  variables globales et docstrings.
- [JSON Schema → AutoLISP](sandbox.md) : tester le générateur dans le navigateur avec Pyodide et VeLisp.

!!! note "Version complète"

    La présentation détaillée du projet, avec le contrat de données et les
    exemples, est disponible dans [Vue d'ensemble](presentation.md).
