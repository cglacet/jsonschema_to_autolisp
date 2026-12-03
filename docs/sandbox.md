---
icon: lucide/flask-conical
---

# Bac à sable

Testez le générateur directement dans le navigateur. Le schéma reste local :
il est traité par Python compilé en WebAssembly via Pyodide.

!!! note

    Le premier lancement télécharge Pyodide et les dépendances Python. Le code
    AutoLISP est généré dans votre navigateur, sans appel serveur. Le runtime,
    s'il est inclus, est placé après les accesseurs. La commande CLI équivalente
    est affichée et peut être copiée. `--source-date` nécessite un fichier
    source ; `--quiet` ne modifie pas la sortie.

    Le code généré peut ensuite être exécuté dans un interpréteur VeLisp
    embarqué, dans un Web Worker. Le bundle est distribué sous
    GPL-3.0-or-later ; son source est disponible sur
    [github.com/cglacet/velisp](https://github.com/cglacet/velisp).

<div class="sandbox">
  <div class="sandbox-header">
    <div>
      <h2>Essayez le générateur</h2>
      <p class="sandbox-intro">
        Modifiez le schéma, choisissez vos options, puis générez les accesseurs.
      </p>
    </div>
    <span class="sandbox-badge">Pyodide · local</span>
  </div>

  <div class="sandbox-options">
    <section class="sandbox-option-group sandbox-option-names">
      <h3>Noms des accesseurs</h3>
      <div class="sandbox-fields">
        <label class="sandbox-field" for="sandbox-separator">
          <span>Séparateur type / propriété</span>
          <select id="sandbox-separator">
            <option value=":" selected>:</option>
            <option value="_">_</option>
            <option value="-">-</option>
          </select>
        </label>

        <label class="sandbox-field" for="sandbox-prefix">
          <span>Préfixe des fonctions</span>
          <input
            id="sandbox-prefix"
            type="text"
            placeholder="ex. schme_"
            autocomplete="off"
            spellcheck="false"
          >
        </label>
      </div>
      <p class="sandbox-example">
        Exemple : <code id="sandbox-example">personne:age</code>
      </p>
    </section>

    <section class="sandbox-option-group">
      <h3>Runtime</h3>
      <label class="sandbox-switch" for="sandbox-runtime">
        <input id="sandbox-runtime" type="checkbox" checked>
        <span>Inclure les helpers <code>jsc_*</code></span>
      </label>
      <p class="sandbox-hint">
        Les helpers sont ajoutés après les accesseurs.
      </p>
    </section>

    <section class="sandbox-option-group">
      <h3>Commentaires de métadonnées</h3>
      <p class="sandbox-hint">
        Ces informations sont injectées dans l'en-tête du fichier AutoLISP.
      </p>
      <label class="sandbox-switch" for="sandbox-include-schema">
        <input id="sandbox-include-schema" type="checkbox">
        <span>Inclure le schéma JSON d'entrée</span>
      </label>
      <label class="sandbox-switch" for="sandbox-generated-at">
        <input id="sandbox-generated-at" type="checkbox">
        <span>Inclure la date de génération</span>
      </label>
    </section>

    <div class="sandbox-actions">
      <button id="sandbox-run" class="sandbox-button" type="button">
        Générer
      </button>
    </div>
  </div>

  <section class="sandbox-panel sandbox-command">
    <div class="sandbox-panel-head">
      <span>Commande équivalente</span>
      <button id="sandbox-copy-command" class="sandbox-copy" type="button">
        Copier
      </button>
    </div>
    <pre id="sandbox-command" class="sandbox-command-output"></pre>
  </section>

  <div class="sandbox-grid">
    <section class="sandbox-panel">
      <div class="sandbox-panel-head">
        <span>Schéma JSON</span>
        <span class="sandbox-hint">éditable</span>
      </div>
      <textarea id="sandbox-schema" spellcheck="false" aria-label="Schéma JSON">{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."},
    "age": {"type": "integer", "description": "Age in years."},
    "tags": {"type": "array", "items": {"type": "string"}}
  }
}</textarea>
    </section>

    <section class="sandbox-panel">
      <div class="sandbox-panel-head">
        <span>AutoLISP généré</span>
        <span class="sandbox-panel-actions">
          <span class="sandbox-hint">lecture seule</span>
          <button id="sandbox-copy" class="sandbox-copy" type="button" disabled>
            Copier
          </button>
        </span>
      </div>
      <pre id="sandbox-output" class="sandbox-output" aria-live="polite"></pre>
    </section>
  </div>

  <section class="sandbox-panel sandbox-interpreter">
    <div class="sandbox-panel-head">
      <span>Interpréteur VeLisp</span>
      <span class="sandbox-hint">local · Web Worker</span>
    </div>
    <div class="sandbox-interpreter-body">
      <p class="sandbox-interpreter-intro">
        Le code généré est rechargé à chaque exécution. La variable
        <code>data</code> reçoit la valeur ci-dessous, lue avec
        <code>read</code>. Les helpers <code>jsc_*</code> doivent être inclus
        pour que les accesseurs fonctionnent.
      </p>

      <div class="sandbox-interpreter-fields">
        <label class="sandbox-field" for="sandbox-data">
          <span>Données AutoLISP</span>
          <textarea
            id="sandbox-data"
            spellcheck="false"
            aria-label="Données AutoLISP"
          >(("name" . "Alice")
 ("age" . 30)
 ("tags" . ("lisp" "json")))</textarea>
        </label>

        <label class="sandbox-field" for="sandbox-expression">
          <span>Expression à évaluer</span>
          <input
            id="sandbox-expression"
            type="text"
            value="(person:name data)"
            autocomplete="off"
            spellcheck="false"
          >
        </label>
      </div>

      <div class="sandbox-interpreter-actions">
        <button id="sandbox-eval" class="sandbox-button" type="button" disabled>
          Exécuter
        </button>
        <span id="sandbox-interpreter-status" class="sandbox-hint">
          En attente du code généré.
        </span>
      </div>

      <pre
        id="sandbox-console"
        class="sandbox-console"
        aria-live="polite"
      >Prêt.</pre>
    </div>
  </section>

  <p id="sandbox-status" class="sandbox-status" data-kind="ready" aria-live="polite">
    Prêt. Le code s'exécute localement dans votre navigateur.
  </p>
</div>
