---
icon: lucide/braces
---

# Schémas avancés

Le générateur reste volontairement petit, mais il couvre les schémas
réutilisables, les objets imbriqués et les références récursives.

## Réutiliser un type avec `$defs`

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "home": {"$ref": "#/$defs/Address"},
    "office": {"$ref": "#/$defs/Address"}
  },
  "$defs": {
    "Address": {
      "type": "object",
      "properties": {
        "city": {"type": "string"}
      }
    }
  }
}
```

`Address` produit son propre groupe d’accesseurs :

```lisp
(address->city (person->home person))
(address->city (person->office person))
```

Si une entrée de `$defs` définit un `title`, ce titre est utilisé pour le nom du
type ; sinon, la clé de `$defs` sert de nom.

Le type est partagé : il n’existe pas d’alias `person->home->city` propre à
chaque propriété.

## Objets inline

Un objet sans `$ref` reçoit un nom synthétique :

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

L’objet devient `person:address`. Le générateur expose deux points de vue :

```lisp
(person->address person)                 ; l'objet adresse
(person:address->city address)           ; ville depuis une adresse
(person->address->city person)           ; ville depuis une personne
```

`person:address->city` part d’une adresse. `person->address->city` part d’une
personne et traverse l’adresse. Le détail est dans
[Les noms](generated-code.md#les-noms).

## Références vers un fichier local

Un `$ref` peut pointer vers un autre fichier JSON Schema local :

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "tag": {"$ref": "common.schema.json#/$defs/Tag"}
  }
}
```

Le chemin est relatif au fichier qui contient la référence. Le schéma cible est
chargé, validé, puis ses accesseurs sont générés :

```lisp
(tag->label (person->tag person))
```

Si le schéma cible définit un `title`, ce titre détermine le nom du type, comme
pour le type racine. Un fichier `person_schema.json` avec
`"title": "Person"` produit donc `person->nom`, pas
`person_schema_json->nom`.

Les erreurs sont remontées à la compilation : fichier absent, JSON invalide,
schéma invalide, pointeur introuvable ou URL distante non supportée.

## `additionalProperties` avec `$ref`

Un `$ref` direct dans `additionalProperties` est résolu de la même façon :

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string"}
  },
  "additionalProperties": {"$ref": "common.schema.json#/$defs/Tag"}
}
```

Le type `Tag` et ses accesseurs sont générés, mais aucun accesseur statique
n’est créé pour les clés additionnelles. Utilisez l’accesseur dynamique :

```lisp
(person->get "metadata" person)
(tag->label (person->get "metadata" person))
```

Pour une clé additionnelle, `person->get` reçoit la clé JSON telle quelle, car le
générateur ne connaît pas son nom à la compilation. Par exemple, utilisez
`"metadata"` et non une forme normalisée inventée.

Les valeurs `additionalProperties` inline sans `$ref` restent lisibles avec
`person->get`, mais ne reçoivent pas de type synthétique dédié.

## Références récursives

```json
{
  "title": "Node",
  "type": "object",
  "properties": {
    "child": {"$ref": "#"}
  }
}
```

```lisp
(node->child node)
```

## Collisions de noms

Si deux noms se normalisent de la même façon, la génération s’arrête au lieu de
créer deux fonctions ambiguës :

```text
firstName  -> person->first_name
first-name -> person->first_name
```

Le message de collision indique les pointeurs JSON concernés.

## Limites

!!! warning "Fonctionnalités non prises en charge"

    - `allOf`, `anyOf` et `oneOf` ne sont pas interprétés ;
    - `prefixItems` et les scopes `$id` imbriqués ne sont pas pris en charge ;
    - les `$ref` distants (`http`, `https`, etc.) ne sont pas récupérés ; les
      fichiers locaux sont supportés ;
    - les `additionalProperties` inline ne reçoivent pas de type synthétique ;
    - aucune validation n’est générée dans le code AutoLISP.

La liste à jour se trouve dans le [guide de contribution](../contribuer.md).

## À vous de jouer

Le [bac à sable Schéma → AutoLISP](../sandbox/schema.md) est le moyen le plus rapide
de tester un schéma avant de l’intégrer au projet.
