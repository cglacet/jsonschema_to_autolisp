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

## Démarrage rapide

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync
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
  (jsc-get x "name"))
```

## CLI

```bash
uv run jsc2lsp --help
uv run jsc2lsp person.schema.json --separator=- -o person.lsp
```

| Option | Effet |
|---|---|
| `--separator :` | `person:name` (défaut) |
| `--separator _` | `person_name` |
| `--separator -` | `person-name` |
| `--no-runtime` | ne pas inclure les helpers `jsc-*` |
| `--quiet` | désactiver couleurs, progression et résumé |

Sur un terminal, la commande affiche une barre de progression, un résumé des
types générés et des messages colorés.

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | alist pointée : `(("name" . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` / `false` | `'true` / `'false` |
| `null` | `'null` |

Les accesseurs retournent `'missing` lorsque la clé est absente ou que la valeur
ne peut pas être parcourue. `'null` et `'missing` se propagent dans les accès
imbriqués.

## Tests

```bash
./test.sh
```

Le script lance `pytest` via `uv` et exécute aussi le code généré avec VeLisp
lorsqu'un binaire local est disponible. La CI ajoute Ruff et la construction
Zensical.

## Documentation

```bash
uv run --group dev zensical serve
```

Le [guide de maintenance](https://cglacet.github.io/jsonschema_to_autolisp/maintenance/)
contient les limites connues et les instructions de publication.

## Structure

```text
jsonschema_to_autolisp/  # générateur et CLI
tests/                   # tests pytest
docs/                    # documentation Zensical
test.sh                  # lance les tests
```

## Licence

Distribué sous **GNU General Public License v3.0 seulement**
(`GPL-3.0-only`). Voir
[LICENSE](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/LICENSE).
