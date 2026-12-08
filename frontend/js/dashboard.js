import { getHealth } from "./api.js";
import { initDevices, refreshDevices } from "./devices.js";
import { initFiles, refreshFiles, renderFiles } from "./files.js";
import { initUploads } from "./upload.js";
import { t } from "./theme.js";

let currentPage = "overview";
let checking = false;
let dashboardTimers = [];
let localAdministration = true;

function showToast(message, kind = "success") {
  const region = document.getElementById("toast-region");
  const item = document.createElement("div");
  item.className = `toast ${kind}`;
  item.textContent = message;
  region.append(item);
  window.setTimeout(() => item.remove(), 2600);
}

function updateAddress() {
  const address = window.location.host || window.location.hostname;
  for (const id of ["server-address", "connection-url-value", "settings-address"]) {
    const element = document.getElementById(id);
    if (element) element.textContent = address;
  }
}

async function updateHealth() {
  if (checking) return;
  checking = true;
  const status = document.getElementById("server-status");
  const note = document.getElementById("server-note");
  try {
    await getHealth();
    status.className = "stat-value server-online";
    status.textContent = `● ${t("serverOnline")}`;
    note.textContent = t("serverOnlineNote");
    window.dispatchEvent(new CustomEvent("localshare:server-health", { detail: { ok: true } }));
  } catch (error) {
    status.className = "stat-value server-offline";
    status.textContent = `● ${t("serverOffline")}`;
    note.textContent = error.message === "NETWORK_ERROR" ? t("serverOfflineNote") : error.message === "TIMEOUT" ? t("serverTimeout") : t("invalidResponse");
    window.dispatchEvent(new CustomEvent("localshare:server-health", { detail: { ok: false } }));
  } finally {
    checking = false;
  }
}

function setPage(page) {
  if (page === "devices" && !localAdministration) return;
  if (!document.getElementById(`page-${page}`)) return;
  currentPage = page;
  document.querySelectorAll(".page-view").forEach((section) => section.classList.toggle("is-visible", section.dataset.view === page));
  document.querySelectorAll("[data-page]").forEach((button) => {
    if (button.classList.contains("nav-item") || button.classList.contains("mobile-nav-item")) {
      button.classList.toggle("is-active", button.dataset.page === page);
    }
  });
  const navButton = document.querySelector(`.nav-item[data-page="${page}"]`);
  const label = navButton?.querySelector("[data-i18n]")?.dataset.i18n;
  const breadcrumbTitle = document.getElementById("breadcrumb-title");
  if (breadcrumbTitle && label) breadcrumbTitle.textContent = t(label);
  document.getElementById("breadcrumb-current").textContent = t("dashboard");
  history.replaceState(null, "", `#${page}`);
}

function initNavigation() {
  document.querySelectorAll("[data-page]").forEach((button) => button.addEventListener("click", () => setPage(button.dataset.page)));
  document.getElementById("global-search")?.addEventListener("focus", () => {
    if (currentPage !== "files") setPage("files");
  });
  document.getElementById("global-search")?.addEventListener("input", () => {
    if (currentPage !== "files") setPage("files");
  });
  window.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      document.getElementById("global-search")?.focus();
    }
  });
  const initial = window.location.hash.slice(1);
  if (["overview", "files", "transfers", "settings"].includes(initial) || (localAdministration && initial === "devices")) setPage(initial);
}

export function initDashboard({ remote = false } = {}) {
  localAdministration = !remote;
  updateAddress();
  initNavigation();
  initFiles();
  initUploads(() => {});
  if (!remote) initDevices();
  document.getElementById("copy-address")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(window.location.origin);
      showToast(t("addressCopied"));
    } catch {
      showToast(t("copyFailed"), "error");
    }
  });
  updateHealth();
  refreshFiles();
  startPolling(remote);

  window.addEventListener("localshare:language", () => {
    renderFiles();
    updateHealth();
    if (!remote) refreshDevices();
    const active = document.querySelector(`.nav-item[data-page="${currentPage}"] [data-i18n]`);
    if (active) document.getElementById("breadcrumb-title").textContent = t(active.dataset.i18n);
    document.getElementById("breadcrumb-current").textContent = t("dashboard");
    updateAddress();
  });
}

function startPolling(remote) {
  if (dashboardTimers.length) return;
  dashboardTimers.push(window.setInterval(() => {
    if (document.visibilityState !== "visible") return;
    updateHealth();
    refreshFiles();
  }, 30000));
  if (!remote) dashboardTimers.push(window.setInterval(() => {
    if (document.visibilityState === "visible" && ["devices", "settings"].includes(currentPage)) refreshDevices();
  }, 10000));
}

export function resumeDashboard({ remote = false } = {}) {
  updateHealth();
  refreshFiles();
  startPolling(remote);
}

export function stopDashboard() {
  dashboardTimers.forEach(window.clearInterval);
  dashboardTimers = [];
}
