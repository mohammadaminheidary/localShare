import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

import {
  authorizationForFileRequest,
  clearDeviceCredential,
  getDeviceCredential,
  requiresDeviceCredential,
  setDeviceCredential,
} from "../js/auth.js";
import { canScanPairingQr, createAttemptController, parsePairingInput, validatePairingPayload } from "../js/pairing.js";
import { getFiles, getPairingStatus, requestPairing } from "../js/api.js";

globalThis.window = {
  location: {
    hostname: "192.168.1.138",
    origin: "http://192.168.1.138:8765",
    href: "http://192.168.1.138:8765/",
    protocol: "http:",
  },
  localStorage: (() => {
    const values = new Map();
    return {
      getItem: (key) => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, String(value)),
      removeItem: (key) => values.delete(key),
      values,
    };
  })(),
  setTimeout,
  clearTimeout,
  dispatchEvent() {},
};
globalThis.CustomEvent ||= class CustomEvent extends Event {
  constructor(type, options = {}) { super(type); this.detail = options.detail; }
};

const credential = { accessToken: "A".repeat(43), deviceId: "b".repeat(32), deviceName: "Android browser" };

test("paired browser credential persists across page reloads and can be cleared", async () => {
  setDeviceCredential(credential);
  assert.equal(getDeviceCredential().accessToken, credential.accessToken);
  const key = `localshare-device-credential:${window.location.origin}`;
  assert.equal(JSON.parse(window.localStorage.getItem(key)).deviceId, credential.deviceId);
  const reloadedAuth = await import("../js/auth.js?reload-check=1");
  assert.equal(reloadedAuth.getDeviceCredential().accessToken, credential.accessToken);
  reloadedAuth.clearDeviceCredential({ persist: false });
  assert.ok(window.localStorage.getItem(key), "page teardown should retain the recognized device");
  const reopenedAuth = await import("../js/auth.js?reload-check=2");
  assert.equal(reopenedAuth.getDeviceCredential().accessToken, credential.accessToken);
  clearDeviceCredential();
  assert.equal(getDeviceCredential(), null);
  assert.equal(window.localStorage.getItem(key), null);
});

test("bearer authorization is limited to same-origin file API requests", () => {
  clearDeviceCredential();
  assert.deepEqual(authorizationForFileRequest("/api/files"), {});
  setDeviceCredential(credential);
  assert.deepEqual(authorizationForFileRequest("/api/files"), { Authorization: `Bearer ${credential.accessToken}` });
  assert.deepEqual(authorizationForFileRequest("/api/files/download/id"), { Authorization: `Bearer ${credential.accessToken}` });
  assert.deepEqual(authorizationForFileRequest("/api/pairing/requests/id/status"), {});
  assert.deepEqual(authorizationForFileRequest("https://example.com/api/files"), {});
  clearDeviceCredential();
});

test("LAN browser requires pairing while loopback dashboard does not", () => {
  assert.equal(requiresDeviceCredential(), true);
  window.location.hostname = "localhost";
  assert.equal(requiresDeviceCredential(), false);
  window.location.hostname = "192.168.1.138";
});

test("pairing payload validation requires the current private server origin", () => {
  const payload = {
    service: "LocalShare", version: 1, host: "192.168.1.138", port: 8765,
    session_id: "c".repeat(32), token: "D".repeat(43),
  };
  assert.deepEqual(validatePairingPayload(JSON.stringify(payload)), payload);
  assert.deepEqual(validatePairingPayload(`${payload.session_id}.${payload.token}`), payload);
  assert.throws(() => validatePairingPayload("not json"), /PAIRING_DATA_INVALID/);
  assert.throws(() => validatePairingPayload(JSON.stringify({ ...payload, host: "8.8.8.8" })), /PAIRING_DATA_INVALID/);
  assert.throws(() => validatePairingPayload(JSON.stringify({ ...payload, host: "192.168.1.139" })), /PAIRING_WRONG_SERVER/);
});

