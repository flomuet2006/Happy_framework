// Réseau de la maison (10.1) : la carte des appareils connectés à la box, en plein écran.
// Au centre la box, autour les appareils présents (anneau intérieur) et ceux vus récemment (anneau extérieur, estompés).
// Les inconnus pulsent en rouge. Le balayage du radar ne tourne QUE pendant une vraie analyse : aucune activité inventée.
// Les points qui circulent entre ce PC, la box et Internet suivent le VRAI débit de la carte réseau du PC (psutil) :
// pas de débit, pas de points. Le trafic des autres appareils n'est pas visible d'ici : il n'est pas dessiné.
// Données : GET /api/reseau (happy_reseau.py). Actions : analyser, « c'est à moi » / renommer, oublier.

import { ouvrirScan, finScan } from "./visage.js";

const TAU = Math.PI * 2;
const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;

let H, opts, racine, cv, ctx, donnees = null, noeuds = [], couleurs = {}, boucle = 0, ouvert = false;
let survol = -1, choisi = "", edition = "", balayage = 0, t0 = performance.now(), dpr = 1, W = 0, Hh = 0;
let inet = null, flux = [], reserve = [0, 0], tPrec = 0, sonde = 0, applisPc = [], liensPc = {};
// Déverrouillage : `hello` = la demande est VRAIMENT en attente sur le PC ; `verdict` = sa vraie réponse, affichée 1,6 s
let hello = false, verdict = null;

// angle stable par appareil : un appareil garde sa place d'une ouverture à l'autre
const graine = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967296; };
const estBox = a => /(^|[^a-z])(box|bbox|livebox|freebox|sfr|router|routeur|gateway|passerelle)/i.test(a.nom) || /\.(1|254)$/.test(a.ip);
// le nom sans l'adresse IP entre parenthèses : l'adresse est déjà affichée en dessous
const nomCourt = a => String(a.nom || "").replace(/\s*\(\d{1,3}(?:\.\d{1,3}){3}\)$/, "");
const depuis = t => { if (!t) return ""; const m = Math.round((Date.now() / 1000 - t) / 60);
  return m < 1 ? "à l'instant" : m < 60 ? `il y a ${m} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`; };

function construire() {
  racine = document.createElement("div");
  racine.id = "cq-reseau"; racine.hidden = true;
  racine.innerHTML = `
    <canvas id="cq-reseau-c"></canvas>
    <header class="cq-ciel-haut">
      <div><h2>Réseau de la maison</h2><p id="cq-reseau-info">Chargement…</p></div>
      <button type="button" id="cq-reseau-scan">Analyser maintenant</button>
      <button type="button" id="cq-reseau-fermer" title="Fermer (Échap)">✕</button>
    </header>
    <aside class="cq-reseau-liste"><section id="cq-reseau-verrou" hidden><h4>Analyse verrouillée</h4>
        <p id="cq-reseau-verrou-p"></p>
        <button type="button" id="cq-reseau-hello" class="plein">Me reconnaître</button></section><section id="cq-reseau-maison" hidden></section><section id="cq-reseau-cnx"></section><h3 id="cq-reseau-titre"></h3><ul id="cq-reseau-ul"></ul>
      <section id="cq-reseau-bbox" hidden><h3>Liste de la box</h3><p id="cq-reseau-bbox-p"></p>
        <form id="cq-reseau-bbox-f"><input type="password" id="cq-reseau-bbox-mdp" autocomplete="off" maxlength="128" placeholder="Mot de passe admin de la Bbox">
        <button type="submit" class="plein">Relier</button></form><button type="button" id="cq-reseau-bbox-oublier" hidden>Oublier le mot de passe</button></section>
      <button type="button" id="cq-reseau-effacer" hidden>Ce n'est pas mon réseau : tout effacer</button>
      <button type="button" id="cq-reseau-verrouiller" hidden>Verrouiller l'analyse du réseau</button></aside>
    <div class="cq-ciel-legende cq-reseau-legende">
      <span><i class="moi"></i>Ce PC</span><span><i class="connu"></i>Tes appareils</span><span><i class="inconnu"></i>Inconnu</span><span><i class="absent"></i>Vu récemment</span><span title="Connexions ouvertes par ce PC vers un autre appareil de la maison. Celles entre deux autres appareils ne passent pas par ce PC : elles ne sont pas visibles d'ici."><i class="lien"></i>Relié à ce PC</span>
    </div>
    <p class="cq-ciel-aide">Je te préviens sur le téléphone quand un appareil inconnu se connecte · « qui est connecté au Wi-Fi ? » · Échap pour fermer</p>`;
  document.body.appendChild(racine);
  cv = racine.querySelector("#cq-reseau-c"); ctx = cv.getContext("2d");
  racine.querySelector("#cq-reseau-fermer").onclick = fermer;
  racine.querySelector("#cq-reseau-scan").onclick = analyser;
  cv.addEventListener("mousemove", e => { const i = toucher(e); if (i !== survol) { survol = i; cv.style.cursor = i >= 0 ? "pointer" : "default"; } });
  cv.addEventListener("click", e => { const i = toucher(e); choisir(i >= 0 ? noeuds[i].a.mac : ""); });
  racine.querySelector("#cq-reseau-ul").addEventListener("click", clicListe);
  racine.querySelector("#cq-reseau-maison").addEventListener("click", async e => {
    const b = e.target.closest("button[data-m]"); if (!b) return;
    if (b.dataset.m === "oui") { b.disabled = true; if (donnees) { donnees.en_cours = true; rendreListe(); }
      return recevoir(await H.api("reseau", { action: "regler", cle: "confirmer" })); }
    fermer();
  });
  racine.querySelector("#cq-reseau-effacer").onclick = () => effacer(true);
  racine.querySelector("#cq-reseau-bbox-f").addEventListener("submit", async e => {
    e.preventDefault(); const c = racine.querySelector("#cq-reseau-bbox-mdp"), mdp = c.value; c.value = "";
    if (!mdp) return;
    racine.querySelector("#cq-reseau-bbox-p").textContent = "Connexion à la box…";
    recevoir(await H.api("reseau", { action: "regler", cle: "bbox", valeur: { mdp } }));
  });
  racine.querySelector("#cq-reseau-bbox-oublier").onclick = async () => recevoir(await H.api("reseau", { action: "regler", cle: "bbox_oublier" }));
  racine.querySelector("#cq-reseau-hello").onclick = deverrouiller;
  racine.querySelector("#cq-reseau-verrouiller").onclick = async () => recevoir(await H.api("reseau", { action: "regler", cle: "verrouiller" }));
  racine.querySelector("#cq-reseau-ul").addEventListener("keydown", e => {
    if (e.key === "Enter" && e.target.matches("input")) { e.preventDefault(); valider(e.target.closest("li").dataset.mac, e.target.value); }
    if (e.key === "Escape" && e.target.matches("input")) { e.stopPropagation(); edition = ""; rendreListe(); }
  });
  document.addEventListener("keydown", e => { if (ouvert && e.key === "Escape" && !e.target.matches("input")) fermer(); });
  addEventListener("resize", () => { if (ouvert) taille(); });
}

