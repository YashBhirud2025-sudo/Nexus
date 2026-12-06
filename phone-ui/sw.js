/* Minimal Service Worker for standalone PWA support (ES6-safe) */
var CACHE_NAME = "nexus-shell-v10";
var SHELL_URLS = [
  "/",
  "/css/style.css?v=10",
  "/js/api.js?v=10",
  "/js/charts.js?v=10",
  "/js/trackpad.js?v=10",
  "/js/gamepad.js?v=10",
  "/js/app.js?v=10",
  "/manifest.json",
  "/assets/icon-192.png"
];

self.addEventListener("install", function (ev) {
  ev.waitUntil(
    caches.open(CACHE_NAME).then(function (cache) {
      return cache.addAll(SHELL_URLS);
    }).catch(function () {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", function (ev) {
  ev.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", function (ev) {
  var url = ev.request.url || "";
  if (ev.request.method !== "GET" || url.indexOf("/api/") !== -1 || url.indexOf("/ws/") !== -1) {
    return;
  }
  ev.respondWith(
    fetch(ev.request).catch(function () {
      return caches.match(ev.request);
    })
  );
});
