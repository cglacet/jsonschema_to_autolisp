# jsonschema-to-autolisp

> ⚠️ **Avertissement IA** — Ce projet a été codé par **DeepSeek V4.1 Flash**
> (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
> avec `uv`, `pytest` et VeLisp.

**Documentation : <https://cglacet.github.io/jsonschema_to_autolisp/>**

Génère une petite bibliothèque d'accesseurs AutoLISP en lecture seule à partir
d'un JSON Schema, et convertit les données JSON en littéraux AutoLISP.

Le JSON n'est **pas** analysé en AutoLISP. La commande `jsc2lsp data` effectue la
conversion en Python ; la commande `jsc2lsp codegen` valide les données contre
le schéma avant de générer. Les accesseurs eux-mêmes ne valident rien à
l'exécution.

## Démarrage rapide : un projet complet

Un répertoire de projet contient un schéma et une ou plusieurs données :

```text
mon-projet/
  person.schema.json
  data1.json
  data2.json
```

Générez tous les fichiers AutoLISP en une commande, sans installer le paquet :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./mon-projet \
    --schema-output ./autolisp/schema \
    --data-output ./autolisp/data \
    --docs-output ./autolisp/docs \
    --runtime-output ./autolisp/runtime
```

Les accesseurs vont dans `autolisp/schema/person.schema.lsp`, les données dans
`autolisp/data/data1.lsp` et `autolisp/data/data2.lsp`, et le runtime dans
`autolisp/runtime/codegen_runtime.lsp`. Le répertoire `schema/` contient aussi
`codegen_loader.lsp`, qui définit une fonction `codegen-load` recevant le
répertoire racine de codegen comme paramètre. Les manifestes Markdown sont écrits
séparément dans
`autolisp/docs/`. Toutes les données sont validées contre le schéma avant la
première écriture. `--runtime-output` est optionnel : sans lui, aucun runtime
n'est produit. Le détail est dans
[Générer un projet complet](https://cglacet.github.io/jsonschema_to_autolisp/guide/codegen/).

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

Pour ajouter le générateur et le convertisseur comme dépendance d'un projet :

```bash
uv add "jsonschema-to-autolisp @ git+https://github.com/cglacet/jsonschema_to_autolisp.git"
```

## CLI

```bash
uv run jsc2lsp --help
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
uv run jsc2lsp person.schema.json -o person.lsp
uv run jsc2lsp data person.json -o person-data.lsp
```

Options de la génération d'accesseurs :

| Option | Effet |
|---|---|
| `--prefix schme_` | `schme_person->name` |
| `--runtime-prefix rt_` | helpers `rt_get`, `rt_nth`, etc. |
| `--no-runtime` | ne pas inclure le runtime |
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

Le préfixe s'applique aux accesseurs générés (`schme_person->name`). Le préfixe
du runtime est configurable avec `--runtime-prefix` (`jsc_` par défaut).

Par défaut, la sortie ne contient aucun timestamp : elle inclut la version du
paquet, le chemin complet de la source et l'empreinte SHA-256 du schéma. Les
dates sont optionnelles.

## Générer un projet complet

```bash
uv run jsc2lsp codegen ./mon-projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
```

La commande lit un schéma et toutes les données du répertoire, valide les
données, puis écrit les accesseurs dans `--schema-output`, les données dans
`--data-output`, les manifestes Markdown dans `--docs-output` et, si demandé, le
runtime dans `--runtime-output`. Elle ajoute aussi `codegen_loader.lsp` dans
`--schema-output` ; ce fichier définit `codegen-load(dossier_codegen)`.
Les noms de fichiers sont conservés : `data1.json` devient `data1.lsp`.
`--runtime-output` accepte un fichier `.lsp` ou un répertoire ; dans ce dernier
cas, le runtime s'appelle `codegen_runtime.lsp`. Sans cette option, aucun
runtime n'est produit. Chaque donnée est écrite dans une variable globale
`*donnee:data1*`, `*donnee:data2*`, etc. `--data-prefix` change ce préfixe et
`--no-global-data` produit des variables sans étoiles et sans `@Global`.

Les fichiers générés sont encodés en `windows-1252` par défaut ; utilisez
`--encoding utf-8` si nécessaire. L'en-tête de chaque fichier contient le chemin
complet de sa source, la commande complète et le hash du dépôt `jsc2lsp`
lorsqu'il est disponible.

Un workspace contenant plusieurs sous-projets est traité par la même commande :
les sorties reproduisent l'arborescence, chaque projet garde un loader isolé et
l'arborescence documentaire est reproduite dans `--docs-output` avec un manifeste
racine. Les collisions de types, d'accesseurs et de variables de données sont
refusées.

## Convertir des données JSON

```bash
uv run jsc2lsp data person.json -o person-data.lsp
```

Sans `-o`, le résultat est écrit sur `stdout`. Le fichier généré définit une
variable globale `*donnee:person*` par défaut. `--data-prefix app_` change le
préfixe ; `--no-global-data` retire les étoiles et la ligne `@Global`. Le JSON
est lu en UTF-8 et la sortie est écrite en UTF-8 par défaut ; `--encoding cp1252`
permet de choisir une autre page de code. `--source-date` et `--generated-at`
ajoutent des dates optionnelles. Le détail est dans le
[guide de conversion](https://cglacet.github.io/jsonschema_to_autolisp/guide/json-to-lisp/).

## Contrat de données

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` / `false` | symboles `true` / `false` (notés `'true` / `'false` en code) |
| `null` | symbole `null` (noté `'null` en code) |

Les clés peuvent être des symboles (`(name . "Alice")`, recommandé) ou des
chaînes (`("name" . "Alice")`). Les clés symboles sont comparées sans tenir
compte de la casse : deux propriétés dont les noms ne diffèrent que par la casse
ne peuvent donc pas être distinguées avec des symboles. Si une clé apparaît
plusieurs fois, la première occurrence gagne.

Les accesseurs retournent `'missing` lorsqu'une clé ou un index manque, ou que
la valeur ne peut pas être parcourue. `'null` et `'missing` sont conservés dans
les accès imbriqués.

## Exemple de sortie

Pour un schéma `Person` avec une propriété `name`, le générateur produit :

```lisp
;|
  @Description Full name.
  @Param x Person object (list of pairs), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person->name (x)
  (jsc_get x "name")
)
```

Un nom d'accesseur se lit comme un chemin : `_` relie les mots d'un même nom,
`:` introduit un type synthétique, et `->` sépare chaque lecture de propriété.

```lisp
(person->name data)             ; lit "name" dans une personne
(person:address->city address)  ; lit "city" dans une adresse
(person->address->city data)    ; lit l'adresse d'une personne, puis sa ville
```

Les deux dernières lignes se ressemblent, mais ne prennent pas le même objet :
`person:address->city` attend une adresse, tandis que `person->address->city`
attend une personne. Le détail de ce cas est expliqué dans
[Noms imbriqués : les cas subtils](#noms-imbriques).

Avec `--prefix schme_`, le préfixe est ajouté une seule fois au début du nom,
pas à chaque segment de sous-type :

```lisp
(schme_person->name data)
(schme_person:address->city address)
(schme_person->address->city data)
(schme_address->city address)
```

Le type synthétique reste `person:address` ; seul le nom public de la fonction
est préfixé.

## Pourquoi un accesseur plutôt que `assoc` ?

`(assoc 'name data)` renvoie la paire `(name . "Alice")`, pas la valeur. Pour
lire la valeur, il faut donc écrire :

```lisp
(cdr (assoc 'name data))
```

L’accesseur généré fait cette lecture et porte un nom plus lisible :

```lisp
(person->name data)
```

Il gère aussi les cas qui demandent plus de code à la main :

| Situation | `(cdr (assoc ...))` | `(person->name data)` |
|---|---|---|
| clé absente | `nil` | `'missing` |
| valeur `null` | `'null` | `'null` |
| objet imbriqué | plusieurs `assoc` et `cdr` | un seul appel |
| tableau | `nth` à la main | `jsc_nth` |

`'missing` veut dire « valeur absente » : clé manquante, index hors bornes ou
valeur impossible à parcourir. `nil` peut aussi représenter une liste vide, donc
il ne permet pas de faire la différence.

Pour un objet imbriqué, l’accesseur prend directement l’objet de départ :

```lisp
(person->address->city data)
```

au lieu de :

```lisp
(cdr (assoc 'city (cdr (assoc 'address data))))
```

Les accesseurs ne valident pas les données par rapport au schéma. Pour du code
rapide dont la forme est connue, `(cdr (assoc ...))` suffit.

<a id="noms-imbriques"></a>

## Noms imbriqués : les cas subtils

Un nom comme `person->name` se lit de gauche à droite : on part d'un objet
`Person`, on suit la propriété `name`. Les objets imbriqués demandent une
distinction supplémentaire, parce qu'il faut nommer à la fois le type de
l'objet et le chemin qui y mène.

`person:address` est le nom du type synthétique créé pour un objet `address`
écrit directement dans `Person`. Ce n'est pas une fonction. `person->address`
est l'accesseur qui lit la propriété `address` dans une personne. Le `:` reste
donc à l'intérieur du nom du type, tandis que `->` décrit une lecture de
propriété. Ce ne sont pas des opérateurs AutoLISP : ce sont des séparateurs
dans le nom du symbole.

<p align="center">
  <a href="https://giphy.com/gifs/math-lady-meme-WRQBXSCnEFJIuxktnw">
    <img src="https://media.giphy.com/media/WRQBXSCnEFJIuxktnw/giphy.gif" alt="Math lady meme">
  </a>
</p>

Prenons un exemple, voulez-vous ?

```lisp
(person:address->city address) ; address est un person:address
(person->address->city person) ; person est un Person
```

- `person:address->city` prend un objet de type `person:address` et lit `city`
  dedans.
- `person->address->city` prend un `Person`, lit sa propriété `address`, puis
  lit `city` dans l'adresse obtenue.

Avec ce schéma :

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "address": {
      "type": "object",
      "properties": {"city": {"type": "string"}}
    }
  }
}
```

et ces données :

```lisp
(setq person '((name . "Alice")
               (address . ((city . "Paris")))))
