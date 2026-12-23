// Scanner du PC (Docteur PC) : le PC vu de l'intérieur, à la seconde, en plein écran.
// Au centre le processeur (un segment par cœur), autour la carte graphique, la mémoire, le disque, le réseau,
// la batterie et la chaleur. Chaque jauge, chaque courbe et chaque point qui circule suit une VRAIE mesure
// (psutil et les compteurs de Windows) : pas de mesure, pas d'animation. Une pièce visée par un diagnostic du
// Docteur PC pulse en rouge. À droite, le radar des programmes : qui prend quoi, et fermer ou calmer en un clic.
// En bas : la durée réelle du démarrage (journal de Windows) et le banc d'essai.
// Données : POST /api/docteur { action: "regler", cle: "direct" | "calmer" | "fermer_programme" | "demarrage" | "banc" | "banc_etat" }.

import { rgba } from "./couleurs.js";

const TAU = Math.PI * 2;
const dit = t => HappyLangue.t(t);          // un texte dessiné n'est pas dans la page : c'est ici qu'il est traduit
const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const MO = 1024 * 1024, GO = 1024 * MO;
const debit = o => o == null ? "—" : o >= GO ? (o / GO).toFixed(1).replace(".", ",") + " Go/s" : o >= MO ? (o / MO).toFixed(o >= 100 * MO ? 0 : 1).replace(".", ",") + " Mo/s" : o >= 1024 ? Math.round(o / 1024) + " Ko/s" : Math.round(o) + " o/s";
const taille = o => o >= GO ? (o / GO).toFixed(1).replace(".", ",") + " Go" : Math.round(o / MO) + " Mo";
const pct = v => v == null ? "—" : Math.round(v) + " %";

let H, racine, cv, ctx, ouvert = false, boucle = 0, minuteur = 0, dpr = 1, W = 0, Hh = 0;
let d = null, couleurs = {}, histo = {}, flux = [], tri = "cpu", choisi = "", diag = {}, banc = null, balayage = 0, tPrec = 0;
const HISTO = 60;

export function ouvrirScanner(h) {
  H = h;
  if (!racine) construire();
  lireCouleurs();
  racine.hidden = false; ouvert = true;
  dimensionner();
  chargerDiagnostics();
  sonder();
  clearInterval(minuteur); minuteur = setInterval(sonder, 1000);
  cancelAnimationFrame(boucle); tPrec = performance.now(); boucle = requestAnimationFrame(dessiner);
}

function fermer() {
  ouvert = false; racine.hidden = true;
  clearInterval(minuteur); cancelAnimationFrame(boucle);
}

