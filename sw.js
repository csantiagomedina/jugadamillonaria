// Service worker de La Jugada Millonaria: abre sin conexión y permite instalarla como app.
// Cambia VERSION cuando cambie index.html para que los teléfonos tomen la versión nueva.
const VERSION = 'ljm-v84';
const BASE = ['./', 'index.html', 'privacidad.html', 'acerca.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png', 'notif-icon-192.png', 'badge-96.png',
  'datos.json', 'data/acumulado/loto.json']; // los datos también: al cambiar VERSION se borra la caché vieja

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

  // datos.json, el histórico y los ganadores (data/historial/*.json, data/ganadores/*.json): siempre la red primero; sin conexión, la última copia guardada
  const hist = /\/data\/(historial|ganadores|acumulado)\/[a-z]+\.json$/.exec(url.pathname);
  if (url.pathname.endsWith('/datos.json') || hist) {
    const clave = hist ? 'data/' + hist[1] + '/' + url.pathname.split('/').pop() : 'datos.json';
    e.respondWith(
      fetch(req).then(r => {
        if (r.ok) { const copia = r.clone(); caches.open(VERSION).then(c => c.put(clave, copia)); }
        return r;
      }).catch(() => caches.open(VERSION).then(c => c.match(clave)).then(r => {
        if (!r) return Response.error();
        const h = new Headers(r.headers); h.set('X-Desde-Cache', '1');
        return r.blob().then(b => new Response(b, { status: 200, headers: h }));
      }))
    );
    return;
  }

  // Páginas: red primero (para ver cambios enseguida), caché si no hay conexión
  if (req.mode === 'navigate') {
    const pagina = /\/(privacidad|acerca)\.html$/.test(url.pathname) ? url.pathname.split('/').pop() : 'index.html';
    e.respondWith(
      fetch(req).then(r => {
        if (r.ok) { const copia = r.clone(); caches.open(VERSION).then(c => c.put(pagina, copia)); }
        return r;
      }).catch(() => caches.match(pagina).then(r => r || caches.match('index.html')))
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

// ---------- Avisos de resultado ----------
// Cuando sale un sorteo nuevo en datos.json y tenías jugadas para esa fecha,
// muestra una notificación con el resultado, tus aciertos y si hubo premio.
// Además avisa cuando salen las jugadas del próximo sorteo (ver armarJugadas).
// Se revisa al abrir la app y, con la app instalada en Android, en segundo plano
// (Periodic Background Sync: Chrome decide cuándo, normalmente varias veces al día).
// En iPhone no existe revisión en segundo plano sin un servidor de push: avisa al abrir o volver a la app.
const AVISOS = 'ljm-avisos'; // caché aparte: no se borra al cambiar VERSION
const p2 = n => String(n).padStart(2, '0');
const seis = n => Array.isArray(n) && n.length === 6 && n.every(x => Number.isInteger(x) && x >= 1 && x <= 40) && new Set(n).size === 6;
const DIA = { 'Mié': 'miércoles', 'Sáb': 'sábado' };

async function leerMarca() {
  const r = await (await caches.open(AVISOS)).match('ultimo');
  return r ? r.text() : '';
}
async function guardarMarca(f) {
  await (await caches.open(AVISOS)).put('ultimo', new Response(f));
}

function armarAviso(d) {
  const s = (d && Array.isArray(d.sorteos)) ? d.sorteos[0] : null;
  if (!s || typeof s.f !== 'string' || !/^\d{2}\/\d{2}\/\d{4}$/.test(s.f) || !seis(s.n)) return null;
  const js = (Array.isArray(d.jugadas) ? d.jugadas : []).filter(j => j && j.f === s.f && seis(j.n));
  if (!js.length) return null;
  const mas = Number.isInteger(s.m) ? s.m : null;
  let mejor = 0;
  const lineas = js.map((j, i) => {
    const h = j.n.filter(x => s.n.includes(x));
    const mh = mas && j.m === mas;
    mejor = Math.max(mejor, h.length);
    return `Jugada ${i + 1}: ${h.length} acierto${h.length === 1 ? '' : 's'}` +
      (h.length ? ` (${h.map(p2).join(', ')})` : '') + (mh ? ' + Más' : '') +
      (h.length >= 3 ? ' · ¡PREMIO!' : '');
  });
  const gano = mejor >= 3;
  const fecha = `${DIA[s.d] || ''} ${s.f.slice(0, 5)}`.trim();
  return {
    f: s.f,
    titulo: gano ? `🎉 ¡Ganaste! Loto del ${fecha}` : `Loto del ${fecha}: ${mejor ? 'acertaste ' + mejor + ', sin premio' : 'sin aciertos'}`,
    cuerpo: `Salió ${s.n.map(p2).join('-')}${mas ? ' · Más ' + p2(mas) : ''}\n` + lineas.join('\n') +
      (gano ? '\nLeidsa paga desde 3 aciertos; confirma el monto en leidsa.com.' : '')
  };
}

async function activo() {
  const r = await (await caches.open(AVISOS)).match('activo');
  return r ? (await r.text()) === '1' : false;
}

// Aviso de jugadas listas: cuando salen las 2 jugadas del próximo sorteo (domingo y jueves),
// avisa con las jugadas y el acumulado (solo Loto + Loto Más). Una vez por sorteo y antes de las 9:00 PM del sorteo.
const sorteoMs = f => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(f || ''); return m ? Date.UTC(+m[3], +m[2] - 1, +m[1] + 1, 1, 0) : NaN; }; // 9:00 PM RD = 01:00 UTC del día siguiente
const mill = n => { const m = n / 1e6; return (Number.isInteger(m) ? m : +m.toFixed(1)).toLocaleString('en-US'); };
const masOk = m => Number.isInteger(m) && m >= 1 && m <= 12;

function armarJugadas(d, ac) {
  const P = d && d.proximo;
  if (!P || typeof P.f !== 'string' || !/^\d{2}\/\d{2}\/\d{4}$/.test(P.f)) return null;
  if (!(Date.now() < sorteoMs(P.f))) return null; // el sorteo ya pasó
  const js = (Array.isArray(P.jugadas) ? P.jugadas : []).filter(j => j && seis(j.n)).slice(0, 2);
  if (!js.length) return null;
  const fecha = `${DIA[P.d] || ''} ${P.f.slice(0, 5)}`.trim();
  const lineas = js.map((j, i) => `Jugada ${i + 1}: ${j.n.map(p2).join('-')}${masOk(j.m) ? ' · Más ' + p2(j.m) : ''}`);
  let acu = '';
  if (ac && typeof ac === 'object') {
    const lo = Number.isFinite(ac.loto) ? ac.loto : 0, ma = Number.isFinite(ac.mas) ? ac.mas : 0;
    if (lo + ma > 0) acu = `\nAcumulado: RD$ ${mill(lo + ma)} millones` + (lo && ma ? ` (Loto ${mill(lo)} + Más ${mill(ma)})` : '');
  }
  return { f: P.f, titulo: `Jugadas listas para el Loto del ${fecha}`, cuerpo: lineas.join('\n') + acu + '\nSorteo a las 9:00 PM.' };
}

async function leerMarcaJ() {
  const r = await (await caches.open(AVISOS)).match('jugadas');
  return r ? r.text() : '';
}
async function guardarMarcaJ(f) {
  await (await caches.open(AVISOS)).put('jugadas', new Response(f));
}

function notificar(titulo, cuerpo, tag) {
  // icon: bola a color, redonda. badge: silueta blanca sobre transparente (Android la usa en la barra).
  return self.registration.showNotification(titulo, {
    body: cuerpo, icon: new URL('notif-icon-192.png', self.registration.scope).href,
    badge: new URL('badge-96.png', self.registration.scope).href, lang: 'es', tag,
    renotify: true, data: { url: './' }
  });
}

async function revisar(forzar) {
  if (self.Notification && Notification.permission !== 'granted') return 'sin permiso';
  if (!forzar && !(await activo())) return 'desactivado'; // solo avisa si el usuario tocó "Activar avisos"
  const r = await fetch('datos.json?v=' + Date.now(), { cache: 'no-store' });
  if (!r.ok) return 'sin datos';
  const d = await r.json();
  let estado = 'nada';

  const a = armarAviso(d);
  if (a) {
    if (forzar || (await leerMarca()) !== a.f) {
      await notificar(a.titulo, a.cuerpo, 'resultado-' + a.f);
      await guardarMarca(a.f);
      estado = 'avisado';
    } else estado = 'ya avisado';
  }

  let ac = null;
  try { const ra = await fetch('data/acumulado/loto.json?v=' + Date.now(), { cache: 'no-store' }); if (ra.ok) ac = await ra.json(); } catch (e) {}
  const j = armarJugadas(d, ac);
  if (j) {
    if (forzar || (await leerMarcaJ()) !== j.f) {
      await notificar(j.titulo, j.cuerpo, 'jugadas-' + j.f);
      await guardarMarcaJ(j.f);
      estado = 'avisado';
    } else if (estado === 'nada') estado = 'ya avisado';
  }
  return estado;
}

self.addEventListener('periodicsync', e => {
  if (e.tag === 'revisar-sorteo') e.waitUntil(revisar(false).catch(() => {}));
});

self.addEventListener('message', e => {
  const t = e.data && e.data.tipo;
  if (t === 'revisar' || t === 'probar') {
    e.waitUntil(revisar(t === 'probar').then(x => e.source && e.source.postMessage({ tipo: 'aviso', estado: x })).catch(() => {}));
  }
});

self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
    for (const c of cs) if ('focus' in c) return c.focus();
    return self.clients.openWindow('./');
  }));
});
