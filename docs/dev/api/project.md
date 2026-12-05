---
icon: lucide/folder-tree
---

# Projet et workspace

La génération complète est séparée en trois temps : découvrir, préparer un plan,
puis écrire les fichiers.

## Découverte

`discover_project` identifie le schéma et les données d’un répertoire.
`discover_workspace` répète l’opération sur les sous-projets.

::: jsonschema_to_autolisp.discovery.discover_project

::: jsonschema_to_autolisp.discovery.discover_workspace

::: jsonschema_to_autolisp.discovery.Project

::: jsonschema_to_autolisp.discovery.Workspace

## Options et plans

`CodegenOptions` transporte les options internes. `PreparedProject` contient les
sources déjà lues, compilées et validées. `ProjectPlan` ajoute les chemins, les
noms et les collisions calculés.

::: jsonschema_to_autolisp.codegen.CodegenOptions

::: jsonschema_to_autolisp.codegen.PreparedProject

::: jsonschema_to_autolisp.codegen.ProjectPlan

::: jsonschema_to_autolisp.codegen._prepare_project

::: jsonschema_to_autolisp.codegen._plan_project

## Génération

`generate_project` traite un projet unique. `generate_workspace` orchestre
plusieurs projets, partage le runtime et écrit un chargeur commun.

::: jsonschema_to_autolisp.codegen.generate_project

::: jsonschema_to_autolisp.codegen.generate_workspace

::: jsonschema_to_autolisp.codegen._write_project

::: jsonschema_to_autolisp.codegen.CodegenResult

::: jsonschema_to_autolisp.codegen.WorkspaceResult

## Chargeur et manifestes

Le chargeur est un fichier AutoLISP généré. Les manifestes sont des pages
Markdown Zensical, séparées des `.lsp`.

::: jsonschema_to_autolisp.loader.loader_text

::: jsonschema_to_autolisp.manifest.manifest_text

::: jsonschema_to_autolisp.manifest.workspace_manifest_text

::: jsonschema_to_autolisp.manifest.manifest_path

::: jsonschema_to_autolisp.manifest.project_manifest_name
