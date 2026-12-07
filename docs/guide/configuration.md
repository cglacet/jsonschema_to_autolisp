---
icon: lucide/settings
---

# Configuration du projet

`codegen` peut lire toutes ses options dans un fichier `codegen.toml`. C’est le
moyen le plus simple de garder une commande courte et reproductible.

Le fichier est chargé automatiquement depuis le répertoire courant. Pour en
utiliser un autre, passez `--config` (`-c`).

## Partir de l’exemple

Le fichier [`examples/codegen.toml`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/examples/codegen.toml)
liste toutes les clés avec leur valeur par défaut.

```toml
--8<-- "examples/codegen.toml"
```

!!! tip "Copier, adapter, lancer"

    Copiez ce fichier en `codegen.toml`, ajustez les chemins, puis lancez :

    ```bash
    jsc2lsp codegen
    ```

## Priorité des valeurs

L’ordre est toujours le même :

1. argument passé sur la ligne de commande ;
2. valeur du fichier `codegen.toml` ;
3. valeur par défaut de la CLI.

Par exemple, `--prefix cli_` remplace le préfixe du fichier. `--global-data` et
`--no-global-data` remplacent `global_data`, `--command` et `--no-command`
remplacent `include_command`, et `--no-runtime-output` désactive un runtime
défini dans le fichier.

```bash
# Utilise ./codegen.toml si présent.
jsc2lsp codegen

# Utilise un fichier précis.
jsc2lsp codegen --config ./config/codegen.toml

# La ligne de commande reste prioritaire.
jsc2lsp codegen --prefix cli_
```

## Accesseur dynamique

`dynamic_accessor_name` choisit le nom de l’accesseur dynamique par type. Le
défaut `get` produit `person->get`.

```toml
dynamic_accessor_name = "get"
```

Voir
[Accesseur dynamique](generated-code.md#accesseur-dynamique).

## Noms des helpers optionnels

Les quatre clés `opt_is_none`, `opt_is_some`, `opt_or` et `opt_expect`
renomment les helpers qui traitent `'missing` et `'null`. Elles sont
indépendantes de `runtime_prefix`. Voir
[Valeurs optionnelles](optional-values.md).

```toml
opt_or = "valeur_ou"
opt_expect = "exiger"
```

## Sentinelles remplacées par nil

`missing_as_nil` et `null_as_nil` remplacent `'missing` et `'null` par `nil`
dans les accesseurs générés. Les deux valent `false` par défaut.

```toml
missing_as_nil = false
null_as_nil = false
```

Voir
[Valeurs optionnelles](optional-values.md#remplacer-les-sentinelles-par-nil).

## Fichier des fonctions

`functions_output` choisit le fichier texte qui liste les fonctions générées
pour l’autocomplétion VS Code. Le défaut est
`.vscode/codegen_fonctions_autolisp.txt`.

```toml
functions_output = ".vscode/codegen_fonctions_autolisp.txt"
```

Voir [Découverte des fonctions](function-discovery.md).

## Chemins

!!! warning "Les chemins sont relatifs au répertoire courant"

    Ils ne sont pas relatifs au fichier `codegen.toml`. C’est la même règle que
    pour les arguments de la ligne de commande.

`source` correspond au répertoire passé en position sur la ligne de commande.
Les clés `source`, `schema_output`, `data_output` et `docs_output` sont
obligatoires si la ligne de commande ne les fournit pas.

!!! note "Clés inconnues"

    Une faute de frappe produit une erreur explicite au lieu d’être ignorée.
    Le fichier reste ainsi facile à maintenir.

Le détail des options est dans [Ligne de commande](cli.md).