```

les deux lectures équivalentes sont :

```lisp
(person->address->city person)                ; "Paris"
(person:address->city (person->address person)) ; "Paris"
```

La seconde forme sert quand l'objet adresse est déjà disponible. La première
évite de l'extraire explicitement. En revanche, appeler l'accesseur de type sur
la personne ne fonctionne pas : la fonction cherche une clé `city` dans la
personne, pas une adresse.

```lisp
(person:address->city person) ; 'missing
```

### Objets inline et types `$ref`

Un objet écrit directement dans une propriété reçoit un type synthétique. Ce
type est propre à cette propriété, ce qui permet de générer l'accès depuis le
parent : `person->address->city`.

Un objet déclaré dans `$defs` et utilisé par `$ref` garde au contraire son nom
de type, par exemple `address`. Il est partagé par plusieurs propriétés et
plusieurs schémas. Le générateur produit donc `address->city`, et l'appel se
fait en deux temps :

```lisp
(address->city (person->home person))
(address->city (person->office person))
```

Il n'y a pas de `person->home->city` ni de `person->office->city` : ces alias
seraient propres à un parent, alors que le type `Address` ne l'est pas.

### Tableaux

Un tableau d'objets suit la même logique. L'élément reçoit un type synthétique
nommé d'après la propriété, par exemple `person:previous_addresses`.

Sans `jsc_nth`, on utilise `nth` directement. Si l'index existe, il renvoie
l'élément ; sinon, il renvoie `nil` :

```lisp
(setq addresses
  '(((city . "Lyon"))
    ((city . "Turin"))))

