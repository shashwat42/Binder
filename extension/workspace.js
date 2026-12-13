import { ACCEPT, MAX_OPEN_FILES, sizeLabel } from "./formats.js";
import { validateFile } from "./files.js";
import notices from "./notices.js";

const $ = id => document.getElementById(id);
const files = [];
let current = null, port = null, frame = null, night = false, generation = 0, failed = false;
let opening = Promise.resolve();

$("picker").accept = ACCEPT;
$("notices").textContent = notices;
const status = text => { $("status").textContent = text; };
const send = value => { if (port) port.postMessage(value); };

function listFiles() {
  $("files").replaceChildren();
  $("file-count").textContent = String(files.length);
  for (const item of files) {
    const row = document.createElement("li"), button = document.createElement("button");
    const type = document.createElement("span"), label = document.createElement("span");
    const name = document.createElement("strong"), detail = document.createElement("small");
    type.className = "file-type"; type.textContent = item.format.ext.toUpperCase();
    label.className = "file-label"; name.textContent = item.file.name;
    detail.textContent = `${item.format.label} · ${sizeLabel(item.file.size)}`;
    button.title = item.file.name; button.setAttribute("aria-current", String(item === current));
    button.addEventListener("click", () => show(item));
    label.append(name, detail); button.append(type, label); row.append(button); $("files").append(row);
  }
}

function stopPreview() {
  generation++;
  if (port) port.close();
  port = null; frame = null;
  failed = false;
  $("document").replaceChildren();
  $("page-form").hidden = true;
  $("search").hidden = true; $("query").value = ""; $("matches").textContent = "";
}

function rendererMessage(event, session) {
  if (session !== generation || !current) return;
  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type === "ready") { if (!failed && $("status").textContent === "Opening local preview…") status("Local preview · files stay in this tab"); return; }
  if (data.type === "shortcut" && data.value === "find") { openSearch(); return; }
  if (data.type === "shortcut" && data.value === "open") { pick(); return; }
  if (data.type === "notice" && typeof data.message === "string" && data.message.length < 300) { status(data.message); return; }
  if (data.type !== "event" || typeof data.value !== "string" || data.value.length > 65536) return;
  const value = data.value;
  const page = /^page (\d{1,7}) (\d{1,7})$/.exec(value);
  if (page && +page[1] >= 1 && +page[2] >= +page[1] && +page[2] <= 1000000) {
    $("page-form").hidden = false; $("page-number").value = page[1];
    $("page-number").max = page[2]; $("page-total").textContent = `of ${page[2]}`;
  }
  const matches = /^(\d{1,9}) (\d{1,9}) [01]$/.exec(value);
  if (matches) $("matches").textContent = `${matches[1]} of ${matches[2]}`;
  if (value === "failed") { failed = true; status("This file could not be previewed. You can save the original or choose another file."); }
  if (value === "elsewhere") status("Use Save original to open this file in another application.");
  if (value === "simple") status("Android’s simple PDF fallback is unavailable in Firefox. Try a different PDF or save the original.");
}

function show(item) {
  if (item === current && frame) return;
  stopPreview(); current = item; night = false;
  $("welcome").hidden = true; $("document").hidden = false;
  $("tools").hidden = false; $("view-controls").hidden = false;
  $("filename").textContent = item.file.name; document.title = `${item.file.name} — Binder`;
  $("filedetail").textContent = `${item.format.label} · ${sizeLabel(item.file.size)} · local file`;
  $("search-toggle").disabled = !item.format.search; $("night").disabled = !item.format.night;
  $("night").setAttribute("aria-pressed", "false"); $("zoom").value = "100";
  status("Opening local preview…");
  const session = generation;
  frame = document.createElement("iframe"); frame.title = `${item.format.label} preview: ${item.file.name}`;
  frame.setAttribute("sandbox", "allow-scripts");
  const params = new URLSearchParams({ name: item.file.name, ext: item.format.ext, night: "0", type: "100" });
  frame.src = `viewer/${item.format.viewer}.html?${params}`;
  const target = frame;
  frame.addEventListener("load", () => {
    if (session !== generation || target !== frame) return;
    const channel = new MessageChannel(); port = channel.port1;
    port.onmessage = event => rendererMessage(event, session);
    port.start();
    // The viewer has an opaque origin; its exact Window and transferred port identify it.
    target.contentWindow.postMessage({ type: "binder:init", file: item.file }, "*", [channel.port2]);
  }, { once: true });
  $("document").append(frame); listFiles();
}

