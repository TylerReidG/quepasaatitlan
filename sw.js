/* Qué Pasa: keeps the last schedule on the phone, so the calendar opens with a weak signal or none.
   When there is a signal, the page and the schedule always come fresh from the site. The saved copy is used
   only when the site does not answer within a few seconds. Pictures and fonts are used from the saved copy first. */
const V = 'qp-4';
const FONTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => Promise.all(['./', 'manifest.webmanifest', 'icon-192.png', 'events.json', 'events-web.json', 'blurbs.json', 'contacts.json', 'contacts-venues.json', 'posters.json', 'schedules.json', 'offerings.json', 'hostform.json', 'analytics.json', 'es.json', 'en.json', 'photos.json', 'pins.json', 'causes.json'].map(f => c.add(f).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
const marked = async res => {
  const h = new Headers(res.headers); h.set('x-qp-saved', '1');
  return new Response(await res.blob(), { status: res.status, statusText: res.statusText, headers: h });
};
/* A language switch reloads the page. For the next few seconds everything comes from the saved copy at once,
   so the other language shows without waiting for the network. */
let FAST = 0;
self.addEventListener('message', e => {
  if (e.data && e.data.qpFast) FAST = Date.now();
  if (e.data && e.data.qpV && e.ports && e.ports[0]) e.ports[0].postMessage({ v: 4 });   // the page asks which copy of this helper is in charge
});
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET') return;
  if (/\.ics$/i.test(u.pathname)) return;   // a calendar file goes straight from the site to the phone, so the phone's own Add screen opens
  const own = u.origin === self.location.origin, font = FONTS.includes(u.hostname);
  if (!own && !font) return;
  const key = own ? u.origin + u.pathname : r.url;
  const image = own && /\.(jpg|jpeg|png|webp|svg)$/i.test(u.pathname);
  e.respondWith((async () => {
    const c = await caches.open(V), saved = await c.match(key);
    const net = fetch(r).then(res => { if (res && (res.ok || res.type === 'opaque')) c.put(key, res.clone()).catch(() => {}); return res; });
    if ((image || font) && saved) { net.catch(() => {}); return saved; }
    if (saved && Date.now() - FAST < 2500) { net.catch(() => {}); return saved; }
    if (!saved) return net;
    const slow = new Promise(done => setTimeout(done, 4000, null));
    try { const res = await Promise.race([net, slow]); if (res && res.ok) return res; } catch (x) {}
    net.catch(() => {});
    return own ? marked(saved) : saved;
  })());
});
