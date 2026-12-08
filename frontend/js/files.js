import { downloadFile, getDownloadUrl, getFiles } from "./api.js";
import { requiresDeviceCredential } from "./auth.js";
import { t } from "./theme.js";

let files = [];
let searchTerm = "";
let sortBy = "name";
let fileView = "list";
let loadError = false;
let fileAccessDenied = false;
let searchTimer = 0;

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let index = 0;
  while (value >= 1024 && index < units.length - 1) { value /= 1024; index += 1; }
  return `${new Intl.NumberFormat(document.documentElement.lang === "fa" ? "fa-IR" : "en-US", { maximumFractionDigits: 1 }).format(value)} ${units[index]}`;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(document.documentElement.lang === "fa" ? "fa-IR" : "en-US", { dateStyle: "medium" }).format(date);
}

function extension(name) {
  const dot = name.lastIndexOf(".");
  return dot > -1 && dot < name.length - 1 ? name.slice(dot + 1).toUpperCase().slice(0, 5) : "FILE";
}

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function makeGlyph(file) { return make("span", "file-glyph", extension(file.name)); }

function makeDownload(file) {
  const link = make("a", "download-link", "↓");
  link.href = getDownloadUrl(file.id);
  link.setAttribute("download", file.name);
  link.setAttribute("aria-label", `${t("download")}: ${file.name}`);
  link.title = t("download");
  if (requiresDeviceCredential()) link.addEventListener("click", async (event) => {
    event.preventDefault();
    link.setAttribute("aria-busy", "true");
    try {
      await downloadFile(file.id, file.name);
    } catch (error) {
      if (error.message === "DOWNLOAD_CANCELLED") return;
      const region = document.getElementById("toast-region");
      const item = make("div", "toast error", t(error.message === "FILE_NOT_FOUND" ? "downloadMissing" : "downloadFailed"));
      region.append(item);
      window.setTimeout(() => item.remove(), 3600);
    } finally { link.removeAttribute("aria-busy"); }
  });
  return link;
}

function sortedFiltered() {
  const query = searchTerm.trim().toLocaleLowerCase();
  const result = files.filter((file) => !query || file.name.toLocaleLowerCase().includes(query));
  return result.sort((a, b) => {
    if (sortBy === "size") return b.size - a.size || a.name.localeCompare(b.name);
    if (sortBy === "date") return new Date(b.uploaded_at || 0) - new Date(a.uploaded_at || 0);
    return a.name.localeCompare(b.name, document.documentElement.lang === "fa" ? "fa" : "en", { sensitivity: "base" });
  });
}

function renderEmpty(container, title, description) {
  const empty = make("div", "empty-state");
  empty.append(make("span", "empty-icon", "▤"), make("strong", "", title), make("p", "", description));
  container.replaceChildren(empty);
}

function renderRecent() {
  const target = document.getElementById("recent-files");
  if (!target) return;
  if (loadError) { renderEmpty(target, t("loadingError"), t(fileAccessDenied ? "filePairingRequired" : "serverOfflineNote")); return; }
  const recent = [...files].sort((a, b) => new Date(b.uploaded_at || 0) - new Date(a.uploaded_at || 0)).slice(0, 5);
  if (!recent.length) { renderEmpty(target, t("emptyFiles"), t("emptyFilesHint")); return; }
  const fragment = document.createDocumentFragment();
  recent.forEach((file) => {
    const row = make("div", "recent-file");
    row.append(makeGlyph(file));
    const name = make("div", "file-name-block");
    name.append(make("strong", "", file.name), make("small", "", formatDate(file.uploaded_at)));
    row.append(name, make("span", "file-detail", extension(file.name)), make("span", "file-detail", formatBytes(file.size)), makeDownload(file));
    fragment.append(row);
  });
  target.replaceChildren(fragment);
}

function addFileRow(container, file, grid = false) {
  const row = make("div", "file-row");
  const name = make("div", "file-name-block");
  name.append(make("strong", "", file.name));
  row.append(makeGlyph(file), name, make("span", "file-type", extension(file.name)), make("span", "file-size", formatBytes(file.size)), make("span", "file-date", formatDate(file.uploaded_at)), makeDownload(file));
  if (grid) row.setAttribute("aria-label", file.name);
  container.append(row);
}

function renderFileList() {
  const container = document.getElementById("file-list");
  if (!container) return;
  container.className = `file-list ${fileView}-mode`;
  if (loadError) { renderEmpty(container, t("loadingError"), t(fileAccessDenied ? "filePairingRequired" : "serverOfflineNote")); return; }
  const visible = sortedFiltered();
  if (!visible.length) {
    renderEmpty(container, searchTerm ? t("noMatches") : t("emptyFiles"), searchTerm ? t("emptySearch") : t("emptyFilesHint"));
    return;
  }
  if (fileView === "list") {
    const header = make("div", "file-row file-header");
    header.append(make("span", ""), make("span", "file-name-cell", t("fileName")), make("span", "file-type", t("type")), make("span", "file-size", t("size")), make("span", "file-date", t("date")), make("span", ""));
    container.replaceChildren(header);
  } else container.replaceChildren();
  visible.forEach((file) => addFileRow(container, file, fileView === "grid"));
}

function renderCounts() {
  const count = new Intl.NumberFormat(document.documentElement.lang === "fa" ? "fa-IR" : "en-US").format(files.length);
  const plural = files.length === 1 ? t("fileCount") : t("fileCountPlural");
  const total = document.getElementById("file-total");
  if (total) total.textContent = loadError ? "—" : `${count} ${plural}`;
  const badge = document.getElementById("nav-file-count");
  if (badge) badge.textContent = loadError ? "—" : count;
}

export function renderFiles() {
  renderRecent();
  renderFileList();
  renderCounts();
}

export async function refreshFiles() {
  try {
    files = await getFiles();
    loadError = false;
    fileAccessDenied = false;
  } catch (error) {
    loadError = true;
    fileAccessDenied = error.status === 401 || error.status === 403;
    console.error("LocalShare file list request failed", error);
  }
  renderFiles();
  return !loadError;
}

export function initFiles() {
  const scheduleSearchRender = () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(renderFileList, 90);
  };
  document.getElementById("file-search")?.addEventListener("input", (event) => { searchTerm = event.target.value; scheduleSearchRender(); });
  document.getElementById("global-search")?.addEventListener("input", (event) => {
    searchTerm = event.target.value;
    const field = document.getElementById("file-search");
    if (field) field.value = searchTerm;
    scheduleSearchRender();
  });
  document.getElementById("file-sort")?.addEventListener("change", (event) => { sortBy = event.target.value; renderFileList(); });
  document.querySelectorAll("[data-file-view]").forEach((button) => button.addEventListener("click", () => {
    fileView = button.dataset.fileView;
    document.querySelectorAll("[data-file-view]").forEach((item) => item.classList.toggle("is-selected", item === button));
    renderFileList();
  }));
  window.addEventListener("localshare:language", renderFiles);
}