function lireCouleurs() {
  const st = getComputedStyle(document.documentElement), v = (n, d) => st.getPropertyValue(n).trim() || d;
  couleurs = { accent: v("--accent", "#5ad8ff"), soft: v("--soft", "#cdf3ff"), texte: v("--text", "#dff6ff"), muted: v("--muted", "#7f9cab"),
    rouge: v("--red", "#ff5a4d"), or: v("--gold", "#ffb347"), deep: v("--deep", "#0a3a52") };
}
function taille() {
  dpr = Math.min(2, devicePixelRatio || 1); W = innerWidth; Hh = innerHeight;
  cv.width = W * dpr; cv.height = Hh * dpr; cv.style.width = W + "px"; cv.style.height = Hh + "px";
  disposer();
}

// centre de la carte : à gauche de la liste
const centre = () => ({ x: Math.max(260, (W - 380) / 2), y: Hh / 2 + 10, r: Math.min((W - 380) * 0.42, Hh * 0.36) });

function disposer() {
  if (!donnees) { noeuds = []; return; }
  const l = donnees.appareils || [], c = centre();
  const box = l.find(a => a.present && !a.moi && estBox(a)) || null;
  const presents = l.filter(a => a.present && a !== box), absents = l.filter(a => !a.present && a !== box);
  const placer = (liste, rayon) => liste.map((a, i) => {
    // réparti régulièrement, décalé par la graine pour un aspect naturel mais stable
    // le secteur du haut reste libre : c'est le chemin vers Internet
    const libre = .8, pas = (TAU - libre) / Math.max(1, liste.length);
    const ang = -Math.PI / 2 + libre / 2 + pas * (i + .5) + (graine(a.mac) - .5) * pas * .4;
    const r = liste.length > 16 ? rayon * (i % 2 ? 1.13 : .87) : rayon;
    return { a, x: c.x + Math.cos(ang) * r, y: c.y + Math.sin(ang) * r * .78, ang };
  });
  const dedans = placer(presents, c.r * .62), dehors = placer(absents, c.r * .9);
  // anneau extérieur : on écarte chaque appareil des appareils de l'anneau intérieur (étiquettes lisibles)
  const ecart = (x, y) => Math.abs(Math.atan2(Math.sin(x - y), Math.cos(x - y)));
  for (const n of dehors) {
    let meilleur = n.ang;
    for (let k = 0; k < 12 && dedans.some(d => ecart(d.ang, meilleur) < .42); k++) meilleur = n.ang + (k % 2 ? -1 : 1) * Math.ceil((k + 1) / 2) * .14;
    n.ang = meilleur; n.x = c.x + Math.cos(meilleur) * c.r * .9; n.y = c.y + Math.sin(meilleur) * c.r * .9 * .78;
  }
  noeuds = [...(box ? [{ a: box, x: c.x, y: c.y, ang: 0, box: true }] : []), ...dedans, ...dehors];
  inet = { x: c.x, y: Math.max(118, c.y - c.r * .87 - 46) };
  placerEtiquettes(c);
}

