import { getPairingStatus, requestPairing } from "./api.js";
import { clearDeviceCredential, getDeviceCredential, setDeviceCredential } from "./auth.js";
import { t } from "./theme.js";

const TOKEN_PATTERN = /^[A-Za-z0-9_-]{32,128}$/;
let cameraStream = null;
let animationFrame = 0;
let onAuthorized = () => {};

export function createAttemptController() {
  let generation = 0;
  return Object.freeze({
    begin: () => ++generation,
    cancel: () => { generation += 1; },
    isActive: (attempt) => attempt === generation,
  });
}

const attempts = createAttemptController();

export function canScanPairingQr(scope = window) {
  return Boolean(scope.isSecureContext && scope.navigator?.mediaDevices?.getUserMedia && typeof scope.BarcodeDetector === "function");
}

function setStatus(key, detail = "", kind = "") {
  const status = document.getElementById("pwa-pairing-status");
  if (!status) return;
  status.dataset.state = kind;
  status.replaceChildren();
  const title = document.createElement("strong");
  title.textContent = t(key);
  status.append(title);
  if (detail) {
    const copy = document.createElement("span");
    copy.textContent = detail;
    status.append(copy);
  }
}

function setBusy(busy) {
  document.getElementById("pwa-pair-start").disabled = busy;
  document.getElementById("pwa-pair-cancel").hidden = !busy;
}

function stopCamera() {
  window.cancelAnimationFrame(animationFrame);
  animationFrame = 0;
  cameraStream?.getTracks().forEach((track) => track.stop());
  cameraStream = null;
  const video = document.getElementById("pwa-pair-camera");
  const button = document.getElementById("pwa-pair-scan");
  if (button) button.textContent = t("pairScan");
  if (video) {
    video.pause();
    video.srcObject = null;
    video.hidden = true;
  }
}

export function validatePairingPayload(raw) {
  let payload;
  const compact = /^([0-9a-f]{32})\.([A-Za-z0-9_-]{32,128})$/.exec(raw.trim());
  try {
    if (compact) {
      const pageUrl = new URL(window.location.href);
      payload = {
        service: "LocalShare", version: 1, host: pageUrl.hostname,
        port: Number(pageUrl.port) || (pageUrl.protocol === "https:" ? 443 : 80),
        session_id: compact[1], token: compact[2],
      };
    } else payload = JSON.parse(raw);
  }
  catch { throw new Error("PAIRING_DATA_INVALID"); }
  if (!payload || payload.service !== "LocalShare" || payload.version !== 1 ||
      !/^[0-9a-f]{32}$/.test(payload.session_id || "") || !TOKEN_PATTERN.test(payload.token || "") ||
      !Number.isInteger(payload.port) || payload.port < 1 || payload.port > 65535) {
    throw new Error("PAIRING_DATA_INVALID");
  }
  const host = String(payload.host || "");
  const octets = host.split(".");
  if (octets.length !== 4 || octets.some((part) => !/^\d{1,3}$/.test(part) || Number(part) > 255 || String(Number(part)) !== part)) {
    throw new Error("PAIRING_DATA_INVALID");
  }
  const [first, second] = octets.map(Number);
  const privateHost = first === 10 || (first === 172 && second >= 16 && second <= 31) || (first === 192 && second === 168);
  if (!privateHost) throw new Error("PAIRING_DATA_INVALID");
  const origin = new URL(`${window.location.protocol}//${host}:${payload.port}`).origin;
  if (origin !== window.location.origin) throw new Error("PAIRING_WRONG_SERVER");
  return payload;
}

export function parsePairingInput(raw) {
  const value = raw.trim();
  if (/^\d{4}$/.test(value)) return { pin: value };
  const payload = validatePairingPayload(value);
  return { session_id: payload.session_id, token: payload.token };
}