function construire() {
  racine = document.createElement("div");
  racine.id = "cq-scanner"; racine.hidden = true;
  racine.innerHTML = `
    <canvas id="cq-scan-c"></canvas>
    <header class="cq-scan-tete">
      <div><h2>Scanner du PC</h2><p id="cq-scan-info">Connexion aux capteurs…</p></div>
      <button type="button" id="cq-scan-boost" title="Priorité à l'appli au premier plan, programmes de fond ralentis, mode performances sur secteur. Tout revient comme avant à l'arrêt.">Boost</button>
      <button type="button" data-v="demarrage">Démarrage</button>
      <button type="button" data-v="banc">Banc d'essai</button>
      <button type="button" id="cq-scan-fermer" title="Fermer (Échap)">✕</button>
    </header>
    <div id="cq-scan-boostbar" hidden></div>
    <div id="cq-scan-coupable" hidden></div>
    <aside class="cq-scan-radar">
      <h3>Radar des programmes</h3>
      <nav id="cq-scan-tri"><button data-t="cpu" class="on">Processeur</button><button data-t="ram">Mémoire</button><button data-t="disque">Disque</button><button data-t="gpu">Graphique</button></nav>
      <ul id="cq-scan-ul"></ul>
      <p class="cq-scan-note">Regroupés par appli, comme le Gestionnaire des tâches. Les composants de Windows et HAPPY lui-même ne peuvent être ni fermés ni calmés.</p>
    </aside>
    <section id="cq-scan-volet" hidden></section>`;
  document.body.appendChild(racine);
  cv = racine.querySelector("#cq-scan-c"); ctx = cv.getContext("2d");
  racine.querySelector("#cq-scan-fermer").onclick = fermer;
  racine.querySelector("#cq-scan-tri").addEventListener("click", e => {
    const b = e.target.closest("button[data-t]"); if (!b) return;
    tri = b.dataset.t; racine.querySelectorAll("#cq-scan-tri button").forEach(x => x.classList.toggle("on", x === b)); liste();
  });
  racine.querySelector("#cq-scan-ul").addEventListener("click", clicListe);
  racine.querySelector("#cq-scan-coupable").addEventListener("click", clicListe);
  racine.querySelectorAll(".cq-scan-tete button[data-v]").forEach(b => b.onclick = () => volet(b.dataset.v));
  racine.querySelector("#cq-scan-volet").addEventListener("click", clicVolet);
  racine.querySelector("#cq-scan-boost").onclick = async () => {
    const actif = !!(d.boost && d.boost.actif), b = racine.querySelector("#cq-scan-boost");
    b.disabled = true;
    const r = await H.api("docteur", { action: "regler", cle: "boost", valeur: !actif });
    b.disabled = false;
    if (r && H.toast) H.toast(r.message, r.ok ? "info" : "erreur");
  };
  document.addEventListener("keydown", e => { if (ouvert && e.key === "Escape") { if (!racine.querySelector("#cq-scan-volet").hidden) volet(""); else fermer(); } });
  addEventListener("resize", () => { if (ouvert) dimensionner(); });
}

function lireCouleurs() {
  const st = getComputedStyle(document.documentElement), v = (n, x) => st.getPropertyValue(n).trim() || x;
  couleurs = { accent: v("--accent", "#5ad8ff"), soft: v("--soft", "#cdf3ff"), texte: v("--text", "#dff6ff"), muted: v("--muted", "#7f9cab"),
    rouge: v("--red", "#ff5a4d"), or: v("--gold", "#ffb347"), vert: v("--green", "#4ade80"), scene: `rgba(${v("--scene", "4, 12, 22")}, .9)` };
}
function dimensionner() {
  dpr = Math.min(2, devicePixelRatio || 1); W = innerWidth; Hh = innerHeight;
  cv.width = W * dpr; cv.height = Hh * dpr; cv.style.width = W + "px"; cv.style.height = Hh + "px";
}

async function chargerDiagnostics() {
  // les pièces visées par un diagnostic du Docteur PC (dernière analyse réelle) pulsent en rouge
  const r = await H.api("docteur"); diag = {};
  const fam = { graphique: "gpu", disque: "disque", memoire: "ram", batterie: "batterie", materiel: "chaleur" };
  for (const x of ((r && r.analyse && r.analyse.diagnostics) || [])) { const p = fam[x.famille]; if (p && !diag[p]) diag[p] = x.titre; }
}

async function sonder() {
  const r = await H.api("docteur", { action: "regler", cle: "direct" });
  if (!r || !ouvert) return;
  if (r.ok === false) { racine.querySelector("#cq-scan-info").textContent = r.message || "Mesures indisponibles."; return; }
  d = r;
  const pousser = (k, v) => { if (v == null) return; (histo[k] = histo[k] || []).push(v); if (histo[k].length > HISTO) histo[k].shift(); };
  pousser("cpu", d.cpu); pousser("ram", d.ram && d.ram.pct); pousser("gpu", d.gpu);
  pousser("disque", d.disque && d.disque.activite); pousser("reseau", d.reseau && d.reseau.recu + d.reseau.envoye);
  pousser("chaleur", d.chaleur); pousser("batterie", d.batterie && d.batterie.pct);
  const f = d.freq_mhz ? ` · ${(d.freq_mhz / 1000).toFixed(2).replace(".", ",")} GHz réels` : "";
  racine.querySelector("#cq-scan-info").textContent = `${d.coeurs} cœurs logiques${d.coeurs_physiques ? ` (${d.coeurs_physiques} physiques)` : ""}${f} · mesures réelles, une par seconde`;
  boost(); coupable(); liste();
  if (banc && banc.en_cours) sonderBanc();
}