// Beaucoup d'appareils : les étiquettes se chevauchaient. Chacune prend une place libre (avec son adresse, sinon sans) ;
// celles qui ne tiennent pas n'apparaissent qu'au survol ou quand l'appareil est choisi (la liste à droite les montre toutes).
function placerEtiquettes(c) {
  const pris = [{ x0: c.x - 70, y0: c.y + 18, x1: c.x + 70, y1: c.y + 52 }];     // l'étiquette de la box
  if (inet) pris.push({ x0: inet.x - 14, y0: inet.y - 14, x1: inet.x + 100, y1: inet.y + 24 });
  for (const n of noeuds) if (!n.box) pris.push({ x0: n.x - 7, y0: n.y - 7, x1: n.x + 7, y1: n.y + 7 });   // les points eux-mêmes
  const croise = r => pris.some(p => r.x0 < p.x1 && r.x1 > p.x0 && r.y0 < p.y1 && r.y1 > p.y0);
  const ordre = noeuds.filter(n => !n.box).sort((p, q) => (q.a.moi - p.a.moi) || ((!q.a.connu && q.a.present) - (!p.a.connu && p.a.present)) || (q.a.present - p.a.present));
  for (const n of ordre) {
    const co = Math.cos(n.ang), si = Math.sin(n.ang), dehors = co > .45 ? "left" : co < -.45 ? "right" : "center";
    ctx.font = "500 13px system-ui, sans-serif";
    const nom = nomCourt(n.a), lnom = Math.min(ctx.measureText(nom.length > 28 ? nom.slice(0, 27) + "…" : nom).width, 230) + 4;
    ctx.font = "10.5px ui-monospace, monospace";
    const lsous = ctx.measureText(n.a.present ? n.a.ip : "vu " + depuis(n.a.dernier)).width + 4;
    // d'abord vers l'extérieur, puis au-dessus, en dessous, de l'autre côté ; avec l'adresse, sinon le nom seul
    const places = [[dehors, dehors === "center" ? (si > 0 ? 24 : -30) : 1], ["center", -16], ["center", 24],
      ...(dehors === "center" ? [] : [[dehors === "left" ? "right" : "left", 1]])];
    n.lab = { voir: false };
    for (const sous of [true, false]) {
      const larg = sous ? Math.max(lnom, lsous) : lnom, h = sous ? 28 : 15;
      const ok = places.find(([cote, dy]) => {
        const ex = cote === "left" ? n.x + 14 : cote === "right" ? n.x - 14 : n.x, ey = n.y + dy;
        const x0 = cote === "left" ? ex : cote === "right" ? ex - larg : ex - larg / 2, r = { x0, y0: ey - 12, x1: x0 + larg, y1: ey - 12 + h };
        if (croise(r)) return false;
        pris.push(r); n.lab = { ex, ey, cote, sous, voir: true }; return true;
      });
      if (ok) break;
    }
    if (!n.lab.voir) {            // au survol : à la place d'origine
      n.lab = { ex: dehors === "left" ? n.x + 14 : dehors === "right" ? n.x - 14 : n.x, ey: n.y + (dehors === "center" ? (si > 0 ? 24 : -30) : 1), cote: dehors, sous: true, voir: false };
    }
  }
}
async function deverrouiller() {
  const b = racine.querySelector("#cq-reseau-hello"); b.disabled = true; b.textContent = "Vérification en cours…";
  hello = true; verdict = null;
  ouvrirScan(H, { titre: "Qui est là ?", apres: "Windows Hello : confirme dans la fenêtre de Windows…" });
  const r = await H.api("reseau", { action: "regler", cle: "deverrouiller" });
  hello = false; verdict = { ok: !!(r && r.ok !== false && !r.verrouille), t: performance.now(), message: (r && r.message) || "PC injoignable." };
  finScan(verdict.ok, verdict.message);
  b.disabled = false; b.textContent = "Me reconnaître";
  recevoir(r);
}
// Visage stylisé au centre quand l'analyse est verrouillée (le vrai scan s'affiche par-dessus : web/visage.js).
function visage(t, c) {
  const x = c.x, y = c.y - 10, w = 62, h = 82, fini = verdict && performance.now() - verdict.t < 1600;
  const col = fini ? (verdict.ok ? couleurs.accent : couleurs.rouge) : couleurs.soft;
  ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = 1.4; ctx.globalAlpha = .9;
  ctx.beginPath(); ctx.ellipse(x, y, w, h, 0, 0, TAU); ctx.stroke();
  ctx.globalAlpha = .45; ctx.lineWidth = 1;
  for (const k of [-.45, 0, .45]) { ctx.beginPath(); ctx.ellipse(x, y, w * Math.cos(k * 1.2), h, 0, 0, TAU); ctx.stroke(); }
  for (const k of [-.5, -.15, .2, .55]) { const yy = y + k * h, ww = w * Math.sqrt(1 - k * k); ctx.beginPath(); ctx.moveTo(x - ww, yy); ctx.lineTo(x + ww, yy); ctx.stroke(); }
  ctx.globalAlpha = .9; ctx.lineWidth = 1.6;
  for (const s of [-1, 1]) { ctx.beginPath(); ctx.ellipse(x + s * 22, y - 14, 9, 4, 0, 0, TAU); ctx.stroke(); }
  ctx.beginPath(); ctx.moveTo(x, y - 6); ctx.lineTo(x - 5, y + 16); ctx.lineTo(x + 3, y + 18); ctx.stroke();
  ctx.beginPath(); ctx.arc(x, y + 30, 16, .25 * Math.PI, .75 * Math.PI); ctx.stroke();
  // coins de visée
  const L = 18, X0 = x - w - 22, X1 = x + w + 22, Y0 = y - h - 18, Y1 = y + h + 18;
  ctx.lineWidth = 2; ctx.beginPath();
  for (const [px, py, sx, sy] of [[X0, Y0, 1, 1], [X1, Y0, -1, 1], [X0, Y1, 1, -1], [X1, Y1, -1, -1]]) { ctx.moveTo(px, py + sy * L); ctx.lineTo(px, py); ctx.lineTo(px + sx * L, py); }
  ctx.stroke();
  if (hello && !calme) {                        // ligne de lecture : seulement pendant que Windows vérifie vraiment
    const k = (Math.sin(t * 2.2) + 1) / 2, yy = Y0 + 6 + k * (Y1 - Y0 - 12);
    const g = ctx.createLinearGradient(0, yy - 14, 0, yy + 2); g.addColorStop(0, "transparent"); g.addColorStop(1, rgba(couleurs.accent, .35));
    ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(X0, yy - 14, X1 - X0, 16);
    ctx.strokeStyle = couleurs.accent; ctx.beginPath(); ctx.moveTo(X0, yy); ctx.lineTo(X1, yy); ctx.stroke();
  }
  ctx.globalAlpha = 1; ctx.textAlign = "center"; ctx.font = "600 12px ui-monospace, monospace"; ctx.fillStyle = col;
  ctx.fillText(hello ? "VÉRIFICATION EN COURS" : fini ? (verdict.ok ? "IDENTITÉ VÉRIFIÉE" : "NON VÉRIFIÉ") : "ANALYSE VERROUILLÉE", x, Y1 + 30);
  if (fini && !verdict.ok) { ctx.font = "12px system-ui, sans-serif"; ctx.fillStyle = couleurs.muted; ctx.fillText(verdict.message.slice(0, 90), x, Y1 + 50); }
  ctx.restore();
}
async function effacer(demander) {
  if (demander && !confirm("Effacer la liste des appareils de ce réseau ? HAPPY ne le surveillera plus. Chez toi, il suffira de relancer une analyse.")) return;
  recevoir(await H.api("reseau", { action: "regler", cle: "effacer" }));
}

