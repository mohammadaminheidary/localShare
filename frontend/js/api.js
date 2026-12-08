import { authorizationForFileRequest, clearDeviceCredential } from "./auth.js";

const API = {
  health: "/api/health",
  files: "/api/files",
  upload: "/api/files/upload",
  network: "/api/network/info",
  devices: "/api/devices",
  pairing: "/api/pairing",
  download: (id) => `/api/files/download/${encodeURIComponent(id)}`
};

async function requestJson(url, options = {}) {
  const target = new URL(url, window.location.href);
  const isFileRequest = target.origin === window.location.origin && /^\/api\/files(?:\/|$)/.test(target.pathname);
  const fileAuthorization = authorizationForFileRequest(target.href);
  let response;
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 5000);
  try {
    response = await fetch(url, {
      credentials: "same-origin",
      ...options,
      cache: "no-store",
      signal: options.signal || controller.signal,
      headers: { Accept: "application/json", ...fileAuthorization, ...(options.headers || {}) }
    });
  } catch (error) {
    throw new Error(error?.name === "AbortError" ? "TIMEOUT" : "NETWORK_ERROR");
  } finally {
    window.clearTimeout(timeoutId);
  }
  if (response.status === 204) return {};
  let payload;
  try { payload = await response.json(); } catch { throw new Error("INVALID_RESPONSE"); }
  if (!response.ok) {
    if (isFileRequest && fileAuthorization.Authorization && (response.status === 401 || response.status === 403)) {
      clearDeviceCredential();
      window.dispatchEvent(new CustomEvent("localshare:device-unauthorized"));
    }
    const error = new Error(payload?.detail || `HTTP_${response.status}`);
    error.status = response.status;
    throw error;
  }
  if (!payload || typeof payload !== "object") throw new Error("INVALID_RESPONSE");
  return payload;
}

export async function getHealth() {
  const data = await requestJson(API.health);
  if (data.status !== "ok" || data.service !== "LocalShare") throw new Error("INVALID_RESPONSE");
  return data;
}

export async function getFiles() {
  const data = await requestJson(API.files);
  if (!Array.isArray(data.files)) throw new Error("INVALID_RESPONSE");
  const valid = data.files.every((file) => file && typeof file.id === "string" && typeof file.name === "string" && Number.isFinite(file.size));
  if (!valid) throw new Error("INVALID_RESPONSE");
  return data.files;
}

export function getDownloadUrl(fileId) {
  return API.download(fileId);
}

export async function downloadFile(fileId, filename) {
  const url = getDownloadUrl(fileId);
  const authorization = authorizationForFileRequest(url);
  let saveHandle = null;
  if (window.isSecureContext && typeof window.showSaveFilePicker === "function") {
    try { saveHandle = await window.showSaveFilePicker({ suggestedName: filename }); }
    catch { throw new Error("DOWNLOAD_CANCELLED"); }
  }
  let response;
  try {
    response = await fetch(url, { cache: "no-store", credentials: "same-origin", headers: authorization });
  } catch {
    throw new Error("NETWORK_ERROR");
  }
  if (!response.ok) {
    if (authorization.Authorization && (response.status === 401 || response.status === 403)) {
      clearDeviceCredential();
      window.dispatchEvent(new CustomEvent("localshare:device-unauthorized"));
    }
    throw new Error(response.status === 404 ? "FILE_NOT_FOUND" : `HTTP_${response.status}`);
  }
  if (saveHandle && response.body) {
    const writable = await saveHandle.createWritable();
    await response.body.pipeTo(writable);
    return;
  }
  // Browsers without a streaming save picker must buffer the response to trigger a download.
  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 30000);
}

export function getUploadUrl() {
  return API.upload;
}

export function getFileAuthorization(url) {
  return authorizationForFileRequest(url);
}

export async function requestPairing(payload) {
  return requestJson(`${API.pairing}/request`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
}

export async function getPairingStatus(requestId, requestToken) {
  return requestJson(`${API.pairing}/requests/${encodeURIComponent(requestId)}/status`, {
    headers: { Authorization: `Bearer ${requestToken}` }
  });
}

export async function getNetworkInfo() {
  return requestJson(API.network);
}

export async function createPairing(host, port) {
  return requestJson(`${API.pairing}/create`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ host, port })
  });
}

export async function getPairingRequests() {
  const data = await requestJson(`${API.pairing}/requests`);
  if (!Array.isArray(data.requests)) throw new Error("INVALID_RESPONSE");
  return data.requests;
}

export async function decidePairing(requestId, decision) {
  return requestJson(`${API.pairing}/requests/${encodeURIComponent(requestId)}/${decision}`, { method: "POST" });
}

export async function getDevices() {
  const data = await requestJson(API.devices);
  if (!Array.isArray(data.devices)) throw new Error("INVALID_RESPONSE");
  return data.devices;
}

export async function renameDevice(deviceId, name) {
  return requestJson(`${API.devices}/${encodeURIComponent(deviceId)}/rename`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name })
  });
}

export async function revokeDevice(deviceId) {
  return requestJson(`${API.devices}/${encodeURIComponent(deviceId)}/revoke`, { method: "POST" });
}