function boost() {
  const b = d.boost || {}, el = racine.querySelector("#cq-scan-boostbar"), bt = racine.querySelector("#cq-scan-boost");
  bt.classList.toggle("on", !!b.actif); bt.textContent = b.actif ? "Arrêter le Boost" : "Boost";
  el.hidden = !b.actif; if (!b.actif) return;
  const min = Math.max(0, Math.round((Date.now() / 1000 - (b.depuis || 0)) / 60)), n = (b.calmes || []).length;
  el.innerHTML = `<b>⚡ BOOST</b><span>${b.appli ? `priorité à « ${echapper(b.appli)} »` : "actif"}${b.auto ? " (jeu détecté)" : ""} · ${n} programme${n > 1 ? "s" : ""} de fond ralenti${n > 1 ? "s" : ""}${b.plan ? " · " + echapper(b.plan) : ""} · depuis ${min} min</span>`;
}

function coupable() {
  const c = d.coupable || {}, el = racine.querySelector("#cq-scan-coupable");
  el.hidden = !c.texte; if (!c.texte) return;
  el.innerHTML = `<b>⚠</b><span>${echapper(c.texte)}</span>` + (c.protege ? `<em>composant de Windows : HAPPY n'y touche pas</em>` :
    `<button data-n="${echapper(c.nom)}" data-a="calmer">Calmer</button><button data-n="${echapper(c.nom)}" data-a="fermer" class="danger">Fermer</button>`);
}

function liste() {
  if (!d) return;
  const ul = racine.querySelector("#cq-scan-ul"), progs = [...(d.programmes || [])].sort((a, b) => b[tri] - a[tri]).filter(p => p[tri] > 0).slice(0, 12);
  const max = Math.max(1e-9, ...progs.map(p => p[tri]));
  const val = p => tri === "ram" ? taille(p.ram) : tri === "disque" ? debit(p.disque) : pct(p[tri]);
  ul.innerHTML = progs.map(p => `<li class="${p.nom === choisi ? "ouvert" : ""}${p.calme ? " calme" : ""}" data-n="${echapper(p.nom)}">
      <div class="l"><span>${echapper(p.nom.replace(/\.exe$/i, ""))}${p.nb > 1 ? ` <small>×${p.nb}</small>` : ""}${p.happy ? ` <small>HAPPY</small>` : ""}${p.calme ? ` <small>calmé</small>` : ""}</span><b>${val(p)}</b></div>
      <i style="width:${Math.max(2, 100 * p[tri] / max)}%"></i>
      ${p.nom === choisi ? `<div class="a">${p.protege ? `<em>${p.happy ? "C'est HAPPY lui-même." : echapper(p.explication ? "Composant de Windows : " + p.explication : "Composant de Windows : on n'y touche pas.")}</em>` :
        `<button data-a="${p.calme ? "retablir" : "calmer"}" data-n="${echapper(p.nom)}">${p.calme ? "Rétablir" : "Calmer"}</button><button class="danger" data-a="fermer" data-n="${echapper(p.nom)}">Fermer</button>`}
        <small>Processeur ${pct(p.cpu)} · RAM ${taille(p.ram)} · disque ${debit(p.disque)} · graphique ${pct(p.gpu)}</small></div>` : ""}</li>`).join("")
    || `<li class="vide">Rien ne consomme pour l'instant.</li>`;
}

