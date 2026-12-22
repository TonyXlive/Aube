// Aube service worker — le réseau d'abord, mais jamais plus de quelques secondes : ensuite, le cache
const VERSION = 'aube-v6';
const AUDIO = 'aube-audio';
const DELAI = 2500; // au-delà, on affiche la version déjà téléchargée (métro, ascenseur…)
let lentLe = 0;       // dernier dépassement : pendant 20 s, on n'attend presque plus
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/favicon.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    for (const k of await caches.keys()) {
      if (k === VERSION || k === AUDIO) continue;
      // on garde les éditions et les polices déjà téléchargées d'une version à l'autre
      const old = await caches.open(k);
      for (const req of await old.keys()) {
        if (!req.url.startsWith(self.location.origin) || req.url.includes('/editions/')) {
          if (!await cache.match(req)) { const r = await old.match(req); if (r) await cache.put(req, r); }
        }
      }
      await caches.delete(k);
    }
    await self.clients.claim();
  })());
});

async function reseauPuisCache(e, key, navigation) {
  const cache = await caches.open(VERSION);
  let hit = await cache.match(key);
  if (!hit && navigation) hit = await cache.match('index.html');
  let tard = false, fini = false;
  const net = fetch(e.request).then(async res => {
    fini = true;
    if (!res.ok) return res;
    const ancien = tard && hit ? await hit.clone().text() : null;
    const neuf = tard ? await res.clone().text() : null;
    await cache.put(key, res.clone());
    // le réseau a fini par répondre avec du neuf : on prévient l'appli
    if (tard && !navigation && neuf !== ancien) {
      for (const c of await self.clients.matchAll()) c.postMessage({ type: 'edition-fraiche' });
    }
    return res;
  });
  e.waitUntil(net.catch(() => {}));
  if (!hit) return net;
  const secours = new Promise(r => setTimeout(() => { tard = true; if (!fini) lentLe = Date.now(); r(hit.clone()); }, Date.now() - lentLe < 20000 ? 400 : DELAI));
  return Promise.race([net.then(r => r.ok ? r : hit.clone()).catch(() => hit.clone()), secours]);
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const sameOrigin = url.origin === self.location.origin;
  // podcast : servi depuis le cache s'il a été téléchargé (avec gestion des plages pour l'avance rapide)
  if (sameOrigin && url.pathname.includes('/podcast/')) {
    e.respondWith((async () => {
      const hit = await caches.open(AUDIO).then(c => c.match(url.origin + url.pathname));
      if (!hit) return fetch(req);
      const range = req.headers.get('range');
      if (!range) return hit;
      const buf = await hit.arrayBuffer();
      const m = /bytes=(\d*)-(\d*)/.exec(range) || [];
      const size = buf.byteLength;
      let start = m[1] ? parseInt(m[1], 10) : 0;
      let end = m[2] ? parseInt(m[2], 10) : size - 1;
      if (!m[1] && m[2]) { start = size - parseInt(m[2], 10); end = size - 1; }
      end = Math.min(end, size - 1);
      return new Response(buf.slice(start, end + 1), { status: 206, headers: {
        'Content-Type': hit.headers.get('Content-Type') || 'audio/ogg',
        'Content-Range': `bytes ${start}-${end}/${size}`,
        'Content-Length': String(end - start + 1), 'Accept-Ranges': 'bytes' } });
    })());
    return;
  }
  const navigation = req.mode === 'navigate' || url.pathname.endsWith('index.html');
  if (sameOrigin && (navigation || url.pathname.includes('/editions/'))) {
    e.respondWith(reseauPuisCache(e, new Request(url.origin + url.pathname), navigation));
    return;
  }
  // polices et icônes : cache d'abord
  if (sameOrigin || url.hostname.endsWith('gstatic.com') || url.hostname.endsWith('googleapis.com')) {
    e.respondWith(caches.match(req).then(r => r || fetch(req).then(res => {
      if (res.ok || res.type === 'opaque') { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); }
      return res;
    })));
  }
});
