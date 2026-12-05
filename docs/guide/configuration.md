---
icon: lucide/settings
---

# Configuration du projet

`jsc2lsp codegen` peut lire toutes ses options dans un fichier `codegen.toml`.
Le fichier est chargé automatiquement depuis le répertoire courant s'il existe.
Utilisez `--config` (`-c`) pour en choisir un autre.

## Fichier d'exemple complet

Le fichier [`examples/codegen.toml`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/examples/codegen.toml)
liste toutes les clés, avec leur valeur par défaut en commentaire.

```toml
--8<-- "examples/codegen.toml"
```

## Priorité des valeurs

L'ordre est le même pour toutes les options :

1. argument passé sur la ligne de commande ;
2. valeur du fichier `codegen.toml` ;
3. valeur par défaut de la CLI.

Ainsi, `--prefix cli_` remplace le préfixe du fichier. `--global-data` et
`--no-global-data` remplacent `global_data`, `--command` et `--no-command`
remplacent `include_command`, et `--no-runtime-output` désactive un runtime
défini dans le fichier.

## Chemins

Les chemins du fichier sont interprétés comme les arguments de la ligne de
commande : relativement au répertoire courant. Ils ne sont pas relatifs au
fichier `codegen.toml`.

```bash
# Utilise ./codegen.toml si présent.
jsc2lsp codegen

# Utilise un fichier précis.
jsc2lsp codegen --config ./config/codegen.toml

# La ligne de commande remplace le fichier.
jsc2lsp codegen --prefix cli_
```

`source` correspond au répertoire passé en position sur la ligne de commande.
Les clés `source`, `schema_output`, `data_output` et `docs_output` sont
obligatoires si la ligne de commande ne les fournit pas.

Les clés inconnues sont refusées pour éviter les fautes de frappe. Le détail des
options est dans [Ligne de commande](cli.md).
