---
icon: lucide/play
---

# Bac à sable

Testez le générateur directement dans le navigateur. Le schéma reste local :
il est traité par Python compilé en WebAssembly via Pyodide.

!!! note

    Le premier lancement télécharge Pyodide et les dépendances Python. Le code
    AutoLISP est généré dans votre navigateur, sans appel serveur.

<link rel="stylesheet" href="../assets/sandbox.css">

<div class="sandbox">
  <div>
    <label for="sandbox-schema">Schéma JSON</label>
    <textarea id="sandbox-schema" spellcheck="false">{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."},
    "age": {"type": "integer", "description": "Age in years."},
    "tags": {"type": "array", "items": {"type": "string"}}
  }
}</textarea>
  </div>

  <div class="sandbox-row">
    <label for="sandbox-separator">
      Séparateur
      <select id="sandbox-separator">
        <option value=":" selected>:</option>
        <option value="_">_</option>
        <option value="-">-</option>
      </select>
    </label>

    <label class="sandbox-check">
      <input id="sandbox-runtime" type="checkbox">
      Inclure le runtime
    </label>

    <button id="sandbox-run" type="button">Générer</button>
  </div>

  <p id="sandbox-status" class="sandbox-status" aria-live="polite">
    Prêt.
  </p>

  <pre id="sandbox-output" class="sandbox-output" aria-live="polite"></pre>
</div>

<script src="../assets/sandbox.js" defer></script>
