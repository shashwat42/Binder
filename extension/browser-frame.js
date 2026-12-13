"use strict";

// Runs only in a manifest-sandboxed renderer, without browser extension APIs.
const scriptList = JSON.parse(document.currentScript.dataset.scripts);
let activePort = null, documentUrl = null;
const tell = value => activePort?.postMessage(value);

function adapt(file) {
  const emit = message => tell({ type: "event", value: String(message) });
  window.vwDocUrl = () => documentUrl;
  window.vwFetchDoc = kind => (kind === "text" ? file.text() : file.arrayBuffer()).then(value => window.vwShowBusy(value, file.size));
  window.vwOpenTextPages = async () => {
    let offset = 0, decoder = null;
    return { next: async () => {
      const end = Math.min(offset + window.VW_TEXT_PAGE, file.size);
      const bytes = new Uint8Array(await file.slice(offset, end).arrayBuffer());
      offset = end;
      if (!decoder) decoder = window.vwDecoder(window.vwEncodingOf(bytes));
      const done = offset >= file.size;
      return { text: decoder.decode(bytes, { stream: !done }), bytes: bytes.byteLength, done };
    } };
  };
  window.vwOfferAddress = () => tell({ type: "notice", message: "External links are disabled in local preview." });
  window.vwAppPort = { postMessage: emit };
  const waiting = window.vwAppPortWaiters; window.vwAppPortWaiters = [];
  waiting.forEach(callback => callback());
}

async function boot(file) {
  documentUrl = URL.createObjectURL(file);
  for (const spec of scriptList) {
    if (spec.nomodule) continue;
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = spec.src; if (spec.type) script.type = spec.type;
      script.onload = resolve; script.onerror = () => reject(new Error("A bundled renderer could not load."));
      document.body.append(script);
    });
    if (spec.src === "app.js") adapt(file);
    if (spec.src === "browser-pdf-lib.js") {
      if (!window.binderPdfReady) throw new Error("The packaged PDF library could not initialize.");
      await window.binderPdfReady;
    }
  }
  tell({ type: "ready" });
}

window.addEventListener("message", event => {
  if (activePort || event.source !== parent || event.origin !== location.origin || event.data?.type !== "binder:init" || !(event.data.file instanceof File) || event.ports.length !== 1) return;
  const file = event.data.file;
  if (file.size <= 0 || file.size > 64 * 1024 * 1024) return;
  activePort = event.ports[0]; activePort.start();
  activePort.onmessage = message => {
    const data = message.data;
    if (!data || typeof data !== "object") return;
    if (data.type === "command" && typeof data.value === "string" && /^(q[^\r\n]{0,500}|[npc]|g\d{1,7}|i[01])$/.test(data.value) && window.vwCommand) window.vwCommand(data.value);
    if (data.type === "zoom" && [75, 100, 125, 150].includes(data.value)) document.documentElement.style.zoom = String(data.value / 100);
  };
  boot(file).catch(() => {
    document.getElementById("vw-status").textContent = "Could not start this local preview. Try another file.";
    tell({ type: "event", value: "failed" });
  });
});
document.addEventListener("click", event => {
  const unlock = event.target.closest?.(".vw-ask-row .vw-ask-btn");
  if (unlock && unlock.form?.querySelector("#vw-pw")) {
    // Firefox suppresses native submit events in a sandbox without allow-forms.
    // Dispatch only the renderer's password callback; actual form navigation stays forbidden.
    event.preventDefault();
    unlock.form.dispatchEvent(new Event("submit", { cancelable: true }));
    return;
  }
  const link = event.target.closest?.("a[href]");
  if (link && !link.getAttribute("href").startsWith("#")) {
    event.preventDefault(); event.stopImmediatePropagation();
    tell({ type: "notice", message: "External links are disabled in local preview." });
  }
}, true);
document.addEventListener("keydown", event => {
  if (event.key === "Enter" && event.target.id === "vw-pw" && event.target.form) {
    event.preventDefault();
    event.target.form.dispatchEvent(new Event("submit", { cancelable: true }));
    return;
  }
  if (!(event.ctrlKey || event.metaKey)) return;
  const key = event.key.toLowerCase();
  if (key === "f" || key === "o") {
    event.preventDefault();
    tell({ type: "shortcut", value: key === "f" ? "find" : "open" });
  }
});
window.addEventListener("pagehide", () => {
  if (documentUrl) URL.revokeObjectURL(documentUrl);
  if (window.binderPdfWorkerUrl) URL.revokeObjectURL(window.binderPdfWorkerUrl);
  activePort?.close();
});
