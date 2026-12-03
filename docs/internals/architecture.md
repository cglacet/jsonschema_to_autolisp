---
icon: lucide/network
---

# Architecture

Le projet tient en quatre modules Python et un petit runtime AutoLISP. Le bac à
sable et la documentation vivent en dehors du paquet.

```text
JSON Schema
    │
    ▼
compiler.py ──► TypeDef / Field
    │
    ▼
emitters.py ──► commentaires + defun
    │
    ▼
person.lsp ──► runtime jsc-*
```

## Les trois étages

1. **Compiler** : valide le schéma avec `jsonschema`, résout les `$ref` avec
   `referencing`, puis construit un graphe de types.
2. **Model** : définit les objets `TypeDef` et `Field`.
3. **Schema** : fournit les helpers d'inspection des nœuds JSON Schema.
4. **Names** : normalise les noms et gère les séparateurs et collisions.
5. **Emitters** : transforme le graphe en code AutoLISP et en commentaires
   AutoLispExt.
6. **Runtime** : fournit les fonctions `jsc-*` utilisées par le code généré.

## Pourquoi un graphe intermédiaire ?

Le graphe sépare la compréhension du schéma de la mise en forme du code. Les
émetteurs n'ont pas à connaître les détails de `$ref`, et un futur émetteur de
validation pourra réutiliser exactement le même graphe.

## Le paquet reste petit

Tout ce qui est spécifique à la documentation — Pyodide, la roue du bac à sable,
le JavaScript, les styles — vit dans `docs/` et `scripts/`. Le paquet
`jsonschema_to_autolisp/` ne contient que le générateur et son runtime.

## Continuer

- [Compilateur](compiler.md)
- [Émetteurs](emitters.md)
- [Runtime AutoLISP](runtime.md)