function deviceIdentity() {
  const android = /Android/i.test(navigator.userAgent);
  return { device_name: android ? "Android browser" : "Web browser", platform: android ? "Android PWA" : "Web PWA" };
}

function sleep(ms) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function completePairing(result) {
  if (result.status !== "approved" || !TOKEN_PATTERN.test(result.access_token || "") || !/^[0-9a-f]{32}$/.test(result.device_id || "")) {
    throw new Error("INVALID_PAIRING_RESPONSE");
  }
  const identity = deviceIdentity();
  setDeviceCredential({ accessToken: result.access_token, deviceId: result.device_id, deviceName: identity.device_name });
  stopCamera();
  setStatus("pairApproved", t("pairConnectedDetail"), "success");
  document.getElementById("pwa-paired-device-name").textContent = identity.device_name;
  document.getElementById("pwa-paired-device-id").textContent = result.device_id;
  document.getElementById("pwa-pair-form").hidden = true;
  document.getElementById("pwa-paired-session").hidden = false;
  setBusy(false);
  onAuthorized();
}

async function pollForApproval(request, attempt) {
  const duration = Math.min(Math.max(Number(request.expires_in) || 300, 1), 300) * 1000;
  const deadline = Date.now() + duration;
  let failures = 0;
  while (attempts.isActive(attempt) && Date.now() < deadline) {
    await sleep(2500);
    if (!attempts.isActive(attempt)) return;
    try {
      const result = await getPairingStatus(request.request_id, request.request_token);
      failures = 0;
      if (result.status === "pending") {
        setStatus("pairWaiting", t("pairWaitingDetail"), "pending");
        continue;
      }
      if (result.status === "rejected") {
        setBusy(false);
        setStatus("pairRejected", t("pairRetryDetail"), "error");
        return;
      }
      completePairing(result);
      return;
    } catch (error) {
      if (!attempts.isActive(attempt)) return;
      if (error.status === 410) {
        setBusy(false);
        setStatus("pairExpired", t("pairRetryDetail"), "error");
        return;
      }
      if (error.status === 401 || error.status === 404 || error.message === "INVALID_PAIRING_RESPONSE") {
        setBusy(false);
        setStatus("pairUnauthorized", t("pairRetryDetail"), "error");
        return;
      }
      failures += 1;
      setStatus("pairConnectionLost", failures > 3 ? t("pairConnectionRetry") : t("pairWaitingDetail"), "pending");
      if (failures >= 8) {
        setBusy(false);
        setStatus("pairConnectionLost", t("pairRetryDetail"), "error");
        return;
      }
    }
  }
  if (attempts.isActive(attempt)) {
    setBusy(false);
    setStatus("pairExpired", t("pairRetryDetail"), "error");
  }
}

async function beginPairing(raw) {
  const attempt = attempts.begin();
  stopCamera();
  setStatus("pairStarting", "", "pending");
  setBusy(true);
  let pairingCredentials;
  try { pairingCredentials = parsePairingInput(raw); }
  catch (error) {
    setBusy(false);
    setStatus(error.message === "PAIRING_WRONG_SERVER" ? "pairWrongServer" : "pairDataInvalid", t("pairRetryDetail"), "error");
    return;
  }
  try {
    const request = await requestPairing({ ...pairingCredentials, ...deviceIdentity() });
    if (!attempts.isActive(attempt)) return;
    if (request.status === "approved") {
      document.getElementById("pwa-pairing-data").value = "";
      completePairing(request);
      return;
    }
    if (request.status !== "pending" || !/^[0-9a-f]{32}$/.test(request.request_id || "") || !TOKEN_PATTERN.test(request.request_token || "")) {
      throw new Error("INVALID_PAIRING_RESPONSE");
    }
    document.getElementById("pwa-pairing-data").value = "";
    setStatus("pairWaiting", t("pairWaitingDetail"), "pending");
    await pollForApproval(request, attempt);
  } catch (error) {
    if (!attempts.isActive(attempt)) return;
    setBusy(false);
    const key = error.status === 410 || error.status === 409 ? "pairExpired" : error.status === 401 ? "pairDataInvalid" : "pairConnectionLost";
    setStatus(key, t("pairRetryDetail"), "error");
  }
}

