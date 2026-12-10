// Service worker de La Jugada Millonaria: abre sin conexión y permite instalarla como app.
// Cambia VERSION cuando cambie index.html para que los teléfonos tomen la versión nueva.
const VERSION = 'ljm-v4';
const BASE = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(BASE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return; // fuentes y enlaces externos: directo a la red

  // datos.json: siempre la red primero; sin conexión, la última copia guardada
  if (url.pathname.endsWith('/datos.json')) {
    e.respondWith(
      fetch(req).then(r => {
        if (r.ok) { const copia = r.clone(); caches.open(VERSION).then(c => c.put('datos.json', copia)); }
        return r;
      }).catch(() => caches.open(VERSION).then(c => c.match('datos.json')).then(r => {
        if (!r) return Response.error();
        const h = new Headers(r.headers); h.set('X-Desde-Cache', '1');
        return r.blob().then(b => new Response(b, { status: 200, headers: h }));
      }))
    );
    return;
  }

  // Páginas: red primero (para ver cambios enseguida), caché si no hay conexión
  if (req.mode === 'navigate') {
    e.respondWith(
      fetch(req).then(r => {
        if (r.ok) { const copia = r.clone(); caches.open(VERSION).then(c => c.put('index.html', copia)); }
        return r;
      }).catch(() => caches.match('index.html'))
    );
    return;
  }

  // Íconos y manifest: caché primero, actualizando en segundo plano
  e.respondWith(
    caches.match(req).then(enCache => {
      const red = fetch(req).then(r => {
        if (r.ok) { const copia = r.clone(); caches.open(VERSION).then(c => c.put(req, copia)); }
        return r;
      }).catch(() => enCache);
      return enCache || red;
    })
  );
});