async function clicListe(e) {
  const b = e.target.closest("button[data-a]");
  if (b) {
    const nom = b.dataset.n, a = b.dataset.a; b.disabled = true;
    let r;
    if (a === "calmer" || a === "retablir") r = await H.api("docteur", { action: "regler", cle: "calmer", valeur: { nom, oui: a === "calmer" } });
    else if (a === "fermer" || a === "forcer") {
      if (a === "forcer" && !confirm(`Forcer l'arrêt de « ${nom} » ? Le travail non enregistré sera perdu.`)) { b.disabled = false; return; }
      b.textContent = "Fermeture…";
      r = await H.api("docteur", { action: "regler", cle: "fermer_programme", valeur: { nom, forcer: a === "forcer" } });
      if (r && r.restant) { b.textContent = "Forcer"; b.dataset.a = "forcer"; b.disabled = false; }
    }
    if (r && H.toast) H.toast(r.message, r.ok ? "info" : "erreur");
    if (!(r && r.restant)) sonder();
    return;
  }
  const li = e.target.closest("li[data-n]"); if (!li) return;
  choisi = choisi === li.dataset.n ? "" : li.dataset.n; liste();
}

// ---------------------------------------------------------------- volet : démarrage, banc d'essai
let voletOuvert = "";
async function volet(v) {
  const el = racine.querySelector("#cq-scan-volet");
  voletOuvert = voletOuvert === v ? "" : v; el.hidden = !voletOuvert;
  racine.querySelectorAll(".cq-scan-tete button[data-v]").forEach(b => b.classList.toggle("on", b.dataset.v === voletOuvert));
  if (voletOuvert === "demarrage") { el.innerHTML = `<h3>Démarrage</h3><p class="cq-scan-attente">Lecture du journal de démarrage de Windows…</p>`; afficherDemarrage(await H.api("docteur", { action: "regler", cle: "demarrage", valeur: false })); }
  if (voletOuvert === "banc") { banc = await H.api("docteur", { action: "regler", cle: "banc_etat" }); afficherBanc(); }
}

