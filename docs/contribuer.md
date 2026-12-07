---
icon: lucide/wrench
---

# Contribuer

Petit guide pour modifier, tester et publier le projet.

!!! tip "Vous cherchez une demande de changement précise ?"

    La [FAQ](faq.md) regroupe les demandes fréquentes avec les fichiers et
    fonctions à modifier.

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
  discovery.py  # découverte des projets et workspaces
  loader.py     # génération du chargeur AutoLISP
  manifest.py   # génération des pages Markdown
  errors.py     # erreur partagée
  codegen.py    # orchestration : validation, plans, écriture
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

Les demandes de changement fréquentes, avec les fichiers et fonctions à
modifier, sont regroupées dans la [FAQ](faq.md).

## Documentation

Le style suit quelques règles simples :

- une idée par paragraphe, des phrases courtes ;
- un seul endroit canonique pour chaque information ; les autres pages
  renvoient vers lui ;
- des exemples copiables et cohérents avec le code généré ;
- pas de doublon entre le README, le guide et les pages développeur.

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

Les pages [Schéma → AutoLISP](sandbox/schema.md) et
[JSON → AutoLISP](sandbox/json.md) chargent Pyodide et la roue générée par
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

La navigation du haut sépare deux publics :

- **Documentation** pour installer, apprendre et expérimenter ;
- **Développeurs** pour l’architecture, l’API Python, la référence complète,
  la contribution et la FAQ.

Les pages API injectent manuellement les docstrings des fonctions clés. La page
`dev/reference.md` est la référence exhaustive générée par `mkdocstrings`.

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
- les `$ref` distants ne sont pas récupérés ; les fichiers locaux sont
  supportés ;
- les objets et tableaux vides valent tous deux `nil` en AutoLISP ;
- l'interpréteur navigateur ne fournit ni DCL, ni système de fichiers réel,
  ni commandes shell ; il exécute uniquement le cœur AutoLISP et les helpers du
  runtime.
