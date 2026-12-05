---
icon: lucide/wrench
---

# Documentation développeur

Cette section s’adresse aux personnes qui maintiennent le paquet Python et la
CLI `jsc2lsp`.

!!! info "Périmètre"

    On documente ici le code Python de l’outil. Les bacs à sable, Pyodide,
    CodeMirror et le bundle VeLisp seront traités dans une passe séparée.

## Carte du code

| Domaine | Modules |
|---|---|
| Entrée CLI | `__main__.py`, `config.py` |
| Lecture du schéma | `schema.py`, `model.py`, `compiler.py`, `names.py` |
| Génération AutoLISP | `emitters.py`, `runtime.lsp` |
| Conversion des données | `json_to_lisp.py` |
| Projet et workspace | `discovery.py`, `codegen.py`, `loader.py`, `manifest.py` |
| Support | `paths.py`, `errors.py`, `version.py` |

## Comment lire cette documentation

- [API publique](api/public.md) : les fonctions destinées aux utilisateurs
  Python.
- [Compilation](api/compiler.md) : schéma JSON vers graphe de types.
- [Émission](api/emitters.md) : graphe vers AutoLISP.
- [Projet et workspace](api/project.md) : découverte, plans et génération.
- [Configuration et CLI](api/config.md) : `codegen.toml` et commandes.
- [Conversion JSON](api/json.md) : données JSON vers littéraux AutoLISP.
- [Référence complète](reference.md) : toute la documentation Python générée.

## Outils de développement

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
./test.sh
```

Le script exécute `pytest` avec couverture et les tests VeLisp lorsqu’un binaire
local est disponible. La CI ajoute Ruff, `ty`, `prek` et la construction
Zensical.

## Conventions

- Les docstrings Python sont en français et suivent le style Google.
- Les fonctions publiques commencent par une phrase de rôle, puis décrivent
  leurs entrées, leurs sorties et leurs erreurs.
- Les fonctions internes sont documentées lorsqu’elles portent une décision
  structurante : résolution de `$ref`, collisions, génération des plans ou
  écriture des fichiers.

!!! tip "Point d’entrée du code"

    Pour comprendre un flux complet, lisez `generate` dans `__init__.py`, puis
    `generate_project` et `generate_workspace` dans `codegen.py`.