(nth 0 addresses)  ; première adresse
(nth 99 addresses) ; nil : l'index 99 n'existe pas
```

Le problème est que `nil` représente aussi une liste vide. Le résultat ne dit
donc pas si l'index manque ou si l'élément est vide. Avec `jsc_nth`, l'absence
d'index devient la sentinelle `'missing`, comme pour le reste des accesseurs :

```lisp
(jsc_nth addresses 0)  ; première adresse
(jsc_nth addresses 99) ; 'missing
```

L'accesseur peut alors propager la sentinelle sans ambiguïté :

```lisp
(person:previous_addresses->city
  (jsc_nth addresses 99)) ; 'missing
```

`jsc_nth` vérifie aussi que la valeur est une liste, que l'index est entier et
qu'il est dans les bornes.

Le type de l'élément n'est pas une personne, donc il n'existe pas d'alias
`person->previous_addresses->city` qui prendrait directement la personne.

Si l'élément contient lui-même un objet inline, l'alias part du type de
l'élément : `person:previous_addresses->geo->lat` prend un élément de
`previousAddresses`, tandis que `person:previous_addresses:geo->lat` prend le
type `geo`.

### Pourquoi cette distinction ?

Elle évite de multiplier les alias pour un même type partagé et rend les
signatures explicites : `person:address->city` attend une adresse,
`person->address->city` attend une personne. Le nom indique donc à la fois le
type attendu et le chemin parcouru.

## Développement local

Pour contribuer ou modifier le générateur.

Prérequis : Python 3.13+ et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
uv run jsc2lsp person.schema.json -o person.lsp
```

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
Worker. Un [second bac à sable](https://cglacet.github.io/jsonschema_to_autolisp/data-sandbox/)
est dédié à la conversion JSON → AutoLISP. Le site est construit avec
[Zensical](https://zensical.org/docs/).

```bash
./scripts/build_sandbox_wheel.sh
./scripts/build_velisp_browser.sh   # optionnel, bundle versionné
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
jsonschema_to_autolisp/  # générateur, conversion et CLI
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
