# jsonschema-to-autolisp

**Documentation : <https://cglacet.github.io/jsonschema_to_autolisp/>**

!!! tip "Lire la documentation en ligne"

    Pour une meilleure mise en page, consultez la documentation publiée sur
    GitHub Pages plutôt que ce fichier directement dans le dépôt.

!!! warning "Avertissement IA"

    Ce projet a été codé par **DeepSeek V4.1 Flash**
    (`verda/deepseek-4-1-flash-1017`) via **OpenCode** (mode Code), puis testé
    avec `uv`, `pytest` et VeLisp.

Génère des accesseurs AutoLISP en lecture seule depuis un JSON Schema, convertit
des données JSON en variables AutoLISP et prépare des projets complets avec
chargeur, documentation et runtime optionnel.

!!! tip "La commande la plus courte"

    Avec un `codegen.toml` dans le répertoire courant, tout est déjà configuré :

    ```bash
    jsc2lsp codegen
    ```

## Démarrage rapide

Prenons un workspace avec deux projets indépendants :

```text
workspace/
  clients/
    client.schema.json
    client1.json
  invoices/
    invoice.schema.json
    invoice1.json
```

Sans installer le paquet, lancez :

```bash
uvx --from "git+https://github.com/cglacet/jsonschema_to_autolisp.git" \
  jsc2lsp codegen ./workspace \
    --schema-output ./out/schema \
    --data-output ./out/data \
    --docs-output ./out/docs \
    --runtime-output ./out/runtime
```

La même configuration peut vivre dans un `codegen.toml` chargé depuis le
répertoire courant, ou dans un fichier choisi avec `--config`. Les arguments de
la ligne de commande restent prioritaires. Le fichier d'exemple complet est
décrit dans
[Configuration du projet](https://cglacet.github.io/jsonschema_to_autolisp/guide/configuration/).

La commande écrit :

```text
out/
  schema/
    codegen_loader.lsp
    client.schema.lsp
    invoice.schema.lsp
  data/
    clients/
      client1.lsp
      index.lsp
    invoices/
      invoice1.lsp
      index.lsp
  docs/
    index.md
    clients.md
    invoices.md
  runtime/
    codegen_runtime.lsp
```

!!! danger "Validation avant écriture"

    Toutes les données sont validées contre leur schéma avec `jsonschema` avant
    la première écriture. Si un fichier ne respecte pas le schéma, rien n'est
    généré.

Exemple d'erreur :

```text
erreur : données invalides :
client1.json : #/age : 'old' is not of type 'integer'
```

!!! tip "Documentation du projet"

    Pour injecter directement l'arborescence documentaire dans la documentation
    existante d'un projet, utilisez `--docs-output ./docs/generated`.

Le détail des workspaces, des collisions et des manifestes est dans
[Générer un projet complet](https://cglacet.github.io/jsonschema_to_autolisp/guide/codegen/).

!!! note "Installation permanente"

    Pour installer `jsc2lsp` durablement et utiliser toutes les commandes,
    consultez [Installer définitivement](https://cglacet.github.io/jsonschema_to_autolisp/installer/).

## Contrat de données

En bref : les objets deviennent des listes de paires, les tableaux des listes,
et `true`, `false`, `null` des symboles. Les clés symboles sont comparées sans
tenir compte de la casse ; les clés incompatibles passent en chaînes. Les
accesseurs retournent `'missing` quand une clé ou un index manque, ou que la
valeur ne peut pas être parcourue.

Le contrat complet est décrit dans
[Convertir des données JSON](https://cglacet.github.io/jsonschema_to_autolisp/guide/json-to-lisp/#contrat-de-donnees).
Les accès imbriqués sont expliqués dans
[Comprendre le code généré](https://cglacet.github.io/jsonschema_to_autolisp/guide/generated-code/).

## Utiliser le code généré

Chaque fichier de données est chargé dans une variable globale :

| Fichier source | Variable générée |
|---|---|
| `clients/client1.json` | `*donnee:client1*` |
| `invoices/invoice1.json` | `*donnee:invoice1*` |

Le chargeur généré importe le runtime, les accesseurs et toutes les données :

```lisp
(load "out/schema/codegen_loader.lsp")
(codegen_load "out")
```

Le même `codegen_load` fonctionne pour un projet unique et pour un workspace :
il charge récursivement tous les `.lsp` générés, puis les données. Chaque
`data/index.lsp` liste les variables disponibles pour son type et, si le schéma
définit un champ `id`, ajoute un dictionnaire indexé par cet identifiant ainsi
qu’une fonction `*donnee:<type>*` pour lire une donnée par ID.

Les accesseurs se lisent ensuite comme des chemins :

```lisp
(client->name *donnee:client1*)
(invoice->amount *donnee:invoice1*)
```

`_` relie les mots, `:` introduit un type synthétique et `->` sépare les
lectures de propriété. Chaque type objet expose aussi un accesseur dynamique,
par exemple `(person->get "nom" data)`. Le préfixe des variables est configurable
avec `--data-prefix`, et `--no-global-data` retire les étoiles et `@Global`.

Les sentinelles `'missing` et `'null` restent le comportement par défaut. Les
helpers `opt_or`, `opt_expect`, `opt_is_none` et `opt_is_some` simplifient leur
traitement. `codegen` écrit aussi `.vscode/codegen_fonctions_autolisp.txt` pour
l’autocomplétion VS Code. Voir
[Valeurs optionnelles](https://cglacet.github.io/jsonschema_to_autolisp/guide/optional-values/)
et
[Découverte des fonctions](https://cglacet.github.io/jsonschema_to_autolisp/guide/function-discovery/).

Pour aller plus loin :

- [Générer un projet complet](https://cglacet.github.io/jsonschema_to_autolisp/guide/codegen/)
- [Comprendre le code généré](https://cglacet.github.io/jsonschema_to_autolisp/guide/generated-code/)
- [Schéma → AutoLISP](https://cglacet.github.io/jsonschema_to_autolisp/sandbox/schema/)
- [JSON → AutoLISP](https://cglacet.github.io/jsonschema_to_autolisp/sandbox/json/)
