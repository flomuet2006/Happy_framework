// Service worker : la page s'ouvre tout de suite, même PC éteint ou hors réseau, et les notifications ouvrent le bon écran.
//  - ESSENTIEL : sans ces fichiers la page ne marche pas ; ils sont tous en réserve, ou la nouvelle version ne s'installe pas.
//  - CONFORT : langues, polices des modes, mise en forme ; un fichier qui manque n'empêche rien.
//  - Le réseau passe d'abord (toujours la dernière version) ; s'il se tait, la réserve répond, sans refaire attendre chaque fichier.
// Les réponses du PC (/api/*), les mini-applis et les gros modèles 3D ne sont JAMAIS mis en réserve ici.
const VERSION = "happy-m-86";          // styles Jarvis et épuré, barre du bas, page 3D
const PARTAGE = "jarvis-partage";      // contenu partagé depuis une autre appli, en attente de la page
const COQUILLE = ["/", "/m.css", "/m-futur.css", "/m-jarvis.css", "/m-hud.css", "/m-fonctions.css", "/m-clair.css", "/modes.css", "/m-epure.css", "/modes.js", "/m-hud.js", "/m-fonctions.js", "/m-hud-avant.js", "/langue.js", "/happy-core-etats.js", "/happy-core-geometrie.js", "/happy-core-gl.js", "/happy-core-2d.js", "/happy-core.js", "/polices/rajdhani-500.woff2", "/polices/rajdhani-600.woff2", "/polices/rajdhani-700.woff2", "/polices/sharetechmono-400.woff2", "/m.js", "/m-verrou.js", "/m-sante.js", "/m-scene.js", "/demarrage.js", "/palette.js", "/manifest.webmanifest", "/icon-192.png"];
const CONFORT = ["/m-tablette.js", "/m-scanner.js", "/holo-tablette.css", "/holo-tablette.js", "/holo-vfx.js", "/holo-cherche.js", "/holo-marqueurs.js", "/holo-marques.js", "/holo-plan.js", "/holo-gestes.js", "/holo-motifs.js", "/md.js", "/m-point.js", "/point-scene.js", "/point-formes.js", "/terre.js", "/economie.js", "/langues/en.json", "/langues/es.json", "/langues/de.json", "/langues/ja.json", "/polices/plex-sans.woff2", "/polices/atkinson-next.woff2", "/polices/nunito.woff2", "/polices/literata.woff2", "/icon-512.png", "/icon-badge.png"];
const JAMAIS = /^\/(api|appli|partage|modeles|vendor)\//;
const DELAI = 2500, REPOS = 15000;     // attente du PC ; puis, s'il s'est tu, la réserve répond aussitôt pendant ce temps
let muetJusqua = 0;

self.addEventListener("install", e => {
  e.waitUntil((async () => {
    const c = await caches.open(VERSION), neuf = u => new Request(u, { cache: "reload" });
    await c.addAll(COQUILLE.map(neuf));
    await Promise.allSettled(CONFORT.map(u => c.add(neuf(u))));
    await self.skipWaiting();
  })());
});
self.addEventListener("activate", e => {
  e.waitUntil((async () => {
    await Promise.all((await caches.keys()).filter(k => k !== VERSION && k !== PARTAGE).map(k => caches.delete(k)));
    try { await self.registration.navigationPreload.enable(); } catch {}          // la page est demandée pendant que le service se réveille
    await self.clients.claim();
  })());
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
/** Le PC, sans l'attendre plus de DELAI. Un relais qui répond 502 (HAPPY fermé sur le PC) compte comme un silence. */
async function duPC(requete, avance) {
  const ctl = new AbortController(); let minuteur;
  const trop = new Promise((_, non) => { minuteur = setTimeout(() => { ctl.abort(); non(new Error("delai")); }, DELAI); });
  try {
    const r = await Promise.race([(async () => (await avance) || fetch(requete, { signal: ctl.signal }))(), trop]);
    if (r.status >= 500) throw new Error("relais");
    muetJusqua = 0; return r;
  } finally { clearTimeout(minuteur); }
}
async function repondre(e, url) {
  const page = e.request.mode === "navigate", cle = page ? "/" : url.pathname, c = await caches.open(VERSION);
  if (Date.now() < muetJusqua && !page) { const r = await c.match(cle); if (r) return r; }
  try {
    const r = await duPC(e.request, page ? e.preloadResponse : null);
    if (r.status === 200 && r.type === "basic" && (!page || /html/.test(r.headers.get("Content-Type") || ""))) e.waitUntil(c.put(cle, r.clone()));
    return r;
  } catch {
    muetJusqua = Date.now() + REPOS;
    return await c.match(cle) || new Response("", { status: 504, statusText: "PC injoignable" });          // jamais la page à la place d'un script ou d'une image
  }
}
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method === "POST" && url.origin === location.origin && url.pathname === "/partage") { e.respondWith(recevoirPartage(e.request)); return; }
  if (e.request.method !== "GET" || url.origin !== location.origin || JAMAIS.test(url.pathname)) return;
  if (e.request.mode === "navigate" && url.pathname !== "/" && url.pathname !== "/index.html") return;
  e.respondWith(repondre(e, url));
});

