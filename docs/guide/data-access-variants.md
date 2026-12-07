---
icon: lucide/route
---

# Variantes d’accès aux données

Deux modèles reviennent souvent pour représenter une collection de personnes.
Ils produisent le même résultat métier, mais pas le même code client.

## Approche 1 — carte JSON avec `additionalProperties`

### Schéma

```json
{
  "title": "Annuaire",
  "type": "object",
  "properties": {
    "persons": {
      "type": "object",
      "additionalProperties": {"$ref": "#/$defs/Person"}
    }
  },
  "$defs": {
    "Person": {
      "title": "Person",
      "type": "object",
      "properties": {"nom": {"type": "string"}}
    }
  }
}
```

### Données

```json
{
  "persons": {
    "person_A": {"nom": "Alice"},
    "person_B": {"nom": "Bob"}
  }
}
```

### Code généré

`Person` produit son groupe d’accesseurs, et `persons` reste une carte :

```lisp
(annuaire->persons annuaire)
(annuaire:persons->get "person_A" carte)
(person->nom personne)
```

La carte `persons` est un type synthétique `annuaire:persons`. Son accesseur
dynamique est `annuaire:persons->get`, avec l’alias `annuaire->persons->get`
depuis le document racine. Aucun accesseur statique `person->person_A` n’est
généré : les clés de la carte ne sont pas connues à la compilation.

### Code client

```lisp
(person->nom
  (annuaire->persons->get "person_A" *donnee:annuaire*)
)
```

L’accesseur dynamique de `Person`, `person->get`, est générique et peut aussi
lire la carte par coïncidence :

```lisp
(person->nom
  (person->get "person_A" (annuaire->persons *donnee:annuaire*))
)
```

Préférez l’accesseur typé de la carte (`annuaire->persons->get`) : il documente
mieux l’intention. Pour les clés additionnelles, la clé est la clé JSON
d’origine, pas une forme normalisée.

### Quand la choisir

- la collection fait partie d’un document plus large ;
- les clés sont dynamiques et le nombre de personnes est modéré ;
- on ne veut pas dupliquer un champ `id` dans chaque valeur ;
- on accepte un seul fichier JSON et un accès par clé dynamique.

### Limites

- pas d’accesseur statique ni d’autocomplétion par clé (`person_A`) ;
- toute la carte est chargée avec le document ;
- le code client dépend de la forme `persons`.

## Approche 2 — fichiers de données et dictionnaire

### Schéma

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "id": {"type": "string"},
    "nom": {"type": "string"}
  }
}
```

### Données

`person_A.json` :

```json
{"id": "person_A", "nom": "Alice"}
```

`person_B.json` :

```json
{"id": "person_B", "nom": "Bob"}
```

### Code généré

`codegen` produit un `data/index.lsp` avec la liste, le dictionnaire et la
fonction de lecture par ID :

```lisp
(setq *liste_donnees:person* '(*donnee:person_a* *donnee:person_b*))
(setq *dico_donnees:person*
  '(("person_A" . *donnee:person_a*)
    ("person_B" . *donnee:person_b*))
)

(defun *donnee:person* (id)
  ...
)
```

Le dictionnaire et la fonction `*donnee:person*` ne sont générés que si le
schéma racine contient le champ d’identifiant configuré (`id` par défaut).

### Code client

```lisp
(person->nom (*donnee:person* "person_A"))
```

Avec `--no-global-data` :

```lisp
(person->nom (donnee:person "person_A"))
```

### Quand la choisir

- chaque personne est une entité indépendante ;
- les fichiers sont ajoutés ou retirés séparément ;
- on veut une liste et un dictionnaire prêts à parcourir ;
- les identifiants doivent être uniques et validés.

### Limites

- chaque objet doit contenir un `id` (ou le champ choisi) ;
- les identifiants dupliqués bloquent la génération ;
- le chargeur charge tous les fichiers de données ;
- les noms de variables dépendent des noms de fichiers, mais la fonction de
  lecture dépend du type (`*donnee:person*`).

## Comparaison

| Critère | Carte JSON | Fichiers + dictionnaire |
|---|---|---|
| Nombre de fichiers | un document | un fichier par personne |
| Identifiant dans la valeur | non | oui |
| Accès par clé | `annuaire->persons->get` | `*donnee:person*` |
| Liste par type | non | oui |
| Dictionnaire par type | non | oui |
| Doublons d’identifiant | clés JSON uniques | erreur de génération |
| Ajout d’une personne | modifier le document | ajouter un fichier |
| Autocomplétion par clé | non | non, les IDs restent dynamiques |
| Chargement | le document entier | tous les fichiers |

## Variantes par options CLI

Les options changent les noms visibles dans le code client.

| Option | Effet | Exemple |
|---|---|---|
| `--data-prefix app:` | préfixe des variables et du getter | `(*app:person* "person_A")` |
| `--no-global-data` | retire les étoiles | `(donnee:person "person_A")` |
| `--data-list-prefix liste:` | nom de la liste par type | `*liste:person*` |
| `--data-dict-prefix dico:` | nom du dictionnaire | `*dico:person*` |
| `--data-id-field uuid` | champ d’identifiant | clés du dictionnaire = `uuid` |
| `--dynamic-accessor-name champ` | renomme l’accesseur de carte | `(person->champ "person_A" carte)` |
| `--prefix schme_` | préfixe les accesseurs | `schme_person->nom`, `schme_annuaire->persons` |
| `--missing-as-nil` / `--null-as-nil` | convertit les sentinelles | `(person->get ...)` retourne `nil` |
| `--runtime-prefix rt_` | préfixe les helpers runtime | noms internes `rt_get`, etc. |

## Autres variantes de schéma

### Carte à la racine

Si le document est directement la carte :

```json
{
  "title": "Persons",
  "type": "object",
  "additionalProperties": {"$ref": "#/$defs/Person"}
}
```

le client devient :

```lisp
(person->nom (persons->get "person_A" *donnee:persons*))
```

### `$ref` vers un fichier local

Le sous-schéma `Person` peut vivre dans un fichier local :

```json
"additionalProperties": {"$ref": "common.schema.json#/$defs/Person"}
```

Le type est chargé et nommé d’après son `title` s’il en a un. Voir
[Schémas avancés](advanced-schemas.md#references-vers-un-fichier-local).

### Sans dictionnaire

Si le schéma n’a pas de champ d’identifiant, l’approche 2 ne produit pas de
getter. Utilisez la liste `*liste_donnees:person*` avec `mapcar`, ou ajoutez un
champ `id`.

### Sans runtime séparé

Si `--runtime-output` est absent, les accesseurs ne sont pas autonomes. Le
runtime doit déjà être chargé dans l’environnement AutoLISP.

## Pour aller plus loin

- [Approches client](client-approaches.md) : billets sur le chargement, les
  accesseurs dynamiques, les sentinelles et les helpers client.
