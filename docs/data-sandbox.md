---
icon: lucide/braces
---

# Bac à sable JSON → AutoLISP

Convertissez un document JSON en donnée AutoLISP directement dans le
navigateur. Le JSON reste local : il est traité par Python compilé en
WebAssembly via Pyodide.

!!! note

    Le premier lancement télécharge Pyodide et les dépendances Python. Aucun
    appel serveur n'est effectué. La conversion utilise la même roue que le
    [bac à sable du générateur](sandbox.md). Le résultat peut ensuite être
    chargé avec `load` ; il définit la variable globale `*donnee:data*` par
    défaut, puis peut être interrogé avec les accesseurs générés depuis un JSON
    Schema.

<div id="json-sandbox" class="sandbox">
  <div class="sandbox-header">
    <div>
      <h2>Convertir des données JSON</h2>
      <p class="sandbox-intro">
        Collez un document JSON, convertissez-le, puis copiez le fichier
        AutoLISP généré. Les objets deviennent des listes de paires, les tableaux
        des listes, et les booléens ou <code>null</code> des symboles prévus par
        le contrat. Le fichier définit une variable globale avec une docstring
        <code>@Global</code>.
      </p>
    </div>
    <div class="sandbox-header-actions">
      <a
        class="sandbox-badge"
        href="https://pyodide.org/"
        target="_blank"
        rel="noopener noreferrer"
        title="Propulsé par Pyodide"
      >Pyodide · local</a>
      <button
        class="sandbox-fullscreen"
        type="button"
        aria-pressed="false"
        title="Plein écran"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M8 3H5a2 2 0 0 0-2 2v3"></path>
          <path d="M21 8V5a2 2 0 0 0-2-2h-3"></path>
          <path d="M3 16v3a2 2 0 0 0 2 2h3"></path>
          <path d="M16 21h3a2 2 0 0 0 2-2v-3"></path>
        </svg>
        <span>Plein écran</span>
      </button>
    </div>
  </div>

  <div class="sandbox-options">
    <section class="sandbox-option-group">
      <h3>Métadonnées</h3>
      <label class="sandbox-switch" for="json-sandbox-generated-at">
        <input id="json-sandbox-generated-at" type="checkbox">
        <span>Inclure la date de génération</span>
      </label>
      <p class="sandbox-hint">
        La sortie reste reproductible tant que cette option est désactivée.
      </p>
    </section>

    <section class="sandbox-option-group">
      <h3>Contrat de données</h3>
      <p class="sandbox-hint">
        Les clés sans espace ni caractère incompatible avec un symbole
        AutoLISP deviennent des symboles. Si une clé est incompatible ou si deux
        clés ne diffèrent que par la casse, l'objet utilise des clés chaînes
        pour préserver les données.
      </p>
    </section>

    <div class="sandbox-actions">
      <button id="json-sandbox-run" class="sandbox-button" type="button">
        Convertir
      </button>
    </div>
  </div>

  <section class="sandbox-panel sandbox-command">
    <div class="sandbox-panel-head">
      <span>Commande équivalente</span>
      <button
        id="json-sandbox-copy-command"
        class="sandbox-copy"
        type="button"
      >
        Copier
      </button>
    </div>
    <pre id="json-sandbox-command" class="sandbox-command-output"></pre>
  </section>

  <div class="sandbox-grid">
    <section class="sandbox-panel">
      <div class="sandbox-panel-head">
        <span>Données JSON</span>
        <span class="sandbox-hint">éditable</span>
      </div>
      <textarea
        id="json-sandbox-input"
        class="sandbox-editor"
        spellcheck="false"
        aria-label="Données JSON"
      >{
  "name": "Alice",
  "age": 30,
  "active": true,
  "deletedAt": null,
  "tags": ["lisp", "json"],
  "location": {"city": "Paris", "country": "France"},
  "previousAddresses": [
    {"city": "Lyon", "country": "France"},
    {"city": "Turin", "country": "Italie"}
  ]
}</textarea>
    </section>

    <section class="sandbox-panel">
      <div class="sandbox-panel-head">
        <span>Données AutoLISP</span>
        <span class="sandbox-panel-actions">
          <button
            id="json-sandbox-inline"
            class="sandbox-generate"
            type="button"
            data-state="idle"
          >
            <span id="json-sandbox-inline-label">Convertir</span>
          </button>
          <span class="sandbox-hint">lecture seule · syntaxe colorée</span>
          <button id="json-sandbox-copy" class="sandbox-copy" type="button" disabled>
            Copier
          </button>
        </span>
      </div>
      <textarea
        id="json-sandbox-output"
        class="sandbox-output"
        spellcheck="false"
        aria-label="Données AutoLISP"
        readonly
      ></textarea>
    </section>
  </div>

  <p
    id="json-sandbox-status"
    class="sandbox-status"
    data-kind="ready"
    aria-live="polite"
  >
    Prêt. La conversion s'exécute localement dans votre navigateur.
  </p>
</div>

## Contrat de sortie

| JSON | AutoLISP |
|---|---|
| objet | liste de paires : `((name . "Alice"))` |
| tableau | liste : `("a" "b")` |
| chaîne | chaîne échappée |
| nombre | entier ou réel |
| `true` / `false` | symboles `true` / `false` (notés `'true` / `'false` en code) |
| `null` | symbole `null` (noté `'null` en code) |

Le résultat commence par un en-tête, puis une docstring et une affectation :

```lisp
;|
  @Description Données JSON issues de data.json.
  @Global *donnee:data*
|;
(setq *donnee:data* '(
  (name . "Alice")
  (active . true)
  (deletedAt . null)
))
```

Le fichier produit peut être chargé directement avec `load`. Le préfixe par
défaut est `donnee:` ; la commande CLI permet de le changer avec
`--data-prefix`, et `--no-global-data` retire les étoiles et la ligne `@Global`.
Le détail de la commande et des options est dans
[Convertir des données JSON](guide/json-to-lisp.md).

Pour tester les accesseurs sur ces données, ouvrez ensuite le
[bac à sable du générateur](sandbox.md) et collez les deux résultats dans
l'interpréteur VeLisp.
