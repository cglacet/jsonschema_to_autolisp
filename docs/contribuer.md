---
icon: lucide/wrench
---

# Contribuer

Petit guide pour modifier, tester et publier le projet.

## Installation

Prérequis : Python 3.13+, [uv](https://docs.astral.sh/uv/) et, pour les tests
d'exécution, [VeLisp](https://github.com/ten0s/velisp). Node.js et npm sont
uniquement nécessaires pour reconstruire le bundle navigateur.

```bash
uv sync --group dev
```

## Tests

```bash
./test.sh
```

Le script utilise `uv run --frozen --group dev pytest`. Il détecte
automatiquement un binaire VeLisp local et ignore les tests d'exécution s'il
n'en trouve pas.

```bash
VELISP=/chemin/vers/velisp ./test.sh
```

Le workflow `.github/workflows/tests.yml` installe VeLisp avec
`scripts/install-velisp.sh`, puis lance Ruff, `pytest` et vérifie la construction
Zensical sur chaque push et pull request. Les tests d'exécution ne sont donc pas
ignorés en CI.

## Qualité

```bash
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen ty check
```

`pytest-cov` génère `coverage.xml` et un rapport terminal à chaque exécution de
`./test.sh`.

Les hooks locaux sont gérés par `prek` :

```bash
uv run prek install
uv run prek run --all-files
```

La configuration SonarQube se trouve dans `sonar-project.properties`.

Une analyse locale, sans token, utilise Docker Compose et le compte
`admin/admin` :

```bash
./scripts/sonar-local.sh
```

SonarQube est alors disponible sur <http://localhost:9000>. Le script génère
aussi `ruff-report.json` et `coverage.xml`.

Le workflow manuel `.github/workflows/sonar.yml` attend les secrets/variables
`SONAR_TOKEN` et `SONAR_HOST_URL` pour une instance distante.

VS Code est préconfiguré dans `.vscode/` : formatage, imports, corrections Ruff,
ty/pytest en tâches, Pylance en mode strict et SonarLint.

Le cahier des charges destiné aux agents IA est dans
[`AGENTS.md`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/AGENTS.md).

## Structure du code

```text
jsonschema_to_autolisp/
  compiler.py   # JSON Schema -> graphe TypeDef/Field
  model.py      # TypeDef et Field
  names.py      # normalisation des noms et collisions
  schema.py     # helpers d'inspection JSON Schema
  emitters.py   # graphe -> code et documentation AutoLISP
  json_to_lisp.py # JSON -> littéraux AutoLISP
  codegen.py    # projet complet : découverte, validation, sorties
  config.py     # chargement de codegen.toml
  paths.py      # chemins affichés dans les sorties
  runtime.lsp   # jsc_get, jsc_nth, sentinelles et helpers
  __main__.py   # CLI Cyclopts + Rich
tests/
  test_generate.py
  test_naming.py
  test_cli.py
  test_json_to_lisp.py
  test_codegen.py
  test_workspace.py
  test_runtime.py
  test_config.py
  test_paths.py
  test_version.py
examples/
  codegen.toml    # configuration complète commentée
docs/
  assets/         # JS/CSS du bac à sable et bundle VeLisp
scripts/
  add_preview_attrs.py
  build_sandbox_wheel.sh
  build_velisp_browser.sh
  install-velisp.sh
```

Flux de génération :

1. `SchemaCompiler` valide le schéma et résout les `$ref`.
2. Il construit un petit graphe de `TypeDef` et `Field`.
3. `emit_document` transforme ce graphe en commentaires AutoLispExt et en
   `defun`.
4. La CLI écrit le résultat sur stdout ou dans `--output`.

Flux de conversion des données :

1. `convert_data` lit le JSON en UTF-8, BOM éventuel compris.
2. `parse_json_data` conserve la première occurrence des clés dupliquées.
3. `convert_json_data` ajoute l'en-tête, la docstring `@Global` et le `setq`
   qui définit la variable de données.
4. La CLI encode le résultat avant de l'écrire, pour ne pas laisser de fichier
   partiel en cas d'erreur d'encodage.

Flux d'un projet complet :

1. `discover_project` trouve le schéma et les données dans le répertoire.
2. `SchemaCompiler` valide le schéma et construit le graphe.
3. `jsonschema` valide toutes les données avant la première écriture.
4. `discover_workspace` identifie un projet unique ou plusieurs sous-projets.
5. `generate_workspace` valide tous les projets et refuse les collisions de
   types, d'accesseurs et de variables avant la première écriture.
6. Les accesseurs vont à la racine de `--schema-output` avec le nom du schéma,
   ou un préfixe de projet en cas de collision ; les données vont dans
   `--data-output` avec un `index.lsp` par projet pour lister les variables du
   type. Le runtime n'est produit que si `--runtime-output` est fourni.
7. Un seul `codegen_loader.lsp` est écrit à la racine de `--schema-output`. Il
   définit `codegen_load`, dont le paramètre `dossier_codegen` est la racine des
   sorties, puis parcourt récursivement les dossiers et les fichiers `.lsp`.
8. Les manifestes sont écrits dans `--docs-output` : `index.md` pour l'index
   racine et un fichier plat `<projet>.md` pour chaque projet. L'index et les
   pages projet listent les variables de données avec un lien vers leur fichier
   JSON source ; les pages projet utilisent aussi les docstrings AutoLISP via
   `::: fonction`.
9. Les fichiers AutoLISP sont encodés en `windows-1252` par défaut ; les
   manifestes sont toujours en UTF-8 pour Zensical. `data` et les bacs à sable
   restent en UTF-8.
10. Chaque en-tête référence le chemin relatif de sa source, la commande
    complète et le hash du dépôt lorsqu'il est accessible.

## Ajouter une fonctionnalité

- **Nouveau type de nœud** : ajouter la découverte dans `compiler.py`, puis
  exposer les métadonnées nécessaires dans `Field` ou `TypeDef`.
- **Nouveau rendu** : ajouter un émetteur dans `emitters.py` et couvrir le
  comportement dans `tests/test_generate.py`.
- **Nouvelle fonction runtime** : l'ajouter dans `runtime.lsp`, puis réserver
  son suffixe dans `RUNTIME_SUFFIXES`.
- **Nouvelle option CLI** : l'ajouter dans `run()`, `codegen_project()` ou
  `convert_data()` dans `__main__.py` et la tester dans `tests/test_cli.py`.
- **Nouvelle conversion de données** : modifier `json_to_lisp.py` et couvrir le
  comportement dans `tests/test_json_to_lisp.py`.
- **Projet complet** : modifier `codegen.py` et couvrir la découverte, la
  validation et les noms de sortie dans `tests/test_codegen.py`.

Les docstrings Python sont en français et suivent le style Google (`Args`,
`Returns`, `Raises`, `Example`). Les commentaires générés suivent le format
AutoLispExt (`@Global`, `@Param`, `@Returns`).

## FAQ

Les entrées ci-dessous sont des demandes de changement, pas des questions
d'utilisation. Chaque réponse indique le ou les fichiers à modifier, puis les
fonctions à cibler lorsque le point d'entrée est précis.

### Données et sorties

??? question "Je veux que les fichiers de données ne contiennent plus de `setq` ni de variable, seulement la donnée brute."

    La composition du fichier est dans `json_to_lisp.py` :
    `convert_json_data` construit l'en-tête, la docstring, le `defun` factice
    et le `setq`. `to_lisp` produit la valeur AutoLISP elle-même.

    `codegen.py` réutilise cette fonction dans `generate_project` ;
    `generate_workspace` passe par ce dernier. `__main__.py` la pilote depuis
    `convert_data`.
    Modifiez la construction de `body` dans `convert_json_data`, puis adaptez
    `tests/test_json_to_lisp.py` et les manifestes générés.

??? question "Je veux que les variables de données ne soient plus globales : pas d'étoiles, pas de `@Global`."

    `json_to_lisp.py` centralise ce choix dans `data_variable_name` et le
    paramètre `global_data` de `convert_json_data`.

    Côté CLI, `__main__.py` expose `--global-data` et `--no-global-data` pour
    `codegen`, et `--no-global-data` pour `data`. `codegen.py` transmet le choix
    à `generate_project`, `generate_workspace` et `build_command_line`.

??? question "Je veux changer le préfixe par défaut des variables de données, `donnee:`."

    La constante est `DEFAULT_DATA_PREFIX` dans `names.py`. Elle est importée
    par `json_to_lisp.py`, utilisée par `data_variable_name` et
    `convert_json_data`, puis validée par `validate_data_prefix`.

    Les options `--data-prefix` sont déclarées dans `__main__.py` et
    transmises par `codegen.py`.

??? question "Je veux que les doublons de clés JSON conservent la dernière valeur au lieu de la première."

    `parse_json_data` et `_first_pair_wins` dans `json_to_lisp.py` décident de
    la clé conservée avant la conversion. Le runtime ne voit que le résultat ;
    il n'a pas à changer.

??? question "Je veux que tous les objets utilisent des clés chaînes, même lorsque des symboles suffiraient."

    `json_to_lisp.py` décide du format avec `_is_symbol_key`,
    `_object_uses_symbols` et `_key_to_lisp`. La lecture correspondante est
    répartie entre `jsc_key_equal` et `jsc_get` dans `runtime.lsp`.

### Accesseurs et docstrings

??? question "Je veux changer le format des docstrings générées (`@Global`, `@Param`, `@Returns`)."

    Le modèle est dans `emitters.py` : `_doc_comment` assemble le bloc et
    `_emit_accessor` fournit les textes. `_returns_label` construit la partie
    `@Returns`.

    Les docstrings écrites à la main sont dans `runtime.lsp` et dans
    `_loader_text` de `codegen.py` : elles doivent suivre le même format.

??? question "Je veux renommer l'argument `donnee_person` ou changer la façon dont il est construit."

    `emitters.py` contient `_argument_prefix`, `_argument_name` et
    `_example_variable`. `_emit_accessor` les appelle, et `_emit_type` transmet
    `data_prefix` et `global_data`.

    Les options qui alimentent ces valeurs passent par `codegen.py` et
    `__main__.py`.

??? question "Je veux revenir à `@Description` et supprimer `@Global` des docstrings."

    Le changement est localisé dans `_doc_comment` (`emitters.py`). Vérifiez
    aussi `runtime.lsp` et `_loader_text` (`codegen.py`), qui portent des
    docstrings manuelles, ainsi que `docs/guide/generated-code.md`.

??? question "Je veux changer la convention de nommage `->`, `:` et `_`."

    `names.py` définit `WORD_SEPARATOR`, `TYPE_SEPARATOR` et
    `ACCESS_SEPARATOR`, puis `identifier`, `pascal` et `reserve`.

    La construction des noms publics est dans `_emit_type`,
    `_parent_accessor_prefix` et `_emit_accessor` (`emitters.py`). Le nom racine
    est réservé par `_reserve_root_name` dans `compiler.py`.

??? question "Je veux que les accesseurs soient en CamelCase plutôt qu'en snake_case."

    `names.py` fournit `pascal` et `identifier`. Les noms de fonctions sont
    assemblés dans `_emit_type` et `_emit_accessor` (`emitters.py`), puis
    contrôlés par `reserve`. Les tests de référence sont dans
    `tests/test_naming.py` et `tests/test_generate.py`.

??? question "Je veux que les accesseurs valident les types ou lèvent une erreur au lieu de retourner `'missing`."

    La validation actuelle est volontairement côté Python :
    `_validate_data` dans `codegen.py` utilise `jsonschema` avant écriture.
    Le code AutoLISP est en lecture seule et les helpers sont dans
    `runtime.lsp` (`jsc_get`, `jsc_nth`).

    Ajouter une validation générée demanderait de modifier `compiler.py`,
    `emitters.py` et le contrat décrit dans `AGENTS.md`.

??? question "Je veux changer le comportement des tableaux ou ajouter un accesseur d'élément."

    `to_lisp` (`json_to_lisp.py`) convertit les tableaux en listes. Le type des
    éléments est traité par `_process_items` et `_item_ref_for`
    (`compiler.py`), puis décrit par `_array_label` et `_returns_label`
    (`emitters.py`).

    La lecture sûre est `jsc_nth` dans `runtime.lsp`.

### Schémas et noms

??? question "Je veux supporter `allOf`, `anyOf`, `oneOf` ou `prefixItems`."

    Le point d'entrée est `SchemaCompiler.build` dans `compiler.py`. Les
    méthodes `_process_type`, `_process_fields`, `_type_for_ref` et `_resolve`
    construisent le graphe ; `schema.py` fournit `has_type`,
    `is_object_schema` et `is_array_schema`.

    `model.py` (`TypeDef` et `Field`) devra probablement exposer de nouvelles
    métadonnées. Les limites sont listées dans `docs/guide/advanced-schemas.md`.

??? question "Je veux changer la détection automatique du schéma dans un répertoire."

    `codegen.py` contient `_SCHEMA_NAMES`, `_SCHEMA_HINTS` et `_SCHEMA_TYPES`.
    La décision est prise par `_has_schema_name`, `_looks_like_schema` et
    `discover_project`.

??? question "Je veux ajouter une nouvelle source de types, par exemple des `$defs` ou des `$ref` externes."

    La résolution locale est dans `_iter_defs`, `_register_defs`,
    `_type_for_ref` et `_resolve` (`compiler.py`). `ref_tail` dans `schema.py`
    normalise les références.

    Les `$ref` externes ne sont pas récupérés : il faudrait ajouter un chargeur
    et une politique de résolution avant `SchemaCompiler.build`.

??? question "Je veux rendre les collisions de noms bloquantes ou modifiables."

    `reserve` dans `names.py` refuse une collision et indique les pointeurs JSON.
    Les appels sont dans `_emit_type` (`emitters.py`) et dans
    `_check_collisions`, `_check_project_collisions` et
    `_check_data_variable_collisions` (`codegen.py`).

### Projet, CLI et configuration

??? question "Je veux changer le nom des fichiers de sortie (`data1.json` vers `data1.lsp`, par exemple)."

    `_output_path` dans `codegen.py` construit le chemin de sortie des données.
    `_workspace_accessor_names` choisit le nom plat des accesseurs, avec un
    préfixe de projet en cas de collision. `_common_root` intervient pour les
    chemins de workspace.

??? question "Je veux retrouver toutes les données générées pour un type."

    `generate_project` écrit un `data/index.lsp` par projet. Le nom de la liste
    vient de `data_list_variable_name` (`json_to_lisp.py`), et le contenu est
    produit par `_data_index_text` (`codegen.py`). Utilisez
    `(mapcar 'eval *liste_donnees:person*)` pour parcourir les données.

??? question "Je veux lier chaque fichier JSON source depuis les pages projet."

    `_manifest_text` (`codegen.py`) reçoit les variables et leurs sources ;
    `repository_file_url` (`paths.py`) déduit l'URL GitHub ou GitLab depuis le
    remote `origin` du dépôt. Sans dépôt Git détectable, seul le nom du fichier
    est affiché.

??? question "Je veux remettre les manifestes à côté des fichiers `.lsp`."

    `_manifest_text` et `_workspace_manifest_text` (`codegen.py`) produisent le
    contenu. `_manifest_path` et `_project_manifest_name` décident du nom plat
    des pages projet, et `_ensure_docs_separate` refuse un répertoire de
    documentation mélangé aux sorties AutoLISP. Modifier ce garde-fou est un
    changement de contrat, pas un simple détail de rendu.

??? question "Je veux changer le chargeur généré, par exemple charger uniquement un projet."

    Le chargeur est produit par `_loader_text` dans `codegen.py`. La constante
    `LOADER_NAME` fixe le nom du fichier, et `generate_project` /
    `generate_workspace` décident de son emplacement. Le workspace écrit un
    seul `codegen_load` à la racine des accesseurs.

??? question "Je veux ajouter une option CLI ou une clé dans `codegen.toml`."

    Déclarez l'option dans `codegen_project` (`__main__.py`), puis ajoutez la
    clé à `_KEYS`, `_STRING_KEYS` ou `_BOOL_KEYS` dans `config.py`. La résolution
    CLI > configuration > défaut passe par `_choose_value` ; les options
    obligatoires par `_required_option`.

    Mettez à jour `build_command_line` dans `codegen.py` pour que l'en-tête
    reproduise la commande, puis `tests/test_cli.py` et `tests/test_config.py`.

??? question "Je veux retirer la commande des en-têtes AutoLISP générés."

    Utilisez `--no-command`, ou `include_command = false` dans `codegen.toml`.
    `generate_project` et `generate_workspace` remplacent alors `command_line`
    par `None` pour les émetteurs, tout en conservant la commande complète dans
    les manifestes et `build_command_line` ajoute `--no-command`.

??? question "Je veux changer l'encodage par défaut des sorties."

    `DEFAULT_CODEGEN_ENCODING` dans `codegen.py` s'applique à `codegen`.
    `DEFAULT_ENCODING` dans `json_to_lisp.py` s'applique à `data`. Les options
    `--encoding` sont dans `__main__.py`, et l'écriture effective passe par
    `OutputFile` et `generate_project`.

??? question "Je veux que les chemins affichés dans les en-têtes soient absolus."

    `project_relative` dans `paths.py` est le point unique de conversion. Il est
    utilisé par `__main__.py` et `codegen.py` pour les en-têtes, les manifestes
    et les exemples de chargement. `emitters.py` reçoit déjà des noms relatifs.

??? question "Je veux que le runtime soit dupliqué par projet au lieu d'être partagé."

    `resolve_runtime_path` et les branches de `generate_project` /
    `generate_workspace` dans `codegen.py` décident de l'emplacement.
    `emit_runtime` et `emit_document` (`emitters.py`) produisent le contenu ;
    `build_command_line` doit refléter le choix.

??? question "Je veux ajouter ou retirer un sous-projet d'un workspace."

    `discover_workspace` dans `codegen.py` construit l'objet `Workspace`.
    `generate_workspace` répartit les sorties et
    `_check_project_collisions` vérifie les types, accesseurs et variables entre
    projets.

??? question "Je veux changer la documentation, la navigation ou le bac à sable."

    La navigation et les extensions Markdown sont dans `zensical.toml`. Les
    pages sont dans `docs/` ; le bac à sable utilise `docs/assets/sandbox.js`,
    `docs/assets/json-sandbox.js` et les scripts de `scripts/`. Le post-traitement
    des aperçus est dans `scripts/add_preview_attrs.py`.

??? question "Je veux modifier les tests ou la CI."

    Les tests Python sont dans `tests/`, le lanceur local dans `test.sh`, et les
    workflows dans `.github/workflows/`. Les hooks `prek` et les dépendances sont
    déclarés dans `pyproject.toml` et `.pre-commit-config.yaml`.

## Documentation

Le style suit quelques règles simples :

- une idée par paragraphe, des phrases courtes ;
- un seul endroit canonique pour chaque information ; les autres pages
  renvoient vers lui ;
- des exemples copiables et cohérents avec le code généré ;
- pas de doublon entre le README, le guide et les pages Internals.

```bash
./scripts/build_sandbox_wheel.sh
uv run --group dev zensical build --clean
uv run python scripts/add_preview_attrs.py
python -m http.server 8000 --directory site
```

Pour le rechargement automatique pendant l'édition, `zensical serve` est
disponible, mais il ne passe pas par le post-traitement des aperçus.

Le site est généré dans `site/`. La configuration se trouve dans
`zensical.toml`. La largeur de la grille principale est ajustée dans
`docs/assets/docs.css`.

La page Vue d'ensemble `docs/presentation.md` inclut directement `README.md`
via `pymdownx.snippets` : modifiez le README, pas la page Vue d'ensemble, pour
éviter les divergences.

Les pages [Schéma → AutoLISP](sandbox.md) et
[JSON → AutoLISP](data-sandbox.md) chargent Pyodide et la roue générée par
`scripts/build_sandbox_wheel.sh`. Le workflow de documentation construit cette
roue automatiquement. Le manifeste inclut un hash SHA-256 dans l'URL pour
éviter qu'un navigateur réutilise une ancienne version en cache.

Après `zensical build`, `scripts/add_preview_attrs.py` ajoute les attributs
d'aperçu au survol aux références croisées générées par `mkdocstrings`.

Le bundle VeLisp utilisé par l'interpréteur est versionné dans
`docs/assets/velisp.min.js`. Il provient du fork
<https://github.com/cglacet/velisp>, lui-même fork de
<https://github.com/ten0s/velisp>. Pour le reconstruire :

```bash
./scripts/build_velisp_browser.sh
```

Le script clone <https://github.com/cglacet/velisp> dans `.cache/velisp`,
installe les dépendances du build navigateur, puis copie le bundle et sa
licence. Pour travailler sur un checkout local du fork :

```bash
VELISP_DIR=/chemin/vers/velisp ./scripts/build_velisp_browser.sh
```

Le bundle est distribué sous GPL-3.0-or-later ; `docs/assets/velisp.LICENSE.txt`
contient la licence et le source reste disponible sur le fork.

Le build navigateur redirige la sortie standard (`princ`, `print`, etc.) vers
`globalThis.__velisp_stdout`, que le worker renvoie au panneau « Sortie
standard ». `globalThis.__velisp_stderr` capture la sortie d'erreur.

Les éditeurs du bac à sable utilisent CodeMirror 5 chargé depuis jsDelivr. La
sortie AutoLISP est un éditeur en lecture seule, avec coloration syntaxique et
une hauteur limitée. Si le CDN est indisponible, les textareas restent
utilisables. Le thème est choisi via la roue crantée et mémorisé dans
`localStorage` (`velisp-editor-theme`), la même clé que le bac à sable du fork.
Raccourcis : `Alt+↑/↓` déplace une ligne,
`Ctrl+/` commente et `Ctrl+Shift+K` supprime une ligne. Chaque bloc peut passer
en plein écran via l'API Fullscreen ; le bouton est masqué si le navigateur ne
la supporte pas. Après une régénération, l'exécution précédente est marquée
obsolète et un bouton **Rafraîchir** apparaît jusqu'à la prochaine exécution.

La documentation suit trois niveaux de lecture :

- **Guide** pour démarrer et comprendre le code généré ;
- **Schéma → AutoLISP** et **JSON → AutoLISP** pour expérimenter ;
- **Internals** pour les docstrings et les détails d'implémentation.

Les pages internes utilisent `mkdocstrings` pour rendre automatiquement les
docstrings Python.

## Publication GitHub Pages

Le workflow `.github/workflows/docs.yml` construit le site avec Zensical et le
déploie sur GitHub Pages à chaque push sur `master` ou `main`.

La source Pages du dépôt est réglée sur **GitHub Actions**. Le site est publié
sur :

<https://cglacet.github.io/jsonschema_to_autolisp/>

## Publication PyPI

Le workflow `.github/workflows/release.yml` construit la distribution et la
publie sur PyPI lorsqu'un tag `v*` est poussé. Il utilise le Trusted Publishing
de PyPI : un environnement GitHub `pypi` doit être configuré côté PyPI.

```bash
git tag v0.1.1
git push origin v0.1.1
```

Installation publique :

```bash
uv tool install jsonschema-to-autolisp
```

## Limites connues

- pas de prédicats de validation générés ;
- `allOf` / `anyOf` / `oneOf` non pris en charge ;
- `prefixItems` et les scopes `$id` imbriqués ne sont pas pris en charge ;
- les `$ref` externes ne sont pas récupérés ;
- les objets et tableaux vides valent tous deux `nil` en AutoLISP ;
- l'interpréteur navigateur ne fournit ni DCL, ni système de fichiers réel,
  ni commandes shell ; il exécute uniquement le cœur AutoLISP et les helpers du
  runtime.
