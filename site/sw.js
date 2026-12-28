// Réseau d'abord, copie locale si on est hors ligne. Le fond de carte n'est pas copié.
const CACHE = "dans-le-coin";
const FICHIERS = ["./", "style.css", "app.js", "dates.js", "secteur.js", "manifest.webmanifest", "icones/192.png",
  "vendor/leaflet.js", "vendor/leaflet.css", "vendor/overpass.woff2",
  "communes/ile-de-france.json", "donnees/ile-de-france.json"];

self.addEventListener("install", (e) => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FICHIERS)));
});
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const reponse = await fetch(e.request);
      if (reponse.ok) e.waitUntil(cache.put(e.request, reponse.clone()));
      return reponse;
    } catch (erreur) {
      const copie = await cache.match(e.request, { ignoreSearch: true });
      if (copie) return copie;
      throw erreur;
    }
  })());
});
