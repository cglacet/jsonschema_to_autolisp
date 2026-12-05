/* Second bac à sable : conversion JSON → AutoLISP dans le navigateur. */

(() => {
  const SCRIPT_URL = document.currentScript?.src;
  const PYODIDE_VERSION = "0.28.3";
  const PYODIDE_INDEX = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
  const CODEMIRROR_VERSION = "5.65.16";
  const CODEMIRROR_BASE = `https://cdn.jsdelivr.net/npm/codemirror@${CODEMIRROR_VERSION}/`;
  const MANIFEST_URL = SCRIPT_URL
    ? new URL("sandbox-wheel.json", SCRIPT_URL).href
    : null;

  function init() {
    const root = document.getElementById("json-sandbox");
    const input = document.getElementById("json-sandbox-input");
    const output = document.getElementById("json-sandbox-output");
    const runButton = document.getElementById("json-sandbox-run");
    const inlineButton = document.getElementById("json-sandbox-inline");
    const inlineLabel = document.getElementById("json-sandbox-inline-label");
    const copyButton = document.getElementById("json-sandbox-copy");
    const copyCommandButton = document.getElementById(
      "json-sandbox-copy-command",
    );
    const commandOutput = document.getElementById("json-sandbox-command");
    const generatedAtInput = document.getElementById(
      "json-sandbox-generated-at",
    );
    const status = document.getElementById("json-sandbox-status");

    if (
      !root ||
      !input ||
      !output ||
      !runButton ||
      !inlineButton ||
      !inlineLabel ||
      !copyButton ||
      !copyCommandButton ||
      !commandOutput ||
      !generatedAtInput ||
      !status
    ) {
      return;
    }

    if (root.dataset.jsonSandboxInitialized === "true") {
      return;
    }
    root.dataset.jsonSandboxInitialized = "true";

    let pyodidePromise = null;
    let wheelUrlPromise = null;
    let inputEditor = null;
    let outputEditor = null;

    function setStatus(message, kind = "ready") {
      status.textContent = message;
      status.dataset.kind = kind;
    }

    function conciseError(error) {
      const message = error instanceof Error ? error.message : String(error);
      const lines = message.trim().split("\n").filter(Boolean);
      return lines[lines.length - 1] || message;
    }

    function editorValue(textarea, editor) {
      return editor ? editor.getValue() : textarea.value;
    }

    function setEditorValue(textarea, editor, value) {
      const text = String(value ?? "");
      if (editor) {
        editor.setValue(text);
      } else {
        textarea.value = text;
      }
    }

    function setupFullscreen() {
      const supported = Boolean(
        document.fullscreenEnabled && Element.prototype.requestFullscreen,
      );
      const buttons = root.querySelectorAll(".sandbox-fullscreen");
      for (const button of buttons) {
        if (!supported) {
          button.hidden = true;
          continue;
        }
        button.addEventListener("click", async () => {
          try {
            if (document.fullscreenElement === root) {
              await document.exitFullscreen();
            } else {
              await root.requestFullscreen();
            }
          } catch (error) {
            setStatus(`Plein écran impossible : ${conciseError(error)}`, "error");
          }
        });
      }
      document.addEventListener("fullscreenchange", () => {
        for (const button of buttons) {
          const active = document.fullscreenElement === root;
          button.setAttribute("aria-pressed", String(active));
          button.title = active ? "Quitter le plein écran" : "Plein écran";
          const label = button.querySelector("span");
          if (label) {
            label.textContent = active ? "Quitter" : "Plein écran";
          }
        }
      });
    }

    function markInputChanged() {
      if (!editorValue(output, outputEditor)) {
        return;
      }
      copyButton.disabled = true;
      setStatus("JSON modifié. Convertissez à nouveau.", "ready");
    }

    function buildCommand() {
      const parts = ["uv run jsc2lsp data data.json", "-o", "data.lsp"];
      if (generatedAtInput.checked) {
        parts.push("--generated-at");
      }
      return parts.join(" ");
    }

    function updateCommand() {
      commandOutput.textContent = buildCommand();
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

    function loadStyle(href) {
      return new Promise((resolve, reject) => {
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = href;
        link.onload = resolve;
        link.onerror = () => reject(new Error(`Impossible de charger ${href}`));
        document.head.appendChild(link);
      });
    }

    async function ensureCodeMirror() {
      if (window.CodeMirror) {
        return;
      }
      const themeFiles = [
        "neo",
        "material-darker",
        "dracula",
        "monokai",
        "eclipse",
      ];
      await Promise.all([
        loadStyle(`${CODEMIRROR_BASE}lib/codemirror.css`),
        ...themeFiles.map((theme) =>
          loadStyle(`${CODEMIRROR_BASE}theme/${theme}.css`),
        ),
      ]);
      await loadScript(`${CODEMIRROR_BASE}lib/codemirror.js`);
      await Promise.all(
        [
          "mode/javascript/javascript.js",
          "mode/commonlisp/commonlisp.js",
          "addon/edit/matchbrackets.js",
          "addon/edit/closebrackets.js",
          "addon/edit/trailingspace.js",
          "addon/comment/comment.js",
          "addon/selection/active-line.js",
        ].map((path) => loadScript(`${CODEMIRROR_BASE}${path}`)),
      );
      if (!window.CodeMirror) {
        throw new Error("CodeMirror indisponible");
      }
    }

    function currentTheme() {
      const scheme = document.body.getAttribute("data-md-color-scheme");
      const dark = scheme
        ? scheme === "slate"
        : (window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false);
      return dark ? "material-darker" : "neo";
    }

    async function setupEditors() {
      try {
        await ensureCodeMirror();
        const common = {
          theme: currentTheme(),
          lineNumbers: true,
          lineWrapping: true,
          matchBrackets: true,
          autoCloseBrackets: true,
          styleActiveLine: true,
          indentUnit: 2,
          tabSize: 2,
          scrollPastEnd: true,
          extraKeys: {
            "Ctrl-Enter": () => convert(),
            "Cmd-Enter": () => convert(),
            "Ctrl-/": "toggleComment",
            "Cmd-/": "toggleComment",
          },
        };

        inputEditor = window.CodeMirror.fromTextArea(input, {
          ...common,
          mode: { name: "javascript", json: true },
        });
        inputEditor
          .getWrapperElement()
          .classList.add("sandbox-cm-json-input");
        inputEditor.on("change", markInputChanged);

        outputEditor = window.CodeMirror.fromTextArea(output, {
          ...common,
          mode: "text/x-common-lisp",
          readOnly: true,
          cursorBlinkRate: -1,
          extraKeys: {
            "Ctrl-Enter": () => convert(),
            "Cmd-Enter": () => convert(),
          },
        });
        outputEditor
          .getWrapperElement()
          .classList.add("sandbox-cm-json-output");

        const refreshTheme = () => {
          const theme = currentTheme();
          inputEditor?.setOption("theme", theme);
          outputEditor?.setOption("theme", theme);
        };
        new MutationObserver(refreshTheme).observe(document.body, {
          attributes: true,
          attributeFilter: ["data-md-color-scheme"],
        });
        window
          .matchMedia?.("(prefers-color-scheme: dark)")
          ?.addEventListener?.("change", refreshTheme);

        requestAnimationFrame(() => {
          inputEditor?.refresh();
          outputEditor?.refresh();
        });
      } catch (error) {
        console.warn(
          "Éditeur CodeMirror indisponible, repli sur les textareas.",
          error,
        );
      }
    }

    async function getWheelUrl() {
      if (!wheelUrlPromise) {
        wheelUrlPromise = (async () => {
          if (!MANIFEST_URL) {
            throw new Error("Manifeste de la roue Python introuvable.");
          }
          const response = await fetch(MANIFEST_URL, { cache: "no-store" });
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

    async function convert() {
      runButton.disabled = true;
      inlineButton.disabled = true;
      copyButton.disabled = true;
      inlineButton.dataset.state = "loading";
      inlineLabel.textContent = "Conversion…";
      setStatus("Chargement de Pyodide…", "loading");

      try {
        const source = editorValue(input, inputEditor);
        if (!source.trim()) {
          throw new Error("Le JSON est vide.");
        }

        const pyodide = await getPyodide();
        setStatus("Conversion…", "loading");
        pyodide.globals.set("json_data_text", source);
        pyodide.globals.set(
          "generated_at",
          generatedAtInput.checked ? new Date().toISOString() : null,
        );

        const resultJson = await pyodide.runPythonAsync(`
import json
from jsonschema_to_autolisp import convert_json_data, parse_json_data

value = parse_json_data(json_data_text)
json.dumps({"output": convert_json_data(
    value,
    source_name="data.json",
    generated_at=generated_at,
)})
`);
        const { output: text } = JSON.parse(resultJson);
        setEditorValue(output, outputEditor, text);
        copyButton.disabled = !text;
        inlineButton.dataset.state = "generated";
        inlineLabel.textContent = "Reconvertir";
        setStatus("Conversion terminée.", "ok");
      } catch (error) {
        setEditorValue(output, outputEditor, "");
        copyButton.disabled = true;
        inlineButton.dataset.state = "idle";
        inlineLabel.textContent = "Convertir";
        setStatus(conciseError(error), "error");
      } finally {
        runButton.disabled = false;
        inlineButton.disabled = false;
      }
    }

    async function copyOutput() {
      const text = editorValue(output, outputEditor);
      if (!text) {
        return;
      }
      try {
        await navigator.clipboard.writeText(text);
        setStatus("AutoLISP copié dans le presse-papiers.", "ok");
      } catch (error) {
        setStatus(`Copie impossible : ${conciseError(error)}`, "error");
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
        setStatus(`Copie impossible : ${conciseError(error)}`, "error");
      }
    }

    generatedAtInput.addEventListener("change", () => {
      updateCommand();
      markInputChanged();
    });
    input.addEventListener("input", markInputChanged);
    runButton.addEventListener("click", convert);
    inlineButton.addEventListener("click", convert);
    copyButton.addEventListener("click", copyOutput);
    copyCommandButton.addEventListener("click", copyCommand);

    updateCommand();
    setupFullscreen();
    setupEditors();
  }

  function bootstrap() {
    if (
      typeof document$ !== "undefined" &&
      typeof document$.subscribe === "function"
    ) {
      document$.subscribe(() => init());
    }

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", init, { once: true });
      return;
    }

    init();
  }

  bootstrap();
})();