// ---------- notifications envoyées par le PC (Web Push) : iOS exige d'en afficher une à chaque message reçu ----------
const lienSur = u => { try { const x = new URL(u, location.origin); return x.origin === location.origin && x.pathname === "/" ? "/" + x.search : "/"; } catch { return "/"; } };
async function pastille() { try { await self.navigator.setAppBadge((await self.registration.getNotifications()).length || undefined); } catch {} }          // le nombre sur l'icône ; la page l'efface en s'ouvrant
self.addEventListener("push", e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = { corps: e.data ? e.data.text() : "" }; }
  const options = { body: d.corps || "", icon: "/icon-192.png", badge: "/icon-badge.png", tag: "jarvis-" + (d.cle || d.t || Date.now()),
                   data: { url: lienSur(d.url || "/"), cle: d.cle || "" } };
  // 6.0 : boutons (Android, ordinateurs). iOS ne les affiche pas : toucher la notification ouvre l'appli sur la question.
  if (Array.isArray(d.actions) && d.actions.length) { options.actions = d.actions.slice(0, 3); options.requireInteraction = true; }
  e.waitUntil(self.registration.showNotification(d.titre || "HAPPY", options).then(pastille));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const data = e.notification.data || {}, url = lienSur(data.url || "/");
  if (e.action && data.cle) {
    // bouton touché : la clé d'action (usage unique) suffit, pas besoin d'ouvrir l'appli
    e.waitUntil((async () => {
      let r;
      try { r = await (await fetch("/api/notif_action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ cle: data.cle, action: e.action }) })).json(); }
      catch { r = { message: "PC injoignable." }; }
      await self.registration.showNotification("HAPPY", { body: r.message || "C'est noté.", icon: "/icon-192.png", badge: "/icon-badge.png", tag: "jarvis-reponse" });
      for (const c of await self.clients.matchAll({ type: "window" })) c.postMessage({ type: "action", message: r.message });
      await pastille();
    })());
    return;
  }
  const plan = (url.match(/[?&]plan=([\w-]+)/) || [])[1];
  e.waitUntil((async () => {
    await pastille();
    for (const c of await self.clients.matchAll({ type: "window", includeUncontrolled: true })) {
      if (!("focus" in c)) continue;
      c.postMessage({ type: "ouvrir", plan, url });                               // l'appli est déjà ouverte : elle va elle-même au bon écran
      try { return await c.focus(); } catch { break; }
    }
    return self.clients.openWindow(url);
  })());
});
// L'abonnement a expiré : seule la page connaît le jeton du téléphone, c'est elle qui se réabonne (tout de suite si elle est ouverte).
self.addEventListener("pushsubscriptionchange", e => {
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(cs => cs.forEach(c => c.postMessage({ type: "reabonner" }))));
});
