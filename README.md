# jsonschema-to-autolisp

> **Avertissement IA** : ce projet a été codé par **DeepSeek V4.1 Flash**
> (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
> avec `uv`, `pytest` et VeLisp.
>
> Documentation : <https://cglacet.github.io/jsonschema_to_autolisp/>

Génère une petite bibliothèque d'accesseurs AutoLISP en lecture seule à partir
d'un JSON Schema.

Le JSON n'est **pas** analysé en AutoLISP. Une autre étape Python convertit le
JSON en structures AutoLISP ; ce projet ne génère que des accesseurs nommés
au-dessus de ces données. La validation reste volontairement du côté de la
conversion JSON → AutoLISP pour le moment.

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | alist pointée : `(("name" . "Alice") ("age" . 42))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` | `'true` |
| `false` | `'false` |
| `null` | `'null` |

Les accesseurs ajoutent une sentinelle : `'missing`, retournée quand une clé est
absente ou quand la valeur ne peut pas être parcourue (par exemple une chaîne
là où un objet était attendu). `'null` et `'missing` se propagent dans les accès
imbriqués :

```lisp
(address:city (person:address person)) ; "Paris", 'null, ou 'missing
(jsc-at (person:tags person) 0)        ; premier tag, 'null, ou 'missing
```

## Installation

Le projet utilise [uv](https://docs.astral.sh/uv/) et son fichier `uv.lock` :

```bash
uv sync
```

Les dépendances sont `jsonschema` (validation du schéma), `referencing`
(résolution des `$ref`), `cyclopts` (CLI) et `rich` (couleurs, progression et
résumé). Les outils de développement sont `pytest` et `zensical`, installés par
`uv sync --group dev`.

## Utilisation

```bash
uv run jsc2lsp person.schema.json -o person.lsp
```

ou, sans passer par le point d'entrée :

```bash
uv run python -m jsonschema_to_autolisp person.schema.json -o person.lsp
```

Par défaut, la sortie contient un petit runtime `jsc-*` et un accesseur par
propriété d'objet.

Sur un terminal, la commande affiche une barre de progression, un tableau
récapitulatif et des couleurs. `--quiet` désactive ces éléments ; le code
AutoLISP reste toujours écrit sur stdout (ou dans `--output`).

### Séparateur de noms

```bash
uv run jsc2lsp person.schema.json --separator : -o person.lsp   # défaut
uv run jsc2lsp person.schema.json --separator _ -o person.lsp
uv run jsc2lsp person.schema.json --separator=- -o person.lsp
```

| Séparateur | Accesseur |
|---|---|
| `:` | `person:address:city` |
| `_` | `person_address_city` |
| `-` | `person-address-city` |

Le séparateur est utilisé entre chaque mot d'un nom généré, y compris aux
frontières camelCase. La clé JSON d'origine est toujours conservée dans l'appel
à `jsc-get`.

`--no-runtime` omet les helpers du runtime, pour les projets qui les chargent
séparément.

## Sortie générée

Pour un schéma comme :

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."}
  }
}
```

le générateur produit :

```lisp
;;; Person
;;; --------------------------------------------
;|
  @Description Full name.
  @Param x Person object (alist), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person:name (x)
  (jsc-get x "name"))
```

Les commentaires suivent la convention AutoLispExt (`@Description`, `@Param`,
`@Returns`, `@Remark`) et sont placés juste avant chaque `defun`.

## Support du schéma

Actuellement pris en charge :

- schémas racine et `$defs` / `definitions` ;
- chaînes de `$ref` locales ;
- `type`, `description`, `title`, `properties` ;
- propriétés objet inline (avec des noms de types synthétiques) ;
- tableaux de primitives, d'objets inline ou d'objets `$ref` ;
- unions booléennes et null ;
- définitions de types scalaires (utilisées pour la documentation, sans
  accesseur généré).

Pas encore pris en charge :

- prédicats de validation (prévus comme un émetteur séparé) ;
- héritage `allOf` / `anyOf` / `oneOf` ;
- `prefixItems` / validation de tuples ;
- scopes `$id` imbriqués ;
- récupération de `$ref` externes (seules les références internes au document
  sont résolues) ;
- contraintes par expression régulière.

Les tableaux vides et les objets vides deviennent tous deux `nil` en AutoLISP :
ils ne peuvent pas être distingués à partir de la valeur seule. Il faut utiliser
l'information de type du schéma quand cette distinction compte. Pour la même
raison, `jsc-at` suppose que son argument est un tableau et ne peut pas rejeter
de manière fiable un alist d'objet passé par erreur.

## Tests

```bash
./test.sh
```

Le script utilise `uv run --frozen --group dev pytest` et détecte
automatiquement un binaire VeLisp local. Les tests d'exécution sont ignorés si
VeLisp n'est pas disponible.

```bash
VELISP=/path/to/velisp ./test.sh
```

La documentation se construit avec Zensical :

```bash
uv run --group dev zensical serve
uv run --group dev zensical build --clean
```

## Organisation

```text
jsonschema_to_autolisp/
  compiler.py   # JSON Schema -> petit graphe TypeDef/Field
  emitters.py   # graphe -> code et documentation AutoLISP
  runtime.lsp   # jsc-get, jsc-at, sentinelles et helpers de type
  __main__.py   # CLI cyclopts + rich
docs/           # documentation Zensical
zensical.toml   # configuration du site
.github/workflows/docs.yml # publication GitHub Pages
test.sh         # lance les tests avec uv
uv.lock         # verrouillage des dépendances
```
