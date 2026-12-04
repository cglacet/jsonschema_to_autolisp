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
    embarqué, dans un Web Worker. Ce bundle provient d'un **fork** de
    [ten0s/velisp](https://github.com/ten0s/velisp), disponible sur
    [github.com/cglacet/velisp](https://github.com/cglacet/velisp) et
    documenté sur <https://cglacet.github.io/velisp/>. Il est distribué sous
    GPL-3.0-or-later.

<div class="sandbox">
  <div class="sandbox-header">
    <div>
      <h2>Essayez le générateur</h2>
      <p class="sandbox-intro">
        Modifiez le schéma, choisissez vos options, puis générez les accesseurs.
        L'exemple couvre les accès directs, imbriqués et les tableaux. Testez
        ensuite le code dans la boîte suivante.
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
    <section class="sandbox-option-group sandbox-option-names">
      <h3>Noms des accesseurs</h3>
      <div class="sandbox-fields">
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
        Exemple : <code id="sandbox-example">person->name</code>
      </p>
      <p class="sandbox-hint">
        Noms : <code>_</code> pour les mots, <code>:</code> pour les types
        synthétiques, <code>-></code> pour les propriétés.
      </p>
    </section>

    <section class="sandbox-option-group">
      <h3>Runtime</h3>
      <label class="sandbox-switch" for="sandbox-runtime">
        <input id="sandbox-runtime" type="checkbox" checked>
        <span>Inclure le runtime dans la sortie</span>
      </label>
      <p class="sandbox-hint">
        Les helpers sont ajoutés après les accesseurs.
      </p>
      <label class="sandbox-field" for="sandbox-runtime-prefix">
        <span>Préfixe runtime</span>
        <input
          id="sandbox-runtime-prefix"
          type="text"
          value="jsc_"
          autocomplete="off"
          spellcheck="false"
        >
      </label>
      <p id="sandbox-runtime-warning" class="sandbox-warning" hidden>
        Le runtime n'est pas affiché dans la sortie, mais il reste inclus dans
        l'interpréteur pour que les tests fonctionnent.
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
      <textarea
        id="sandbox-schema"
        class="sandbox-editor"
        spellcheck="false"
        aria-label="Schéma JSON"
      >{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."},
    "age": {"type": "integer", "description": "Age in years."},
    "tags": {
      "type": "array",
      "description": "Skills and interests.",
      "items": {"type": "string"}
    },
    "location": {
      "type": "object",
      "description": "Current location.",
      "properties": {
        "city": {"type": "string", "description": "City name."},
        "country": {"type": "string", "description": "Country name."}
      }
    },
    "previousAddresses": {
      "type": "array",
      "description": "Previous addresses, most recent first.",
      "items": {
        "type": "object",
        "properties": {
          "city": {"type": "string", "description": "City name."},
          "country": {"type": "string", "description": "Country name."}
        }
      }
    }
  }
}</textarea>
    </section>

    <section class="sandbox-panel">
      <div class="sandbox-panel-head">
        <span>AutoLISP généré</span>
        <span class="sandbox-panel-actions">
          <button
            id="sandbox-generate-inline"
            class="sandbox-generate"
            type="button"
            data-state="idle"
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
              <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"></path>
              <path d="M3 3v5h5"></path>
              <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"></path>
              <path d="M16 21v-5h5"></path>
            </svg>
            <span id="sandbox-generate-label">Générer l'AutoLISP</span>
          </button>
          <span class="sandbox-hint">lecture seule · syntaxe colorée</span>
          <button id="sandbox-copy" class="sandbox-copy" type="button" disabled>
            Copier
          </button>
        </span>
      </div>
      <textarea
        id="sandbox-output"
        class="sandbox-output"
        spellcheck="false"
        aria-label="AutoLISP généré"
        readonly
      ></textarea>
    </section>
  </div>

  <p id="sandbox-status" class="sandbox-status" data-kind="ready" aria-live="polite">
    Prêt. Le code s'exécute localement dans votre navigateur.
  </p>
</div>

<div class="sandbox sandbox-interpreter-box">
  <div class="sandbox-header">
    <div>
      <h2>Essayez le code généré</h2>
      <p class="sandbox-intro">
        Le code généré est rechargé à chaque exécution. La variable
        <code>data</code> reçoit la valeur ci-dessous, lue avec
        <code>read</code>. Les appels à <code>princ</code> s'affichent dans la
        sortie standard, sous le résultat. Le runtime reste disponible dans
        l'interpréteur même s'il n'est pas affiché dans la sortie. Chaque bloc
        peut être ouvert en plein écran. Astuce : <kbd>Alt</kbd> +
        <kbd>↑</kbd>/<kbd>↓</kbd> déplace une ligne, <kbd>Ctrl</kbd>/<kbd>⌘</kbd>
        + <kbd>/</kbd> commente.
      </p>
    </div>
    <div class="sandbox-header-actions">
      <span class="sandbox-badge">VeLisp · Web Worker</span>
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

  <section class="sandbox-panel sandbox-interpreter">
    <div class="sandbox-panel-head">
      <span>Interpréteur VeLisp</span>
      <span class="sandbox-panel-actions">
        <span class="sandbox-hint">local · Web Worker</span>
        <a
          class="sandbox-interpreter-help"
          href="#fonctions-web-lol"
          title="Fonctions web LOL"
          aria-label="Fonctions web LOL"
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
            <circle cx="12" cy="12" r="10"></circle>
            <path d="M12 16v-4"></path>
            <path d="M12 8h.01"></path>
          </svg>
        </a>
        <a
          class="sandbox-interpreter-repo"
          href="https://github.com/cglacet/velisp"
          target="_blank"
          rel="noopener noreferrer"
          title="Fork VeLisp — source du bundle"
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
            <line x1="6" y1="3" x2="6" y2="15"></line>
            <circle cx="18" cy="6" r="3"></circle>
            <circle cx="6" cy="18" r="3"></circle>
            <path d="M18 9a9 9 0 0 1-9 9"></path>
          </svg>
          <span>VeLisp</span>
        </a>
        <button
          id="sandbox-editor-settings"
          class="sandbox-interpreter-settings"
          type="button"
          aria-label="Thème des éditeurs"
          aria-expanded="false"
          title="Thème des éditeurs"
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
            <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.38a2 2 0 0 0-.73-2.73l-.15-.09a2 2 0 0 1-1-1.74v-.51a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"></path>
            <circle cx="12" cy="12" r="3"></circle>
          </svg>
        </button>
      </span>
    </div>
    <div class="sandbox-interpreter-body">
      <div id="sandbox-editor-theme-panel" class="sandbox-theme-panel" hidden>
        <label for="sandbox-editor-theme">Thème des éditeurs</label>
        <select id="sandbox-editor-theme">
          <option value="auto">Auto (clair/sombre)</option>
          <option value="neo">Neo (clair)</option>
          <option value="material-darker">Material Dark</option>
          <option value="dracula">Dracula</option>
          <option value="monokai">Monokai</option>
          <option value="eclipse">Eclipse</option>
        </select>
        <span class="sandbox-hint">sauvegardé localement</span>
      </div>
      <div class="sandbox-interpreter-fields">
        <label class="sandbox-field" for="sandbox-data">
          <span class="sandbox-field-head">
            <span>Données AutoLISP</span>
            <span class="sandbox-hint">
              variable data · symboles recommandés
            </span>
          </span>
          <textarea
            id="sandbox-data"
            class="sandbox-data-input sandbox-editor"
            spellcheck="false"
            aria-label="Données AutoLISP"
          >((name . "Alice")
 (age . 30)
 (tags .
  ("lisp" "json" "autolisp")
 )
 (location .
  ((city . "Paris")
   (country . "France")
  )
 )
 (previousAddresses .
  (((city . "Lyon")
    (country . "France")
   )
   ((city . "Turin")
    (country . "Italie")
   )
  )
 )
)</textarea>
        </label>

        <label class="sandbox-field" for="sandbox-expression">
          <span class="sandbox-field-head">
            <span>Expression à évaluer</span>
            <span class="sandbox-hint">Ctrl/⌘ + Entrée</span>
          </span>
          <textarea
            id="sandbox-expression"
            class="sandbox-expression-input sandbox-editor"
            spellcheck="false"
            autocomplete="off"
            aria-label="Expression AutoLISP à évaluer"
          >(progn
  (princ "Accès direct : ")
  (princ (person->name data))
  (princ "\nComposé en une instruction : ")
  (princ (person->location->city data))
  (princ "\nComposé en deux instructions : ")
  (princ (person:location->city (person->location data)))
  (princ "\nN-ième élément : ")
  (princ (jsc_nth (person->tags data) 1))
  (princ "\nSous-propriété du N-ième élément : ")
  (princ (person:previous_addresses->city
           (jsc_nth (person->previous_addresses data) 1)))
  (princ "\n")
  nil
)</textarea>
        </label>
      </div>

      <div class="sandbox-interpreter-actions">
        <button id="sandbox-eval" class="sandbox-button" type="button" disabled>
          Exécuter
        </button>
        <div class="sandbox-interpreter-status-line">
          <span
            id="sandbox-interpreter-status"
            class="sandbox-hint sandbox-interpreter-status"
          >
            En attente du code généré.
          </span>
          <button
            id="sandbox-interpreter-refresh"
            class="sandbox-copy"
            type="button"
            hidden
          >
            Rafraîchir
          </button>
        </div>
      </div>

      <div class="sandbox-output-block">
        <div class="sandbox-output-head">
          <span>Résultat de l'expression</span>
        </div>
        <pre
          id="sandbox-console"
          class="sandbox-console"
          aria-live="polite"
        >Prêt.</pre>
      </div>

      <div id="sandbox-stdout-panel" class="sandbox-output-block" hidden>
        <div class="sandbox-output-head">
          <span>Sortie standard · princ / print</span>
          <button
            id="sandbox-stdout-clear"
            class="sandbox-copy"
            type="button"
          >
            Effacer
          </button>
        </div>
        <pre
          id="sandbox-stdout"
          class="sandbox-stdout"
          aria-live="polite"
        ></pre>
      </div>

      <div id="sandbox-html" class="sandbox-html" hidden>
        <div class="sandbox-html-head">
          <span>HTML généré</span>
          <button id="sandbox-html-close" class="sandbox-copy" type="button">
            Fermer
          </button>
        </div>
        <iframe
          id="sandbox-html-frame"
          class="sandbox-html-frame"
          sandbox="allow-scripts"
          title="HTML généré par AutoLISP"
        ></iframe>
      </div>

      <p id="sandbox-lol-notice" class="sandbox-lol-notice" hidden></p>
    </div>
  </section>
</div>

<a id="fonctions-web-lol"></a>

??? info "Fonctions web LOL"

    Ces fonctions ne sont disponibles que dans l'interpréteur du bac à sable.
    Elles sont exécutées par le navigateur, pas par AutoCAD.

    | Fonction | Effet |
    |---|---|
    | `(alert "Coucou")` | Affiche une alerte native du navigateur. |
    | `(html "<h1>Hello</h1>")` | Rend du HTML dans un iframe isolé sous la console. |
    | `(clear-html)` | Ferme la sortie HTML. |
    | `(open-url "https://example.com")` | Ouvre un onglet ; le navigateur peut le bloquer. |
    | `(set-title "LOL")` | Change le titre de l'onglet. |
    | `(confetti)` | Lance une pluie de confettis. |
    | `(speak "Bonjour")` | Utilise la synthèse vocale du navigateur. |
    | `(beep)` ou `(beep 880)` | Joue un bip Web Audio. |
    | `(vibrate)` ou `(vibrate 300)` | Fait vibrer un appareil mobile compatible. |
    | `(rickroll)` | Ouvre une vidéo que vous connaissez probablement. |
    | `(lol)` | Déclenche un effet aléatoire parmi les précédents. |

    Exemple :

    ```lisp
    (alert "Prêt à tester ?")
    (html "<h1>Bonjour</h1><p>Ce HTML vient d'AutoLISP.</p>")
    (confetti)
    ```