function afficherDemarrage(r) {
  const el = racine.querySelector("#cq-scan-volet"); if (voletOuvert !== "demarrage") return;
  if (!r || !r.ok) {
    el.innerHTML = `<h3>Démarrage</h3><p>${echapper((r && r.message) || "Lecture impossible.")}</p>` + (r && r.admin ? `<button class="plein" data-b="demarrage_admin">Lire avec l'autorisation</button>` : "");
    return;
  }
  const max = Math.max(1, ...r.demarrages.map(b => b.s));
  el.innerHTML = `<h3>Démarrage <span>${r.dernier_s != null ? `${String(r.dernier_s).replace(".", ",")} s la dernière fois · ${r.verdict}` : "aucun démarrage noté"}</span></h3>
    ${r.avant_s ? `<p>Moyenne des 5 derniers : ${String(r.moyenne_s).replace(".", ",")} s, contre ${String(r.avant_s).replace(".", ",")} s avant.</p>` : r.moyenne_s ? `<p>Moyenne des derniers démarrages : ${String(r.moyenne_s).replace(".", ",")} s (jusqu'au bureau prêt).</p>` : ""}
    <div class="cq-scan-barres">${r.demarrages.slice().reverse().map(b => `<div title="${echapper(b.t.replace("T", " "))} : ${b.s} s"><i style="height:${100 * b.s / max}%"></i><small>${echapper(b.t.slice(8, 10) + "/" + b.t.slice(5, 7))}</small></div>`).join("")}</div>
    <h4>Ce qui l'a ralenti</h4>
    <ul class="cq-scan-freins">${r.freins.map(f => `<li><span>${echapper(f.nom)} <small>${echapper(f.genre)}</small></span><b>+${String(f.perte_moy_s).replace(".", ",")} s</b><small>${f.fois} démarrage${f.fois > 1 ? "s" : ""}</small></li>`).join("") || `<li class="vide">Windows n'a signalé aucun ralentisseur.</li>`}</ul>
    <p class="cq-scan-note">Source : journal « Diagnostics-Performance » de Windows. Pour retirer un programme du démarrage, utilise la liste du Docteur PC (réglage annulable).</p>`;
}

function afficherBanc() {
  const el = racine.querySelector("#cq-scan-volet"); if (voletOuvert !== "banc" || !banc) return;
  const r = banc.resultat, h = banc.historique || [];
  const etape = { disque: "Disque (sans le cache de Windows)", processeur: "Processeur : un cœur, puis tous les cœurs à fond", memoire: "Mémoire" }[banc.en_cours];
  el.innerHTML = `<h3>Banc d'essai</h3>` + (banc.en_cours ? `<p class="cq-scan-attente">${etape}… ${Math.round(100 * (banc.progres || 0))} %</p><div class="cq-scan-prog"><i style="width:${100 * (banc.progres || 0)}%"></i></div>` :
    `<p>Écrit puis relit 1 Go sur le disque, fait tourner le processeur à fond 20 secondes (pour voir s'il ralentit en chauffant) et mesure la mémoire. Environ 40 secondes. Le fichier de test est supprimé.</p><button class="plein" data-b="banc">${r ? "Relancer le test" : "Lancer le test"}</button>`)
    + (r && !banc.en_cours ? (r.erreur ? `<p>${echapper(r.erreur)}</p>` : `
      <div class="cq-scan-chiffres">
        <div><small>Lecture disque</small><b>${r.disque.lecture} Mo/s</b></div><div><small>Écriture disque</small><b>${r.disque.ecriture} Mo/s</b></div>
        ${r.disque.aleatoire_iops ? `<div><small>Petites lectures</small><b>${r.disque.aleatoire_iops}/s</b></div>` : ""}
        <div><small>Processeur, 1 cœur</small><b>${r.processeur.un_coeur}</b></div><div><small>Tous les cœurs</small><b>${r.processeur.tous}</b></div>
        ${r.processeur.perte_chaleur != null ? `<div><small>Perte à chaud</small><b>${r.processeur.perte_chaleur} %</b></div>` : ""}
        <div><small>Mémoire</small><b>${String(r.memoire.copie_go_s).replace(".", ",")} Go/s</b></div>
      </div>
      ${(r.processeur.courbe || []).length ? `<div class="cq-scan-courbe" title="Vitesse du processeur seconde par seconde, tous les cœurs à fond">${r.processeur.courbe.map(x => `<i style="height:${100 * x / Math.max(...r.processeur.courbe)}%"></i>`).join("")}</div>` : ""}
      <ul class="cq-scan-verdicts">${(r.verdicts || []).map(([n, t]) => `<li class="${n}">${echapper(t)}</li>`).join("")}</ul>
      ${r.disque.approximatif ? `<p class="cq-scan-note">Hors Windows, la lecture du disque peut passer par le cache : chiffre approximatif.</p>` : ""}`) : "")
    + (h.length > 1 ? `<p class="cq-scan-note">${h.length} tests enregistrés · scores du processeur : unités de travail par seconde, à comparer entre tes propres tests.</p>` : "");
}

async function sonderBanc() {
  banc = await H.api("docteur", { action: "regler", cle: "banc_etat" });
  afficherBanc();
}

async function clicVolet(e) {
  const b = e.target.closest("button[data-b]"); if (!b) return;
  b.disabled = true;
  if (b.dataset.b === "demarrage_admin") { b.textContent = "Autorise HAPPY dans la fenêtre de Windows…"; afficherDemarrage(await H.api("docteur", { action: "regler", cle: "demarrage", valeur: true })); }
  if (b.dataset.b === "banc") { const r = await H.api("docteur", { action: "regler", cle: "banc" }); if (r && H.toast) H.toast(r.message, r.ok ? "info" : "erreur"); sonderBanc(); }
}

// ---------------------------------------------------------------- dessin
function centre() {
  // volet ouvert (démarrage, banc d'essai) : le processeur se décale pour rester visible à côté du volet
  const x = Math.max(300, (W - 400) / 2 + 20), v = voletOuvert ? 28 + Math.min(460, W - 440) + 140 : 0;
  return { x: Math.max(x, v), y: Hh / 2 + 24, r: Math.min((W - 420) * .36, Hh * .33) };
}