test("manual pairing accepts a four-digit PIN without including it in a URL", () => {
  assert.deepEqual(parsePairingInput("0427"), { pin: "0427" });
  assert.throws(() => parsePairingInput("427"), /PAIRING_DATA_INVALID/);
  assert.throws(() => parsePairingInput("04275"), /PAIRING_DATA_INVALID/);
});

test("QR scan capability stays disabled outside a secure camera-capable context", () => {
  assert.equal(canScanPairingQr({ isSecureContext: false, navigator: { mediaDevices: { getUserMedia() {} } }, BarcodeDetector: class {} }), false);
  assert.equal(canScanPairingQr({ isSecureContext: true, navigator: {}, BarcodeDetector: class {} }), false);
  assert.equal(canScanPairingQr({ isSecureContext: true, navigator: { mediaDevices: { getUserMedia() {} } }, BarcodeDetector: class {} }), true);
});

test("cancelling a pairing attempt invalidates its polling generation", () => {
  const attempts = createAttemptController();
  const pending = attempts.begin();
  assert.equal(attempts.isActive(pending), true);
  attempts.cancel();
  assert.equal(attempts.isActive(pending), false);
  const retry = attempts.begin();
  assert.ok(retry > pending);
  assert.equal(attempts.isActive(retry), true);
});

test("pairing credentials are stored locally without logging them", async () => {
  const authSource = await readFile(new URL("../js/auth.js", import.meta.url), "utf8");
  const pairingSource = await readFile(new URL("../js/pairing.js", import.meta.url), "utf8");
  assert.match(authSource, /localStorage/);
  assert.doesNotMatch(authSource + pairingSource, /sessionStorage|console\.log/);
});

test("pairing calls use the existing endpoints and temporary request bearer", async () => {
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    const payload = String(url).endsWith("/request")
      ? { request_id: "e".repeat(32), request_token: "R".repeat(43), status: "pending", expires_in: 300 }
      : { status: "pending" };
    return { status: 202, ok: true, json: async () => payload };
  };
  const created = await requestPairing({ session_id: "c".repeat(32), token: "Q".repeat(43), device_name: "Android browser", platform: "Android PWA" });
  assert.equal(created.status, "pending");
  await getPairingStatus(created.request_id, created.request_token);
  assert.equal(calls[0].url, "/api/pairing/request");
  assert.equal(JSON.parse(calls[0].options.body).session_id, "c".repeat(32));
  assert.equal(calls[1].url, `/api/pairing/requests/${"e".repeat(32)}/status`);
  assert.equal(calls[1].options.headers.Authorization, `Bearer ${"R".repeat(43)}`);
  await requestPairing({ pin: "0427", device_name: "Android browser", platform: "Android PWA" });
  assert.equal(JSON.parse(calls[2].options.body).pin, "0427");
});

test("file API bearer is sent only when present and is cleared after unauthorized response", async () => {
  let requestHeaders;
  let unauthorized = 0;
  window.dispatchEvent = (event) => { if (event.type === "localshare:device-unauthorized") unauthorized += 1; };
  setDeviceCredential(credential);
  globalThis.fetch = async (_url, options) => {
    requestHeaders = options.headers;
    return { status: 401, ok: false, json: async () => ({ detail: "unauthorized" }) };
  };
  await assert.rejects(getFiles(), /unauthorized/);
  assert.equal(requestHeaders.Authorization, `Bearer ${credential.accessToken}`);
  assert.equal(unauthorized, 1);
  assert.equal(getDeviceCredential(), null);
});

test("pairing reports network failure without exposing request credentials", async () => {
  globalThis.fetch = async () => { throw new TypeError("offline"); };
  await assert.rejects(
    requestPairing({ session_id: "c".repeat(32), token: "Q".repeat(43), device_name: "Android browser", platform: "Android PWA" }),
    (error) => error.message === "NETWORK_ERROR",
  );
});
