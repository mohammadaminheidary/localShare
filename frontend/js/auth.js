const STORAGE_PREFIX = "localshare-device-credential:";
const TOKEN_PATTERN = /^[A-Za-z0-9_-]{32,128}$/;
const DEVICE_ID_PATTERN = /^[0-9a-f]{32}$/;

let deviceCredential = null;
let credentialLoaded = false;

function isLoopback(hostname) {
  const host = String(hostname || "").replace(/^\[|\]$/g, "").toLowerCase();
  return host === "localhost" || host === "::1" || host.startsWith("127.");
}

function storageKey() {
  return `${STORAGE_PREFIX}${window.location.origin}`;
}

function normalizeCredential(credential) {
  if (!credential || typeof credential.accessToken !== "string" || !TOKEN_PATTERN.test(credential.accessToken)) return null;
  if (typeof credential.deviceId !== "string" || !DEVICE_ID_PATTERN.test(credential.deviceId)) return null;
  return Object.freeze({
    accessToken: credential.accessToken,
    deviceId: credential.deviceId,
    deviceName: typeof credential.deviceName === "string" ? credential.deviceName.slice(0, 80) : "Web device",
  });
}

function restoreCredential() {
  if (credentialLoaded) return deviceCredential;
  credentialLoaded = true;
  try {
    const stored = window.localStorage.getItem(storageKey());
    if (!stored) return null;
    const credential = normalizeCredential(JSON.parse(stored));
    if (credential) deviceCredential = credential;
    else window.localStorage.removeItem(storageKey());
  } catch {
    // Storage may be disabled or unavailable; pairing still works for this page session.
  }
  return deviceCredential;
}

export function requiresDeviceCredential() {
  return !isLoopback(window.location.hostname);
}

export function setDeviceCredential(credential) {
  const normalized = normalizeCredential(credential);
  if (!normalized) throw new Error("INVALID_DEVICE_CREDENTIAL");
  deviceCredential = normalized;
  credentialLoaded = true;
  try { window.localStorage.setItem(storageKey(), JSON.stringify(normalized)); }
  catch { /* Keep this page session usable when browser storage is unavailable. */ }
}

export function getDeviceCredential() {
  return restoreCredential();
}

export function clearDeviceCredential({ persist = true } = {}) {
  deviceCredential = null;
  credentialLoaded = true;
  if (persist) {
    try { window.localStorage.removeItem(storageKey()); }
    catch { /* The current page still forgets the credential if storage is unavailable. */ }
  }
}

export function authorizationForFileRequest(value) {
  const target = new URL(value, window.location.href);
  const credential = getDeviceCredential();
  if (target.origin !== window.location.origin || !/^\/api\/files(?:\/|$)/.test(target.pathname) || !credential) return {};
  return { Authorization: `Bearer ${credential.accessToken}` };
}
