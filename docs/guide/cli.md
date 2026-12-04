---
icon: lucide/terminal
---

# Ligne de commande

La commande `jsc2lsp` est construite avec Cyclopts et Rich. Elle affiche une
progression, un résumé des types générés et des erreurs lisibles sur un
terminal.

## Générer un fichier

```bash
uv run jsc2lsp person.schema.json -o person.lsp
```

Sans `-o`, le code est écrit sur `stdout` :

```bash
uv run jsc2lsp person.schema.json > person.lsp
```

## Options utiles

| Option | Effet |
|---|---|
| `--separator :` | `person:name` (défaut) |
| `--separator ->` | `person->name` |
| `--separator _` | `person_name` |
| `--separator -` | `person-name` |
| `--prefix schme_` | `schme_person:name` |
| `--no-runtime` | ne pas inclure `jsc_get`, `jsc_at`, etc. |
| `--include-schema` | inclure le schéma JSON en commentaire |
| `--source-date` | inclure la date de modification du schéma |
| `--generated-at` | inclure la date de génération |
| `--runtime-at-end` | placer le runtime après les accesseurs |
| `--quiet` | désactiver couleurs, progression et résumé |
| `-o`, `--output` | fichier de sortie |
| `--help`, `--version` | aide et version |

`--source-date` nécessite un fichier source. `--quiet` ne change pas le code
généré.

Les séparateurs `:` et `->` sont les formes naturelles. `_` et `-` restent
acceptés pour compatibilité.

Le préfixe s'applique aux accesseurs générés (`schme_person:name`). Le runtime
garde des noms prévisibles (`jsc_get`, `jsc_at`, etc.).

La sortie par défaut est reproductible : version du paquet et empreinte SHA-256
du schéma, sans timestamp. Les dates sont opt-in.

## Entrée standard

```bash
cat person.schema.json | uv run jsc2lsp - -o person.lsp
```

## Aide et version

```bash
uv run jsc2lsp --help
uv run jsc2lsp --version
```

## Scripts et CI

Quand `stdout` n'est pas un terminal, la progression et le résumé sont
désactivés automatiquement : le code reste propre à rediriger. `--quiet` rend
l'intention explicite.

```bash
uv run jsc2lsp person.schema.json --quiet > person.lsp
```
