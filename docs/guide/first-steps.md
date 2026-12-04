---
icon: lucide/footprints
---

# Premiers pas

Bienvenue ! Ce guide part du principe que vous savez écrire du JSON, mais pas
forcément de l'AutoLISP.

Le projet répond à une question simple : **comment lire des données JSON dans
AutoLISP sans écrire `(cdr (assoc "nom" ...))` partout ?**

La réponse est une petite bibliothèque d'accesseurs générée depuis votre JSON
Schema.

## Le contrat de données

Une autre étape Python convertit le JSON en structures AutoLISP. Le générateur
part de ce contrat :

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` / `false` | `'true` / `'false` |
| `null` | `'null` |

Les clés peuvent être des symboles (`(name . "Alice")`, recommandé) ou des
chaînes (`("name" . "Alice")`). Les clés symboles sont comparées sans tenir
compte de la casse. Si une clé apparaît plusieurs fois, la première occurrence
gagne.

Les accesseurs retournent `'missing` quand une clé ou un index manque, ou que
la valeur ne peut pas être parcourue. `'null` et `'missing` se propagent dans
les accès imbriqués.

## Votre premier schéma

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."},
    "age": {"type": "integer", "description": "Age in years."}
  }
}
```

Générez le code :

```bash
uv run jsc2lsp person.schema.json -o person.lsp
```

Vous obtenez des fonctions comme :

```lisp
;|
  @Description Full name.
  @Param x Person object (list of pairs), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark Propriété JSON "name" de Person.
|;
(defun person->name (x)
  (jsc_get x "name")
)
```

Il ne reste plus qu'à lire les données :

```lisp
(person->name person) ; "Alice", 'null, ou 'missing
(person->age person)  ; 42, 'null, ou 'missing
```

## Et si la donnée est incomplète ?

C'est là que les sentinelles sont utiles :

```lisp
(person->name '((age . 42))) ; 'missing
(person->name 'null)         ; 'null
(person->name '("a" "b"))    ; 'missing
```

Vous pouvez donc tester explicitement `(eq valeur 'missing)` sans confondre une
valeur absente, un `null`, un booléen et une liste vide.

!!! tip "Essayez tout de suite"

    Le [bac à sable](../sandbox.md) exécute le générateur directement dans votre
    navigateur, sans installation.

## La suite

- [Comprendre le code généré](generated-code.md)
- [Aller plus loin avec les schémas](advanced-schemas.md)
- [Utiliser la CLI](cli.md)
