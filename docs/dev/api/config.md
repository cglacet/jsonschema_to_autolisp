---
icon: lucide/settings
---

# Configuration et CLI

La configuration `codegen.toml` est fusionnée avec les arguments de la ligne de
commande, puis convertie en `CodegenOptions`.

## Fichier `codegen.toml`

::: jsonschema_to_autolisp.config.CodegenConfig

::: jsonschema_to_autolisp.config.load_codegen_config

::: jsonschema_to_autolisp.config.resolve_config_path

## Commandes

Les commandes Cyclopts sont documentées ici pour les mainteneurs qui ajoutent
une option ou modifient la priorité CLI > configuration > défaut.

::: jsonschema_to_autolisp.__main__.codegen_project

::: jsonschema_to_autolisp.__main__.run

::: jsonschema_to_autolisp.__main__.convert_data

## Reconstruction de commande

`build_command_line` produit la commande rappelée dans les en-têtes AutoLISP et
les manifestes.

::: jsonschema_to_autolisp.codegen.build_command_line
