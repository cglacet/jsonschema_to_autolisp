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
    const dataInput = document.getElementById("sandbox-data");
    const expressionInput = document.getElementById("sandbox-expression");
    const evalButton = document.getElementById("sandbox-eval");
    const interpreterStatus = document.getElementById(
      "sandbox-interpreter-status",
    );
    const consoleOutput = document.getElementById("sandbox-console");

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
      !exampleOutput ||
      !dataInput ||
      !expressionInput ||
      !evalButton ||
      !interpreterStatus ||
      !consoleOutput
    ) {
      return;
    }

    let pyodidePromise = null;
    let wheelUrlPromise = null;
    let expressionEdited = false;
    let veLispWorker = null;
    let veLispRequestId = 0;
    const veLispPending = new Map();

    function setStatus(message, kind = "ready") {
      status.textContent = message;
      status.dataset.kind = kind;
    }

    function setInterpreterStatus(message, kind = "ready") {
      interpreterStatus.textContent = message;
      interpreterStatus.dataset.kind = kind;
    }

    function firstAccessor(code) {
      const match = code.match(/^\s*\(defun\s+([^\s()]+)\s+\(x\)/m);
      return match ? match[1] : null;
    }

    function onWorkerMessage(event) {
      const { id, ok, result, error } = event.data || {};
      const request = veLispPending.get(id);
      if (!request) {
        return;
      }
      clearTimeout(request.timer);
      veLispPending.delete(id);
      if (ok) {
        request.resolve(result);
      } else {
        request.reject(new Error(error || "Erreur VeLisp."));
      }
    }

    function onWorkerError(event) {
      const message = event.message || "Le worker VeLisp a échoué.";
      for (const request of veLispPending.values()) {
        clearTimeout(request.timer);
        request.reject(new Error(message));
      }
      veLispPending.clear();
      if (veLispWorker) {
        veLispWorker.terminate();
        veLispWorker = null;
      }
    }

    function getWorker() {
      if (!veLispWorker) {
        const base = SCRIPT_URL || document.baseURI;
        veLispWorker = new Worker(new URL("velisp-worker.js", base));
        veLispWorker.addEventListener("message", onWorkerMessage);
        veLispWorker.addEventListener("error", onWorkerError);
      }
      return veLispWorker;
    }

    function runInWorker(payload) {
      return new Promise((resolve, reject) => {
        let worker;
        try {
          worker = getWorker();
        } catch (error) {
          reject(error);
          return;
        }

        const id = ++veLispRequestId;
        const timer = setTimeout(() => {
          const request = veLispPending.get(id);
          if (!request) {
            return;
          }
          veLispPending.delete(id);
          if (veLispWorker === worker) {
            worker.terminate();
            veLispWorker = null;
          }
          reject(new Error("Exécution interrompue après 6 secondes."));
        }, 6000);

        veLispPending.set(id, { resolve, reject, timer });
        worker.postMessage({ id, ...payload });
      });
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
      evalButton.disabled = true;
      output.textContent = "";
      consoleOutput.textContent = "";
      consoleOutput.dataset.kind = "ready";
      setInterpreterStatus("En attente du code généré.", "ready");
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
        const accessor = firstAccessor(code);
        if (!expressionEdited && accessor) {
          expressionInput.value = `(${accessor} data)`;
        }
        evalButton.disabled = !code;
        if (code) {
          consoleOutput.textContent = "Code chargé. Exécutez une expression.";
          setInterpreterStatus("Prêt à exécuter.", "ready");
        }
        setStatus("Génération terminée.", "ok");
      } catch (error) {
        output.textContent = "";
        copyButton.disabled = true;
        evalButton.disabled = true;
        consoleOutput.textContent = "";
        setInterpreterStatus("Génération échouée.", "error");
        setStatus(error instanceof Error ? error.message : String(error), "error");
      } finally {
        runButton.disabled = false;
      }
    }

    async function evaluateExpression() {
      const code = output.textContent;
      if (!code) {
        setInterpreterStatus("Générez d'abord du code AutoLISP.", "error");
        return;
      }

      evalButton.disabled = true;
      consoleOutput.textContent = "Exécution…";
      consoleOutput.dataset.kind = "ready";
      setInterpreterStatus("Exécution dans VeLisp…", "loading");
      const started = performance.now();

      try {
        const result = await runInWorker({
          code,
          data: dataInput.value,
          expression: expressionInput.value,
        });
        const elapsed = Math.max(0, Math.round(performance.now() - started));
        consoleOutput.textContent = result === "" ? "(nil)" : result;
        consoleOutput.dataset.kind = "ok";
        setInterpreterStatus(`Exécuté en ${elapsed} ms.`, "ok");
      } catch (error) {
        consoleOutput.textContent =
          error instanceof Error ? error.message : String(error);
        consoleOutput.dataset.kind = "error";
        setInterpreterStatus("Échec de l'exécution.", "error");
      } finally {
        evalButton.disabled = false;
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

    expressionInput.addEventListener("input", () => {
      expressionEdited = true;
    });
    expressionInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        evaluateExpression();
      }
    });

    runButton.addEventListener("click", generate);
    copyButton.addEventListener("click", copyOutput);
    copyCommandButton.addEventListener("click", copyCommand);
    evalButton.addEventListener("click", evaluateExpression);
    updateCommand();
    updateExample();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
