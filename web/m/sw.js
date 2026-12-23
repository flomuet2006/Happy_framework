// Service worker minimal : garde en cache la « coquille » de la page pour qu'elle
// s'ouvre instantanément. Les appels /api/* ne sont JAMAIS mis en cache.
const VERSION = "happy-m-69";          // langues, nouveau thème clair et modes de vie : cache mobile mis à jour
const PARTAGE = "jarvis-partage";      // contenu partagé depuis une autre appli, en attente de la page
const COQUILLE = ["/", "/m.css", "/m-futur.css", "/m-jarvis.css", "/m-hud.css", "/m-clair.css", "/modes.css", "/modes.js", "/m-hud.js", "/m-hud-avant.js", "/langue.js", "/happy-core-etats.js", "/happy-core-geometrie.js", "/happy-core-gl.js", "/happy-core-2d.js", "/happy-core.js", "/polices/rajdhani-500.woff2", "/polices/rajdhani-600.woff2", "/polices/rajdhani-700.woff2", "/polices/sharetechmono-400.woff2", "/m.js", "/demarrage.js", "/palette.js", "/manifest.webmanifest", "/icon-192.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(VERSION).then(c => c.addAll(COQUILLE)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION && k !== PARTAGE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
// « Partager › HAPPY » (Android) : le contenu est gardé ici, puis la page l'envoie au PC avec SON jeton.
async function recevoirPartage(requete) {
  try {
    const f = await requete.formData(), c = await caches.open(PARTAGE);
    for (const k of await c.keys()) await c.delete(k);
    const champ = k => String(f.get(k) || "").trim().slice(0, 2000);
    const titre = champ("titre"), texte = champ("texte"), lien = champ("lien") || (texte.match(/https?:\/\/\S+/) || [""])[0];
    const fichiers = f.getAll("fichiers").filter(x => x && x.size).slice(0, 6);
    await c.put("/partage/meta", new Response(JSON.stringify({ titre, texte, lien, n: fichiers.length, noms: fichiers.map(x => x.name), types: fichiers.map(x => x.type) })));
    for (let i = 0; i < fichiers.length; i++) await c.put("/partage/f/" + i, new Response(fichiers[i]));
  } catch {}
  return Response.redirect("/?partage=1", 303);
}
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method === "POST" && url.origin === location.origin && url.pathname === "/partage") { e.respondWith(recevoirPartage(e.request)); return; }
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // réseau d'abord (toujours la dernière version), cache en secours hors ligne.
  // Délai court : si CE PC est éteint, la page s'ouvre quand même depuis le cache
  // et bascule sur un autre PC du groupe (m.js) au lieu d'attendre indéfiniment.
  const ctl = new AbortController(); const minuteur = setTimeout(() => ctl.abort(), 2500);
  e.respondWith(fetch(e.request, { signal: ctl.signal }).finally(() => clearTimeout(minuteur)).then(r => {
    if (r.ok) { const copie = r.clone(); caches.open(VERSION).then(c => c.put(e.request, copie)); }
    return r;
  }).catch(() => caches.match(e.request).then(r => r || caches.match("/"))));
});

// Notifications envoyées par le PC (Web Push). iOS exige d'afficher une notification à chaque message reçu.
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = { corps: e.data ? e.data.text() : "" }; }
  const options = { body: d.corps || "", icon: "/icon-192.png", badge: "/icon-192.png", tag: "jarvis-" + (d.t || Date.now()),
                   data: { url: typeof d.url === "string" && d.url.startsWith("/") ? d.url : "/", cle: d.cle || "" } };
  // 6.0 : boutons (Android, ordinateurs). iOS ne les affiche pas : toucher la notification ouvre l'appli sur la question.
  if (Array.isArray(d.actions) && d.actions.length) { options.actions = d.actions.slice(0, 3); options.requireInteraction = true; }
  e.waitUntil(self.registration.showNotification(d.titre || "HAPPY", options));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const data = e.notification.data || {}, url = data.url || "/";
  if (e.action && data.cle) {
    // bouton touché : la clé d'action (usage unique) suffit, pas besoin d'ouvrir l'appli
    e.waitUntil(fetch("/api/notif_action", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cle: data.cle, action: e.action }) }).then(r => r.json()).catch(() => ({ message: "PC injoignable." }))
      .then(r => self.registration.showNotification("HAPPY", { body: r.message || "C'est noté.", icon: "/icon-192.png", tag: "jarvis-reponse" })
      .then(() => self.clients.matchAll({ type: "window" }).then(cs => cs.forEach(c => c.postMessage({ type: "action", message: r.message }))))));
    return;
  }
  const plan = (url.match(/[?&]plan=([\w-]+)/) || [])[1];
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(cs => {
    for (const c of cs) { if ("focus" in c) { if (plan) c.postMessage({ type: "ouvrir", plan }); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
