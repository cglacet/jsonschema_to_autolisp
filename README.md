# jsonschema-to-autolisp

> ⚠️ **Avertissement IA** — Ce projet a été codé par **DeepSeek V4.1 Flash**
> (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
> avec `uv`, `pytest` et VeLisp.

**Documentation : <https://cglacet.github.io/jsonschema_to_autolisp/>**

Génère une petite bibliothèque d'accesseurs AutoLISP en lecture seule à partir
d'un JSON Schema.

Le JSON n'est **pas** analysé en AutoLISP. Une autre étape Python convertit le
JSON en structures AutoLISP ; ce projet ne génère que les accesseurs nommés
au-dessus de ces données. La validation reste du côté de la conversion
JSON → AutoLISP.

## Installation

### Depuis PyPI

```bash
uv tool install jsonschema-to-autolisp
# ou
pip install jsonschema-to-autolisp
```

La publication PyPI est déclenchée par un tag `v*` via le workflow `Release`.
Tant que la première release n'est pas publiée, utilisez l'installation depuis
GitHub.

### Depuis GitHub

```bash
uv tool install "git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

Pour ajouter le générateur comme dépendance d'un projet :

```bash
uv add "jsonschema-to-autolisp @ git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

## Développement local

Pour contribuer ou modifier le générateur.

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
uv run jsc2lsp person.schema.json -o person.lsp
```

Pour un schéma `Person` avec une propriété `name`, le générateur produit :

```lisp
;|
  @Description Full name.
  @Param x Person object (alist), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person:name (x)
  (jsc_get x "name")
)
```

## Accesseur généré ou `assoc` directe ?

`(assoc 'name data)` retourne la paire `(name . "Alice")`, pas la valeur. La
lecture directe complète est donc :

```lisp
(cdr (assoc 'name data))
```

L’accesseur généré fait la même lecture :

```lisp
(person:name data)
```

La différence porte sur les cas limites et sur la forme des clés :

| Cas | `(cdr (assoc ...))` | `(person:name data)` |
|---|---|---|
| clé symbole | `(assoc 'name data)` | fonctionne |
| clé chaîne | `(assoc "name" data)` | fonctionne aussi |
| clé absente | `nil` | `'missing` |
| valeur `null` | `'null` | `'null` |
| accès imbriqué | chaîne manuelle de `cdr` et `assoc` | accesseurs dédiés qui propagent `'missing` et `'null` |
| tableau | `nth` à la main | `jsc_at`, avec contrôle d’index |

Par exemple, l’accès imbriqué s’écrit :

```lisp
(cdr (assoc 'city (cdr (assoc 'address data))))
```

avec les accesseurs générés :

```lisp
(person:address:city data)
```

`nil` ne permet pas de distinguer une clé absente d’un tableau vide ; `'missing`
le permet. Les accesseurs ne valident pas les données : la validation reste du
côté de la conversion JSON → AutoLISP. Pour du code rapide dont la forme des
données est maîtrisée, `(cdr (assoc ...))` reste parfaitement adapté.

## CLI

```bash
uv run jsc2lsp --help
uv run jsc2lsp person.schema.json --separator=- -o person.lsp
```

| Option | Effet |
|---|---|
| `--separator :` | `person:name` (défaut) |
| `--separator ->` | `person->name` |
| `--separator _` | `person_name` |
| `--separator -` | `person-name` |
| `--prefix schme_` | `schme_person:name` |
| `--no-runtime` | ne pas inclure les helpers `jsc_*` |
| `--include-schema` | inclure le schéma JSON en commentaire |
| `--source-date` | inclure la date de modification du schéma |
| `--generated-at` | inclure la date de génération |
| `--runtime-at-end` | placer le runtime après les accesseurs |
| `--quiet` | désactiver couleurs, progression et résumé |
| `-o`, `--output` | fichier de sortie |
| `--help`, `--version` | aide et version |

`--source-date` nécessite un fichier source. `--quiet` ne change pas le code
généré. Sur un terminal, la commande affiche une barre de progression, un résumé
des types générés et des messages colorés.

Les séparateurs `:` et `->` sont les formes naturelles. `_` et `-` restent
acceptés pour compatibilité.

Le préfixe s'applique aux accesseurs générés (`schme_person:name`). Le runtime
garde des noms prévisibles (`jsc_get`, `jsc_at`, etc.).

Par défaut, la sortie est reproductible : elle contient la version du paquet et
l'empreinte SHA-256 du schéma, mais aucun timestamp. Les dates sont optionnelles.

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | alist pointée : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` / `false` | `'true` / `'false` |
| `null` | `'null` |

Les clés peuvent être des symboles (`(name . "Alice")`, recommandé) ou des
chaînes (`("name" . "Alice")`). Les clés symboles sont comparées sans tenir
compte de la casse : deux propriétés dont les noms ne diffèrent que par la casse
ne peuvent donc pas être distinguées avec des symboles. Si une clé apparaît
plusieurs fois, la première occurrence gagne.

Les accesseurs retournent `'missing` lorsque la clé est absente ou que la valeur
ne peut pas être parcourue. `'null` et `'missing` se propagent dans les accès
imbriqués.

## Tests

```bash
./test.sh
```

Le script lance `pytest` avec couverture via `uv` et exécute aussi le code généré
avec VeLisp lorsqu'un binaire local est disponible. La CI ajoute Ruff, ty et la
construction Zensical.

## Documentation

Un [bac à sable interactif](https://cglacet.github.io/jsonschema_to_autolisp/sandbox/)
permet de tester le générateur dans le navigateur avec Pyodide. Le code généré
peut aussi être exécuté dans un interpréteur VeLisp embarqué, dans un Web
Worker. Le site est construit avec [Zensical](https://zensical.org/docs/).

```bash
./scripts/build_sandbox_wheel.sh
./scripts/build_velisp_browser.sh   # optionnel, bundle déjà versionné
uv run --group dev zensical build --clean
uv run python scripts/add_preview_attrs.py
python -m http.server 8000 --directory site
```

Pour le rechargement automatique pendant l'édition, utiliser
`uv run --group dev zensical serve` ; le post-traitement des aperçus n'est
alors pas appliqué.

Le [guide de démarrage](https://cglacet.github.io/jsonschema_to_autolisp/guide/first-steps/)
et la [documentation interne](https://cglacet.github.io/jsonschema_to_autolisp/internals/architecture/)
sont aussi disponibles. Le [guide de maintenance](https://cglacet.github.io/jsonschema_to_autolisp/maintenance/)
contient les limites connues et les instructions de publication.

## Structure

```text
jsonschema_to_autolisp/  # générateur et CLI
tests/                   # tests pytest
docs/                    # documentation Zensical + bac à sable
scripts/                 # outillage de documentation
AGENTS.md                # cahier des charges pour agents IA
test.sh                  # lance les tests
```

## Licence

Distribué sous **GNU General Public License v3.0 seulement**
(`GPL-3.0-only`). Voir
[LICENSE](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/LICENSE).

Le bundle VeLisp du bac à sable provient du fork
[`cglacet/velisp`](https://github.com/cglacet/velisp), lui-même fork de
[`ten0s/velisp`](https://github.com/ten0s/velisp). Il est distribué sous
GPL-3.0-or-later ; voir
[`docs/assets/velisp.LICENSE.txt`](docs/assets/velisp.LICENSE.txt).
