import { getFileAuthorization, getUploadUrl } from "./api.js";
import { clearDeviceCredential } from "./auth.js";
import { formatBytes, refreshFiles } from "./files.js";
import { t } from "./theme.js";

let queue = [];
let queueHead = 0;
let history = [];
let isProcessing = false;
let renderScheduled = false;
let onChange = () => {};
const HISTORY_LIMIT = 50;

function id() { return globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`; }

function toast(message, kind = "success") {
  const region = document.getElementById("toast-region");
  const item = document.createElement("div");
  item.className = `toast ${kind}`;
  item.textContent = message;
  region.append(item);
  window.setTimeout(() => item.remove(), 3600);
}

function statusText(item) {
  if (item.status === "uploading") return `${t("uploading")} ${item.progress}%`;
  if (item.status === "done") return t("completed");
  if (item.status === "failed") return t("failed");
  return t("queued");
}

function remember(item) {
  history.push({
    ...item,
    file: { name: item.file.name, size: item.file.size },
  });
  if (history.length > HISTORY_LIMIT) history.splice(0, history.length - HISTORY_LIMIT);
}

function renderQueue() {
  const target = document.getElementById("upload-queue");
  if (!target) return;
  const fragment = document.createDocumentFragment();
  const active = queue.slice(queueHead, queueHead + 6);
  const recentCount = 6 - active.length;
  const recent = recentCount ? history.slice(-recentCount) : [];
  [...recent, ...active].forEach((item) => {
    const row = document.createElement("div");
    row.className = "queue-item";
    const ext = item.file.name.includes(".") ? item.file.name.split(".").pop().slice(0, 5).toUpperCase() : "FILE";
    const glyph = document.createElement("span"); glyph.className = "file-glyph"; glyph.textContent = ext;
    const main = document.createElement("div"); main.className = "queue-main";
    const title = document.createElement("div"); title.className = "queue-name";
    const filename = document.createElement("span"); filename.textContent = item.file.name;
    const size = document.createElement("span"); size.textContent = formatBytes(item.file.size);
    title.append(filename, size);
    const meta = document.createElement("div"); meta.className = "queue-meta"; meta.textContent = item.error || (item.status === "uploading" ? `${formatBytes(item.loaded)} ${t("bytesSent")}` : "");
    main.append(title, meta);
    if (item.status === "uploading") {
      const track = document.createElement("div"); track.className = "progress-track";
      track.setAttribute("role", "progressbar");
      track.setAttribute("aria-label", `${t("uploading")}: ${item.file.name}`);
      track.setAttribute("aria-valuemin", "0");
      track.setAttribute("aria-valuemax", "100");
      track.setAttribute("aria-valuenow", String(item.progress));
      const bar = document.createElement("span"); bar.style.width = `${item.progress}%`; track.append(bar); main.append(track);
    }
    const status = document.createElement("span"); status.className = `queue-status ${item.status === "done" ? "success" : item.status === "failed" ? "failure" : ""}`; status.textContent = statusText(item);
    row.append(glyph, main, status); fragment.append(row);
  });
  target.replaceChildren(fragment);
}

function renderTransfers() {
  const target = document.getElementById("transfer-list");
  if (!target) return;
  const active = queue.slice(queueHead, queueHead + HISTORY_LIMIT).filter((item) => item.status === "queued" || item.status === "uploading");
  const records = [...history, ...active].slice(-HISTORY_LIMIT).reverse();
  if (!records.length) {
    const empty = document.createElement("div"); empty.className = "empty-state compact-empty";
    const icon = document.createElement("span"); icon.className = "empty-icon"; icon.textContent = "⇄";
    const title = document.createElement("strong"); title.textContent = t("noTransfers");
    const copy = document.createElement("p"); copy.textContent = t("noTransfersHint");
    empty.append(icon, title, copy); target.replaceChildren(empty); return;
  }
  const fragment = document.createDocumentFragment();
  records.forEach((record) => {
    const row = document.createElement("div"); row.className = "transfer-row";
    const glyph = document.createElement("span"); glyph.className = "file-glyph"; glyph.textContent = record.file.name.includes(".") ? record.file.name.split(".").pop().slice(0, 5).toUpperCase() : "FILE";
    const name = document.createElement("div"); name.className = "file-name-block";
    const strong = document.createElement("strong"); strong.textContent = record.file.name;
    const small = document.createElement("small");
    small.textContent = record.status === "done" ? t("sessionCompleted") : record.status === "failed" ? record.error : record.status === "uploading" ? `${formatBytes(record.loaded)} ${t("bytesSent")}` : t("queued");
    name.append(strong, small);
    if (record.status === "uploading") {
      const track = document.createElement("div"); track.className = "progress-track";
      track.setAttribute("role", "progressbar");
      track.setAttribute("aria-label", `${t("uploading")}: ${record.file.name}`);
      track.setAttribute("aria-valuemin", "0");
      track.setAttribute("aria-valuemax", "100");
      track.setAttribute("aria-valuenow", String(record.progress));
      const bar = document.createElement("span"); bar.style.width = `${record.progress}%`; track.append(bar); name.append(track);
    }
    const state = document.createElement("span"); state.className = `transfer-state ${record.status === "failed" ? "failure" : ""}`;
    state.textContent = record.status === "done" ? t("completed") : record.status === "failed" ? t("failed") : record.status === "uploading" ? `${t("uploading")} ${record.progress}%` : t("queued");
    const meta = document.createElement("span"); meta.className = "transfer-meta"; meta.textContent = formatBytes(record.file.size);
    row.append(glyph, name, state, meta); fragment.append(row);
  });
  target.replaceChildren(fragment);
}

function notifyChange() {
  if (renderScheduled) return;
  renderScheduled = true;
  const render = () => {
    renderScheduled = false;
    renderQueue();
    renderTransfers();
    onChange();
  };
  if (typeof window.requestAnimationFrame === "function") window.requestAnimationFrame(render);
  else window.setTimeout(render, 16);
}

function uploadOne(item) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    const form = new FormData();
    form.append("file", item.file, item.file.name);
    item.status = "uploading";
    item.loaded = 0;
    item.progress = 0;
    notifyChange();
    xhr.open("POST", getUploadUrl());
    xhr.setRequestHeader("Accept", "application/json");
    const authorization = getFileAuthorization(getUploadUrl());
    if (authorization.Authorization) xhr.setRequestHeader("Authorization", authorization.Authorization);
    xhr.upload.addEventListener("progress", (event) => {
      if (!event.lengthComputable || !event.total) return;
      item.loaded = Math.min(event.loaded, item.file.size);
      item.progress = Math.min(99, Math.round(event.loaded / event.total * 100));
      notifyChange();
    });
    xhr.addEventListener("load", async () => {
      let payload;
      try { payload = JSON.parse(xhr.responseText); } catch { payload = null; }
      if ((xhr.status === 401 || xhr.status === 403) && authorization.Authorization) {
        clearDeviceCredential();
        window.dispatchEvent(new CustomEvent("localshare:device-unauthorized"));
      }
      if (xhr.status >= 200 && xhr.status < 300 && payload && typeof payload.id === "string") {
        item.status = "done";
        item.loaded = item.file.size;
        item.progress = 100;
        remember(item);
        toast(`${t("uploadSuccess")}: ${item.file.name}`);
        resolve(true);
      } else {
        item.status = "failed";
        item.error = payload?.detail || `${t("uploadFailed")} (${xhr.status || t("unknownError")})`;
        remember(item);
        toast(`${t("uploadFailed")}: ${item.file.name}`, "error");
        resolve(false);
      }
      notifyChange();
    });
    xhr.addEventListener("error", () => {
      item.status = "failed"; item.error = t("serverOfflineNote"); remember(item);
      toast(`${t("uploadFailed")}: ${item.file.name}`, "error"); notifyChange(); resolve(false);
    });
    xhr.addEventListener("abort", () => {
      item.status = "failed"; item.error = t("uploadFailed"); remember(item); notifyChange(); resolve(false);
    });
    xhr.send(form);
  });
}

async function processQueue() {
  if (isProcessing) return;
  isProcessing = true;
  let uploadedAny = false;
  try {
    while (queueHead < queue.length) {
      const item = queue[queueHead];
      if (item.status === "queued") uploadedAny = (await uploadOne(item)) || uploadedAny;
      queueHead += 1;
      notifyChange();
    }
  } finally {
    if (queueHead) queue.splice(0, queueHead);
    queueHead = 0;
    isProcessing = false;
  }
  if (uploadedAny) await refreshFiles();
  if (queueHead < queue.length) processQueue();
}

export function enqueueFiles(fileList) {
  const selected = Array.from(fileList || []);
  if (!selected.length) { toast(t("noFilesSelected"), "error"); return; }
  queue.push(...selected.map((file) => ({ id: id(), file, status: "queued", loaded: 0, progress: 0 })));
  notifyChange();
  processQueue();
}

export function initUploads(refreshDashboard) {
  onChange = refreshDashboard;
  const picker = document.getElementById("file-picker");
  const zone = document.getElementById("drop-zone");
  document.querySelectorAll('[data-action="choose-files"]').forEach((button) => button.addEventListener("click", () => picker.click()));
  picker.addEventListener("change", () => { enqueueFiles(picker.files); picker.value = ""; });
  zone.addEventListener("click", () => picker.click());
  zone.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); picker.click(); } });
  ["dragenter", "dragover"].forEach((type) => zone.addEventListener(type, (event) => { event.preventDefault(); zone.classList.add("is-dragover"); }));
  ["dragleave", "drop"].forEach((type) => zone.addEventListener(type, (event) => { event.preventDefault(); zone.classList.remove("is-dragover"); }));
  zone.addEventListener("drop", (event) => enqueueFiles(event.dataTransfer.files));
  window.addEventListener("localshare:language", notifyChange);
  renderQueue(); renderTransfers();
}
