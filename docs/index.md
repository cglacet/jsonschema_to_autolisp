---
icon: lucide/home
---

# jsonschema-to-autolisp

Générez des accesseurs AutoLISP typés depuis un JSON Schema, convertissez des
données JSON en variables AutoLISP et préparez un projet complet en une
commande.

!!! tip "La commande la plus courte"

    Avec un [`codegen.toml`](guide/configuration.md) dans le répertoire courant,
    les entrées, sorties et préfixes sont déjà configurés :

    ```bash
    jsc2lsp codegen
    ```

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
- [Schéma → AutoLISP](sandbox/schema.md) et [JSON → AutoLISP](sandbox/json.md) :
  essayer dans le navigateur, sans installation.

## Explorer

- [Vue d'ensemble](presentation.md) : contrat de données et démarrage rapide.
- [Code généré](guide/generated-code.md) : noms, sentinelles et structure.
- [Variantes d’accès aux données](guide/data-access-variants.md) : carte JSON,
  fichiers et dictionnaire.
- [Approches client](guide/client-approaches.md) : notes sur le code Lisp, JSON
  et schéma.
- [Valeurs optionnelles](guide/optional-values.md) : traiter `'missing` et
  `'null` avec `opt_or` et `opt_expect`.
- [Découverte des fonctions](guide/function-discovery.md) : fichier texte pour
  l’autocomplétion VS Code.
- [Schémas avancés](guide/advanced-schemas.md) : `$defs`, objets inline et
  limites.
- [Convertir des données JSON](guide/json-to-lisp.md) : variables et préfixes.
- [Ligne de commande](guide/cli.md) : toutes les options.

## Licence

Distribué sous **GNU General Public License v3.0 seulement**
(`GPL-3.0-only`). Voir
[LICENSE](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/LICENSE).

Le bundle VeLisp du bac à sable provient du fork
[`cglacet/velisp`](https://github.com/cglacet/velisp), lui-même fork de
[`ten0s/velisp`](https://github.com/ten0s/velisp). Il est distribué sous
GPL-3.0-or-later ; voir
[`velisp.LICENSE.txt`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/docs/assets/velisp.LICENSE.txt).
