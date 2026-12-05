---
icon: lucide/circle-help
---

# FAQ

Les entrées ci-dessous sont des demandes de changement, pas des questions
d'utilisation. Chaque réponse indique le ou les fichiers à modifier, puis les
fonctions à cibler lorsque le point d'entrée est précis.

## Données et sorties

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

    Les options `--data-prefix`, `--data-list-prefix`, `--data-dict-prefix` et
    `--data-id-field` sont déclarées dans `__main__.py` et transmises par
    `codegen.py`.

??? question "Je veux que les doublons de clés JSON conservent la dernière valeur au lieu de la première."

    `parse_json_data` et `_first_pair_wins` dans `json_to_lisp.py` décident de
    la clé conservée avant la conversion. Le runtime ne voit que le résultat ;
    il n'a pas à changer.

??? question "Je veux que tous les objets utilisent des clés chaînes, même lorsque des symboles suffiraient."

    `json_to_lisp.py` décide du format avec `_is_symbol_key`,
    `_object_uses_symbols` et `_key_to_lisp`. La lecture correspondante est
    répartie entre `jsc_key_equal` et `jsc_get` dans `runtime.lsp`.

## Accesseurs et docstrings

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

## Schémas et noms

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

## Projet, CLI et configuration

??? question "Je veux changer le nom des fichiers de sortie (`data1.json` vers `data1.lsp`, par exemple)."

    `_output_path` dans `codegen.py` construit le chemin de sortie des données.
    `_workspace_accessor_names` choisit le nom plat des accesseurs, avec un
    préfixe de projet en cas de collision. `_common_root` intervient pour les
    chemins de workspace.

??? question "Je veux retrouver toutes les données générées pour un type."

    `generate_project` écrit un `data/index.lsp` par projet. Les noms viennent
    de `data_list_variable_name` et `data_dict_variable_name`
    (`json_to_lisp.py`), et le contenu est produit par `_data_index_text`
    (`codegen.py`). Le dictionnaire n'est généré que si le schéma contient le
    champ `id` configuré. Utilisez `(mapcar 'eval *liste_donnees:person*)` pour
    parcourir les données et `(assoc id *dico_donnees:person*)` pour en cibler
    une.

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
