# TODO — qualité et maturité

Plan issu de la revue du dépôt. Les changements de la phase 0 ne doivent pas
modifier l’API utilisateur : mêmes options CLI, mêmes clés `codegen.toml`, mêmes
fichiers générés et même sortie.

## Phase 0 — qualité interne

- [x] Centraliser la logique de nommage des accesseurs entre `_emit_type` et
  `accessor_groups`.
- [x] Ajouter un test qui vérifie que les groupes d’accesseurs couvrent
  exactement les `defun` générés.
- [x] Ajouter `py.typed` au paquet.
- [x] Introduire un dataclass interne `CodegenOptions` pour arrêter de faire
  transiter 15 paramètres entre `__main__.py`, `codegen.py` et les helpers.
- [x] Éviter la double compilation/validation : `_prepare_project` compile et
  valide une seule fois, puis `_plan_project` et `_write_project` réutilisent
  les artefacts.
- [x] Extraire de `codegen.py` les modules internes indépendants :
  - `discovery.py` : projets, workspaces et détection des schémas ;
  - `loader.py` : génération du chargeur ;
  - `manifest.py` : pages Markdown ;
  - `errors.py` : erreur partagée.
- [ ] Poursuivre le découpage si nécessaire : `project.py` pour la préparation et
  l’écriture, `workspace.py` pour l’orchestration, `git.py` pour les helpers Git.
- [ ] Centraliser les constantes et valeurs par défaut dispersées entre
  `config.py`, `__main__.py`, `codegen.py`, `json_to_lisp.py` et `names.py`.
- [ ] Ajouter des tests de caractérisation :
  - snapshot de l’arbre de sortie d’un projet ;
  - snapshot d’un workspace ;
  - snapshot du chargeur ;
  - snapshot de `data/index.lsp` ;
  - snapshot des manifestes ;
  - chemins Windows et backslashes.

## Phase 1 — sûreté et expérience utilisateur

- [ ] Ajouter `codegen --check` : échouer si les sorties ne sont pas à jour.
- [ ] Ajouter `--dry-run`.
- [ ] Ajouter un résumé machine `--json`.
- [ ] Ajouter `jsc2lsp init` pour créer un `codegen.toml`.
- [ ] Ajouter `--print-config`.
- [ ] Avertir ou échouer sur les mots-clés JSON Schema non interprétés
  (`allOf`, `anyOf`, `oneOf`, `prefixItems`, `$ref` externes).
- [ ] Documenter le comportement des données sans ID dans le dictionnaire.
- [ ] Étudier un chargeur basé sur un manifeste de fichiers, ou une option de
  chargement explicite.

## Phase 2 — documentation et maturité

- [ ] Tutoriel « de zéro à AutoCAD ».
- [ ] FAQ utilisateur séparée de la FAQ contributeur.
- [ ] Page « Dépannage ».
- [ ] Diagrammes Mermaid pour l’architecture et les arborescences.
- [ ] Mettre les limites de schéma en évidence dès le démarrage.
- [ ] Tableau de référence des clés `codegen.toml`.
- [ ] `CHANGELOG.md`.
- [ ] `SECURITY.md`.
- [ ] Templates d’issues et de pull requests.
- [ ] Checklist de release et statut PyPI clarifié.
- [ ] Tests de propriétés sur JSON → AutoLISP.
- [ ] Test d’intégration AutoCAD réel, ou limitation documentée clairement.

## Helpers optionnels — extensions

Les quatre helpers principaux sont `opt_is_none`, `opt_is_some`, `opt_or` et
`opt_expect`. Les extensions suivantes restent à étudier.

- [ ] `opt_map` : appliquer une fonction à une valeur présente, propager la
  sentinelle sinon. Équivalent de `Option.map` / `fmap`.
- [ ] `opt_or_else` : défaut paresseux calculé par une fonction. Équivalent de
  `unwrap_or_else` / `defaultWith`.
- [ ] `opt_to_list` : retourner `(list valeur)` ou `nil`. Équivalent de
  `maybeToList` / `Option.toList`.
