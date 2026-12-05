---
icon: lucide/footprints
---

# Premiers pas

Ce guide part du principe que vous savez écrire du JSON, mais pas forcément de
l'AutoLISP. Le projet répond à une question simple : **comment lire des données
JSON sans écrire `(cdr (assoc "nom" ...))` partout ?**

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
générateur part d'un contrat simple :

- un objet devient une liste de paires : `((name . "Alice"))` ;
- un tableau devient une liste : `("a" "b")` ;
- `true`, `false` et `null` deviennent des symboles ;
- une chaîne reste une chaîne, un nombre reste un entier ou un réel.

Les clés peuvent être des symboles (recommandé) ou des chaînes. Les clés
symboles sont comparées sans tenir compte de la casse. Les accesseurs retournent
`'missing` quand une clé ou un index manque, ou que la valeur ne peut pas être
parcourue.

Le contrat complet, les doublons et la propagation de `'null` et `'missing`
sont détaillés dans
[Convertir des données JSON](json-to-lisp.md#contrat-de-donnees).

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
(setq person '((name . "Alice") (age . 42)))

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

    Le [bac à sable Schéma → AutoLISP](../sandbox.md) exécute le générateur
    directement dans votre navigateur. Le
    [bac à sable JSON → AutoLISP](../data-sandbox.md) convertit les données.

## La suite

- [Générer un projet complet](codegen.md)
- [Comprendre le code généré](generated-code.md)
- [Aller plus loin avec les schémas](advanced-schemas.md)
- [Utiliser la CLI](cli.md)
- [Convertir des données JSON](json-to-lisp.md)
