---
icon: lucide/download
---

# Installer définitivement

Cette page installe `jsc2lsp` de façon permanente sur votre machine. Pour un
essai ponctuel sans installation, utilisez plutôt la commande `uvx` du
[démarrage rapide](presentation.md#demarrage-rapide).

## Depuis PyPI

```bash
uv tool install jsonschema-to-autolisp
# ou
pip install jsonschema-to-autolisp
```

Pour mettre à jour plus tard :

```bash
uv tool upgrade jsonschema-to-autolisp
```

## Depuis GitHub

Tant que la première release PyPI n'est pas publiée :

```bash
uv tool install "git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

Pour ajouter le générateur comme dépendance d'un projet :

```bash
uv add "jsonschema-to-autolisp @ git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

## Commandes

```bash
jsc2lsp --help
jsc2lsp codegen ./workspace \
  --schema-output ./out/schema \
  --data-output ./out/data \
  --docs-output ./out/docs \
  --runtime-output ./out/runtime
jsc2lsp person.schema.json -o person.lsp
jsc2lsp data person.json -o person-data.lsp
```

La commande `codegen` génère un projet ou un workspace complet. La commande
directe génère les accesseurs d'un seul schéma, et `data` convertit un fichier
JSON en variable AutoLISP.

!!! tip "Options détaillées"

    Les options de génération, de conversion, d'encodage et de dates sont
    documentées dans le [guide CLI](guide/cli.md).
