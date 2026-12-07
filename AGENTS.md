# Cahier des charges pour agents IA

Ce document décrit le projet tel qu'il doit être reconstruit depuis zéro. Il
sert de contrat pour un agent de codage. **Ne pas ajouter de fonctionnalité non
listée ici sans demande explicite.**

## But

Générer une petite bibliothèque d'accesseurs **AutoLISP en lecture seule** à
partir d'un JSON Schema, convertir des données JSON en littéraux AutoLISP et
traiter un projet complet depuis un répertoire.

Le JSON n'est jamais analysé en AutoLISP. La commande `jsc2lsp data` effectue la
conversion en Python ; `jsc2lsp codegen` valide les données contre le schéma
avant de générer. Le projet génère les fonctions de lecture au-dessus de ces
structures.

## Non-objectifs

- Pas de parseur JSON en AutoLISP.
- Pas de validation dans le code AutoLISP généré.
- Pas d'accès en écriture.
- Pas de serveur, de base de données ou d'API.
- Pas de fonctionnalités non décrites dans ce document.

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
ne peuvent pas être distinguées avec des symboles. Si une clé apparaît plusieurs
fois, la première occurrence gagne.

Dans un fichier de données lu par `read`, les symboles `true`, `false` et `null`
s'écrivent sans quote. La notation `'true` désigne le même symbole dans le code
AutoLISP évalué.

Sentinelle supplémentaire : `'missing`, retournée quand une clé ou un index
manque, ou que la valeur ne peut pas être parcourue. `'null` et `'missing` se
propagent dans les accès imbriqués.

## Sortie attendue

Pour un schéma :

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."}
  }
}
```

produire :

```lisp
;| @Global
   Full name.
   @Param donnee_person <Person object (list of pairs), 'null, 'missing> : Objet Person à parcourir. Exemple : `*donnee:person*`.
   @Returns <String, 'null, 'missing> Champ JSON "name" dans Person.
|;
(defun person->name (donnee_person)
  (jsc_get donnee_person "name")
)
```

Les commentaires suivent le format AutoLispExt et sont placés juste avant chaque
`defun`.

L'en-tête généré contient toujours la version du paquet, le chemin de la source
relatif à la racine du projet, la commande complète pour `codegen`, les préfixes
d'accesseurs et de runtime, et une empreinte SHA-256 stable. Il inclut aussi le
hash du commit du dépôt `jsc2lsp` lorsque celui-ci est accessible. Il ne contient
pas de timestamp par défaut.

## Architecture

```text
jsonschema_to_autolisp/
  names.py      # normalisation des noms, collisions
  schema.py     # helpers d'inspection JSON Schema
  model.py      # TypeDef et Field
  compiler.py   # validation, $ref, construction du graphe
  emitters.py   # graphe -> commentaires + defun
  json_to_lisp.py  # données JSON -> littéraux AutoLISP
  discovery.py  # découverte des projets et workspaces
  loader.py     # génération du chargeur AutoLISP
  manifest.py   # génération des pages Markdown
  errors.py     # erreur partagée
  codegen.py    # orchestration : validation, plans, écriture
  config.py     # chargement de codegen.toml
  paths.py      # chemins affichés dans les sorties
  runtime.lsp   # helpers jsc_*
  __main__.py   # CLI Cyclopts + Rich