async function addFiles(picked) {
  let rejected = 0;
  for (const file of picked.slice(0, MAX_OPEN_FILES + 1)) {
    if (files.length >= MAX_OPEN_FILES) { status("You can open up to 20 files in this tab. Close a document first."); break; }
    try {
      const format = await validateFile(file);
      const existing = files.find(item => item.file.name === file.name && item.file.size === file.size && item.file.lastModified === file.lastModified);
      const item = existing || { file, format };
      if (!existing) files.push(item);
      show(item);
    } catch (error) { rejected++; status(`${file.name}: ${error.message}`); }
  }
  listFiles();
  if (rejected && picked.length > 1) status(`${rejected} file(s) could not be opened. Unsupported formats and oversized files were skipped.`);
}

function queueFiles(picked) { opening = opening.then(() => addFiles(Array.from(picked))).catch(() => status("Could not open those files. Please try again.")); }
function pick() { $("picker").click(); }
$("open").addEventListener("click", pick); $("welcome-open").addEventListener("click", pick);
$("picker").addEventListener("change", event => { queueFiles(event.target.files); event.target.value = ""; });
$("close").addEventListener("click", () => {
  if (!current) return;
  const at = files.indexOf(current); files.splice(at, 1); stopPreview(); current = null;
  if (files.length) show(files[Math.min(at, files.length - 1)]);
  else {
    $("welcome").hidden = false; $("document").hidden = true; $("tools").hidden = true; $("view-controls").hidden = true;
    $("filename").textContent = "Your documents, within reach."; $("filedetail").textContent = "A familiar place for your files.";
    document.title = "Binder — local documents"; status("Workspace cleared. Ready when you are.");
  }
  listFiles(); $("open").focus();
});
$("save").addEventListener("click", () => {
  if (!current) return;
  const url = URL.createObjectURL(current.file), link = document.createElement("a");
  link.href = url; link.download = current.file.name; document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
});
function openSearch() {
  if (!current || !current.format.search) return;
  $("search").hidden = false; $("query").focus(); $("query").select();
}
$("search-toggle").addEventListener("click", openSearch);
$("query").addEventListener("input", () => send({ type: "command", value: "q" + $("query").value }));
$("search").addEventListener("submit", event => { event.preventDefault(); send({ type: "command", value: "n" }); });
$("previous-match").addEventListener("click", () => send({ type: "command", value: "p" }));
$("search-close").addEventListener("click", () => { send({ type: "command", value: "c" }); $("search").hidden = true; $("search-toggle").focus(); });
$("night").addEventListener("click", () => { night = !night; $("night").setAttribute("aria-pressed", String(night)); send({ type: "command", value: night ? "i1" : "i0" }); });
$("page-form").addEventListener("submit", event => {
  event.preventDefault(); const value = Number($("page-number").value);
  if (Number.isInteger(value) && value >= 1 && value <= Number($("page-number").max)) send({ type: "command", value: "g" + value });
});
$("zoom").addEventListener("change", () => send({ type: "zoom", value: Number($("zoom").value) }));
window.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "o") { event.preventDefault(); pick(); }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "f" && current?.format.search) { event.preventDefault(); openSearch(); }
  if (event.key === "Escape" && !$("search").hidden) $("search-close").click();
});
let dragging = 0;
window.addEventListener("dragenter", event => { if (event.dataTransfer.types.includes("Files")) { event.preventDefault(); dragging++; $("drop-overlay").hidden = false; } });
window.addEventListener("dragover", event => { if (event.dataTransfer.types.includes("Files")) { event.preventDefault(); event.dataTransfer.dropEffect = "copy"; } });
window.addEventListener("dragleave", () => { if (--dragging <= 0) { dragging = 0; $("drop-overlay").hidden = true; } });
window.addEventListener("drop", event => { event.preventDefault(); dragging = 0; $("drop-overlay").hidden = true; if (event.dataTransfer.files.length) queueFiles(event.dataTransfer.files); });
$("about").addEventListener("click", () => $("about-dialog").showModal());
$("about-close").addEventListener("click", () => $("about-dialog").close());
window.addEventListener("pagehide", stopPreview);
