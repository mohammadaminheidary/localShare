import { createPairing, decidePairing, getDevices, getNetworkInfo, getPairingRequests, renameDevice, revokeDevice } from "./api.js";
import { t } from "./theme.js";

let qrTimer = null;
let expiresAt = null;
let networkLoaded = false;

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function toast(message, error = false) {
  const region = document.getElementById("toast-region");
  const item = node("div", `toast ${error ? "error" : "success"}`, message);
  region.append(item);
  window.setTimeout(() => item.remove(), 3200);
}

function showError(message) {
  const target = document.getElementById("pairing-error");
  target.textContent = message;
  target.hidden = false;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(document.documentElement.lang === "fa" ? "fa-IR" : "en-US", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function clearEmpty(title, detail, className = "device-empty") {
  const empty = node("div", `empty-state ${className}`);
  empty.append(node("strong", "", title), node("p", "", detail));
  return empty;
}

function updateCounts(devices, requests) {
  const active = devices === null ? null : devices.filter((device) => device.status === "active").length;
  const pending = requests === null ? null : requests.filter((item) => item.status === "pending").length;
  const locale = document.documentElement.lang === "fa" ? "fa-IR" : "en-US";
  document.getElementById("device-count").textContent = devices === null ? "—" : String(devices.length);
  document.getElementById("active-device-count").textContent = active === null ? "—" : new Intl.NumberFormat(locale).format(active);
  document.getElementById("pending-count").textContent = pending === null ? "—" : new Intl.NumberFormat(locale).format(pending);
  document.getElementById("settings-pending-count").textContent = pending === null ? "—" : new Intl.NumberFormat(locale).format(pending);
}

function renderRequests(requests) {
  const target = document.getElementById("pending-devices");
  const pending = requests.filter((item) => item.status === "pending");
  if (!pending.length) {
    target.replaceChildren(clearEmpty(t("noPending"), t("noPendingHint")));
    return;
  }
  const fragment = document.createDocumentFragment();
  pending.forEach((item) => {
    const row = node("div", "device-request");
    row.append(node("span", "file-glyph", "▣"));
    const main = node("div", "device-row-main");
    main.append(node("strong", "", item.device_name), node("small", "", `${item.platform} · ${formatDate(item.requested_at)}`));
    row.append(main, node("span", "device-detail", `${t("clientAddress")}: ${item.client_ip || "—"}`));
    const actions = node("div", "request-actions");
    const approve = node("button", "small-action", t("approveAction"));
    approve.type = "button";
    approve.addEventListener("click", async () => {
      approve.disabled = true;
      try { await decidePairing(item.request_id, "approve"); toast(`${t("approveAction")}: ${item.device_name}`); await refreshDevices(); }
      catch { approve.disabled = false; toast(t("approvalFailed"), true); }
    });
    const reject = node("button", "small-action danger", t("rejectAction"));
    reject.type = "button";
    reject.addEventListener("click", async () => {
      reject.disabled = true;
      try { await decidePairing(item.request_id, "reject"); toast(`${t("rejectAction")}: ${item.device_name}`); await refreshDevices(); }
      catch { reject.disabled = false; toast(t("approvalFailed"), true); }
    });
    actions.append(approve, reject); row.append(actions); fragment.append(row);
  });
  target.replaceChildren(fragment);
}

function renderDevices(devices) {
  const target = document.getElementById("registered-devices");
  if (!devices.length) {
    target.replaceChildren(clearEmpty(t("noDevices"), t("noDevicesHint")));
    return;
  }
  const fragment = document.createDocumentFragment();
  devices.forEach((device) => {
    const revoked = device.status === "revoked";
    const row = node("div", "device-row");
    row.append(node("span", "file-glyph", "▣"));
    const main = node("div", "device-row-main");
    main.append(node("strong", "", device.name), node("small", "", `${device.platform} · ${t(revoked ? "revokedStatus" : "activeStatus")}`));
    row.append(main, node("span", `status-pill ${revoked ? "status-revoked" : "status-ok"}`, t(revoked ? "revokedStatus" : "activeStatus")));
    row.append(node("span", "device-detail", `${t("registeredAt")}: ${formatDate(device.registered_at)} · ${t("lastActive")}: ${formatDate(device.last_active)}`));
    const actions = node("div", "device-actions");
    const rename = node("button", "small-action", t("renameAction"));
    rename.type = "button";
    rename.addEventListener("click", async () => {
      const newName = window.prompt(t("renamePrompt"), device.name);
      if (newName === null || !newName.trim()) return;
      rename.disabled = true;
      try { await renameDevice(device.device_id, newName.trim()); await refreshDevices(); }
      catch { rename.disabled = false; toast(t("deviceUpdateFailed"), true); }
    });
    const revoke = node("button", "small-action danger", t("revokeAction"));
    revoke.type = "button";
    revoke.disabled = revoked;
    revoke.addEventListener("click", async () => {
      if (!window.confirm(t("revokeConfirm"))) return;
      revoke.disabled = true;
      try { await revokeDevice(device.device_id); await refreshDevices(); }
      catch { revoke.disabled = false; toast(t("deviceUpdateFailed"), true); }
    });
    actions.append(rename, revoke); row.append(actions); fragment.append(row);
  });
  target.replaceChildren(fragment);
}

async function loadNetworkAddresses() {
  const select = document.getElementById("network-address-select");
  const warning = document.getElementById("network-warning");
  warning.textContent = "";
  const port = Number(window.location.port) || (window.location.protocol === "https:" ? 443 : 80);
  document.getElementById("pairing-port-value").textContent = String(port);
  try {
    const info = await getNetworkInfo();
    select.replaceChildren(new Option(t("selectLanAddress"), ""));
    info.addresses.forEach((item) => {
      const option = new Option(item.address, item.address);
      select.add(option);
      if (item.selected) select.value = item.address;
    });
    if (!info.addresses.length) warning.textContent = t("networkUnavailable");
    else if (info.requires_manual_selection) warning.textContent = t("networkAmbiguous");
    warning.hidden = !warning.textContent;
    networkLoaded = true;
  } catch {
    warning.textContent = t("networkUnavailable");
    warning.hidden = false;
    networkLoaded = false;
  }
}

function startCountdown() {
  window.clearInterval(qrTimer);
  const display = document.getElementById("qr-countdown");
  const tick = () => {
    const seconds = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
    const minutes = Math.floor(seconds / 60);
    const remaining = seconds % 60;
    display.textContent = `${String(minutes).padStart(2, "0")}:${String(remaining).padStart(2, "0")}`;
    if (seconds === 0) {
      window.clearInterval(qrTimer);
      document.getElementById("pairing-qr").removeAttribute("src");
      document.getElementById("pairing-manual-pin").textContent = "----";
      document.getElementById("pairing-error").textContent = t("pairingExpired");
      document.getElementById("pairing-error").hidden = false;
    }
  };
  tick(); qrTimer = window.setInterval(tick, 1000);
}

async function generateQr() {
  const error = document.getElementById("pairing-error");
  error.hidden = true;
  const host = document.getElementById("manual-address").value.trim() || document.getElementById("network-address-select").value;
  const port = Number(document.getElementById("pairing-port-value").textContent);
  if (!host) { showError(t("selectAddressError")); return; }
  const button = document.getElementById("generate-qr");
  button.disabled = true;
  try {
    const created = await createPairing(host, port);
    document.getElementById("pairing-qr").src = created.qr_code;
    document.getElementById("pairing-manual-pin").textContent = /^\d{4}$/.test(created.manual_code || "") ? created.manual_code : "----";
    document.getElementById("qr-address").textContent = `${created.host}:${created.port}`;
    expiresAt = new Date(created.expires_at).getTime();
    document.getElementById("qr-result").hidden = false;
    startCountdown();
    toast(t("pairingCreated"));
  } catch (requestError) {
    showError(requestError.message === "NETWORK_ERROR" ? t("serverOfflineNote") : (requestError.message || t("pairingFailed")));
  } finally { button.disabled = false; }
}

export async function refreshDevices() {
  const [devicesResult, requestsResult] = await Promise.allSettled([getDevices(), getPairingRequests()]);
  if (devicesResult.status === "fulfilled") renderDevices(devicesResult.value);
  else document.getElementById("registered-devices").replaceChildren(clearEmpty(t("loadingError"), devicesResult.reason?.status === 403 ? t("deviceControlsOnHost") : t("deviceUpdateFailed")));
  if (requestsResult.status === "fulfilled") renderRequests(requestsResult.value);
  else document.getElementById("pending-devices").replaceChildren(clearEmpty(t("loadingError"), requestsResult.reason?.status === 403 ? t("deviceControlsOnHost") : t("approvalFailed")));
  updateCounts(devicesResult.status === "fulfilled" ? devicesResult.value : null, requestsResult.status === "fulfilled" ? requestsResult.value : null);
}

export function initDevices() {
  if (!networkLoaded) loadNetworkAddresses();
  document.getElementById("generate-qr").addEventListener("click", generateQr);
  document.getElementById("hide-qr").addEventListener("click", () => {
    window.clearInterval(qrTimer);
    document.getElementById("pairing-qr").removeAttribute("src");
    document.getElementById("pairing-manual-pin").textContent = "----";
    document.getElementById("qr-result").hidden = true;
  });
  window.addEventListener("localshare:language", () => { if (networkLoaded) loadNetworkAddresses(); refreshDevices(); });
  return refreshDevices();
}