```

Le paquet doit rester petit. La documentation dynamique, Pyodide, les assets
web et les scripts de build vivent dans `docs/` et `scripts/`.

## Compilation

`SchemaCompiler` doit :

1. valider le schéma avec `jsonschema` ;
2. résoudre les `$ref` locaux avec `referencing` ;
3. suivre les chaînes de `$ref` ;
4. produire un graphe de `TypeDef` et `Field` ;
5. gérer `$defs`, `definitions`, les objets inline, les tableaux et les
   références récursives.

Contraintes :

- `$id` imbriqués non pris en charge ;
- `$ref` distants non pris en charge ; les fichiers JSON Schema locaux sont
  supportés ;
- `allOf`, `anyOf`, `oneOf` non interprétés ;
- `prefixItems` non pris en charge.

## Noms

Un nom d'accesseur se lit comme un chemin :

- `_` relie les mots d'un même nom ;
- `:` introduit un type synthétique ;
- `->` sépare chaque lecture de propriété.

Exemples :

- `person->name` lit `name` dans une personne ;
- `person:address->city` lit `city` dans une adresse ;
- `person->address->city` lit l'adresse d'une personne, puis sa ville.

Le préfixe commun est ajouté une seule fois au début de chaque nom public, y
compris pour les types synthétiques : `schme_person:address->city`.

Les objets inline produisent les deux points de vue à tous les niveaux : le
type synthétique (`person:address`) et le chemin depuis le parent
(`person->address`). Les types `$ref` gardent l'accès par le type
(`address->city`) et ne génèrent pas d'alias propre à un parent. Les tableaux
passent par l'accesseur du type d'élément.

Règles :

- découper camelCase/PascalCase, les acronymes et la ponctuation ;
- retirer les accents ;
- préfixer un nom qui commence par un chiffre ;
- réserver les noms runtime ;
- échouer en cas de collision en indiquant les pointeurs JSON concernés.

## CLI

```bash
uv run jsc2lsp schema.json -o schema.lsp
uv run jsc2lsp data data.json -o data.lsp
uv run jsc2lsp codegen ./projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --runtime-output ./autolisp/runtime
```

Options de génération :

- `-o`, `--output` ;
- `--prefix` : préfixe commun des accesseurs ;
- `--runtime-prefix` : préfixe des helpers runtime (`jsc_` par défaut) ;
- `--no-runtime` ;
- `--include-schema` ;
- `--source-date` ;
- `--generated-at` ;
- `--runtime-at-end` ;
- `--quiet` ;
- `--help`, `--version`.

Options de conversion `data` :

- `-o`, `--output` : fichier de sortie, `stdout` par défaut ;
- `--data-prefix` : préfixe de la variable, `donnee:` par défaut ;
- `--no-global-data` : retirer les étoiles et la ligne `@Global` ;
- `--encoding` : encodage du fichier de sortie, UTF-8 par défaut ;
- `--source-date` ;
- `--generated-at` ;
- `--quiet`.

La sortie `data` définit une variable, par exemple :

```lisp
;|
  @Global
  Données JSON issues de `x.json`.
|;
(defun *donnee:x* () nil)


