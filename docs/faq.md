---
icon: lucide/circle-help
---

# FAQ

Les entrées ci-dessous sont des demandes de changement, pas des questions
d’utilisation. Chaque réponse indique le ou les fichiers à modifier, puis les
fonctions à cibler lorsque le point d’entrée est précis. Les liens renvoient vers
la page API ou la référence complète.

## Données et sorties

??? question "Je veux que les fichiers de données ne contiennent plus de `setq` ni de variable, seulement la donnée brute."

    La composition du fichier est dans
    [`json_to_lisp.py`](dev/reference.md#jsonschema_to_autolisp.json_to_lisp) :
    [`convert_json_data`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.convert_json_data)
    construit l’en-tête, la docstring, le `defun` factice et le `setq`.
    [`to_lisp`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.to_lisp)
    produit la valeur AutoLISP elle-même.

    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen) réutilise
    cette fonction dans
    [`generate_project`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_project).
    [`__main__.py`](dev/reference.md#jsonschema_to_autolisp.__main__) la pilote
    depuis
    [`convert_data`](dev/api/config.md#jsonschema_to_autolisp.__main__.convert_data).

    Modifiez la construction de `body` dans `convert_json_data`, puis adaptez
    `tests/test_json_to_lisp.py` et les manifestes générés.

??? question "Je veux que les variables de données ne soient plus globales : pas d’étoiles, pas de `@Global`."

    [`json_to_lisp.py`](dev/reference.md#jsonschema_to_autolisp.json_to_lisp)
    centralise ce choix dans
    [`data_variable_name`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.data_variable_name)
    et le paramètre `global_data` de
    [`convert_json_data`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.convert_json_data).

    Côté CLI, [`__main__.py`](dev/reference.md#jsonschema_to_autolisp.__main__)
    expose `--global-data` et `--no-global-data` pour `codegen`, et
    `--no-global-data` pour `data`.
    [`generate_project`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_project)
    et
    [`generate_workspace`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_workspace)
    transmettent le choix.

??? question "Je veux changer le préfixe par défaut des variables de données, `donnee:`."

    La constante `DEFAULT_DATA_PREFIX` est dans
    [`names.py`](dev/reference.md#jsonschema_to_autolisp.names). Elle est
    importée par
    [`json_to_lisp.py`](dev/reference.md#jsonschema_to_autolisp.json_to_lisp),
    utilisée par
    [`data_variable_name`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.data_variable_name)
    et `convert_json_data`, puis validée par
    [`validate_data_prefix`](dev/api/compiler.md#jsonschema_to_autolisp.names.validate_data_prefix).

    Les options `--data-prefix`, `--data-list-prefix`, `--data-dict-prefix` et
    `--data-id-field` sont déclarées dans `__main__.py` et transmises par
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen).

??? question "Je veux que les doublons de clés JSON conservent la dernière valeur au lieu de la première."

    [`parse_json_data`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.parse_json_data)
    et `_first_pair_wins` dans
    [`json_to_lisp.py`](dev/reference.md#jsonschema_to_autolisp.json_to_lisp)
    décident de la clé conservée avant la conversion. Le runtime ne voit que le
    résultat ; il n’a pas à changer.

??? question "Je veux que tous les objets utilisent des clés chaînes, même lorsque des symboles suffiraient."

    [`json_to_lisp.py`](dev/reference.md#jsonschema_to_autolisp.json_to_lisp)
    décide du format avec `_is_symbol_key`, `_object_uses_symbols` et
    `_key_to_lisp`. La lecture correspondante est répartie entre
    `jsc_key_equal` et `jsc_get` dans
    [`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp).

## Accesseurs et docstrings

??? question "Je veux renommer l’accesseur dynamique `person->get`."

    Utilisez `--dynamic-accessor-name champ`, ou la clé
    `dynamic_accessor_name` dans `codegen.toml`. Les noms sont construits par
    `_dynamic_accessor_specs` et émis par `_emit_dynamic_accessor` dans
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters). Une
    propriété nommée comme l’accesseur dynamique déclenche une erreur explicite.
    Voir
    [Accesseur dynamique](guide/generated-code.md#accesseur-dynamique).

??? question "Je veux changer le format des docstrings générées (`@Global`, `@Param`, `@Returns`)."

    Le modèle est dans
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) :
    [`_doc_comment`](dev/api/emitters.md#jsonschema_to_autolisp.emitters._doc_comment)
    assemble le bloc et
    [`_emit_accessor`](dev/api/emitters.md#jsonschema_to_autolisp.emitters._emit_accessor)
    fournit les textes. `_returns_label` construit la partie `@Returns`.

    Les docstrings écrites à la main sont dans
    [`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp)
    et dans
    [`loader_text`](dev/api/project.md#jsonschema_to_autolisp.loader.loader_text) :
    elles doivent suivre le même format.

??? question "Je veux renommer l’argument `donnee_person` ou changer la façon dont il est construit."

    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) contient
    `_argument_prefix`, `_argument_name` et `_example_variable`.
    [`_emit_accessor`](dev/api/emitters.md#jsonschema_to_autolisp.emitters._emit_accessor)
    les appelle, et `_emit_type` transmet `data_prefix` et `global_data`.

    Les options qui alimentent ces valeurs passent par
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen) et
    [`__main__.py`](dev/reference.md#jsonschema_to_autolisp.__main__).

??? question "Je veux revenir à `@Description` et supprimer `@Global` des docstrings."

    Le changement est localisé dans
    [`_doc_comment`](dev/api/emitters.md#jsonschema_to_autolisp.emitters._doc_comment)
    ([`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters)).
    Vérifiez aussi `runtime.lsp` et
    [`loader_text`](dev/api/project.md#jsonschema_to_autolisp.loader.loader_text),
    qui portent des docstrings manuelles, ainsi que
    [`docs/guide/generated-code.md`](guide/generated-code.md).

??? question "Je veux changer la convention de nommage `->`, `:` et `_`."

    [`names.py`](dev/reference.md#jsonschema_to_autolisp.names) définit
    `WORD_SEPARATOR`, `TYPE_SEPARATOR` et `ACCESS_SEPARATOR`, puis
    [`identifier`](dev/api/compiler.md#jsonschema_to_autolisp.names.identifier),
    [`pascal`](dev/api/compiler.md#jsonschema_to_autolisp.names.pascal) et
    [`reserve`](dev/api/compiler.md#jsonschema_to_autolisp.names.reserve).

    La construction des noms publics est dans `_emit_type`,
    `_parent_accessor_prefix` et `_emit_accessor` dans
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters). Le nom
    racine est réservé par `_reserve_root_name` dans
    [`compiler.py`](dev/reference.md#jsonschema_to_autolisp.compiler).

??? question "Je veux que les accesseurs soient en CamelCase plutôt qu’en snake_case."

    [`names.py`](dev/reference.md#jsonschema_to_autolisp.names) fournit
    [`pascal`](dev/api/compiler.md#jsonschema_to_autolisp.names.pascal) et
    [`identifier`](dev/api/compiler.md#jsonschema_to_autolisp.names.identifier).
    Les noms de fonctions sont assemblés dans `_emit_type` et `_emit_accessor`
    dans [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters), puis
    contrôlés par
    [`reserve`](dev/api/compiler.md#jsonschema_to_autolisp.names.reserve). Les
    tests de référence sont `tests/test_naming.py` et `tests/test_generate.py`.

??? question "Je veux que les accesseurs valident les types ou lèvent une erreur au lieu de retourner `'missing`."

    La validation actuelle est volontairement côté Python : `_validate_data`
    dans [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen) utilise
    `jsonschema` avant écriture. Le code AutoLISP est en lecture seule et les
    helpers sont dans
    [`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp)
    (`jsc_get`, `jsc_nth`).

    Ajouter une validation générée demanderait de modifier
    [`compiler.py`](dev/reference.md#jsonschema_to_autolisp.compiler),
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) et le
    contrat décrit dans `AGENTS.md`.

??? question "Je veux remplacer `'missing` par une valeur par défaut sans écrire de `if`."

    Utilisez `opt_or`, défini dans
    [`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp) :

    ```lisp
    (opt_or (person->name person) "inconnu")
    ```

    Il retourne le second argument quand la valeur est `'missing` ou `'null`.
    `opt_is_none` et `opt_is_some` testent ces deux sentinelles. Les noms se
    configurent avec `--opt-or`, `--opt-is-none`, `--opt-is-some` et
    `--opt-expect`, ou leurs clés `codegen.toml` ; voir
    [Valeurs optionnelles](guide/optional-values.md).

??? question "Je veux que les accesseurs retournent `nil` au lieu de `'missing` ou `'null`."

    Utilisez `--missing-as-nil` et/ou `--null-as-nil`, ou les clés
    `missing_as_nil` et `null_as_nil` dans `codegen.toml`. Le remplacement est
    appliqué par `_emit_accessor` dans
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) via les
    helpers `jsc_nil_missing` et `jsc_nil_null` de
    [`runtime.lsp`](https://github.com/cglacet/jsonschema_to_autolisp/blob/master/jsonschema_to_autolisp/runtime.lsp).

    Attention : `nil` représente aussi les listes vides. Voir
    [Valeurs optionnelles](guide/optional-values.md#remplacer-les-sentinelles-par-nil).

??? question "Je veux changer le comportement des tableaux ou ajouter un accesseur d’élément."

    [`to_lisp`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.to_lisp)
    convertit les tableaux en listes. Le type des éléments est traité par
    `_process_items` et `_item_ref_for` dans
    [`compiler.py`](dev/reference.md#jsonschema_to_autolisp.compiler), puis
    décrit par `_array_label` et `_returns_label` dans
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters).

    La lecture sûre est `jsc_nth` dans `runtime.lsp`.

## Schémas et noms

??? question "Je veux supporter `allOf`, `anyOf`, `oneOf` ou `prefixItems`."

    Le point d’entrée est
    [`SchemaCompiler.build`](dev/api/compiler.md#jsonschema_to_autolisp.compiler.SchemaCompiler.build)
    dans [`compiler.py`](dev/reference.md#jsonschema_to_autolisp.compiler). Les
    méthodes `_process_type`, `_process_fields`, `_type_for_ref` et `_resolve`
    construisent le graphe ;
    [`schema.py`](dev/reference.md#jsonschema_to_autolisp.schema) fournit
    `has_type`, `is_object_schema` et `is_array_schema`.

    [`model.py`](dev/reference.md#jsonschema_to_autolisp.model) (`TypeDef` et
    `Field`) devra probablement exposer de nouvelles métadonnées. Les limites
    sont listées dans [`docs/guide/advanced-schemas.md`](guide/advanced-schemas.md).

??? question "Je veux changer la détection automatique du schéma dans un répertoire."

    [`discovery.py`](dev/reference.md#jsonschema_to_autolisp.discovery) contient
    `_SCHEMA_NAMES`, `_SCHEMA_HINTS` et `_SCHEMA_TYPES`. La décision est prise
    par `_has_schema_name`, `_looks_like_schema` et
    [`discover_project`](dev/api/project.md#jsonschema_to_autolisp.discovery.discover_project).

??? question "Je veux ajouter une nouvelle source de types, par exemple des `$defs` ou des `$ref` externes."

    La résolution locale est dans `_iter_defs`, `_register_defs`,
    `_type_for_ref` et `_resolve` dans
    [`compiler.py`](dev/reference.md#jsonschema_to_autolisp.compiler).
    [`ref_tail`](dev/api/compiler.md#jsonschema_to_autolisp.schema.ref_tail)
    dans [`schema.py`](dev/reference.md#jsonschema_to_autolisp.schema) normalise
    les références.

    Les `$ref` vers un fichier JSON Schema local sont supportés par
    `_retrieve_local` : le fichier est chargé, validé et ajouté au registre
    `referencing`. Les `$ref` distants (`http`, `https`, etc.) ne sont pas
    récupérés.

    Un `$ref` direct dans `additionalProperties` est résolu par
    `_process_additional` ; le type cible et ses accesseurs sont générés, mais
    aucun accesseur statique n’est créé pour les clés additionnelles. Les
    schémas locaux référencés sont aussi exclus des fichiers de données par
    `discovery.py`.

??? question "Je veux rendre les collisions de noms bloquantes ou modifiables."

    [`reserve`](dev/api/compiler.md#jsonschema_to_autolisp.names.reserve) dans
    [`names.py`](dev/reference.md#jsonschema_to_autolisp.names) refuse une
    collision et indique les pointeurs JSON. Les appels sont dans `_emit_type`
    de [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) et dans
    `_check_collisions`, `_check_project_collisions` et
    `_check_data_variable_collisions` de
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen).

## Projet, CLI et configuration

??? question "Je veux changer le nom des fichiers de sortie (`data1.json` vers `data1.lsp`, par exemple)."

    `_output_path` dans [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen)
    construit le chemin de sortie des données. `_workspace_accessor_names`
    choisit le nom plat des accesseurs, avec un préfixe de projet en cas de
    collision. `_common_root` intervient pour les chemins de workspace.

??? question "Je veux l’autocomplétion des fonctions générées dans VS Code."

    `codegen` écrit `.vscode/codegen_fonctions_autolisp.txt` par défaut. Le
    fichier contient un nom de fonction par ligne. `_function_names` collecte
    les accesseurs, les getters de données, les helpers runtime et
    `codegen_load` ; `_write_functions_file` écrit la liste triée dans
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen).

    Utilisez `--functions-output` pour changer le chemin, ou
    `--no-functions-output` pour désactiver. La configuration VS Code est
    décrite dans [Découverte des fonctions](guide/function-discovery.md).

??? question "Je veux retrouver toutes les données générées pour un type."

    [`generate_project`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_project)
    écrit un `data/index.lsp` par projet. Les noms viennent de
    [`data_list_variable_name`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.data_list_variable_name)
    et
    [`data_dict_variable_name`](dev/api/json.md#jsonschema_to_autolisp.json_to_lisp.data_dict_variable_name),
    et le contenu est produit par `_data_index_text` dans
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen). Le
    dictionnaire n’est généré que si le schéma contient le champ `id`
    configuré. Utilisez `(mapcar 'eval *liste_donnees:person*)` pour parcourir
    les données, `(assoc id *dico_donnees:person*)` pour retrouver la variable,
    ou directement `(*donnee:person* id)` pour obtenir la donnée. Le nom de la
    fonction suit `--data-prefix` et le type racine ; voir
    [Listes et dictionnaires de données](guide/generated-code.md#listes-et-dictionnaires-de-donnees).

??? question "Je veux lier chaque fichier JSON source depuis les pages projet."

    [`manifest_text`](dev/api/project.md#jsonschema_to_autolisp.manifest.manifest_text)
    reçoit les variables et leurs sources ;
    [`repository_file_url`](dev/api/json.md#jsonschema_to_autolisp.paths.repository_file_url)
    dans [`paths.py`](dev/reference.md#jsonschema_to_autolisp.paths) déduit
    l’URL GitHub ou GitLab depuis le remote `origin` du dépôt. Sans dépôt Git
    détectable, seul le nom du fichier est affiché.

??? question "Je veux remettre les manifestes à côté des fichiers `.lsp`."

    [`manifest_text`](dev/api/project.md#jsonschema_to_autolisp.manifest.manifest_text)
    et
    [`workspace_manifest_text`](dev/api/project.md#jsonschema_to_autolisp.manifest.workspace_manifest_text)
    produisent le contenu.
    [`manifest_path`](dev/api/project.md#jsonschema_to_autolisp.manifest.manifest_path)
    et
    [`project_manifest_name`](dev/api/project.md#jsonschema_to_autolisp.manifest.project_manifest_name)
    décident du nom plat des pages projet, et `_ensure_docs_separate` refuse un
    répertoire de documentation mélangé aux sorties AutoLISP. Modifier ce
    garde-fou est un changement de contrat, pas un simple détail de rendu.

??? question "Je veux changer le chargeur généré, par exemple charger uniquement un projet."

    Le chargeur est produit par
    [`loader_text`](dev/api/project.md#jsonschema_to_autolisp.loader.loader_text)
    dans [`loader.py`](dev/reference.md#jsonschema_to_autolisp.loader). La
    constante `LOADER_NAME` fixe le nom du fichier, et
    [`generate_project`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_project)
    / `generate_workspace` décident de son emplacement. Le workspace écrit un
    seul `codegen_load` à la racine des accesseurs.

??? question "Je veux ajouter une option CLI ou une clé dans `codegen.toml`."

    Déclarez l’option dans
    [`codegen_project`](dev/api/config.md#jsonschema_to_autolisp.__main__.codegen_project)
    dans [`__main__.py`](dev/reference.md#jsonschema_to_autolisp.__main__), puis
    ajoutez la clé à `_KEYS`, `_STRING_KEYS` ou `_BOOL_KEYS` dans
    [`config.py`](dev/reference.md#jsonschema_to_autolisp.config). La résolution
    CLI > configuration > défaut passe par `_choose_value` ; les options
    obligatoires par `_required_option`.

    Mettez à jour
    [`build_command_line`](dev/api/config.md#jsonschema_to_autolisp.codegen.build_command_line)
    dans [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen), puis
    `tests/test_cli.py` et `tests/test_config.py`.

??? question "Je veux retirer la commande des en-têtes AutoLISP générés."

    Utilisez `--no-command`, ou `include_command = false` dans `codegen.toml`.
    [`generate_project`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_project)
    et `generate_workspace` remplacent alors `command_line` par `None` pour les
    émetteurs, tout en conservant la commande complète dans les manifestes et
    `build_command_line` ajoute `--no-command`.

??? question "Je veux changer l’encodage par défaut des sorties."

    `DEFAULT_CODEGEN_ENCODING` dans
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen) s’applique à
    `codegen`. `DEFAULT_ENCODING` dans
    [`json_to_lisp.py`](dev/reference.md#jsonschema_to_autolisp.json_to_lisp)
    s’applique à `data`. Les options `--encoding` sont dans
    [`__main__.py`](dev/reference.md#jsonschema_to_autolisp.__main__), et
    l’écriture effective passe par `OutputFile` et `generate_project`.

??? question "Je veux que les chemins affichés dans les en-têtes soient absolus."

    [`project_relative`](dev/api/json.md#jsonschema_to_autolisp.paths.project_relative)
    dans [`paths.py`](dev/reference.md#jsonschema_to_autolisp.paths) est le point
    unique de conversion. Il est utilisé par
    [`__main__.py`](dev/reference.md#jsonschema_to_autolisp.__main__) et
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen) pour les
    en-têtes, les manifestes et les exemples de chargement.
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) reçoit déjà
    des noms relatifs.

??? question "Je veux que le runtime soit dupliqué par projet au lieu d’être partagé."

    `resolve_runtime_path` et les branches de
    [`generate_project`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_project)
    / `generate_workspace` dans
    [`codegen.py`](dev/reference.md#jsonschema_to_autolisp.codegen) décident de
    l’emplacement.
    [`emit_runtime`](dev/api/emitters.md#jsonschema_to_autolisp.emitters.emit_runtime)
    et `emit_document` dans
    [`emitters.py`](dev/reference.md#jsonschema_to_autolisp.emitters) produisent
    le contenu ; `build_command_line` doit refléter le choix.

??? question "Je veux ajouter ou retirer un sous-projet d’un workspace."

    [`discover_workspace`](dev/api/project.md#jsonschema_to_autolisp.discovery.discover_workspace)
    dans [`discovery.py`](dev/reference.md#jsonschema_to_autolisp.discovery)
    construit l’objet `Workspace`.
    [`generate_workspace`](dev/api/project.md#jsonschema_to_autolisp.codegen.generate_workspace)
    répartit les sorties et `_check_project_collisions` vérifie les types,
    accesseurs et variables entre projets.

??? question "Je veux changer la documentation, la navigation ou le bac à sable."

    La navigation et les extensions Markdown sont dans `zensical.toml`. Les
    pages sont dans `docs/` ; le bac à sable utilise `docs/assets/sandbox.js`,
    `docs/assets/json-sandbox.js` et les scripts de `scripts/`. Le
    post-traitement des aperçus est dans `scripts/add_preview_attrs.py`.

??? question "Je veux modifier les tests ou la CI."

    Les tests Python sont dans `tests/`, le lanceur local dans `test.sh`, et les
    workflows dans `.github/workflows/`. Les hooks `prek` et les dépendances sont
    déclarés dans `pyproject.toml` et `.pre-commit-config.yaml`.
