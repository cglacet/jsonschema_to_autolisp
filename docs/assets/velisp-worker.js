/*
 * VeLisp Web Worker.
 *
 * Reçoit le code AutoLISP généré, les données et une expression. Chaque
 * exécution crée un interpréteur neuf : pas d'état partagé entre les essais.
 * Le bundle VeLisp est distribué sous GPL-3.0-or-later ; voir
 * velisp.LICENSE.txt et https://github.com/cglacet/velisp.
 */

/* global VeLispBrowser */
importScripts("velisp.min.js");

function lispString(value) {
  return `"${value
    .replace(/\\/g, "\\\\")
    .replace(/"/g, '\\"')
    .replace(/\r/g, "\\r")
    .replace(/\n/g, "\\n")}"`;
}

function evaluate(message) {
  const interpreter = VeLispBrowser.createInterpreter();
  interpreter.eval(message.code);

  if (message.data && message.data.trim()) {
    interpreter.eval(`(setq data (read ${lispString(message.data)}))`);
  }

  const result = interpreter.eval(message.expression || "data");
  return String(result);
}

self.addEventListener("message", (event) => {
  const message = event.data || {};
  try {
    self.postMessage({
      id: message.id,
      ok: true,
      result: evaluate(message),
    });
  } catch (error) {
    self.postMessage({
      id: message.id,
      ok: false,
      error: error instanceof Error ? error.message : String(error),
    });
  }
});
