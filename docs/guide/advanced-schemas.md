---
icon: lucide/braces
---

# Schémas avancés

Le générateur reste volontairement petit, mais il couvre déjà les schémas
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
(address:city (person:home person))
(address:city (person:office person))
```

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

Résultat :

```lisp
(person:address person)                  ; l'objet adresse
(person:address:city person)             ; accès direct depuis Person
```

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
(node:child node)
```

## Collisions de noms

Si deux propriétés produisent le même symbole, le générateur ajoute un suffixe
au lieu d'écraser silencieusement une fonction :

```lisp
(defun person:address:city (x)
  ...
)

(defun person:address:city:2 (x)
  ...
)
```

## Limites actuelles

- `allOf` / `anyOf` / `oneOf` ne sont pas encore interprétés ;
- `prefixItems` et les scopes `$id` imbriqués ne sont pas pris en charge ;
- les `$ref` externes ne sont pas récupérés ;
- la validation n'est pas générée.

La liste à jour se trouve dans le [guide de maintenance](../maintenance.md).

## À vous de jouer

Le [bac à sable](../sandbox.md) est le moyen le plus rapide de tester un schéma
avant de l'intégrer au projet.