function pieces() {
  if (!d) return [];
  const l = [
    { k: "gpu", nom: "Carte graphique", v: d.gpu, txt: d.gpu != null ? pct(d.gpu) : "—", sous: d.gpu_memoire ? `${taille(d.gpu_memoire)} de mémoire vidéo` : d.gpu == null ? (d.compteurs === false ? "compteur de Windows indisponible" : "lecture des compteurs…") : "", flux: d.gpu ? d.gpu / 100 : 0 },
    { k: "ram", nom: "Mémoire", v: d.ram && d.ram.pct, txt: d.ram ? pct(d.ram.pct) : "—", sous: d.ram ? `${taille(d.ram.utilise)} / ${taille(d.ram.total)}` : "", flux: 0 },
    { k: "disque", nom: "Disque", v: d.disque && d.disque.activite, txt: d.disque ? pct(d.disque.activite) : "—",
      sous: d.disque ? `↓ ${debit(d.disque.lecture)}  ↑ ${debit(d.disque.ecriture)}` : "", sous2: d.disque_place ? `${taille(d.disque_place.libre)} libres` : "",
      flux: d.disque ? Math.min(1, Math.log10(1 + (d.disque.lecture + d.disque.ecriture) / 1024) / 6) : 0 },
    { k: "reseau", nom: "Réseau", v: null, txt: d.reseau ? debit(d.reseau.recu + d.reseau.envoye) : "—",
      sous: d.reseau ? `↓ ${debit(d.reseau.recu)}  ↑ ${debit(d.reseau.envoye)}` : "", flux: d.reseau ? Math.min(1, Math.log10(1 + (d.reseau.recu + d.reseau.envoye) / 1024) / 5) : 0 },
  ];
  if (d.batterie) l.push({ k: "batterie", nom: "Batterie", v: 100 - d.batterie.pct, txt: d.batterie.pct + " %", inverse: true,
    sous: d.batterie.secteur ? "sur secteur" : d.batterie.reste_s ? `${Math.floor(d.batterie.reste_s / 3600)} h ${String(Math.floor(d.batterie.reste_s / 60) % 60).padStart(2, "0")} restantes` : "sur batterie", flux: 0 });
  if (d.chaleur != null || d.bridage) l.push({ k: "chaleur", nom: "Chaleur", v: d.chaleur != null ? Math.max(0, Math.min(100, (d.chaleur - 30) / 0.65)) : null,
    txt: d.chaleur != null ? `${Math.round(d.chaleur)} °C` : "—", sous: d.bridage ? `processeur bridé de ${d.bridage} %` : "zone thermique (ACPI)", alerte: !!d.bridage, flux: 0 });
  const c = centre(), n = l.length;
  l.forEach((p, i) => { const a = -Math.PI / 2 + TAU * (i + .5) / n; p.x = c.x + Math.cos(a) * c.r; p.y = c.y + Math.sin(a) * c.r * .82; p.a = a; });
  return l;
}

function teinte(v) { return v == null ? couleurs.muted : v >= 90 ? couleurs.rouge : v >= 70 ? couleurs.or : couleurs.accent; }

