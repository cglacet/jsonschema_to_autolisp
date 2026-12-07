---
icon: lucide/cog
---

# Architecture

Documentation interne du générateur, du convertisseur et du mode projet.

Le générateur tient en quelques modules Python et un petit runtime AutoLISP. Le
bac à sable et la documentation vivent en dehors du paquet. Cette page décrit le
flux général ; les pages API détaillent les fonctions clés.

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
codegen.py ──► accesseurs + données + fonctions + runtime
```

## Les composants

1. **Compiler** : valide le schéma avec `jsonschema`, résout les `$ref` avec
   `referencing`, puis construit un graphe de types.
2. **Model** : définit les objets `TypeDef` et `Field`.
3. **Schema** : fournit les helpers d'inspection des nœuds JSON Schema.
4. **Names** : normalise les noms et gère les collisions.
5. **Emitters** : transforme le graphe en code AutoLISP et en commentaires
   AutoLispExt, avec un accesseur dynamique par type objet.
6. **Conversion JSON** : `json_to_lisp.py` transforme les données JSON en
   littéraux AutoLISP, avec des clés symboles ou chaînes selon le contrat.
7. **Projet complet** : `discovery.py` trouve les sources, `codegen.py`
   valide les données, prépare les plans et écrit les accesseurs, les données,
   le fichier de fonctions pour l’autocomplétion, les manifestes Markdown et le
   runtime optionnel. `loader.py` produit le chargeur, `manifest.py` produit les
   pages Zensical.
8. **Runtime** : fournit les helpers `jsc_*` et `opt_*` utilisés par le code
   généré. Le préfixe `jsc_*` est configurable avec `--runtime-prefix` ; les
   noms `opt_*` ont leurs propres options.
9. **CLI** : lit le schéma ou les données, pilote la génération et affiche le
   résumé.

## Lire les docstrings

Les pages API injectent manuellement les docstrings des fonctions clés. La
[documentation de référence](reference.md) rend tous les modules Python pour les
recherches ponctuelles.

## Pourquoi un graphe intermédiaire ?

Le graphe sépare la compréhension du schéma de la mise en forme du code. Les
émetteurs n'ont pas à connaître les détails de `$ref`, et un futur émetteur de
validation pourra réutiliser exactement le même graphe.

!!! note "Le paquet reste petit"

    Tout ce qui est spécifique à la documentation — Pyodide, la roue du bac à
    sable, le JavaScript, les styles — vit dans `docs/` et `scripts/`. Le paquet
    `jsonschema_to_autolisp/` ne contient que le générateur et son runtime.

## Continuer

- [API publique](api/public.md)
- [Compilation](api/compiler.md)
- [Émission](api/emitters.md)
- [Projet et workspace](api/project.md)
- [Configuration et CLI](api/config.md)
- [Conversion JSON](api/json.md)
- [Référence complète](reference.md)
