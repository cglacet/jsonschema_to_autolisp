---
icon: lucide/notebook-pen
---

# Approches client : code Lisp, JSON et schéma

Cette page rassemble plusieurs billets sur la façon d’utiliser le code généré
côté client. Ce ne sont pas des recettes exclusives : un projet peut mélanger
plusieurs approches selon les données et le niveau de confiance attendu.

## Billet 1 — Le schéma comme contrat, les données comme variables

L’approche de base est volontairement directe : le schéma définit des types, les
fichiers JSON deviennent des variables AutoLISP, et le code généré fournit des
accesseurs nommés.

```lisp
(person->nom *donnee:person_a*)
(person->adresse->ville *donnee:person_a*)
```

Le chargeur évite de gérer les fichiers un par un :

```lisp
(load "autolisp/schema/codegen_loader.lsp")
(codegen_load "autolisp")
```

**Ce que ça donne** : des noms stables, de l’autocomplétion, et un code client
qui se lit comme le schéma.

**Le prix** : il faut régénérer quand le schéma change, et les données sont
chargées selon l’organisation des fichiers. Les accès restent en lecture seule.

**Quand c’est le bon choix** : schéma stable, données de taille raisonnable,
client AutoLISP qui veut des fonctions explicites plutôt qu’un parcours JSON
générique.

## Billet 2 — Accesseur statique ou accesseur dynamique ?

Deux façons de lire une propriété :

```lisp
(person->nom person)              ; statique, nommé
(person->get "nom" person)        ; dynamique, par clé
```

L’accesseur dynamique est utile quand la clé vient d’une variable, d’un fichier
de configuration ou d’une carte JSON. Il accepte les noms normalisés des
propriétés connues, et la clé JSON d’origine en repli.

```lisp
(person->get "deleted_at" person) ; propriété deletedAt
(person->get "deletedAt" person)  ; clé d’origine
```

**Statique** : lisible, documenté, autocomplété. À préférer pour les champs
connus et stables.

**Dynamique** : souple, mais la clé est une chaîne et l’autocomplétion ne connaît
pas les clés additionnelles. Il faut accepter les fautes de frappe et les
sentinelles.

L’option `--dynamic-accessor-name champ` remplace `get` par `champ`. Une
propriété qui porterait déjà ce nom bloque la génération : c’est volontaire.

## Billet 3 — Carte, tableau ou fichiers : trois façons de stocker une collection

### Carte JSON

```json
{"persons": {"person_A": {"nom": "Alice"}}}
```

```lisp
(person->nom
  (annuaire->persons->get "person_A" *donnee:annuaire*)
)
```

Pratique pour un document unique, mais les clés sont dynamiques et il n’y a pas
d’accesseur statique par personne.

### Tableau JSON

```json
[{"nom": "Alice"}, {"nom": "Bob"}]
```

```lisp
(person:item->nom (jsc_nth *donnee:persons* 0))
```

Pratique pour une liste ordonnée. L’accès par identifiant demande de parcourir
la liste ou de construire un index côté client.

### Fichiers + dictionnaire

Un fichier par personne, avec un `id` :

```lisp
(person->nom (*donnee:person* "person_A"))
```

C’est l’approche la plus proche d’un dépôt d’entités : ajout de fichier,
validation par `id`, liste et dictionnaire générés. En contrepartie, il faut un
champ d’identifiant et gérer les doublons.

Le détail de ces trois modèles est dans
[Variantes d’accès aux données](data-access-variants.md).

## Billet 4 — Sentinelles, nil et erreurs

Par défaut, les accesseurs distinguent :

- `'missing` : clé ou index absent ;
- `'null` : `null` JSON ;
- `nil` : liste ou objet vide.

C’est fidèle, mais verbeux côté client. Les helpers `opt_*` servent de contrat
local :

```lisp
(opt_or (person->nom person) "inconnu")
(opt_expect (person->nom person) "nom obligatoire")
(if (opt_is_none valeur) ...)
```

Le mode `--missing-as-nil` / `--null-as-nil` simplifie le client, au prix de la
distinction entre absence et liste vide. À utiliser quand cette distinction
n’est pas utile au domaine.

**Règle pratique** : sentinelles aux frontières du système, `opt_or` ou
`opt_expect` dès que le client exprime une intention métier.

## Billet 5 — Charger, préfixer, autocompléter

Un seul `codegen_load` suffit pour un projet ou un workspace. Le runtime peut
être séparé ou embarqué ; le préfixe des accesseurs et celui du runtime sont
indépendants.

```bash
jsc2lsp codegen ./projet \
  --prefix app_ \
  --runtime-prefix rt_ \
  --data-prefix donnee: \
  --functions-output .vscode/codegen_fonctions_autolisp.txt
```

```lisp
(app_person->nom *donnee:person_a*)
(rt_get *donnee:person_a* "nom")
```

Le fichier de fonctions sert à l’autocomplétion VS Code. Voir
[Découverte des fonctions](function-discovery.md).

**Conseil** : gardez un préfixe par domaine (`app_`, `facture_`) et évitez de
réutiliser les noms des helpers `opt_*` comme variables locales.

## Billet 6 — Les petits helpers que le client doit écrire

La bibliothèque génère des accesseurs, pas une couche métier. Trois fonctions
client reviennent souvent :

```lisp
;; Raccourci de lecture par ID
(defun person_by_id (id)
  (*donnee:person* id)
)

;; Parcours de toutes les personnes
(defun person_names ()
  (mapcar
    '(lambda (personne) (person->nom personne))
    (mapcar 'eval *liste_donnees:person*)
  )
)

;; Lecture avec valeur par défaut
(defun person_name_or (personne defaut)
  (opt_or (person->nom personne) defaut)
)
```

Ces helpers restent petits et explicites. Ils évitent de répéter `assoc`,
`mapcar` et les tests de sentinelles dans tout le client.

## Billet 7 — Ce que la lib ne fera pas

- pas de parseur JSON en AutoLISP : la conversion est faite en Python ;
- pas de validation dans le code généré : `jsonschema` valide avant écriture ;
- pas d’écriture : les accesseurs sont en lecture seule ;
- pas de `$ref` distants : les fichiers locaux sont supportés, les URL non ;
- pas de `allOf`, `anyOf`, `oneOf`, `prefixItems` ni de `$id` imbriqués ;
- pas de méthodes de mutation ni de sérialisation inverse.

Si le client doit créer, modifier ou valider des objets à l’exécution, il faut
une autre couche, ou un autre outil. Le code généré reste un adaptateur de
lecture entre JSON Schema et AutoLISP.