(setq *donnee:x* '((nom . "nom")))
```

Avec `--no-global-data`, la variable perd ses étoiles et la docstring n'inclut
plus `@Global`.

Options du projet `codegen` :

- `--config`, `-c` : fichier `codegen.toml` alternatif ;
- `--schema-output` : répertoire des accesseurs, obligatoire ;
- `--data-output` : répertoire des données, obligatoire ;
- `--docs-output` : répertoire des manifestes Markdown, obligatoire ;
- `--runtime-output` : fichier runtime, ou répertoire pour
  `codegen_runtime.lsp` ; optionnel ;
- `--prefix`, `--runtime-prefix` ;
- `--dynamic-accessor-name` : nom de l’accesseur dynamique par type, `get` par
  défaut ;
- `--opt-is-none`, `--opt-is-some`, `--opt-or`, `--opt-expect` : noms des helpers
  optionnels, sans préfixe runtime ;
- `--missing-as-nil`, `--null-as-nil` : remplacer `'missing` et `'null` par
  `nil` dans les accesseurs générés ;
- `--functions-output` : fichier texte des fonctions générées, par défaut
  `.vscode/codegen_fonctions_autolisp.txt` ;
- `--no-functions-output` : ne pas générer ce fichier ;
- `--data-prefix` : préfixe des variables de données, `donnee:` par défaut ;
- `--data-list-prefix` : préfixe de la liste par type, `liste_donnees:` par défaut ;
- `--data-dict-prefix` : préfixe du dictionnaire par ID, `dico_donnees:` par défaut ;
- `--data-id-field` : champ JSON servant d'identifiant, `id` par défaut ;
- `--global-data`, `--no-global-data` : créer ou non des variables globales ;
- `--command`, `--no-command` : inclure ou non la commande dans les en-têtes ;
- `--no-runtime-output` : ne pas produire de runtime malgré la configuration ;
- `--encoding` : encodage des sorties, `windows-1252` par défaut ;
- `--include-schema` ;
- `--source-date`, `--generated-at` ;
- `--quiet`.

`codegen` découvre un schéma unique (`schema.json`, `json-schema.json`,
`*.schema.json`, sinon détection par contenu) et au moins un fichier de données.
Il valide toutes les données avec `jsonschema` avant la première écriture. Les
noms sont conservés : `data1.json` devient `data1.lsp`. Les accesseurs sont
écrits à la racine de `--schema-output` en conservant le nom du schéma ; en cas
de collision, le libellé du projet est ajouté en préfixe. Chaque projet reçoit
aussi `data/index.lsp`, qui liste les variables de données de son type racine,
par exemple `*liste_donnees:person*`. Chaque type objet reçoit un accesseur
dynamique `<type>->get`, avec un alias de chemin pour les types inline, par
exemple `person->get`, `person:address->get` et `person->address->get`. Si le
schéma racine définit le champ
d'identifiant configuré, ce fichier ajoute le dictionnaire
`*dico_donnees:person*` et une fonction `*donnee:person*` qui retourne la donnée
associée à un ID. Le runtime inclut aussi `opt_is_none`, `opt_is_some`, `opt_or`
et `opt_expect` pour traiter `'missing` et `'null` côté client. Les options
`missing_as_nil` et `null_as_nil` remplacent ces sentinelles par `nil` dans les
accesseurs. `codegen` écrit aussi un fichier texte trié des fonctions générées
pour l’autocomplétion VS Code, `.vscode/codegen_fonctions_autolisp.txt` par
défaut. Sans `--runtime-output`, aucun runtime
n'est produit et les accesseurs ne l'incluent pas. Un chargeur
`codegen_loader.lsp` reste à la racine des accesseurs ; il définit
`codegen_load`, dont le paramètre `dossier_codegen` est le répertoire racine des
sorties, puis charge récursivement runtime, accesseurs et données sans chemin
relatif au fichier courant. Les manifestes sont écrits dans `--docs-output`,
jamais à côté des fichiers `.lsp` : `index.md` pour l'index racine et un fichier
plat `<projet>.md` par projet. L'index et les pages projet listent les variables
de données et lient chaque fichier JSON à sa source Git. Les sorties sont
encodées en `windows-1252` par défaut ; `data` et les bacs à sable restent en UTF-8. Le
résumé CLI rappelle les options et affiche en rouge l'absence de runtime.

`codegen.toml` peut fournir toutes les options du projet, y compris
`include_command`. Il est chargé depuis le répertoire courant lorsqu'il existe,
ou depuis le chemin donné à `--config`.
Les arguments de la ligne de commande remplacent les valeurs du fichier, qui
remplacent elles-mêmes les valeurs par défaut. Les chemins du fichier sont
relatifs au répertoire courant.

Un workspace peut contenir plusieurs sous-projets. Les données et les
manifestes reproduisent l'arborescence, les accesseurs sont aplatis à la racine
de `--schema-output`, un chargeur unique `codegen_load` est écrit à la racine
des accesseurs, le runtime est partagé et les manifestes sont écrits dans
`--docs-output` avec un `index.md` racine et des pages plates par projet. Les
collisions de types, d'accesseurs et de variables de données sont bloquantes. Si
la racine est elle-même un projet, la sortie reste celle d'un projet unique, sans
sous-arborescence. Les manifestes sont des pages Markdown UTF-8 avec front matter
Zensical, même quand les fichiers AutoLISP utilisent `windows-1252`.

La sortie par défaut ne contient aucun timestamp : version du paquet, chemin
relatif de la source et empreinte SHA-256 du schéma. Les dates et le schéma
embarqué sont opt-in. La conversion de données suit les mêmes règles de flux
`stdout`/`stderr` et inclut aussi le chemin relatif de la source.

Le code généré va sur `stdout` si `--output` est absent. Les messages, couleurs,
la progression et le résumé Rich vont sur `stderr`. Sur un terminal, afficher
une bannière, une barre de progression et un tableau récapitulatif.

## Documentation

Documentation statique avec Zensical, publique sur :

<https://cglacet.github.io/jsonschema_to_autolisp/>

La navigation du haut contient deux onglets.

**Documentation**

- Accueil ;
- Vue d'ensemble ;
- Installer définitivement ;
- Guide : premiers pas, projet complet, configuration, code généré, variantes
  d’accès aux données, approches client, valeurs optionnelles, découverte des
  fonctions, schémas avancés, CLI, conversion JSON ;
- Bac à sable : Schéma → AutoLISP ;
- Bac à sable : JSON → AutoLISP.

**Développeurs**

- Vue d'ensemble du code ;
- Architecture ;
- API Python : API publique, compilation, émission, projet et workspace,
  configuration et CLI, conversion JSON ;
- Référence complète générée par `mkdocstrings` ;
- Contribuer et FAQ.

Les pages API injectent manuellement les docstrings des fonctions clés. La page
de référence complète est la seule à rendre tous les modules.

La page `docs/index.md` est une page d'accueil courte. La page
`docs/presentation.md` inclut `README.md` via `pymdownx.snippets`. Les pages
Internals utilisent `mkdocstrings` et les docstrings Google-style.

Le bac à sable est une page Pyodide avec un interpréteur VeLisp optionnel
exécuté dans un Web Worker. Son code vit dans :

```text
docs/sandbox/schema.md
docs/sandbox/json.md
docs/assets/sandbox.js
docs/assets/json-sandbox.js
docs/assets/sandbox.css
docs/assets/velisp-worker.js
docs/assets/velisp.min.js
docs/assets/velisp.LICENSE.txt
scripts/add_preview_attrs.py
scripts/build_sandbox_wheel.sh
scripts/build_velisp_browser.sh
```

Le bundle `velisp.min.js` est construit depuis le fork
<https://github.com/cglacet/velisp>, lui-même fork de
<https://github.com/ten0s/velisp>, et distribué sous GPL-3.0-or-later.

La roue Python est générée à la construction du site et ignorée par Git.

## Distribution

Le paquet se construit avec `uv build` et se publie sur PyPI via le workflow
`Release`, déclenché par un tag `v*`. La publication utilise le Trusted
Publishing PyPI et l'environnement GitHub `pypi`.

Installation publique :

```bash
uv tool install jsonschema-to-autolisp
```

## Tests et qualité

- Python 3.13, géré par `uv`.
- Tests avec `pytest` et `pytest-cov`.
- `ruff check`, `ruff format --check`.
- `ty check`.
- Hooks `prek` : Ruff, ty, `uv lock --check`, hygiène des fichiers.
- CI GitHub Actions : tests, Ruff, ty, couverture, build Zensical.
- SonarQube local sans token :

```bash
./scripts/sonar-local.sh
```

SonarQube démarre sur <http://localhost:9000> avec `admin/admin`.

## Docstrings

Docstrings Python en français, au format Google :

```python
"""Résumé.

Args:
    value: Description.

Returns:
    Description.

Raises:
    ValueError: Description.

Example:
    >>> exemple()
    'résultat'
"""
```

Les fonctions internes sont documentées aussi. La documentation ne doit pas
être une simple API brute : elle doit raconter le pourquoi, puis afficher les
docstrings.

## Contraintes d'implémentation

- Aucune dépendance inutile dans le paquet.
- Le runtime AutoLISP doit rester petit et sans dépendance.
- Les titres, descriptions et clés JSON doivent être échappés avant insertion
  dans les commentaires ou littéraux.
- Le code généré ne doit jamais être exécuté pendant la génération.
- Le README doit rester concis, accueillant et pointer vers la documentation.
- Le projet doit rester sous licence GPL-3.0-only.

## Critères d'acceptation

- `./test.sh` passe.
- `uv run --frozen ruff check .` passe.
- `uv run --frozen ruff format --check .` passe.
- `uv run --frozen ty check` passe.
- `./scripts/build_sandbox_wheel.sh` puis `zensical build --clean` passent.
- `uv run --frozen prek run --all-files` passe.
- La CI GitHub Actions est verte.
- Les pages Guide, Bac à sable et Internals répondent en HTTP 200.

## Attribution IA

Le README et la page d'accueil de la documentation doivent afficher :

> **Avertissement IA** — Ce projet a été codé par **DeepSeek V4.1 Flash**
> (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
> avec `uv`, `pytest` et VeLisp.
