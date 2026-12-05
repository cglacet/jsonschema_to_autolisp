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

## Tout un projet en une commande

Si votre répertoire contient déjà un schéma et des données, la commande
`codegen` génère les accesseurs, les données AutoLISP et le runtime, sans
installer le paquet :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./mon-projet \
    --schema-output ./autolisp/schema \
    --data-output ./autolisp/data \
    --docs-output ./autolisp/docs \
    --runtime-output ./autolisp/runtime
```

Le schéma est validé, toutes les données sont vérifiées contre lui, puis les
fichiers `.lsp` sont écrits. Voir
[Générer un projet complet](codegen.md).

## Le contrat de données

La commande `jsc2lsp data` convertit le JSON en structures AutoLISP. Le
générateur part de ce contrat :

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne |
| nombre | entier ou réel |
| `true` / `false` | symboles `true` / `false` (notés `'true` / `'false` en code) |
| `null` | symbole `null` (noté `'null` en code) |

Les clés peuvent être des symboles (`(name . "Alice")`, recommandé) ou des
chaînes (`("name" . "Alice")`). Les clés symboles sont comparées sans tenir
compte de la casse. Si une clé apparaît plusieurs fois, la première occurrence
gagne.

Dans un fichier de données lu par `read`, les symboles `true`, `false` et `null`
s'écrivent sans quote. La notation `'true` désigne le même symbole dans le code
AutoLISP évalué.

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
;| @Global
   Full name.
   @Param donnee_person <Person object (list of pairs), 'null, 'missing> : Objet Person à parcourir. Exemple : `*donnee:person*`.
   @Returns <String, 'null, 'missing> Champ JSON "name" dans Person.
|;
(defun person->name (donnee_person)
  (jsc_get donnee_person "name")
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
    navigateur, sans installation. Le [bac à sable JSON](../data-sandbox.md)
    convertit les données dans le navigateur.

## La suite

- [Générer un projet complet](codegen.md)
- [Comprendre le code généré](generated-code.md)
- [Aller plus loin avec les schémas](advanced-schemas.md)
- [Utiliser la CLI](cli.md)
- [Convertir des données JSON](json-to-lisp.md)
