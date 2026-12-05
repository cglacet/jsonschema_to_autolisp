---
icon: lucide/braces
---

# Schémas avancés

Le générateur est volontairement petit, mais il couvre les schémas
réutilisables et les objets imbriqués.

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

`Address` produit son propre groupe d'accesseurs :

```lisp
(address->city (person->home person))
(address->city (person->office person))
```

Le type `Address` est partagé par plusieurs propriétés. Le générateur ne crée
donc pas d'alias propre à un parent, comme `person->home->city`.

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

L'objet reçoit le type synthétique `person:address`. Le générateur produit
l'accès depuis ce type et l'accès depuis la personne :

```lisp
(person->address person)                 ; l'objet adresse
(person:address->city address)           ; ville depuis une adresse
(person->address->city person)           ; ville depuis une personne
```

`person:address->city` part d'une adresse, tandis que
`person->address->city` part d'une personne. Le détail est dans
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

Si deux noms se normalisent de la même façon, le générateur s'arrête avec une
erreur au lieu de créer deux fonctions ambiguës :

```text
firstName  -> person->first_name
first-name -> person->first_name
```

La génération échoue avec un message de collision qui indique les pointeurs
JSON concernés.

## Limites

- `allOf` / `anyOf` / `oneOf` ne sont pas interprétés ;
- `prefixItems` et les scopes `$id` imbriqués ne sont pas pris en charge ;
- les `$ref` externes ne sont pas récupérés ;
- la validation n'est pas générée.

La liste à jour se trouve dans le [guide de contribution](../contribuer.md).

## À vous de jouer

Le [bac à sable Schéma → AutoLISP](../sandbox.md) est le moyen le plus rapide
de tester un schéma avant de l'intégrer au projet.
