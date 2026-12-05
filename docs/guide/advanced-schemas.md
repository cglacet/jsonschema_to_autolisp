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
    - les `$ref` externes ne sont pas récupérés ;
    - aucune validation n’est générée dans le code AutoLISP.

La liste à jour se trouve dans le [guide de contribution](../contribuer.md).

## À vous de jouer

Le [bac à sable Schéma → AutoLISP](../sandbox/schema.md) est le moyen le plus rapide
de tester un schéma avant de l’intégrer au projet.
