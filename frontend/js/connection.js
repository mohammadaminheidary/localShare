import { getHealth } from "./api.js";
import { t } from "./theme.js";

const ADDRESS_KEY = "localshare-server-address";

function privateAddress(hostname) {
  if (hostname === "localhost" || hostname === "127.0.0.1") return true;
  const groups = hostname.split(".");
  if (groups.length !== 4 || groups.some((part) => !/^\d{1,3}$/.test(part))) return false;
  const octets = groups.map(Number);
  if (octets.some((part, index) => part > 255 || String(part) !== groups[index])) return false;
  return octets[0] === 10 ||
    (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) ||
    (octets[0] === 192 && octets[1] === 168) ||
    (octets[0] === 127);
}

export function normalizeServerAddress(value) {
  const raw = value.trim();
  const url = new URL(/^[a-z][a-z\d+.-]*:\/\//i.test(raw) ? raw : `http://${raw}`);
  if (!(["http:", "https:"].includes(url.protocol)) || url.username || url.password || url.search || url.hash) {
    throw new Error("SERVER_ADDRESS_INVALID");
  }
  if (url.pathname !== "/" || !privateAddress(url.hostname)) throw new Error("SERVER_ADDRESS_INVALID");
  return url.origin;
}

function readAddress() {
  try { return localStorage.getItem(ADDRESS_KEY) || window.location.origin; }
  catch { return window.location.origin; }
}

function displayResult(key, kind = "") {
  const target = document.getElementById("pwa-connection-result");
  if (!target) return;
  target.textContent = t(key);
  target.dataset.state = kind;
  target.dataset.messageKey = key;
}

export function initializeConnection() {
  const input = document.getElementById("pwa-server-address");
  const button = document.getElementById("pwa-connect");
  if (!input || !button) return;
  input.value = readAddress();

  const connect = async () => {
    let target;
    try { target = normalizeServerAddress(input.value); }
    catch { displayResult("serverAddressInvalid", "error"); return; }

    try { localStorage.setItem(ADDRESS_KEY, target); } catch { /* The address is a convenience; the page remains usable without persistence. */ }
    if (target !== window.location.origin) {
      displayResult("connectionSwitching", "pending");
      window.location.assign(`${target}/`);
      return;
    }

    button.disabled = true;
    displayResult("connectionChecking", "pending");
    try {
      await getHealth();
      displayResult("serverConnected", "success");
      window.dispatchEvent(new CustomEvent("localshare:server-health", { detail: { ok: true } }));
    } catch {
      displayResult("connectionStatusError", "error");
      window.dispatchEvent(new CustomEvent("localshare:server-health", { detail: { ok: false } }));
    } finally { button.disabled = false; }
  };

  button.addEventListener("click", connect);
  input.addEventListener("keydown", (event) => { if (event.key === "Enter") connect(); });
  document.getElementById("network-retry")?.addEventListener("click", () => window.location.reload());
  window.addEventListener("localshare:language", () => {
    const result = document.getElementById("pwa-connection-result");
    if (result?.dataset.messageKey) result.textContent = t(result.dataset.messageKey);
  });
}
