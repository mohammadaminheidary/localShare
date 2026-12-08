const CACHE_PREFIX = "localshare-shell-";
const CACHE_VERSION = "v8";
const CACHE_NAME = `${CACHE_PREFIX}${CACHE_VERSION}`;
const SHELL_ASSETS = [
  "/",
  "/manifest.webmanifest",
  "/static/css/app.css",
  "/static/js/app.js",
  "/static/js/api.js",
  "/static/js/dashboard.js",
  "/static/js/devices.js",
  "/static/js/files.js",
  "/static/js/upload.js",
  "/static/js/theme.js",
  "/static/js/pwa.js",
  "/static/js/connection.js",
  "/static/js/auth.js",
  "/static/js/pairing.js",
  "/static/assets/favicon.svg",
  "/static/assets/fonts/Vazirmatn-Variable.woff2",
  "/static/assets/icons/localshare-192.png",
  "/static/assets/icons/localshare-512.png",
  "/static/assets/icons/localshare-maskable-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(SHELL_ASSETS.map((url) => new Request(url, { cache: "reload" })));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME).map((name) => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  // Never cache API responses, pairing/device state, credentials, or user file bytes.
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return;

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response.ok && response.headers.get("content-type")?.includes("text/html")) {
          const cache = await caches.open(CACHE_NAME);
          await cache.put("/", response.clone());
        }
        return response;
      } catch {
        return (await caches.match("/")) || new Response("LocalShare is offline; the Windows server cannot be reached. | لوکال‌شِر آفلاین است و سرور ویندوز در دسترس نیست.", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
    })());
    return;
  }

  const isShellAsset = SHELL_ASSETS.some((path) => new URL(path, self.location.origin).pathname === url.pathname);
  if (!isShellAsset) return;
  event.respondWith((async () => {
    const cached = await caches.match(request);
    if (cached) return cached;
    const response = await fetch(request);
    if (response.ok && response.type === "basic") {
      const cache = await caches.open(CACHE_NAME);
      await cache.put(request, response.clone());
    }
    return response;
  })());
});
