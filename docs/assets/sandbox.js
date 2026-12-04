/* Sandbox Pyodide : génère du code AutoLISP localement dans le navigateur. */

const SCRIPT_URL = document.currentScript?.src;

(() => {
  const PYODIDE_VERSION = "0.28.3";
  const PYODIDE_INDEX = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
  const CODEMIRROR_VERSION = "5.65.16";
  const CODEMIRROR_BASE = `https://cdn.jsdelivr.net/npm/codemirror@${CODEMIRROR_VERSION}/`;
  const THEME_STORAGE_KEY = "velisp-editor-theme";
  const LEGACY_THEME_KEYS = [
    "jsc-sandbox-editor-theme",
    "velisp-sandbox-editor-theme",
  ];
  const EDITOR_THEMES = new Set([
    "auto",
    "neo",
    "material-darker",
    "dracula",
    "monokai",
    "eclipse",
  ]);
  const MANIFEST_URL = SCRIPT_URL
    ? new URL("sandbox-wheel.json", SCRIPT_URL).href
    : null;

  function init() {
    const schemaInput = document.getElementById("sandbox-schema");
    const prefixInput = document.getElementById("sandbox-prefix");
    const runtimeInput = document.getElementById("sandbox-runtime");
    const runtimePrefixInput = document.getElementById("sandbox-runtime-prefix");
    const runtimeWarning = document.getElementById("sandbox-runtime-warning");
    const includeSchemaInput = document.getElementById("sandbox-include-schema");
    const generatedAtInput = document.getElementById("sandbox-generated-at");
    const runButton = document.getElementById("sandbox-run");
    const inlineGenerateButton = document.getElementById(
      "sandbox-generate-inline",
    );
    const inlineGenerateLabel = document.getElementById(
      "sandbox-generate-label",
    );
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
    const interpreterRefreshButton = document.getElementById(
      "sandbox-interpreter-refresh",
    );
    const consoleOutput = document.getElementById("sandbox-console");
    // Optionnel : une ancienne page HTML peut rester en cache avec un
    // sandbox.js plus récent.
    const stdoutPanel = document.getElementById("sandbox-stdout-panel");
    const stdoutOutput = document.getElementById("sandbox-stdout");
    const stdoutClear = document.getElementById("sandbox-stdout-clear");
    const htmlPanel = document.getElementById("sandbox-html");
    const htmlFrame = document.getElementById("sandbox-html-frame");
    const htmlClose = document.getElementById("sandbox-html-close");
    const lolNotice = document.getElementById("sandbox-lol-notice");
    const editorSettingsButton = document.getElementById(
      "sandbox-editor-settings",
    );
    const themePanel = document.getElementById("sandbox-editor-theme-panel");
    const themeSelect = document.getElementById("sandbox-editor-theme");

    if (
      !schemaInput ||
      !prefixInput ||
      !runtimeInput ||
      !runtimePrefixInput ||
      !runtimeWarning ||
      !includeSchemaInput ||
      !generatedAtInput ||
      !runButton ||
      !inlineGenerateButton ||
      !inlineGenerateLabel ||
      !copyButton ||
      !copyCommandButton ||
      !commandOutput ||
      !exampleOutput ||
      !dataInput ||
      !expressionInput ||
      !evalButton ||
      !interpreterStatus ||
      !consoleOutput ||
      !htmlPanel ||
      !htmlFrame ||
      !htmlClose ||
      !lolNotice ||
      !editorSettingsButton ||
      !themePanel ||
      !themeSelect
    ) {
      return;
    }

    // navigation.instant remplace le contenu sans recharger la page. Le
    // marqueur évite d'initialiser deux fois le même document.
    const sandboxRoot = schemaInput.closest(".sandbox");
    if (!sandboxRoot || sandboxRoot.dataset.sandboxInitialized === "true") {
      return;
    }
    sandboxRoot.dataset.sandboxInitialized = "true";

    let pyodidePromise = null;
    let wheelUrlPromise = null;
    let expressionEdited = false;
    let veLispWorker = null;
    let veLispRequestId = 0;
    let pendingPopup = null;
    let htmlObjectUrl = null;
    let interpreterCode = "";
    let schemaEditor = null;
    let dataEditor = null;
    let expressionEditor = null;
    let outputEditor = null;
    let syncingEditor = false;
    let editorTheme = readStoredTheme();
    themeSelect.value = editorTheme;
    const veLispPending = new Map();
    const lolHelp = document.querySelector(".sandbox-interpreter-help");
    const lolDetails = document
      .getElementById("fonctions-web-lol")
      ?.closest("p")?.nextElementSibling;

    if (lolHelp && lolDetails && "open" in lolDetails) {
      lolHelp.addEventListener("click", () => {
        lolDetails.open = true;
      });
    }

    function setStatus(message, kind = "ready") {
      status.textContent = message;
      status.dataset.kind = kind;
    }

    function setInterpreterStatus(message, kind = "ready") {
      interpreterStatus.textContent = message;
      interpreterStatus.dataset.kind = kind;
    }

    function setInterpreterOutdated(outdated, message = "") {
      if (interpreterRefreshButton) {
        interpreterRefreshButton.hidden = !outdated;
        interpreterRefreshButton.disabled = !outdated || !interpreterCode;
      }
      if (outdated && message) {
        setInterpreterStatus(message, "stale");
      }
    }

    function conciseError(error) {
      const message = error instanceof Error ? error.message : String(error);
      const lines = message.trim().split("\n").filter(Boolean);
      return lines[lines.length - 1] || message;
    }

    function setupFullscreen() {
      const buttons = document.querySelectorAll(".sandbox-fullscreen");
      const supported = Boolean(
        document.fullscreenEnabled && Element.prototype.requestFullscreen,
      );
      for (const button of buttons) {
        if (!supported) {
          button.hidden = true;
          continue;
        }
        button.addEventListener("click", async () => {
          const target = button.closest(".sandbox");
          if (!target) {
            return;
          }
          try {
            if (document.fullscreenElement === target) {
              await document.exitFullscreen();
            } else {
              await target.requestFullscreen();
            }
          } catch (error) {
            const report = target.classList.contains("sandbox-interpreter-box")
              ? setInterpreterStatus
              : setStatus;
            report(`Plein écran impossible : ${conciseError(error)}`, "error");
          }
        });
      }
      document.addEventListener("fullscreenchange", () => {
        for (const button of buttons) {
          const target = button.closest(".sandbox");
          const active = document.fullscreenElement === target;
          button.setAttribute("aria-pressed", String(active));
          button.title = active ? "Quitter le plein écran" : "Plein écran";
          const label = button.querySelector("span");
          if (label) {
            label.textContent = active ? "Quitter" : "Plein écran";
          }
        }
      });
    }

    function updateRuntimeWarning() {
      runtimeWarning.hidden = runtimeInput.checked;
    }

    function firstAccessor(code) {
      const match = code.match(/^\s*\(defun\s+([^\s()]+)\s+\(x\)/m);
      return match ? match[1] : null;
    }

    function editorValue(input, editor) {
      return editor ? editor.getValue() : input.value;
    }

    function setEditorValue(input, editor, value) {
      if (!editor) {
        input.value = value;
        return;
      }
      syncingEditor = true;
      editor.setValue(value);
      syncingEditor = false;
    }

    function outputValue() {
      if (outputEditor) {
        return outputEditor.getValue();
      }
      // La sortie était un <pre> avant l'éditeur CodeMirror.
      return output.tagName === "TEXTAREA" ? output.value : output.textContent;
    }

    function setOutput(value) {
      const text = String(value ?? "");
      if (outputEditor) {
        outputEditor.setValue(text);
      } else if (output.tagName === "TEXTAREA") {
        output.value = text;
      } else {
        output.textContent = text;
      }
    }

    function readStoredTheme() {
      try {
        let value = localStorage.getItem(THEME_STORAGE_KEY);
        let migrated = false;
        if (!EDITOR_THEMES.has(value)) {
          for (const key of LEGACY_THEME_KEYS) {
            const legacy = localStorage.getItem(key);
            if (EDITOR_THEMES.has(legacy)) {
              value = legacy;
              migrated = true;
              break;
            }
          }
        }
        const theme = EDITOR_THEMES.has(value) ? value : "auto";
        if (migrated) {
          localStorage.setItem(THEME_STORAGE_KEY, theme);
          for (const key of LEGACY_THEME_KEYS) {
            localStorage.removeItem(key);
          }
        }
        return theme;
      } catch {
        return "auto";
      }
    }

    function storeTheme(value) {
      try {
        localStorage.setItem(THEME_STORAGE_KEY, value);
        for (const key of LEGACY_THEME_KEYS) {
          localStorage.removeItem(key);
        }
      } catch {
        // Le stockage local peut être indisponible en navigation privée.
      }
    }

    function isDarkScheme() {
      const scheme = document.body.getAttribute("data-md-color-scheme");
      if (scheme) {
        return scheme === "slate";
      }
      return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
    }

    function resolveEditorTheme() {
      const selected = themeSelect.value || "auto";
      if (selected !== "auto") {
        return selected;
      }
      return isDarkScheme() ? "material-darker" : "neo";
    }

    function applyEditorTheme() {
      const theme = resolveEditorTheme();
      for (const editor of [
        schemaEditor,
        outputEditor,
        dataEditor,
        expressionEditor,
      ]) {
        editor?.setOption("theme", theme);
      }
    }

    function closeThemePanel() {
      themePanel.hidden = true;
      editorSettingsButton.setAttribute("aria-expanded", "false");
    }

    function onWorkerMessage(event) {
      if (event.data?.type === "action") {
        handleLolAction(event.data);
        return;
      }
      const { id, ok, result, stdout, error } = event.data || {};
      const request = veLispPending.get(id);
      if (!request) {
        return;
      }
      clearTimeout(request.timer);
      veLispPending.delete(id);
      if (ok) {
        request.resolve({ result, stdout: stdout || "" });
      } else {
        const failure = new Error(error || "Erreur VeLisp.");
        failure.stdout = stdout || "";
        request.reject(failure);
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

    function showLolNotice(text, link) {
      lolNotice.textContent = "";
      lolNotice.append(document.createTextNode(text));
      if (link) {
        lolNotice.append(link);
      }
      lolNotice.hidden = false;
    }

    function clearLolNotice() {
      lolNotice.hidden = true;
      lolNotice.textContent = "";
    }

    function htmlDocument(markup) {
      const text = String(markup ?? "");
      if (/^\s*<!doctype/i.test(text) || /<html[\s>]/i.test(text)) {
        return text;
      }
      return `<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body {
      background: #fff;
      color: #1d2330;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      margin: 1rem;
    }
  </style>
</head>
<body>${text}</body>
</html>`;
    }

    function renderHtml(markup) {
      if (htmlObjectUrl) {
        URL.revokeObjectURL(htmlObjectUrl);
      }
      htmlObjectUrl = URL.createObjectURL(
        new Blob([htmlDocument(markup)], { type: "text/html" }),
      );
      htmlFrame.src = htmlObjectUrl;
      htmlPanel.hidden = false;
    }

    function clearHtml() {
      const previous = htmlObjectUrl;
      htmlObjectUrl = null;
      htmlFrame.src = "about:blank";
      htmlPanel.hidden = true;
      if (previous) {
        URL.revokeObjectURL(previous);
      }
    }

    function clearStdout() {
      if (!stdoutOutput || !stdoutPanel) {
        return;
      }
      stdoutOutput.textContent = "";
      stdoutPanel.hidden = true;
    }

    function showStdout(text) {
      if (!stdoutOutput || !stdoutPanel) {
        return;
      }
      const value = String(text ?? "");
      stdoutOutput.textContent = value;
      stdoutPanel.hidden = value === "";
    }

    function preparePopup() {
      if (pendingPopup) {
        pendingPopup.close();
        pendingPopup = null;
      }
      if (
        !/\(\s*(open-url|rickroll)\b/i.test(
          editorValue(expressionInput, expressionEditor),
        )
      ) {
        return;
      }
      pendingPopup = window.open("about:blank", "_blank");
      if (pendingPopup) {
        pendingPopup.opener = null;
      }
    }

    function openUrl(raw) {
      let target;
      try {
        target = new URL(raw, window.location.href);
      } catch {
        showLolNotice("URL invalide.");
        return;
      }
      if (target.protocol !== "http:" && target.protocol !== "https:") {
        showLolNotice("Seules les URL http(s) sont autorisées.");
        return;
      }

      if (pendingPopup) {
        try {
          pendingPopup.location.replace(target.href);
          pendingPopup = null;
          clearLolNotice();
          return;
        } catch {
          pendingPopup.close();
          pendingPopup = null;
        }
      }

      const popup = window.open(target.href, "_blank", "noopener,noreferrer");
      if (popup) {
        clearLolNotice();
        return;
      }

      const link = document.createElement("a");
      link.href = target.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Ouvrir l'onglet";
      showLolNotice("Le navigateur a bloqué l'ouverture. ", link);
    }

    function speak(text) {
      if (!("speechSynthesis" in window)) {
        showLolNotice("La synthèse vocale n'est pas disponible.");
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = "fr-FR";
      window.speechSynthesis.speak(utterance);
    }

    function playBeep(frequency = 440) {
      const AudioCtor = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtor) {
        showLolNotice("Web Audio n'est pas disponible.");
        return;
      }
      if (!playBeep.context) {
        playBeep.context = new AudioCtor();
      }
      const audio = playBeep.context;
      if (audio.state === "suspended") {
        audio.resume();
      }

      const now = audio.currentTime;
      const oscillator = audio.createOscillator();
      const gain = audio.createGain();
      oscillator.type = "sine";
      oscillator.frequency.value = Number(frequency) || 440;
      gain.gain.setValueAtTime(0.05, now);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.2);
      oscillator.connect(gain);
      gain.connect(audio.destination);
      oscillator.start(now);
      oscillator.stop(now + 0.2);
    }

    function vibrate(duration = 200) {
      if (!navigator.vibrate) {
        showLolNotice("La vibration n'est pas disponible sur cet appareil.");
        return;
      }
      const value = Math.max(20, Math.min(Number(duration) || 200, 1000));
      navigator.vibrate(value);
    }

    function launchConfetti() {
      const canvas = document.createElement("canvas");
      canvas.className = "sandbox-confetti";
      document.body.appendChild(canvas);
      const context = canvas.getContext("2d");
      if (!context) {
        canvas.remove();
        return;
      }

      const ratio = window.devicePixelRatio || 1;
      const width = window.innerWidth;
      const height = window.innerHeight;
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);

      const colors = [
        "#2457d6",
        "#f59e0b",
        "#ef4444",
        "#10b981",
        "#8b5cf6",
        "#ec4899",
      ];
      const particles = Array.from({ length: 160 }, () => ({
        x: Math.random() * width,
        y: -20 - Math.random() * height * 0.5,
        vx: (Math.random() - 0.5) * 2.2,
        vy: 2 + Math.random() * 3,
        size: 4 + Math.random() * 6,
        rotation: Math.random() * Math.PI,
        spin: (Math.random() - 0.5) * 0.2,
        color: colors[Math.floor(Math.random() * colors.length)],
      }));

      const started = performance.now();
      function frame(now) {
        if (now - started > 2600) {
          canvas.remove();
          return;
        }
        context.clearRect(0, 0, width, height);
        for (const particle of particles) {
          particle.x += particle.vx;
          particle.y += particle.vy;
          particle.vy += 0.06;
          particle.rotation += particle.spin;
          context.save();
          context.translate(particle.x, particle.y);
          context.rotate(particle.rotation);
          context.fillStyle = particle.color;
          context.fillRect(
            -particle.size / 2,
            -particle.size / 4,
            particle.size,
            particle.size / 2,
          );
          context.restore();
        }
        requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame);
    }

    function randomLol() {
      const effects = [
        launchConfetti,
        () => playBeep(880),
        () => {
          document.title = "LOL";
        },
        () => speak("LOL"),
      ];
      effects[Math.floor(Math.random() * effects.length)]();
      if (Math.random() < 0.5) {
        launchConfetti();
      }
    }

    function handleLolAction(message) {
      try {
        switch (message.action) {
          case "alert":
            window.alert(message.message ?? "");
            break;
          case "html":
            renderHtml(message.markup);
            break;
          case "clear-html":
            clearHtml();
            break;
          case "open-url":
            openUrl(message.url);
            break;
          case "set-title":
            document.title = message.title ?? document.title;
            break;
          case "confetti":
            launchConfetti();
            break;
          case "speak":
            speak(message.message ?? "");
            break;
          case "beep":
            playBeep(message.frequency);
            break;
          case "vibrate":
            vibrate(message.duration);
            break;
          case "rickroll":
            openUrl("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
            break;
          case "lol":
            randomLol();
            break;
          default:
            break;
        }
      } catch (error) {
        setInterpreterStatus(
          `Action web impossible : ${error instanceof Error ? error.message : error}`,
          "error",
        );
      }
    }

    function shellQuote(value) {
      return `"${value.replace(/["\\$`]/g, "\\$&")}"`;
    }

    function buildCommand() {
      const parts = ["uv run jsc2lsp schema.json", "-o", "schema.lsp"];

      if (prefixInput.value) {
        parts.push("--prefix", shellQuote(prefixInput.value));
      }

      if (runtimePrefixInput.value !== "jsc_") {
        parts.push(`--runtime-prefix=${runtimePrefixInput.value}`);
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
      exampleOutput.textContent = `${prefix}person->name`;
    }

    function defaultExpression() {
      const prefix = prefixInput.value;
      const runtime = runtimePrefixInput.value;
      return `(progn
  (princ "Accès direct : ")
  (princ (${prefix}person->name data))
  (princ "\\nComposé en une instruction : ")
  (princ (${prefix}person->location->city data))
  (princ "\\nComposé en deux instructions : ")
  (princ (${prefix}person:location->city (${prefix}person->location data)))
  (princ "\\nN-ième élément : ")
  (princ (${runtime}nth (${prefix}person->tags data) 1))
  (princ "\\nSous-propriété du N-ième élément : ")
  (princ (${prefix}person:previous_addresses->city
           (${runtime}nth (${prefix}person->previous_addresses data) 1)))
  (princ "\\n")
  nil
)`;
    }

    function refreshDefaultExpression() {
      if (!expressionEdited) {
        setEditorValue(expressionInput, expressionEditor, defaultExpression());
      }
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

    function moveLines(cm, direction) {
      const selections = cm.listSelections();
      if (selections.length !== 1) {
        return;
      }

      const selection = selections[0];
      const from = Math.min(selection.anchor.line, selection.head.line);
      const to = Math.max(selection.anchor.line, selection.head.line);
      if (direction < 0 && from === 0) {
        return;
      }
      if (direction > 0 && to === cm.lastLine()) {
        return;
      }

      const block = cm.getRange(
        { line: from, ch: 0 },
        { line: to, ch: cm.getLine(to).length },
      );

      cm.operation(() => {
        if (direction < 0) {
          const above = cm.getLine(from - 1);
          cm.replaceRange(
            `${block}\n${above}`,
            { line: from - 1, ch: 0 },
            { line: to, ch: cm.getLine(to).length },
            "+move",
          );
        } else {
          const below = cm.getLine(to + 1);
          cm.replaceRange(
            `${below}\n${block}`,
            { line: from, ch: 0 },
            { line: to + 1, ch: cm.getLine(to + 1).length },
            "+move",
          );
        }

        const delta = direction < 0 ? -1 : 1;
        cm.setSelection(
          { line: selection.anchor.line + delta, ch: selection.anchor.ch },
          { line: selection.head.line + delta, ch: selection.head.ch },
          { scroll: false },
        );
      });
    }

    async function setupEditors() {
      try {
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

        const common = {
          theme: "material-darker",
          lineNumbers: true,
          lineWrapping: true,
          matchBrackets: true,
          autoCloseBrackets: true,
          styleActiveLine: true,
          indentUnit: 2,
          tabSize: 2,
          lineWiseCopyCut: true,
          scrollPastEnd: true,
          showTrailingSpace: true,
          extraKeys: {
            "Ctrl-Enter": () => evaluateExpression(),
            "Cmd-Enter": () => evaluateExpression(),
            "Alt-Up": (cm) => moveLines(cm, -1),
            "Alt-Down": (cm) => moveLines(cm, 1),
            "Ctrl-/": "toggleComment",
            "Cmd-/": "toggleComment",
            "Ctrl-Shift-K": "deleteLine",
            "Cmd-Shift-K": "deleteLine",
          },
        };

        schemaEditor = window.CodeMirror.fromTextArea(schemaInput, {
          ...common,
          mode: { name: "javascript", json: true },
        });
        schemaEditor.getWrapperElement().classList.add("sandbox-cm-schema");

        dataEditor = window.CodeMirror.fromTextArea(dataInput, {
          ...common,
          mode: "text/x-common-lisp",
        });
        dataEditor.getWrapperElement().classList.add("sandbox-cm-data");

        expressionEditor = window.CodeMirror.fromTextArea(expressionInput, {
          ...common,
          mode: "text/x-common-lisp",
        });
        expressionEditor.getWrapperElement().classList.add("sandbox-cm-expression");
        expressionEditor.on("change", () => {
          if (!syncingEditor) {
            expressionEdited = true;
          }
        });

        if (output.tagName === "TEXTAREA") {
          outputEditor = window.CodeMirror.fromTextArea(output, {
            ...common,
            mode: "text/x-common-lisp",
            readOnly: true,
            cursorBlinkRate: -1,
            extraKeys: {
              "Ctrl-Enter": () => evaluateExpression(),
              "Cmd-Enter": () => evaluateExpression(),
            },
          });
          outputEditor.getWrapperElement().classList.add("sandbox-cm-output");
        }

        applyEditorTheme();
        const schemeObserver = new MutationObserver(applyEditorTheme);
        schemeObserver.observe(document.body, {
          attributes: true,
          attributeFilter: ["data-md-color-scheme"],
        });
        window
          .matchMedia?.("(prefers-color-scheme: dark)")
          ?.addEventListener?.("change", applyEditorTheme);

        requestAnimationFrame(() => {
          schemaEditor?.refresh();
          outputEditor?.refresh();
          dataEditor?.refresh();
          expressionEditor?.refresh();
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
          // Le manifeste change à chaque build de la roue : ne pas le mettre en
          // cache, sinon un ancien runtime peut rester chargé dans Pyodide.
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

    async function generate() {
      runButton.disabled = true;
      inlineGenerateButton.disabled = true;
      inlineGenerateButton.dataset.state = "loading";
      inlineGenerateLabel.textContent = "Génération…";
      copyButton.disabled = true;
      evalButton.disabled = true;
      const previousCode = interpreterCode;
      setInterpreterOutdated(false);
      interpreterCode = "";
      setOutput("");
      consoleOutput.textContent = "";
      consoleOutput.dataset.kind = "ready";
      clearStdout();
      clearHtml();
      clearLolNotice();
      setInterpreterStatus("En attente du code généré.", "ready");
      setStatus("Chargement de Pyodide…", "loading");

      try {
        const pyodide = await getPyodide();
        setStatus("Génération…", "loading");
        pyodide.globals.set(
          "schema_json",
          editorValue(schemaInput, schemaEditor),
        );
        pyodide.globals.set("prefix", prefixInput.value);
        pyodide.globals.set("runtime_prefix", runtimePrefixInput.value);
        pyodide.globals.set("include_runtime", runtimeInput.checked);
        pyodide.globals.set("include_schema", includeSchemaInput.checked);
        pyodide.globals.set(
          "generated_at",
          generatedAtInput.checked ? new Date().toISOString() : null,
        );

        const resultJson = await pyodide.runPythonAsync(`
import json
from jsonschema_to_autolisp import generate

schema = json.loads(schema_json)
options = dict(
    prefix=prefix,
    runtime_prefix=runtime_prefix,
    include_schema=include_schema,
    generated_at=generated_at,
    runtime_at_end=True,
)
output = generate(schema, include_runtime=include_runtime, **options)
interpreter = output if include_runtime else generate(
    schema,
    include_runtime=True,
    **options,
)
json.dumps({"output": output, "interpreter": interpreter})
`);
        const { output: code, interpreter } = JSON.parse(resultJson);
        const codeChanged = Boolean(previousCode) && previousCode !== interpreter;
        interpreterCode = interpreter;
        setOutput(code);
        const runtimeStale = !interpreterCode.includes(
          `(defun ${runtimePrefixInput.value}key_equal`,
        );
        if (runtimeStale) {
          setStatus(
            "Runtime obsolète détecté. Rechargez la page (Ctrl+F5) pour mettre à jour Pyodide.",
            "error",
          );
        }
        copyButton.disabled = !code;
        inlineGenerateButton.dataset.state = code ? "generated" : "idle";
        inlineGenerateLabel.textContent = code
          ? "Régénérer"
          : "Générer l'AutoLISP";
        const accessor = firstAccessor(code);
        const currentExpression = editorValue(
          expressionInput,
          expressionEditor,
        ).trim();
        if (!expressionEdited && !currentExpression && accessor) {
          setEditorValue(
            expressionInput,
            expressionEditor,
            `(${accessor} data)`,
          );
        }
        evalButton.disabled = !code;
        if (code && codeChanged) {
          consoleOutput.textContent =
            "Code régénéré. Exécutez à nouveau l'expression.";
          setInterpreterOutdated(true, "Code régénéré — exécutez à nouveau.");
        } else if (code) {
          consoleOutput.textContent = "Code chargé. Exécutez une expression.";
          setInterpreterOutdated(false);
          setInterpreterStatus("Prêt à exécuter.", "ready");
        }
        if (!runtimeStale) {
          setStatus("Génération terminée.", "ok");
        }
      } catch (error) {
        setOutput("");
        interpreterCode = "";
        setInterpreterOutdated(false);
        copyButton.disabled = true;
        evalButton.disabled = true;
        inlineGenerateButton.dataset.state = "idle";
        inlineGenerateLabel.textContent = "Générer l'AutoLISP";
        consoleOutput.textContent = "";
        setInterpreterStatus("Génération échouée.", "error");
        setStatus(conciseError(error), "error");
      } finally {
        runButton.disabled = false;
        inlineGenerateButton.disabled = false;
      }
    }

    async function evaluateExpression() {
      const code = interpreterCode || outputValue();
      if (!code) {
        setInterpreterStatus("Générez d'abord du code AutoLISP.", "error");
        return;
      }

      evalButton.disabled = true;
      setInterpreterOutdated(false);
      consoleOutput.textContent = "Exécution…";
      consoleOutput.dataset.kind = "ready";
      clearStdout();
      setInterpreterStatus("Exécution dans VeLisp…", "loading");
      preparePopup();
      const started = performance.now();

      try {
        const { result, stdout } = await runInWorker({
          code,
          data: editorValue(dataInput, dataEditor),
          expression: editorValue(expressionInput, expressionEditor),
        });
        const elapsed = Math.max(0, Math.round(performance.now() - started));
        showStdout(stdout);
        consoleOutput.textContent = result === "" ? "(nil)" : result;
        consoleOutput.dataset.kind = "ok";
        setInterpreterStatus(`Exécuté en ${elapsed} ms.`, "ok");
      } catch (error) {
        showStdout(error.stdout || "");
        consoleOutput.textContent = conciseError(error);
        consoleOutput.dataset.kind = "error";
        setInterpreterStatus("Échec de l'exécution.", "error");
      } finally {
        if (pendingPopup) {
          pendingPopup.close();
          pendingPopup = null;
        }
        evalButton.disabled = false;
      }
    }

    async function copyOutput() {
      const code = outputValue();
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
      prefixInput,
      runtimePrefixInput,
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
        refreshDefaultExpression();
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

    runtimeInput.addEventListener("change", updateRuntimeWarning);

    editorSettingsButton.addEventListener("click", (event) => {
      event.stopPropagation();
      const opening = themePanel.hidden;
      themePanel.hidden = !opening;
      editorSettingsButton.setAttribute("aria-expanded", String(opening));
      if (opening) {
        themeSelect.focus();
      }
    });

    themeSelect.addEventListener("change", () => {
      editorTheme = themeSelect.value;
      storeTheme(editorTheme);
      applyEditorTheme();
    });

    document.addEventListener("click", (event) => {
      if (themePanel.hidden) {
        return;
      }
      if (
        themePanel.contains(event.target) ||
        editorSettingsButton.contains(event.target)
      ) {
        return;
      }
      closeThemePanel();
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeThemePanel();
      }
    });

    runButton.addEventListener("click", generate);
    inlineGenerateButton.addEventListener("click", generate);
    copyButton.addEventListener("click", copyOutput);
    copyCommandButton.addEventListener("click", copyCommand);
    evalButton.addEventListener("click", evaluateExpression);
    interpreterRefreshButton?.addEventListener("click", evaluateExpression);
    htmlClose.addEventListener("click", clearHtml);
    stdoutClear?.addEventListener("click", clearStdout);
    updateCommand();
    updateExample();
    updateRuntimeWarning();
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