function toucher(e) {
  const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  let best = -1, d0 = 26 * 26;
  noeuds.forEach((n, i) => { const d = (n.x - x) ** 2 + (n.y - y) ** 2; if (d < d0) { d0 = d; best = i; } });
  return best;
}

// transparence quel que soit le format de la couleur du thème (#hex, rgb(), nom…)
const memo = {};
function rgba(c, a) {
  const k = c + a; if (memo[k]) return memo[k];
  ctx.fillStyle = "#000"; ctx.fillStyle = c; const v = ctx.fillStyle;
  let r = 0, g = 0, b = 0;
  if (v[0] === "#") { r = parseInt(v.slice(1, 3), 16); g = parseInt(v.slice(3, 5), 16); b = parseInt(v.slice(5, 7), 16); }
  else { const m = v.match(/[\d.]+/g) || [0, 0, 0]; [r, g, b] = m.map(Number); }
  return (memo[k] = `rgba(${r},${g},${b},${a})`);
}
function couleur(a) { return a.moi ? couleurs.or : !a.connu ? couleurs.rouge : couleurs.accent; }

function dessiner(now) {
  const t = (now - t0) / 1000, c = centre();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, Hh);
  // anneaux et graduations (décor fixe, tourne très lentement)
  ctx.save(); ctx.translate(c.x, c.y); ctx.scale(1, .78);
  for (const [k, rr] of [[0, c.r * .62], [1, c.r], [2, c.r * 1.12]]) {
    ctx.beginPath(); ctx.arc(0, 0, rr, 0, TAU);
    ctx.strokeStyle = couleurs.accent; ctx.globalAlpha = k === 2 ? .08 : .18; ctx.lineWidth = k === 2 ? 6 : 1; ctx.stroke();
  }
  ctx.globalAlpha = .35; ctx.lineWidth = 1;
  const rot = calme ? 0 : t * .03;
  for (let i = 0; i < 120; i++) {
    const a = i / 120 * TAU + rot, l = i % 10 ? 4 : 10, r1 = c.r * 1.12;
    ctx.beginPath(); ctx.moveTo(Math.cos(a) * r1, Math.sin(a) * r1); ctx.lineTo(Math.cos(a) * (r1 + l), Math.sin(a) * (r1 + l)); ctx.stroke();
  }
  // balayage : seulement pendant une vraie analyse
  if (donnees && donnees.en_cours) {
    balayage = (balayage + (calme ? 0 : .045)) % TAU;
    const g = ctx.createConicGradient ? ctx.createConicGradient(balayage - .9, 0, 0) : null;
    if (g) { g.addColorStop(0, "transparent"); g.addColorStop(.14, rgba(couleurs.accent, .33)); g.addColorStop(.145, "transparent");
      ctx.globalAlpha = .9; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, c.r * 1.12, 0, TAU); ctx.fill(); }
  }
  ctx.restore();
  if (hello || (donnees && donnees.verrouille) || (verdict && performance.now() - verdict.t < 1600)) { visage(t, c); return; }
  // liens box -> appareils présents
  const hub = noeuds.find(n => n.box) || { x: c.x, y: c.y };
  for (const n of noeuds) {
    if (n.box || !n.a.present) continue;
    ctx.globalAlpha = n.a.mac === choisi ? .8 : .28; ctx.strokeStyle = couleur(n.a); ctx.lineWidth = n.a.mac === choisi ? 1.6 : 1;
    ctx.setLineDash(n.a.connu ? [] : [4, 5]); ctx.beginPath(); ctx.moveTo(hub.x, hub.y); ctx.lineTo(n.x, n.y); ctx.stroke();
  }
  ctx.setLineDash([]);
  // Internet, au-dessus de la box : lien plein s'il répond, pointillé rouge s'il est coupé
  const cx = (donnees && donnees.connexion) || {}, coupe = cx.net_ok === false, pc = noeuds.find(n => n.a && n.a.moi);
  if (inet) {
    ctx.globalAlpha = .55; ctx.strokeStyle = coupe ? couleurs.rouge : couleurs.accent; ctx.lineWidth = 1.2;
    ctx.setLineDash(coupe ? [5, 6] : []); ctx.beginPath(); ctx.moveTo(hub.x, hub.y); ctx.lineTo(inet.x, inet.y); ctx.stroke(); ctx.setLineDash([]);
    ctx.globalAlpha = 1; ctx.strokeStyle = coupe ? couleurs.rouge : couleurs.soft; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(inet.x, inet.y, 11, 0, TAU); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(inet.x, inet.y, 5, 11, 0, 0, TAU); ctx.moveTo(inet.x - 11, inet.y); ctx.lineTo(inet.x + 11, inet.y); ctx.stroke();
    etiquette(inet.x + 20, inet.y + 4, "Internet", "", coupe ? couleurs.rouge : couleurs.soft, true, "left");
    ctx.textAlign = "left"; ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = coupe ? couleurs.rouge : couleurs.muted;
    ctx.fillText(cx.net_ms != null ? `${Math.round(cx.net_ms)} ms` : cx.mesure ? "ne répond pas" : "mesure…", inet.x + 20, inet.y + 18);
  }
  // flux réels du PC : réception (Internet -> box -> PC, bleu) et envoi (PC -> box -> Internet, or)
  const dt = tPrec ? Math.min(.1, t - tPrec) : 0; tPrec = t;
  if (pc && inet && !calme) {
    [cx.descendant || 0, cx.montant || 0].forEach((debit, sens) => {
      const parSeconde = debit > 200 ? Math.min(16, 1.5 + 3.2 * Math.log10(debit / 1000 + 1)) : 0;
      reserve[sens] += parSeconde * dt;
      while (reserve[sens] >= 1 && flux.length < 160) { reserve[sens] -= 1; flux.push({ sens, p: 0, v: .55 + Math.random() * .2 }); }
      if (!parSeconde) reserve[sens] = 0;
    });
    const chemin = sens => sens ? [pc, hub, inet] : [inet, hub, pc];
    flux = flux.filter(f => (f.p += f.v * dt) < 1);
    for (const f of flux) {
      const [a, b, c2] = chemin(f.sens), k = f.p < .5 ? f.p * 2 : (f.p - .5) * 2, [u, v] = f.p < .5 ? [a, b] : [b, c2];
      const x = u.x + (v.x - u.x) * k, y = u.y + (v.y - u.y) * k;
      ctx.globalAlpha = .9; ctx.fillStyle = f.sens ? couleurs.or : couleurs.accent;
      ctx.beginPath(); ctx.arc(x, y, 2.2, 0, TAU); ctx.fill();
    }
    ctx.globalAlpha = 1;
  }
  // vraies connexions de CE PC vers un autre appareil de la maison (psutil) : arc or, avec le nom de l'appli
  if (pc) {
    for (const n of noeuds) {
      const qui = !n.box && n.a.present && !n.a.moi && liensPc[n.a.ip];
      if (!qui) continue;
      const mx = (pc.x + n.x) / 2, my = (pc.y + n.y) / 2, dx = n.x - pc.x, dy = n.y - pc.y, L = Math.hypot(dx, dy) || 1;
      const kx = mx - dy / L * L * .18, ky = my + dx / L * L * .18;              // courbe : on la distingue du rayon box -> appareil
      ctx.globalAlpha = .75; ctx.strokeStyle = couleurs.or; ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.moveTo(pc.x, pc.y); ctx.quadraticCurveTo(kx, ky, n.x, n.y); ctx.stroke();
      if (!calme) {
        const k = (t * .5) % 1, x = (1 - k) * (1 - k) * pc.x + 2 * (1 - k) * k * kx + k * k * n.x, y = (1 - k) * (1 - k) * pc.y + 2 * (1 - k) * k * ky + k * k * n.y;
        ctx.globalAlpha = .95; ctx.fillStyle = couleurs.or; ctx.beginPath(); ctx.arc(x, y, 2.2, 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = .9; ctx.font = "10px ui-monospace, monospace"; ctx.textAlign = "center"; ctx.fillStyle = couleurs.or;
      ctx.fillText(qui.slice(0, 2).join(", ").slice(0, 32), (pc.x + 2 * kx + n.x) / 4, (pc.y + 2 * ky + n.y) / 4 - 6);
    }
    ctx.globalAlpha = 1;
  }
  // centre : la box (ou un moyeu si elle ne s'est pas présentée)
  const pouls = calme ? .5 : (Math.sin(t * 1.6) + 1) / 2;
  ctx.globalAlpha = 1;
  const halo = ctx.createRadialGradient(hub.x, hub.y, 0, hub.x, hub.y, 60);
  halo.addColorStop(0, rgba(couleurs.accent, .4)); halo.addColorStop(1, "transparent");
  ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(hub.x, hub.y, 60, 0, TAU); ctx.fill();
  hexagone(hub.x, hub.y, 18, couleurs.accent, 1);
  etiquette(hub.x, hub.y + 34, noeuds.find(n => n.box)?.a.nom || "Box",
    [noeuds.find(n => n.box)?.a.ip, cx.box_ms != null ? `${Math.round(cx.box_ms)} ms` : cx.box_ok === false ? "ne répond pas" : ""].filter(Boolean).join(" · "),
    cx.box_ok === false ? couleurs.rouge : couleurs.soft, true);
  // appareils
  noeuds.forEach((n, i) => {
    if (n.box) return;
    const a = n.a, col = couleur(a), sur = i === survol || a.mac === choisi;
    ctx.globalAlpha = a.present ? 1 : .38;
    if (!a.connu && a.present) {                                 // inconnu : onde qui s'élargit
      const k = calme ? .5 : (t * .8) % 1;
      ctx.strokeStyle = col; ctx.globalAlpha = (1 - k) * .7; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(n.x, n.y, 10 + k * 26, 0, TAU); ctx.stroke(); ctx.globalAlpha = 1;
    }
    const g = ctx.createRadialGradient(n.x, n.y, 0, n.x, n.y, sur ? 26 : 20);
    g.addColorStop(0, rgba(col, a.present ? .67 : .27)); g.addColorStop(1, "transparent");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(n.x, n.y, sur ? 26 : 20, 0, TAU); ctx.fill();
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(n.x, n.y, a.moi ? 6.5 : 5, 0, TAU); ctx.fill();
    if (a.moi) { ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(n.x, n.y, 11 + pouls * 2, 0, TAU); ctx.stroke(); }
    // étiquette vers l'extérieur, à la place libre trouvée par placerEtiquettes (au survol : toujours, avec l'adresse)
    const lab = n.lab;
    if (lab && lab.voir) {
      etiquette(lab.ex, lab.ey, nomCourt(a), lab.sous || sur ? (a.present ? a.ip : "vu " + depuis(a.dernier)) : "", a.connu ? couleurs.texte : couleurs.rouge, sur, lab.cote);
    }
    ctx.globalAlpha = 1;
  });
  const s = noeuds[survol];
  if (s && !s.box && s.lab && !s.lab.voir) {
    ctx.font = "600 13px system-ui, sans-serif"; const w = ctx.measureText(nomCourt(s.a)).width + 12;
    const x0 = s.lab.cote === "left" ? s.lab.ex - 6 : s.lab.cote === "right" ? s.lab.ex - w + 6 : s.lab.ex - w / 2;
    ctx.fillStyle = "rgba(4, 12, 22, .88)"; ctx.fillRect(x0, s.lab.ey - 15, w, 34);
    etiquette(s.lab.ex, s.lab.ey, nomCourt(s.a), s.a.present ? s.a.ip : "vu " + depuis(s.a.dernier), s.a.connu ? couleurs.texte : couleurs.rouge, true, s.lab.cote);
  }
}
function hexagone(x, y, r, col, a) {
  ctx.globalAlpha = a; ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.beginPath();
  for (let i = 0; i <= 6; i++) { const t = i / 6 * TAU + TAU / 12; ctx[i ? "lineTo" : "moveTo"](x + Math.cos(t) * r, y + Math.sin(t) * r); }
  ctx.stroke(); ctx.fillStyle = col; ctx.globalAlpha = a * .18; ctx.fill(); ctx.globalAlpha = 1;
}
function etiquette(x, y, nom, sous, col, fort, aligne = "center") {
  ctx.textAlign = aligne;
  ctx.font = `${fort ? 600 : 500} 13px system-ui, sans-serif`; ctx.fillStyle = col;
  const n = nom.length > 28 ? nom.slice(0, 27) + "…" : nom;
  ctx.fillText(n, x, y);
  if (sous) { ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = couleurs.muted; ctx.fillText(sous, x, y + 14); }
}

function animer(now) { if (!ouvert) return; dessiner(now || performance.now()); boucle = requestAnimationFrame(animer); }

function rendreListe() {
  const l = (donnees && donnees.appareils) || [], presents = l.filter(a => a.present), inconnus = presents.filter(a => !a.connu);
  const v = !!(donnees && donnees.verrouille);
  racine.querySelector("#cq-reseau-verrou").hidden = !v;
  if (v) {
    const c = donnees.createur !== false;
    racine.querySelector("#cq-reseau-hello").hidden = !c;
    racine.querySelector("#cq-reseau-verrou-p").textContent = c
      ? "Réservée au créateur de HAPPY. Elle s'ouvre quand HAPPY reconnaît ton visage à l'ouverture, confirmé par Windows Hello. Le scan n'a pas eu lieu ou ne t'a pas reconnu : recommence ici."
      : `Réservée au créateur de HAPPY. ${donnees.raison_createur || ""}`;
  }
  racine.querySelector("#cq-reseau-verrouiller").hidden = v || !donnees;
  racine.querySelector("#cq-reseau-titre").hidden = v; racine.querySelector("#cq-reseau-ul").hidden = v;
  const q = donnees && donnees.confirmer && !donnees.en_cours, zq = racine.querySelector("#cq-reseau-maison");
  zq.hidden = !q;
  if (q) zq.innerHTML = `<p><b>Es-tu bien chez toi, sur le Wi-Fi de ta propre box&nbsp;?</b> Je n'analyse que le réseau de ta maison :
      jamais au lycée, au travail ou chez quelqu'un d'autre.</p>
    <div><button type="button" data-m="oui" class="plein">Oui, je suis chez moi</button><button type="button" data-m="non">Non</button></div>`;
  racine.querySelector("#cq-reseau-effacer").hidden = !l.length || q;
  racine.querySelector("#cq-reseau-scan").hidden = !!q || v;
  racine.querySelector("#cq-reseau-info").textContent = !donnees ? "Chargement…" : donnees.en_cours ? "Analyse en cours…" : v ? "Verrouillée : réservée au créateur de HAPPY" : q ? "À confirmer : es-tu chez toi ?" : donnees.ailleurs ? donnees.message
    : `${presents.length} connecté${presents.length > 1 ? "s" : ""}` + (inconnus.length ? ` · ${inconnus.length} inconnu${inconnus.length > 1 ? "s" : ""}` : "")
      + (donnees.dernier ? ` · analysé ${depuis(donnees.dernier)}` : "") + (donnees.actif === false ? " · surveillance coupée" : "");
  racine.querySelector("#cq-reseau-titre").textContent = inconnus.length ? "Inconnus : à toi ou à un invité ?" : "Appareils";
  racine.querySelector("#cq-reseau-ul").innerHTML = l.length ? l.map(a => `<li data-mac="${echapper(a.mac)}" class="${a.present ? "" : "absent"} ${a.connu ? "" : "inconnu"} ${a.mac === choisi ? "choisi" : ""}">
      <i style="background:${couleur(a)}"></i>
      <span>${edition === a.mac ? `<input value="${echapper(a.nom.startsWith("Appareil sans nom") || a.nom.startsWith("Téléphone ou tablette") ? "" : a.nom)}" maxlength="40" placeholder="Nom (ex. Tablette de Léo)">`
        : `<b title="${echapper(a.nom)}">${echapper(nomCourt(a))}</b>`}<small>${echapper(a.ip)} · ${a.present ? "connecté" : "vu " + depuis(a.dernier)}${a.lien ? " · " + echapper(a.lien) : ""}</small>${a.present && liensPc[a.ip] ? `<small class="lien-pc">relié à ce PC : ${echapper(liensPc[a.ip].join(", "))}</small>` : ""}${a.detail ? `<small>${echapper(a.detail)}</small>` : ""}${a.moi ? "" : `<small class="mac" title="${a.privee ? "Adresse privée, choisie par l'appareil (téléphone, tablette) : compare-la à celle affichée dans ses réglages Wi-Fi" : "Adresse matérielle de l'appareil"}">${echapper(a.mac)}${a.privee ? " · adresse privée" : ""}</small>`}</span>
      ${edition === a.mac ? `<button data-a="ok" class="plein">OK</button>`
        : a.moi ? "" : a.connu ? `<button data-a="nommer">Renommer</button>` : `<button data-a="nommer" class="plein">C'est à moi</button><button data-a="oublier">Oublier</button>`}
    </li>`).join("") : `<li class="vide">${q ? "Rien d'enregistré." : "Pas encore d'analyse : « Analyser maintenant »."}</li>`;
  const bx = donnees && donnees.bbox, zb = racine.querySelector("#cq-reseau-bbox");
  zb.hidden = !bx || !!(donnees && donnees.verrouille);
  if (bx) {
    racine.querySelector("#cq-reseau-bbox-p").textContent = bx.message || (bx.relie
      ? `Reliée : HAPPY lit la liste de ta box à chaque analyse${bx.appareils ? ` (${bx.appareils} appareils)` : ""}.`
      : "Ta box connaît le nom et le type de chaque appareil. Mot de passe d'administration de la Bbox (gardé chiffré par Windows sur ce PC) :");
    racine.querySelector("#cq-reseau-bbox-f").hidden = !!bx.relie;
    racine.querySelector("#cq-reseau-bbox-oublier").hidden = !bx.relie;
  }
  const champ = racine.querySelector("#cq-reseau-ul input"); if (champ) champ.focus();
}
const virgule = x => x.toFixed(1).replace(".", ",");
const octets = v => v >= 1e9 ? virgule(v / 1e9) + " Go/s" : v >= 1e6 ? virgule(v / 1e6) + " Mo/s" : v >= 1e3 ? Math.round(v / 1e3) + " ko/s" : Math.round(v) + " o/s";
const heure = t => new Date(t * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
function rendreConnexion() {
  const z = racine.querySelector("#cq-reseau-cnx"), c = donnees && donnees.connexion;
  if (!c) { z.innerHTML = ""; return; }
  const enCours = c.coupure_en_cours, jour = c.coupures_jour || [];
  z.innerHTML = `<h3>Connexion de ce PC</h3>
    <div class="cnx-grille">
      <div><small>Internet</small><b class="${c.net_ok === false ? "ko" : ""}">${c.net_ms != null ? Math.round(c.net_ms) + " ms" : c.mesure ? "coupé" : "…"}</b></div>
      <div><small>Box</small><b class="${c.box_ok === false ? "ko" : ""}">${c.box_ms != null ? Math.round(c.box_ms) + " ms" : c.mesure ? "muette" : "…"}</b></div>
      <div><small>↓ Réception</small><b>${octets(c.descendant || 0)}</b></div>
      <div><small>↑ Envoi</small><b class="or">${octets(c.montant || 0)}</b></div>
    </div>
    <canvas id="cq-reseau-courbe" height="46"></canvas>
    <p class="cnx-coupures ${enCours || jour.length ? "ko" : ""}">${enCours ? `Coupure en cours depuis ${heure(enCours.debut)} (${enCours.cause === "box" ? "la box ne répond pas" : "la ligne Internet"})`
      : jour.length ? `${jour.length} coupure${jour.length > 1 ? "s" : ""} aujourd'hui : ` + jour.slice(-3).map(x => `${heure(x.debut)} (${Math.max(1, Math.round(x.duree_s / 60))} min)`).join(", ")
      : "Aucune coupure aujourd'hui"}</p>
    ${applisPc.length ? `<h3>Applis connectées</h3><ul class="cnx-applis">${applisPc.filter(a => a.internet + a.local).slice(0, 6).map(a =>
      `<li><span>${echapper(a.nom)}</span><small>${a.internet ? a.internet + " vers Internet" : ""}${a.internet && a.local ? " · " : ""}${a.local ? a.local + " maison" : ""}</small></li>`).join("")}</ul>
      <p class="cnx-note">Connexions ouvertes : Windows ne donne pas le débit par appli.</p>` : ""}`;
  courbe(z.querySelector("#cq-reseau-courbe"), c.debits || []);
}
function courbe(cv2, pts) {
  const w = cv2.clientWidth || 300, h = 46, k = Math.min(2, devicePixelRatio || 1); cv2.width = w * k; cv2.height = h * k;
  const g = cv2.getContext("2d"); g.scale(k, k);
  if (pts.length < 2) { g.fillStyle = couleurs.muted; g.font = "10.5px ui-monospace, monospace"; g.fillText("Débit : mesure en cours…", 0, 26); return; }
  const max = Math.max(2000, ...pts.map(p => Math.max(p[1], p[2]))), t0c = pts[0][0], t1 = pts[pts.length - 1][0] || t0c + 1;
  [[1, couleurs.accent], [2, couleurs.or]].forEach(([i, col]) => {
    g.beginPath(); pts.forEach((p, j) => { const x = (p[0] - t0c) / Math.max(1, t1 - t0c) * w, y = h - 3 - Math.sqrt(p[i] / max) * (h - 17); j ? g.lineTo(x, y) : g.moveTo(x, y); });
    g.strokeStyle = col; g.globalAlpha = .9; g.lineWidth = 1.3; g.stroke();
  });
  g.globalAlpha = 1; g.fillStyle = couleurs.muted; g.font = "9.5px ui-monospace, monospace"; g.textAlign = "right";
  g.fillText(`3 min · max ${octets(max)}`, w, 10);
}
async function sonder() {
  if (!ouvert || document.hidden) return;
  const r = await H.api("reseau", { action: "regler", cle: "trafic" });
  if (!r || !ouvert) return;
  applisPc = r.applis || applisPc;
  liensPc = r.liens || {};
  if (edition) { donnees.connexion = r.connexion; rendreConnexion(); return; }    // on ne casse pas une saisie en cours
  recevoir(r);
}
function choisir(mac) { choisi = mac; rendreListe(); racine.querySelector(`#cq-reseau-ul li[data-mac="${CSS.escape(mac)}"]`)?.scrollIntoView({ block: "nearest" }); }
async function clicListe(e) {
  const li = e.target.closest("li[data-mac]"); if (!li) return;
  const b = e.target.closest("button[data-a]"), mac = li.dataset.mac;
  if (!b) { if (!e.target.matches("input")) choisir(mac); return; }
  if (b.dataset.a === "nommer") { edition = mac; choisi = mac; rendreListe(); return; }
  if (b.dataset.a === "ok") return valider(mac, li.querySelector("input").value);
  if (b.dataset.a === "oublier") recevoir(await H.api("reseau", { action: "regler", cle: "oublier", valeur: { mac } }));
}
async function valider(mac, nom) { edition = ""; recevoir(await H.api("reseau", { action: "regler", cle: "nommer", valeur: { mac, nom: nom.trim() } })); }
function recevoir(r) {
  if (!r || r.dispo === false) { racine.querySelector("#cq-reseau-info").textContent = "Moniteur du réseau indisponible."; return; }
  donnees = r; disposer(); rendreListe(); rendreConnexion();
  if (opts && opts.maj) opts.maj(r);
}
async function analyser() {
  const b = racine.querySelector("#cq-reseau-scan"); b.disabled = true; b.textContent = "Analyse…";
  if (donnees) { donnees.en_cours = true; rendreListe(); }
  recevoir(await H.api("reseau", { action: "regler", cle: "scanner" }));
  b.disabled = false; b.textContent = "Analyser maintenant";
}

export async function ouvrirReseau(api, options = {}) {
  H = api; opts = options;
  if (!racine) construire();
  ouvert = true; racine.hidden = false; document.body.classList.add("cq-ciel-ouvert");
  lireCouleurs(); taille(); rendreListe();
  cancelAnimationFrame(boucle); animer();
  recevoir(await H.api("reseau", { action: "regler", cle: "ouvrir" }));   // « es-tu chez toi ? » à chaque ouverture
  clearInterval(sonde); sonde = setInterval(sonder, 2000); sonder();
  // une analyse récente suffit ; la toute première ne part que du bouton (le PC peut être au lycée ou au travail)
  if (donnees && (donnees.appareils || []).length && !donnees.ailleurs && !donnees.confirmer && !donnees.verrouille && Date.now() / 1000 - (donnees.dernier || 0) > 600) analyser();
}
export function rafraichirReseau(r) { if (ouvert) { if (r) recevoir(r); else H.api("reseau").then(recevoir); } }
export function fermer() {
  if (!ouvert) return;
  ouvert = false; racine.hidden = true; edition = ""; document.body.classList.remove("cq-ciel-ouvert"); clearInterval(sonde); flux = [];
  cancelAnimationFrame(boucle);
}
export const reseauOuvert = () => ouvert;
