/* Sandbox Pyodide : génère du code AutoLISP localement dans le navigateur. */

const SCRIPT_URL = document.currentScript?.src;

(() => {
  const PYODIDE_VERSION = "0.28.3";
  const PYODIDE_INDEX = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
  const MANIFEST_URL = SCRIPT_URL
    ? new URL("sandbox-wheel.json", SCRIPT_URL).href
    : null;

  function init() {
    const schemaInput = document.getElementById("sandbox-schema");
    const separatorInput = document.getElementById("sandbox-separator");
    const prefixInput = document.getElementById("sandbox-prefix");
    const runtimeInput = document.getElementById("sandbox-runtime");
    const includeSchemaInput = document.getElementById("sandbox-include-schema");
    const generatedAtInput = document.getElementById("sandbox-generated-at");
    const runButton = document.getElementById("sandbox-run");
    const copyButton = document.getElementById("sandbox-copy");
    const copyCommandButton = document.getElementById("sandbox-copy-command");
    const status = document.getElementById("sandbox-status");
    const commandOutput = document.getElementById("sandbox-command");
    const exampleOutput = document.getElementById("sandbox-example");
    const output = document.getElementById("sandbox-output");

    if (
      !schemaInput ||
      !separatorInput ||
      !prefixInput ||
      !runtimeInput ||
      !includeSchemaInput ||
      !generatedAtInput ||
      !runButton ||
      !copyButton ||
      !copyCommandButton ||
      !commandOutput ||
      !exampleOutput
    ) {
      return;
    }

    let pyodidePromise = null;
    let wheelUrlPromise = null;

    function setStatus(message, kind = "ready") {
      status.textContent = message;
      status.dataset.kind = kind;
    }

    function shellQuote(value) {
      return `"${value.replace(/["\\$`]/g, "\\$&")}"`;
    }

    function buildCommand() {
      const parts = ["uv run jsc2lsp schema.json", "-o", "schema.lsp"];

      if (separatorInput.value === "-") {
        parts.push("--separator=-");
      } else if (separatorInput.value !== ":") {
        parts.push("--separator", separatorInput.value);
      }

      if (prefixInput.value) {
        parts.push("--prefix", shellQuote(prefixInput.value));
      }

      if (runtimeInput.checked) {
        parts.push("--runtime-at-end");
      } else {
        parts.push("--no-runtime");
      }

      if (includeSchemaInput.checked) {
        parts.push("--include-schema");
      }

      if (generatedAtInput.checked) {
        parts.push("--generated-at");
      }

      return parts.join(" ");
    }

    function updateCommand() {
      commandOutput.textContent = buildCommand();
    }

    function updateExample() {
      const prefix = prefixInput.value;
      const separator = separatorInput.value;
      exampleOutput.textContent = `${prefix}personne${separator}age`;
    }

    function loadScript(src) {
      return new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = src;
        script.onload = resolve;
        script.onerror = () => reject(new Error(`Impossible de charger ${src}`));
        document.head.appendChild(script);
      });
    }

    async function getWheelUrl() {
      if (!wheelUrlPromise) {
        wheelUrlPromise = (async () => {
          if (!MANIFEST_URL) {
            throw new Error("Manifeste de la roue Python introuvable.");
          }
          const response = await fetch(MANIFEST_URL);
          if (!response.ok) {
            throw new Error(`Manifeste indisponible (${response.status}).`);
          }
          const manifest = await response.json();
          return new URL(manifest.wheel, SCRIPT_URL).href;
        })().catch((error) => {
          wheelUrlPromise = null;
          throw error;
        });
      }
      return wheelUrlPromise;
    }

    async function getPyodide() {
      if (!pyodidePromise) {
        pyodidePromise = (async () => {
          if (!window.loadPyodide) {
            await loadScript(`${PYODIDE_INDEX}pyodide.js`);
          }
          const pyodide = await window.loadPyodide({ indexURL: PYODIDE_INDEX });
          await pyodide.loadPackage("micropip");
          const micropip = pyodide.pyimport("micropip");
          await micropip.install("jsonschema");
          await micropip.install("referencing");
          await micropip.install(await getWheelUrl(), undefined, false);
          return pyodide;
        })().catch((error) => {
          pyodidePromise = null;
          throw error;
        });
      }
      return pyodidePromise;
    }

    async function generate() {
      runButton.disabled = true;
      copyButton.disabled = true;
      output.textContent = "";
      setStatus("Chargement de Pyodide…", "loading");

      try {
        const pyodide = await getPyodide();
        setStatus("Génération…", "loading");
        pyodide.globals.set("schema_json", schemaInput.value);
        pyodide.globals.set("separator", separatorInput.value);
        pyodide.globals.set("prefix", prefixInput.value);
        pyodide.globals.set("include_runtime", runtimeInput.checked);
        pyodide.globals.set("include_schema", includeSchemaInput.checked);
        pyodide.globals.set(
          "generated_at",
          generatedAtInput.checked ? new Date().toISOString() : null,
        );

        const code = await pyodide.runPythonAsync(`
import json
from jsonschema_to_autolisp import generate

schema = json.loads(schema_json)
generate(
    schema,
    separator=separator,
    prefix=prefix,
    include_runtime=include_runtime,
    include_schema=include_schema,
    generated_at=generated_at,
    runtime_at_end=True,
)
`);
        output.textContent = code;
        copyButton.disabled = !code;
        setStatus("Génération terminée.", "ok");
      } catch (error) {
        output.textContent = "";
        copyButton.disabled = true;
        setStatus(error instanceof Error ? error.message : String(error), "error");
      } finally {
        runButton.disabled = false;
      }
    }

    async function copyOutput() {
      const code = output.textContent;
      if (!code) {
        return;
      }
      try {
        await navigator.clipboard.writeText(code);
        setStatus("Code AutoLISP copié dans le presse-papiers.", "ok");
      } catch (error) {
        setStatus(
          `Copie impossible : ${error instanceof Error ? error.message : error}`,
          "error",
        );
      }
    }

    async function copyCommand() {
      const text = commandOutput.textContent;
      if (!text) {
        return;
      }
      try {
        await navigator.clipboard.writeText(text);
        setStatus("Commande copiée dans le presse-papiers.", "ok");
      } catch (error) {
        setStatus(
          `Copie impossible : ${error instanceof Error ? error.message : error}`,
          "error",
        );
      }
    }

    for (const control of [
      separatorInput,
      prefixInput,
      runtimeInput,
      includeSchemaInput,
      generatedAtInput,
    ]) {
      control.addEventListener("input", () => {
        updateCommand();
        updateExample();
      });
      control.addEventListener("change", () => {
        updateCommand();
        updateExample();
      });
    }

    runButton.addEventListener("click", generate);
    copyButton.addEventListener("click", copyOutput);
    copyCommandButton.addEventListener("click", copyCommand);
    updateCommand();
    updateExample();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
