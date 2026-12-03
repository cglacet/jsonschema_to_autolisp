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
    const runButton = document.getElementById("sandbox-run");
    const copyButton = document.getElementById("sandbox-copy");
    const status = document.getElementById("sandbox-status");
    const output = document.getElementById("sandbox-output");

    if (
      !schemaInput ||
      !separatorInput ||
      !prefixInput ||
      !runtimeInput ||
      !runButton ||
      !copyButton
    ) {
      return;
    }

    let pyodidePromise = null;
    let wheelUrlPromise = null;

    function setStatus(message, kind = "ready") {
      status.textContent = message;
      status.dataset.kind = kind;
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

        const code = await pyodide.runPythonAsync(`
import json
from jsonschema_to_autolisp import generate

schema = json.loads(schema_json)
generate(
    schema,
    separator=separator,
    prefix=prefix,
    include_runtime=include_runtime,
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

    runButton.addEventListener("click", generate);
    copyButton.addEventListener("click", copyOutput);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
