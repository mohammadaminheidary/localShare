import { initDashboard } from "./dashboard.js";
import { initializeConnection } from "./connection.js";
import { initializePwa } from "./pwa.js";
import { initializePreferences } from "./theme.js";
import { getDeviceCredential, requiresDeviceCredential } from "./auth.js";
import { initializePairing, showDisconnectedPairingState, showUnauthorizedPairingState } from "./pairing.js";
import { resumeDashboard, stopDashboard } from "./dashboard.js";

initializePreferences();
initializePwa();
initializeConnection();

const remoteDevice = requiresDeviceCredential();
const pairingGate = document.getElementById("pwa-pairing-gate");
const appShell = document.getElementById("app-shell");
const mobileNav = document.querySelector(".mobile-nav");
const sessionBanner = document.getElementById("pwa-session-banner");
let dashboardStarted = false;

function hideLocalAdministration() {
  document.querySelectorAll('[data-page="devices"]').forEach((element) => { element.hidden = true; });
  document.getElementById("page-devices").hidden = true;
  document.querySelectorAll(".pair-shortcut").forEach((element) => { element.hidden = true; });
}

function showAuthorizedDashboard() {
  const credential = getDeviceCredential();
  if (!credential) return;
  pairingGate.hidden = true;
  appShell.hidden = false;
  mobileNav.hidden = false;
  sessionBanner.hidden = false;
  document.getElementById("pwa-session-name").textContent = credential.deviceName;
  document.getElementById("pwa-session-id").textContent = credential.deviceId;
  hideLocalAdministration();
  if (!dashboardStarted) {
    initDashboard({ remote: true });
    dashboardStarted = true;
  } else resumeDashboard({ remote: true });
}

function returnToPairing(unauthorized) {
  stopDashboard();
  appShell.hidden = true;
  mobileNav.hidden = true;
  sessionBanner.hidden = true;
  pairingGate.hidden = false;
  if (unauthorized) showUnauthorizedPairingState();
  else showDisconnectedPairingState();
}

if (!remoteDevice) {
  pairingGate.hidden = true;
  initDashboard();
} else {
  appShell.hidden = true;
  mobileNav.hidden = true;
  pairingGate.hidden = false;
  hideLocalAdministration();
  initializePairing(showAuthorizedDashboard);
  window.addEventListener("localshare:device-unauthorized", () => returnToPairing(true));
  window.addEventListener("localshare:device-disconnected", () => returnToPairing(false));
  window.addEventListener("pageshow", (event) => { if (event.persisted) window.location.reload(); });
  if (getDeviceCredential()) showAuthorizedDashboard();
}
