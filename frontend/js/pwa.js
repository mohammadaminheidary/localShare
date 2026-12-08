import { t } from "./theme.js";

let deferredInstallPrompt = null;
let serverAvailable = null;

function isStandalone() {
  return window.matchMedia?.("(display-mode: standalone)").matches || navigator.standalone === true;
}

function setInstallState() {
  const state = document.getElementById("pwa-install-state");
  const installButton = document.getElementById("install-app");
  const secureNote = document.getElementById("install-secure-note");
  if (secureNote) secureNote.hidden = Boolean(window.isSecureContext);
  if (isStandalone()) {
    if (state) state.textContent = t("installStandalone");
    if (installButton) installButton.hidden = true;
  } else if (deferredInstallPrompt) {
    if (state) state.textContent = t("installReady");
    if (installButton) installButton.hidden = false;
  } else {
    if (state) state.textContent = t(window.isSecureContext ? "installUnsupported" : "installNeedsSecure");
    if (installButton) installButton.hidden = true;
  }
}

function updateNetworkBanner() {
  const banner = document.getElementById("network-banner");
  const message = document.getElementById("network-banner-text");
  if (!banner || !message) return;
  if (!navigator.onLine) {
    message.textContent = t("browserOfflineShell");
    banner.hidden = false;
  } else if (serverAvailable === false) {
    message.textContent = t("serverUnavailableOnline");
    banner.hidden = false;
  } else {
    banner.hidden = true;
  }
}

async function registerServiceWorker() {
  if (!window.isSecureContext || !("serviceWorker" in navigator)) return;
  try {
    await navigator.serviceWorker.register("/sw.js", { scope: "/", updateViaCache: "none" });
  } catch {
    // HTTP LAN origins are not secure contexts in most browsers; the online app still works.
  }
}

export function initializePwa() {
  registerServiceWorker();
  setInstallState();
  updateNetworkBanner();

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    deferredInstallPrompt = event;
    setInstallState();
  });
  window.addEventListener("appinstalled", () => {
    deferredInstallPrompt = null;
    setInstallState();
  });
  window.matchMedia?.("(display-mode: standalone)").addEventListener?.("change", setInstallState);
  window.addEventListener("online", updateNetworkBanner);
  window.addEventListener("offline", updateNetworkBanner);
  window.addEventListener("localshare:server-health", (event) => {
    serverAvailable = Boolean(event.detail?.ok);
    updateNetworkBanner();
  });
  window.addEventListener("localshare:language", () => { setInstallState(); updateNetworkBanner(); });

  document.getElementById("install-app")?.addEventListener("click", async () => {
    if (!deferredInstallPrompt || isStandalone()) return;
    const prompt = deferredInstallPrompt;
    deferredInstallPrompt = null;
    await prompt.prompt();
    await prompt.userChoice;
    setInstallState();
  });

  const help = document.getElementById("install-help");
  document.getElementById("install-help-open")?.addEventListener("click", () => help?.showModal?.());
  document.getElementById("install-help-close")?.addEventListener("click", () => help?.close?.());
  help?.addEventListener("click", (event) => { if (event.target === help) help.close(); });
}