async function scanQr() {
  if (!canScanPairingQr()) return;
  const button = document.getElementById("pwa-pair-scan");
  if (cameraStream) {
    stopCamera();
    setStatus("pairNotConnected", t("pairManualHint"));
    return;
  }
  button.disabled = true;
  try {
    const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
    cameraStream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" } } });
    const video = document.getElementById("pwa-pair-camera");
    video.srcObject = cameraStream;
    video.hidden = false;
    await video.play();
    button.textContent = t("pairStopScan");
    const scanFrame = async () => {
      if (!cameraStream) return;
      try {
        const codes = await detector.detect(video);
        const value = codes.find((code) => code.rawValue)?.rawValue;
        if (value) {
          document.getElementById("pwa-pairing-data").value = value;
          stopCamera();
          button.disabled = false;
          await beginPairing(value);
          return;
        }
      } catch { /* Continue scanning while the camera is active. */ }
      animationFrame = window.requestAnimationFrame(scanFrame);
    };
    animationFrame = window.requestAnimationFrame(scanFrame);
    setStatus("pairCameraActive", "", "pending");
  } catch {
    stopCamera();
    setStatus("pairCameraUnavailable", t("pairManualHint"), "error");
  } finally { button.disabled = false; }
}

export function initializePairing(onSuccess) {
  onAuthorized = onSuccess;
  const credential = getDeviceCredential();
  if (credential) {
    document.getElementById("pwa-paired-device-name").textContent = credential.deviceName;
    document.getElementById("pwa-paired-device-id").textContent = credential.deviceId;
    document.getElementById("pwa-pair-form").hidden = true;
    document.getElementById("pwa-paired-session").hidden = false;
    setStatus("pairApproved", t("pairConnectedDetail"), "success");
  }
  document.getElementById("pwa-pair-start").addEventListener("click", () => beginPairing(document.getElementById("pwa-pairing-data").value.trim()));
  document.getElementById("pwa-pair-cancel").addEventListener("click", () => {
    attempts.cancel();
    setBusy(false);
    setStatus("pairCancelled", t("pairCancelDetail"), "");
  });
  document.getElementById("pwa-pair-scan").hidden = !canScanPairingQr();
  document.getElementById("pwa-pair-scan").addEventListener("click", scanQr);
  const disconnect = () => {
    attempts.cancel();
    stopCamera();
    clearDeviceCredential();
    document.getElementById("pwa-paired-session").hidden = true;
    document.getElementById("pwa-pair-form").hidden = false;
    document.getElementById("pwa-pairing-data").value = "";
    setStatus("pairNotConnected", t("pairManualHint"), "");
    window.dispatchEvent(new CustomEvent("localshare:device-disconnected"));
  };
  document.getElementById("pwa-device-disconnect").addEventListener("click", disconnect);
  document.getElementById("pwa-session-disconnect").addEventListener("click", disconnect);
  window.addEventListener("pagehide", () => {
    attempts.cancel();
    stopCamera();
    clearDeviceCredential({ persist: false });
  });
}

export function showUnauthorizedPairingState() {
  attempts.cancel();
  clearDeviceCredential();
  stopCamera();
  document.getElementById("pwa-paired-session").hidden = true;
  document.getElementById("pwa-pair-form").hidden = false;
  setStatus("pairUnauthorized", t("pairRetryDetail"), "error");
}

export function showDisconnectedPairingState() {
  attempts.cancel();
  clearDeviceCredential();
  stopCamera();
  document.getElementById("pwa-paired-session").hidden = true;
  document.getElementById("pwa-pair-form").hidden = false;
  setStatus("pairNotConnected", t("pairManualHint"), "");
}
