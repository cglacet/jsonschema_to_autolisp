---
icon: lucide/cog
---

# Internals

Documentation interne du générateur, du convertisseur et du mode projet.

Le générateur tient en quelques modules Python et un petit runtime AutoLISP. Le
bac à sable et la documentation vivent en dehors du paquet.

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
person.lsp ──► runtime jsc_*

JSON data
    │
    ▼
json_to_lisp.py ──► data.lsp

Projet (schéma + données)
    │
    ▼
codegen.py ──► accesseurs + données + runtime
```

## Les composants

1. **Compiler** : valide le schéma avec `jsonschema`, résout les `$ref` avec
   `referencing`, puis construit un graphe de types.
2. **Model** : définit les objets `TypeDef` et `Field`.
3. **Schema** : fournit les helpers d'inspection des nœuds JSON Schema.
4. **Names** : normalise les noms et gère les collisions.
5. **Emitters** : transforme le graphe en code AutoLISP et en commentaires
   AutoLispExt.
6. **Conversion JSON** : `json_to_lisp.py` transforme les données JSON en
   littéraux AutoLISP, avec des clés symboles ou chaînes selon le contrat.
7. **Projet complet** : `codegen.py` découvre un projet ou un workspace,
   valide les données contre le schéma, vérifie les collisions entre projets et
   répartit les accesseurs, les données, les manifestes Markdown et le runtime
   optionnel. Un chargeur unique `codegen_load` reçoit le répertoire racine
   `dossier_codegen` et utilise `vl-directory-files` pour charger récursivement
   les `.lsp`, sans chemin relatif au fichier courant. Les manifestes sont
   écrits dans `--docs-output`, séparément des `.lsp`, avec un `index.md`
   racine et une page plate par projet. Ils restent en UTF-8 pour Zensical.
8. **Runtime** : fournit les helpers `jsc_*` utilisés par le code généré. Leur
   préfixe est configurable avec `--runtime-prefix`.
9. **CLI** : lit le schéma ou les données, pilote la génération et affiche le
   résumé.

## Lire les docstrings

Chaque fonction documentée indique son rôle, ses entrées/sorties et une ligne
**Impact** qui précise ce qu'elle change dans le fichier AutoLISP final. Les
références croisées entre fonctions sont cliquables et disposent d'un aperçu au
survol.

## Pourquoi un graphe intermédiaire ?

Le graphe sépare la compréhension du schéma de la mise en forme du code. Les
émetteurs n'ont pas à connaître les détails de `$ref`, et un futur émetteur de
validation pourra réutiliser exactement le même graphe.

!!! note "Le paquet reste petit"

    Tout ce qui est spécifique à la documentation — Pyodide, la roue du bac à
    sable, le JavaScript, les styles — vit dans `docs/` et `scripts/`. Le paquet
    `jsonschema_to_autolisp/` ne contient que le générateur et son runtime.

## Continuer

- [Compilateur](compiler.md)
- [Émetteurs](emitters.md)
- [Runtime AutoLISP](runtime.md)