function dessiner(t) {
  if (!ouvert) return;
  const dt = Math.min(.1, (t - tPrec) / 1000); tPrec = t;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, Hh);
  const c = centre(), ps = pieces();
  // grille légère
  ctx.strokeStyle = rgba(couleurs.accent, .06); ctx.lineWidth = 1;
  for (let r = 60; r < c.r * 1.5; r += 60) { ctx.beginPath(); ctx.ellipse(c.x, c.y, r, r * .82, 0, 0, TAU); ctx.stroke(); }
  // balayage : seulement pendant un vrai test (banc d'essai en cours)
  if (banc && banc.en_cours && !calme) {
    balayage = (balayage + dt * 1.6) % TAU;
    const g = ctx.createConicGradient(balayage, c.x, c.y); g.addColorStop(0, rgba(couleurs.accent, .22)); g.addColorStop(.12, rgba(couleurs.accent, 0)); g.addColorStop(1, rgba(couleurs.accent, 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(c.x, c.y, c.r * 1.25, 0, TAU); ctx.fill();
  }
  // liens et flux réels
  for (const p of ps) {
    ctx.strokeStyle = diag[p.k] ? rgba(couleurs.rouge, .35) : rgba(couleurs.accent, .18); ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(p.x, p.y); ctx.stroke();
    if (p.flux > 0.01 && !calme) {
      const voulu = Math.round(2 + p.flux * 10);
      const mien = flux.filter(f => f.k === p.k);
      if (mien.length < voulu && Math.random() < dt * 6) flux.push({ k: p.k, s: Math.random() < .5 ? 0 : 1, u: 0 });
    }
  }
  flux = flux.filter(f => {
    const p = ps.find(x => x.k === f.k); if (!p || p.flux <= 0.01) return false;
    f.u += dt * (.25 + p.flux * 1.1);
    if (f.u >= 1) return false;
    const u = f.s ? 1 - f.u : f.u, x = c.x + (p.x - c.x) * u, y = c.y + (p.y - c.y) * u;
    ctx.fillStyle = p.k === "reseau" ? couleurs.or : couleurs.accent; ctx.globalAlpha = Math.sin(Math.PI * f.u);
    ctx.beginPath(); ctx.arc(x, y, 2.2, 0, TAU); ctx.fill(); ctx.globalAlpha = 1; return true;
  });
  noyau(c, t);
  for (const p of ps) piece(p, t);
  boucle = requestAnimationFrame(dessiner);
}

function noyau(c, t) {
  const R = Math.max(70, c.r * .3), cores = (d && d.cpu_coeurs) || [], n = Math.max(1, cores.length);
  const g = ctx.createRadialGradient(c.x, c.y, 0, c.x, c.y, R * 1.4);
  g.addColorStop(0, rgba(couleurs.accent, .16)); g.addColorStop(1, rgba(couleurs.accent, 0));
  ctx.fillStyle = g; ctx.beginPath(); ctx.arc(c.x, c.y, R * 1.4, 0, TAU); ctx.fill();
  // un segment par cœur : sa longueur = sa charge réelle
  const pas = TAU / n, ecart = Math.min(.06, pas * .18);
  for (let i = 0; i < n; i++) {
    const a0 = -Math.PI / 2 + i * pas + ecart / 2, a1 = a0 + pas - ecart, v = cores[i] || 0;
    ctx.lineWidth = 9; ctx.lineCap = "butt";
    ctx.strokeStyle = rgba(couleurs.accent, .12); ctx.beginPath(); ctx.arc(c.x, c.y, R, a0, a1); ctx.stroke();
    ctx.strokeStyle = teinte(v); ctx.beginPath(); ctx.arc(c.x, c.y, R, a0, a0 + (a1 - a0) * Math.min(1, v / 100)); ctx.stroke();
  }
  ctx.strokeStyle = diag.chaleur && d && d.bridage ? couleurs.rouge : rgba(couleurs.accent, .35); ctx.lineWidth = 1;
  ctx.beginPath(); ctx.arc(c.x, c.y, R - 14, 0, TAU); ctx.stroke();
  ctx.textAlign = "center"; ctx.fillStyle = couleurs.texte;
  ctx.font = "600 34px ui-monospace, monospace"; ctx.fillText(d ? pct(d.cpu) : "—", c.x, c.y + 6);
  ctx.font = "600 10px ui-monospace, monospace"; ctx.fillStyle = couleurs.muted;
  ctx.fillText(dit("PROCESSEUR"), c.x, c.y - 26);
  if (d && d.freq_mhz) { ctx.fillStyle = d.bridage ? couleurs.rouge : couleurs.soft; ctx.fillText(dit(`${(d.freq_mhz / 1000).toFixed(2).replace(".", ",")} GHz${d.freq_base ? ` / ${(d.freq_base / 1000).toFixed(1).replace(".", ",")} de base` : ""}`), c.x, c.y + 26); }
  courbe(histo.cpu, c.x - R * .55, c.y + 36, R * 1.1, 18, couleurs.accent, 100);
}

function piece(p, t) {
  const r = 34, v = p.v;
  const alerte = diag[p.k] || p.alerte;
  if (alerte && !calme) {
    const k = (Math.sin(t / 380) + 1) / 2;
    ctx.strokeStyle = couleurs.rouge; ctx.globalAlpha = .25 + .45 * k; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(p.x, p.y, r + 9 + 5 * k, 0, TAU); ctx.stroke(); ctx.globalAlpha = 1;
  }
  ctx.fillStyle = couleurs.scene; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, TAU); ctx.fill();
  ctx.lineWidth = 5; ctx.strokeStyle = rgba(couleurs.accent, .14); ctx.beginPath(); ctx.arc(p.x, p.y, r - 3, 0, TAU); ctx.stroke();
  if (v != null) { ctx.strokeStyle = alerte ? couleurs.rouge : teinte(v); ctx.beginPath(); ctx.arc(p.x, p.y, r - 3, -Math.PI / 2, -Math.PI / 2 + TAU * Math.min(1, Math.max(0, v) / 100)); ctx.stroke(); }
  ctx.textAlign = "center"; ctx.fillStyle = couleurs.texte; ctx.font = "600 13px ui-monospace, monospace";
  ctx.fillText(dit(p.txt), p.x, p.y + 5);
  // étiquette vers l'extérieur
  const dx = Math.cos(p.a), dy = Math.sin(p.a), droite = dx > .3, gauche = dx < -.3;
  const ex = p.x + (droite ? r + 14 : gauche ? -(r + 14) : 0), ey = p.y + (droite || gauche ? -10 : dy > 0 ? r + 22 : -(r + 52));
  ctx.textAlign = droite ? "left" : gauche ? "right" : "center";
  ctx.font = "600 10.5px ui-monospace, monospace"; ctx.fillStyle = alerte ? couleurs.rouge : couleurs.accent;
  ctx.fillText(dit(p.nom).toUpperCase(), ex, ey);
  ctx.font = "12px system-ui, sans-serif"; ctx.fillStyle = couleurs.soft;
  if (p.sous) ctx.fillText(dit(p.sous), ex, ey + 16);
  if (p.sous2) { ctx.fillStyle = couleurs.muted; ctx.fillText(dit(p.sous2), ex, ey + 31); }
  if (diag[p.k]) { ctx.fillStyle = couleurs.rouge; ctx.font = "11px system-ui, sans-serif"; ctx.fillText("⚠ " + dit(diag[p.k]), ex, ey + (p.sous2 ? 46 : 31)); }
  const h = histo[p.k];
  if (h && h.length > 1) {
    const lx = droite ? ex : gauche ? ex - 110 : ex - 55, ly = ey + (p.sous2 || diag[p.k] ? (diag[p.k] && p.sous2 ? 54 : 39) : 24);
    courbe(h, lx, ly, 110, 16, p.k === "reseau" ? couleurs.or : couleurs.accent, p.k === "reseau" || p.k === "chaleur" ? null : 100);
  }
}

function courbe(h, x, y, w, hh, coul, max) {
  if (!h || h.length < 2) return;
  const m = max || Math.max(1, ...h), mi = max ? 0 : Math.min(...h) * .9;
  ctx.strokeStyle = coul; ctx.globalAlpha = .7; ctx.lineWidth = 1.2; ctx.beginPath();
  h.forEach((v, i) => { const px = x + w * i / (HISTO - 1) + w * (HISTO - h.length) / (HISTO - 1), py = y + hh - hh * Math.max(0, (v - mi)) / Math.max(1e-9, m - mi); i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
  ctx.stroke(); ctx.globalAlpha = 1;
}
