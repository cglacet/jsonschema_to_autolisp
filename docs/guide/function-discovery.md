---
icon: lucide/list
---

# Découverte des fonctions

`codegen` peut écrire un fichier texte qui liste toutes les fonctions AutoLISP
générées. Il sert de source à des extensions VS Code pour l’autocomplétion.

## Fichier généré

Par défaut :

```text
.vscode/codegen_fonctions_autolisp.txt
```

Le chemin est relatif au répertoire courant. Chaque ligne contient un nom de
fonction, sans en-tête ni commentaire. Les noms sont triés et sans doublon.

```text
*donnee:person*
address->city
client->name
codegen_load
jsc_get
jsc_nil_missing
jsc_nil_null
jsc_nth
opt_expect
opt_is_none
opt_is_some
opt_or
person->address->get
person->get
person->name
person:address->get
```

Le fichier est réécrit à chaque exécution de `codegen`.

### Contenu

Le fichier inclut :

- tous les accesseurs générés, y compris les accesseurs dynamiques
  `<type>->get`, pour tous les projets ;
- les fonctions de lecture par ID, comme `*donnee:person*` ;
- les helpers runtime, si un runtime est produit, dont
  `jsc_nil_missing` et `jsc_nil_null` ;
- les helpers optionnels `opt_*` ;
- le chargeur public `codegen_load`.

Il n’inclut pas `codegen_load_dir`, qui reste un détail d’implémentation, ni les
variables de données.

### Options

| Option | Effet |
|---|---|
| `--functions-output chemin.txt` | choisir le fichier de sortie |
| `--no-functions-output` | ne pas générer le fichier |
| `functions_output = "chemin.txt"` | équivalent dans `codegen.toml` |

```bash
jsc2lsp codegen ./projet \
  --schema-output ./autolisp/schema \
  --data-output ./autolisp/data \
  --docs-output ./autolisp/docs \
  --functions-output .vscode/codegen_fonctions_autolisp.txt
```

## Autocomplétion VS Code

### Complete from File

L’extension
[Complete from File](https://marketplace.visualstudio.com/items?itemName=rioj7.complete-from-file)
affiche les lignes d’un fichier comme suggestions de complétion.

Ajoutez dans `.vscode/settings.json` :

```json
{
  "complete-from-file.documents": {
    "autolisp": {
      "documentSelectors": [
        { "language": "autolisp", "scheme": "file" }
      ],
      "files": [
        "${workspaceFolder}${pathSeparator}.vscode${pathSeparator}codegen_fonctions_autolisp.txt"
      ]
    }
  },
  "complete-from-file.minimalCharacterCount": 1
}
```

Adaptez `autolisp` à l’identifiant de langage fourni par votre extension
AutoLISP. VS Code l’affiche avec **Change Language Mode** (`Ctrl+K M`).

L’extension relit le fichier quand il change : une nouvelle exécution de
`codegen` suffit généralement, sans redémarrer VS Code.

### Dictionary Completion

L’extension
[Dictionary Completion](https://marketplace.visualstudio.com/items?itemName=yzhang.dictionary-completion)
sait aussi charger des dictionnaires externes :

```json
{
  "dictCompletion.useExternalUserDictFile": true,
  "dictCompletion.externalUserDictFiles": [
    "/chemin/vers/mon-projet/.vscode/codegen_fonctions_autolisp.txt"
  ],
  "dictCompletion.leastNumOfChars": 1
}
```

Elle est plus orientée complétion de mots que de symboles de code. Pour des noms
de fonctions AutoLISP, **Complete from File** est généralement plus directe.

!!! tip "Solution native"

    VS Code peut aussi compléter à partir des mots des fichiers ouverts avec
    `"editor.wordBasedSuggestionsMode": "allDocuments"`. Il faut alors garder
    `codegen_fonctions_autolisp.txt` ouvert dans l’éditeur.
