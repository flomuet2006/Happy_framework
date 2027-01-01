// H.A.P.P.Y. — interface web. Le « cerveau » est en Python (happy_serveur.py).
import * as THREE from "./vendor/three.module.min.js";
import { initCode, evenementIA, evenementPortfolio, ouvrirPage, modaleActive, modale } from "./code.js";
import { rendreMarkdown } from "./md.js";
import { economie, planifier } from "./economie.js";
import { suivre as nommerReglages } from "./acces.js";
import { lancerBienvenue } from "./bienvenue.js";
import { entrer as chargerRetours, initRetours } from "./retours.js";
import { configurerVisage } from "./visage.js";
import { ouvrirScanner } from "./scanner.js";
import { indicateur, chargerMesIA } from "./passerelle.js";
import { chargerEquipe } from "./equipe.js";
import { chargerMaison3D } from "./maison.js";
import { initAccueil, majAccueil, initGestes, majGestes } from "./capteurs.js";
import { initLangue, majLangue } from "./choix-langue.js";
import { monterVideo, majVideo } from "./video.js";
import { initPagesReglages, trouver, montrer, connecte, ouverte, viderRecherche } from "./reglages.js";
import { initHologrammes, pageHologramme } from "./hologrammes.js";
import { NoyauDemarrage, NoyauVivant } from "./demarrage.js";

const JETON = document.querySelector('meta[name="jarvis-jeton"]').content;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MAX_BULLES = 300;

// ============================================================
// API
// ============================================================
async function api(chemin, corps) {
  try {
    const r = await fetch("/api/" + chemin, {
      method: corps === undefined ? "GET" : "POST",
      headers: { "X-Jarvis-Token": JETON, "Content-Type": "application/json" },
      body: corps === undefined ? undefined : JSON.stringify(corps),
    });
    return await r.json();
  } catch (e) { return null; }
}

// ============================================================
// THÈMES DE COULEUR
// ============================================================
// Palettes : web/palette.js (commun au PC et au téléphone). 17 thèmes prêts + tes thèmes personnels.
const P = window.JarvisPalette;
function melange(a, b, t) { return P.melange(a, b, t); }
let themeActif = "stark";
const ecouteursTheme = [];

function appliquerTheme(nom, sauver = false, apercu = null) {
  if (!apercu) { if (!P.existe(nom)) nom = "stark"; themeActif = nom; }
  const lumiere = HappyModes.lumiere(S.mode);                       // les modes de vie ont leurs couleurs (modes.js) ; la Nuit reste sombre
  const t = apercu ? P.palette(nom, lumiere, apercu, S.fort) : HappyModes.palette(nom, S.mode, S.fort);
  document.documentElement.dataset.mode = lumiere; document.documentElement.dataset.contraste = S.fort ? "fort" : "";
  HappyModes.appliquer(t, document.documentElement, S.fort);
  ecouteursTheme.forEach(f => f(t));
  $$("#themes button").forEach(b => b.classList.toggle("actif", !apercu && b.dataset.t === themeActif));
  if (sauver) { api("theme", { nom }); garderMaCouleur(); }
}
const jourCourt = iso => new Date(iso + "T00:00:00").toLocaleDateString(HappyLangue.locale(), { day: "numeric", month: "short" });
/** La page est en clair ? Ton choix (S.mode) ne suffit pas : la Nuit reste sombre. */
const enClair = () => document.documentElement.dataset.mode === "clair";
/** Un thème choisi pendant un mode qui a ses propres couleurs : ce mode prend ta couleur, sinon rien ne bougerait à l'écran. */
async function garderMaCouleur() {
  const { actuel, nom, valeurs } = HappyModes.etat; if (valeurs.couleur !== "mode") return;
  const r = await api("modes", { action: "regler", mode: actuel, cle: "couleur", valeur: "mienne" });
  if (r && r.ok) { HappyModes.recevoir(r); toast(`Le mode ${nom} garde maintenant ta couleur. Ses couleurs d'origine sont dans Réglages › Modes.`, "info"); }
}

// ---------- Réglages › Thème : grille + atelier de couleurs (6.0) ----------
const echapper = x => String(x).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
function dessinerThemes() {
  const zone = $("#themes"); if (!zone) return; zone.innerHTML = "";
  const cat = P.catalogue();
  P.ORDRE.concat(Object.keys(cat).filter(n => cat[n].perso)).forEach(n => {
    const b = document.createElement("button"); b.dataset.t = n; b.title = cat[n].libelle;
    const t = P.palette(n, "sombre");
    b.innerHTML = `<i style="--c:${t.accent};--c2:${t.gold};--f:${t.bg}"></i><span>${echapper(cat[n].libelle)}</span>` + (cat[n].perso ? `<em title="Supprimer">×</em>` : "");
    b.onclick = e => {
      if (e.target.tagName === "EM") { if (confirm(`Supprimer le thème « ${cat[n].libelle} » ?`)) supprimerThemePerso(n.slice(6)); return; }
      if (atelier.ouvert) fermerAtelier(false);
      appliquerTheme(n, true);
    };
    b.classList.toggle("actif", n === themeActif); zone.appendChild(b);
  });
}
const atelier = { ouvert: false };
function valeursAtelier() { return { accent: $("#at-accent").value, second: $("#at-second").value, fond: $("#at-fond").value }; }
function apercuAtelier() {
  const v = valeursAtelier(), l = P.lisibilite(v);
  appliquerTheme(themeActif, false, v);
  $("#at-lisible").textContent = l.ok ? `Lisibilité : bonne (contraste ${l.ratio}:1)` : `⚠ ${l.message} (contraste ${l.ratio}:1, il faut au moins 3:1)`;
  $("#at-lisible").classList.toggle("alerte", !l.ok);
  $("#at-ok").disabled = !l.ok;
}
function ouvrirAtelier() {
  const t = P.palette(themeActif, "sombre");
  $("#at-accent").value = t.accent; $("#at-second").value = t.gold; $("#at-fond").value = t.bg;
  $("#atelier").hidden = false; atelier.ouvert = true; $("#at-ouvrir").textContent = "Fermer l'atelier"; apercuAtelier();
}
function fermerAtelier(remettre = true) {
  $("#atelier").hidden = true; atelier.ouvert = false; $("#at-ouvrir").textContent = "Créer mon thème";
  if (remettre) appliquerTheme(themeActif);
}
async function enregistrerThemePerso() {
  const v = valeursAtelier(), nom = $("#at-nom").value.trim() || "Mon thème";
  const r = await api("theme", { perso: { nom, ...v } });
  if (!r || !r.ok) { toast((r && r.erreur) || "Thème refusé.", "erreur"); return; }
  P.definirPerso(r.themes_perso); fermerAtelier(false); appliquerTheme(r.nom, false); garderMaCouleur(); dessinerThemes();
  $("#at-nom").value = "";
  toast(`Thème « ${nom} » enregistré et appliqué.`, "info");
}
async function supprimerThemePerso(id) {
  const r = await api("theme", { supprimer: id }); if (!r) return;
  P.definirPerso(r.themes_perso);
  if (!P.existe(themeActif)) appliquerTheme("stark", true); else appliquerTheme(themeActif);
  dessinerThemes();
}
function initAtelier() {
  ["#at-accent", "#at-second", "#at-fond"].forEach(id => $(id).oninput = apercuAtelier);
  $("#at-ouvrir").onclick = () => atelier.ouvert ? fermerAtelier() : ouvrirAtelier();
  $("#at-hasard").onclick = () => {
    if (!atelier.ouvert) ouvrirAtelier();
    let h; for (let i = 0; i < 8; i++) { h = P.hasard(); if (P.lisibilite(h).ok) break; }
    $("#at-accent").value = h.accent; $("#at-second").value = h.second; $("#at-fond").value = h.fond; apercuAtelier();
  };
  $("#at-annuler").onclick = () => fermerAtelier();
  $("#at-ok").onclick = enregistrerThemePerso;
  $$("#at-idees button").forEach(b => b.onclick = () => {
    const [a, s2, f] = b.dataset.c.split(","); $("#at-accent").value = a; $("#at-second").value = s2; $("#at-fond").value = f; apercuAtelier();
  });
}

// ============================================================
// ÉTAT GLOBAL
// ============================================================
const S = { mode: document.documentElement.dataset.mode === "clair" ? "clair" : "sombre", nom: "HAPPY", etat: "veille", veille: false, muet: false, micro: false, vocal: false, traitement: false, stats: {}, niveau: null,
            reduit: false, debutSession: Date.now(), page: "chat", pageAvantVocal: "chat", file: [], typage: false };

const ETATS = {
  veille:    { lib: "En veille",   court: "Veille",        c: "--deep",  vocal: "Veille" },
  ecoute:    { lib: "À l'écoute",  court: "À l'écoute…",   c: "--gold",  vocal: "Je t'écoute" },
  reflexion: { lib: "Réflexion",   court: "Happy réfléchit…", c: "--amber", vocal: "Je réfléchis" },
  parle:     { lib: "Réponse",     court: "Happy répond…", c: "--accent", vocal: "Je réponds" },
};
const etatEffectif = () => (S.etat === "veille" && S.typage) ? "parle" : S.etat;
const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

// ============================================================
// SPHÈRE 3D (Three.js)
// ============================================================
const sphères = [];
class Sphere {
  constructor(canvas, { n = 650, dist = 4.3, pas = [1, 5, 13], leger = 1 } = {}) {
    this.dist = dist; this.leger = leger;   // leger < 1 : points, traits, anneaux et cœur plus discrets
    this.canvas = canvas; this.ok = true; this.n = n; this.t0 = performance.now(); this.niveau = 0; this.etat = "veille";
    try {
      this.rend = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    } catch (e) { this.ok = false; canvas.style.display = "none"; return; }
    this.rend.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.scene = new THREE.Scene();
    this.cam = new THREE.PerspectiveCamera(42, 1, 0.1, 50);
    this.cam.position.z = dist;
    this.groupe = new THREE.Group(); this.scene.add(this.groupe);

    // points répartis en spirale de Fibonacci
    this.base = new Float32Array(n * 3); this.pos = new Float32Array(n * 3);
    const or = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < n; i++) {
      const y = 1 - (i / (n - 1)) * 2, r = Math.sqrt(1 - y * y), a = i * or;
      this.base.set([Math.cos(a) * r, y, Math.sin(a) * r], i * 3);
    }
    // Treillis local de la spirale de Fibonacci. L'ancienne recherche des
    // voisins triait n distances pour chacun des n points (O(n²)), ce qui
    // gelait WebView2 au démarrage sur les PC moins rapides.
    const idx = [], pasPossibles = pas;
    for (let i = 0; i < n; i++) for (const pas of pasPossibles) {
      const j = i + pas;
      if (j < n) idx.push(i, j);
    }
    this.geoPts = new THREE.BufferGeometry(); this.geoPts.setAttribute("position", new THREE.BufferAttribute(this.pos, 3));
    this.matPts = new THREE.PointsMaterial({ size: 0.028, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true });
    this.points = new THREE.Points(this.geoPts, this.matPts); this.groupe.add(this.points);
    this.geoLignes = new THREE.BufferGeometry(); this.geoLignes.setAttribute("position", new THREE.BufferAttribute(this.pos, 3)); this.geoLignes.setIndex(idx);
    this.matLignes = new THREE.LineBasicMaterial({ transparent: true, opacity: 0.22, blending: THREE.AdditiveBlending, depthWrite: false });
    this.lignes = new THREE.LineSegments(this.geoLignes, this.matLignes); this.groupe.add(this.lignes);

    // anneaux orbitaux
    this.anneaux = [];
    for (const [r, ep, incl, vit] of [[1.38, 0.006, 1.2, 0.35], [1.62, 0.004, 0.5, -0.25], [1.2, 0.005, 2.2, 0.5]]) {
      const m = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false });
      const mesh = new THREE.Mesh(new THREE.TorusGeometry(r, ep, 8, 160), m);
      mesh.rotation.set(incl, 0, 0); mesh.userData = { vit, incl }; this.anneaux.push(mesh); this.groupe.add(mesh);
    }
    // cœur lumineux
    const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d");
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(0.25, "rgba(255,255,255,.55)"); gr.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
    this.matCoeur = new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false });
    this.coeur = new THREE.Sprite(this.matCoeur); this.scene.add(this.coeur);
    this.couleurs();
    new ResizeObserver(() => this.redim()).observe(canvas);
    this.redim();
    sphères.push(this);
  }
  couleurs() {
    if (!this.ok) return;
    // fond clair : le mélange additif ne se verrait pas, on passe en mélange normal
    const bl = enClair() ? THREE.NormalBlending : THREE.AdditiveBlending;
    for (const m of [this.matPts, this.matLignes, this.matCoeur, ...this.anneaux.map(a => a.material)]) if (m.blending !== bl) { m.blending = bl; m.needsUpdate = true; }
    const c = new THREE.Color(cssVar(ETATS[this.etat === "veille" ? "veille" : this.etat].c) || cssVar("--accent"));
    const veille = this.etat === "veille";
    this.cible = veille ? new THREE.Color(cssVar("--accent")).lerp(new THREE.Color(cssVar("--deep")), 0.55) : c;
    if (!this.courant) this.courant = this.cible.clone();
  }
  definirEtat(e) { this.etat = e; this.couleurs(); }
  redim() {
    if (!this.ok) return;
    const w = Math.max(40, this.canvas.clientWidth), h = Math.max(40, this.canvas.clientHeight);
    this.rend.setSize(w, h, false); this.cam.aspect = w / h; this.cam.updateProjectionMatrix();
    // la sphère doit tenir dans la plus petite dimension
    const dem = Math.min(1, w / h);
    this.cam.position.z = this.dist / Math.min(1, dem * 1.15);
  }
  dessiner(now, visible) {
    if (!this.ok || !visible) return;
    const t = (now - this.t0) / 1000;
    // niveau : réel si connu, sinon simulé selon l'état
    let cible;
    if (S.niveau != null && (this.etat === "ecoute" || this.etat === "parle")) cible = S.niveau;
    else if (this.etat === "parle") cible = 0.35 + 0.35 * Math.abs(Math.sin(t * 7.3) * Math.sin(t * 3.1 + 1));
    else if (this.etat === "ecoute") cible = 0.18 + 0.12 * Math.sin(t * 4);
    else if (this.etat === "reflexion") cible = 0.14 + 0.1 * Math.sin(t * 9);
    else cible = 0.04 + 0.03 * Math.sin(t * 1.4);
    this.niveau += (cible - this.niveau) * 0.25;
    const tonN = tonActif(); if (tonN) this.niveau = Math.min(1, this.niveau + tonN.pic * 0.06 * (0.5 + 0.5 * Math.sin(t * 6)));
    const L = this.niveau, n = this.n, b = this.base, p = this.pos;
    const amp = 0.05 + L * 0.34;
    for (let i = 0; i < n; i++) {
      const x = b[i*3], y = b[i*3+1], z = b[i*3+2];
      const o = Math.sin(x * 3.1 + t * 1.7) * Math.cos(y * 2.7 - t * 1.3) + Math.sin(z * 3.9 + t * 2.3) * 0.6;
      const k = 1 + amp * o * 0.5 + L * 0.12;
      p[i*3] = x * k; p[i*3+1] = y * k; p[i*3+2] = z * k;
    }
    this.geoPts.attributes.position.needsUpdate = true; this.geoLignes.attributes.position.needsUpdate = true;
    const ton = tonActif();
    if (ton) { if (!this.couleurTon || this.nomTon !== tonCourant.nom) { this.couleurTon = new THREE.Color(cssVar(ton.c)); this.nomTon = tonCourant.nom; } }
    this.courant.lerp(ton ? this.couleurTon : this.cible, 0.08);
    this.matPts.color.copy(this.courant); this.matLignes.color.copy(this.courant);
    const vit = (this.etat === "reflexion" ? 1.9 : this.etat === "ecoute" ? 0.7 : this.etat === "parle" ? 0.6 + L : 0.22) * (tonN ? tonN.vit : 1);
    this.groupe.rotation.y += 0.004 * vit; this.groupe.rotation.x = Math.sin(t * 0.3) * 0.18;
    this.matPts.size = (0.024 + L * 0.03) * (0.5 + 0.5 * this.leger);
    this.matLignes.opacity = (0.16 + L * 0.35) * this.leger;
    this.anneaux.forEach((a, i) => { a.rotation.z += 0.006 * a.userData.vit * (0.5 + vit); a.material.color.copy(this.courant); a.material.opacity = (0.35 + L * 0.5) * this.leger; a.scale.setScalar(1 + L * 0.08 * (i + 1)); });
    const s = 0.55 + L * 1.3 + (this.etat === "veille" ? 0.06 * Math.sin(t * 1.6) : 0);
    const sc = s * 1.7 * (0.4 + 0.6 * this.leger); this.coeur.scale.set(sc, sc, 1); const clair = enClair(); this.matCoeur.color.copy(this.courant).lerp(new THREE.Color("#ffffff"), clair ? 0.1 : 0.45); this.matCoeur.opacity = ((clair ? 0.4 : 0.7) + L * 0.3) * (0.5 + 0.5 * this.leger);
    this.rend.render(this.scene, this.cam);
  }
}
// ============================================================
// NOYAU « ORBITE » : sphère de fins tracés lumineux façon circuit, orbite inclinée, arcs extérieurs discontinus.
// Canvas 2D (sans WebGL), centre vide, volontairement épuré. Même interface que Sphere (dessiner, definirEtat, couleurs, redim).
// ============================================================
class AnneauxJarvis {
  constructor(canvas) {
    this.canvas = canvas; this.ctx = canvas.getContext("2d"); this.ok = !!this.ctx; this.t0 = performance.now();
    this.niveau = 0; this.etat = "veille"; this.cible = [90, 216, 255]; this.courant = [90, 216, 255]; this.tc = 0; this.dpr = 1;
    if (!this.ok) { canvas.style.display = "none"; return; }
    // aléatoire fixe : le dessin est le même à chaque lancement
    let s = 7; const rnd = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const p3 = (lat, lon) => [Math.cos(lat) * Math.cos(lon), Math.sin(lat), Math.cos(lat) * Math.sin(lon)];
    // tracés sur la sphère : on avance tantôt en longitude, tantôt en latitude (angles droits, comme des pistes de circuit)
    this.traces = [];
    for (let m = 0; m < 36; m++) {
      let lat = (rnd() - 0.5) * 2.5, lon = rnd() * 6.283, axe = rnd() < 0.5 ? 0 : 1; const pts = [p3(lat, lon)];
      for (let k = 0, n = 3 + Math.floor(rnd() * 4); k < n; k++) {
        const len = (0.12 + rnd() * 0.5) * (rnd() < 0.5 ? -1 : 1), pas = Math.max(2, Math.ceil(Math.abs(len) / 0.07));
        for (let i = 0; i < pas; i++) { if (axe === 0) lon += len / pas; else lat = Math.max(-1.35, Math.min(1.35, lat + len / pas)); pts.push(p3(lat, lon)); }
        axe ^= 1;
      }
      this.traces.push(pts);
    }
    // arcs de latitude plus marqués (calottes, équateur)
    this.arcs = [];
    for (const lat of [1.0, 0.62, -0.1, -0.62, -1.0]) {
      const dep = rnd() * 6.283, tot = 0.9 + rnd() * 1.6, pts = [];
      for (let a = 0; a <= tot; a += 0.05) pts.push(p3(lat, dep + a));
      this.arcs.push(pts);
    }
    // arcs extérieurs discontinus, par couronne
    this.couronnes = [0.86, 0.925, 0.985].map((r, i) => ({ r, v: (i % 2 ? -1 : 1) * (0.05 + 0.03 * i),
      morceaux: Array.from({ length: 4 + i }, () => [rnd() * 6.283, 0.25 + rnd() * 0.9]) }));
    this.couleurs();
    new ResizeObserver(() => this.redim()).observe(canvas);
    this.redim();
    sphères.push(this);
  }
  couleurs() {
    if (!this.ok) return;
    const e = ETATS[this.etat] || ETATS.veille;
    const nom = this.etat === "veille" ? "--accent" : e.c;
    try { const c = new THREE.Color(cssVar(nom) || cssVar("--accent")); this.cible = [Math.round(c.r * 255), Math.round(c.g * 255), Math.round(c.b * 255)]; } catch (x) {}
  }
  definirEtat(e) { this.etat = e; this.couleurs(); }
  redim() {
    if (!this.ok) return;
    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(40, this.canvas.clientWidth), h = Math.max(40, this.canvas.clientHeight);
    this.canvas.width = Math.round(w * this.dpr); this.canvas.height = Math.round(h * this.dpr);
  }
  dessiner(now, visible) {
    if (!this.ok || !visible) return;
    const t = (now - this.t0) / 1000;
    let cible;
    if (S.niveau != null && (this.etat === "ecoute" || this.etat === "parle")) cible = S.niveau;
    else if (this.etat === "parle") cible = 0.35 + 0.35 * Math.abs(Math.sin(t * 7.3) * Math.sin(t * 3.1 + 1));
    else if (this.etat === "ecoute") cible = 0.18 + 0.12 * Math.sin(t * 4);
    else if (this.etat === "reflexion") cible = 0.14 + 0.1 * Math.sin(t * 9);
    else cible = 0.04 + 0.03 * Math.sin(t * 1.4);
    this.niveau += (cible - this.niveau) * 0.25;
    const L = Math.max(0, Math.min(1, this.niveau));
    if (now - this.tc > 800) { this.couleurs(); this.tc = now; }
    for (let i = 0; i < 3; i++) this.courant[i] += (this.cible[i] - this.courant[i]) * 0.08;
    const [cr, cg, cb] = this.courant.map(Math.round);
    const rgba = al => `rgba(${cr},${cg},${cb},${Math.max(0, Math.min(1, al))})`;
    const vit = this.etat === "reflexion" ? 2 : this.etat === "ecoute" ? 0.9 : this.etat === "parle" ? 0.8 + L : 0.5;

    const g = this.ctx, W = this.canvas.width, H = this.canvas.height, d = this.dpr, TAU = Math.PI * 2;
    g.clearRect(0, 0, W, H);
    const R = Math.min(W, H) / 2 * 0.96, w = d * Math.max(1, Math.min(2.2, R / (104 * d))), Rs = R * 0.6 * (1 + L * 0.05);
    g.save(); g.translate(W / 2, H / 2); g.lineCap = "round"; g.lineJoin = "round";
    g.globalCompositeOperation = enClair() ? "source-over" : "lighter";
    const gain = 0.75 + L * 0.5;

    // 4 niveaux de transparence : un seul tracé par niveau (rapide)
    const lots = () => [new Path2D(), new Path2D(), new Path2D(), new Path2D()];
    const seg = (P, x0, y0, x1, y1, z) => { const b = Math.max(0, Math.min(3, Math.floor((z * 0.5 + 0.5) * 4))); P[b].moveTo(x0, y0); P[b].lineTo(x1, y1); };
    const tracer = (P, larg, base) => P.forEach((p, b) => { g.strokeStyle = rgba((0.12 + 0.88 * (b + 0.5) / 4) * base * gain); g.lineWidth = larg; g.stroke(p); });

    // rotation de la sphère
    const yaw = t * 0.22 * vit, cy = Math.cos(yaw), sy = Math.sin(yaw), tilt = 0.38, ct = Math.cos(tilt), st = Math.sin(tilt);
    const proj = (p) => { const x1 = p[0] * cy + p[2] * sy, z1 = -p[0] * sy + p[2] * cy; return [x1 * Rs, (p[1] * ct - z1 * st) * Rs, p[1] * st + z1 * ct]; };

    // 1. tracés fins
    const fins = lots();
    for (const pts of this.traces) { let a = proj(pts[0]); for (let i = 1; i < pts.length; i++) { const b = proj(pts[i]); seg(fins, a[0], a[1], b[0], b[1], (a[2] + b[2]) / 2); a = b; } }
    tracer(fins, 1.1 * w, 1);
    // un tracé qui s'illumine à tour de rôle
    { const pts = this.traces[Math.floor(t * 0.7 * vit) % this.traces.length], P = new Path2D(); let a = proj(pts[0]); P.moveTo(a[0], a[1]);
      for (let i = 1; i < pts.length; i++) { a = proj(pts[i]); P.lineTo(a[0], a[1]); } g.strokeStyle = rgba(0.95); g.lineWidth = 2 * w; g.stroke(P); }
    // 2. arcs de latitude plus lumineux
    const gros = lots();
    for (const pts of this.arcs) { let a = proj(pts[0]); for (let i = 1; i < pts.length; i++) { const b = proj(pts[i]); seg(gros, a[0], a[1], b[0], b[1], (a[2] + b[2]) / 2); a = b; } }
    tracer(gros, 1.7 * w, 1);
    // contour très discret
    g.strokeStyle = rgba(0.14); g.lineWidth = 1 * w; g.beginPath(); g.arc(0, 0, Rs, 0, TAU); g.stroke();

    // 3. orbite inclinée (3 fils, un éclat qui la parcourt)
    const orb = lots(), ri = t * 0.12 * vit, cri = Math.cos(ri), sri = Math.sin(ri), ox = 0.34, cox = Math.cos(ox), sox = Math.sin(ox), oz = -0.2, coz = Math.cos(oz), soz = Math.sin(oz);
    for (const [rr, amp] of [[1.4, 1], [1.44, 0.6], [1.36, 0.5]]) {
      let prev = null;
      for (let i = 0; i <= 120; i++) {
        const an = i / 120 * TAU; let x = Math.cos(an) * rr, y = 0, z = Math.sin(an) * rr;
        const x1 = x * cri + z * sri, z1 = -x * sri + z * cri;                   // tourne dans son plan
        const y2 = y * cox - z1 * sox, z2 = y * sox + z1 * cox;                  // incline
        const x3 = x1 * coz - y2 * soz, y3 = x1 * soz + y2 * coz;                // bascule
        const p = [x3 * Rs, y3 * Rs, z2 / rr];   // z2/rr : devant (+) ou derrière (−) la sphère
        if (prev) { const eclat = Math.pow(0.5 + 0.5 * Math.cos(an - t * 1.1 * vit), 3); seg(orb, prev[0], prev[1], p[0], p[1], ((p[2] + prev[2]) / 2) * 0.6 + (eclat - 0.3) * amp * 1.4); }
        prev = p;
      }
    }
    tracer(orb, 1.1 * w, 1);

    // 4. arcs extérieurs discontinus
    for (const c of this.couronnes) {
      const rot = t * c.v * vit;
      for (const [dep, long] of c.morceaux) for (const dr of [0, -2.6 * w]) {
        g.strokeStyle = rgba(dr ? 0.16 : 0.3); g.lineWidth = 1 * w; g.beginPath(); g.arc(0, 0, Math.max(0, R * c.r + dr), dep + rot, dep + rot + long); g.stroke();
      }
    }
    g.restore();
  }
}

let sphereMini = null, sphereVocale = null;
/** Vrai si l'élément est réellement à l'écran : la nouvelle interface masque #app sans changer de page (visibility). Relu 3 fois/s au plus. */
const vus = new WeakMap();
function seVoit(el, now) {
  const v = vus.get(el);
  if (v && now - v.t < 350) return v.oui;
  const oui = !!el && el.offsetParent !== null && getComputedStyle(el).visibility !== "hidden";
  vus.set(el, { t: now, oui }); return oui;
}
function boucle3D(now) {
  const sphere = S.page === "chat" ? sphereMini : S.page === "vocal" ? sphereVocale : null;
  const visible = !!sphere && !document.hidden && seVoit(sphere.canvas, now);
  // mode Économie : le noyau reste affiché, mais redessiné seulement 4 fois par seconde
  // (avant, il n'était plus dessiné du tout : le panneau NOYAU restait vide)
  planifier(boucle3D, !visible || S.reduit ? 250 : 33, visible);
  if (visible) sphere.dessiner(now, true);
}

// ============================================================
// FOND ANIMÉ
// ============================================================
const fond = { c: $("#fond"), g: null, parts: [], grille: null, w: 0, h: 0, t0: performance.now(), dernier: 0, couvert: false, depuis: 0, fige: null };
function initFond() {
  fond.g = fond.c.getContext("2d");
  const redim = () => { fond.w = fond.c.width = innerWidth; fond.h = fond.c.height = innerHeight; fond.grille = null;
    fond.parts = Array.from({ length: Math.round(Math.min(70, fond.w * fond.h / 26000)) }, () => ({ x: Math.random() * fond.w, y: Math.random() * fond.h, r: 0.6 + Math.random() * 1.4, vx: (Math.random() - .5) * .12, vy: -0.05 - Math.random() * .16, a: .15 + Math.random() * .45 })); };
  addEventListener("resize", redim); redim();
  ecouteursTheme.push(() => { fond.grille = null; });
}
function dessinerFond(now) {
  // en Repos et en Conversation, le fond opaque de la nouvelle interface le recouvre (après 0,6 s de fondu)
  const couvert = document.body.classList.contains("cq") && document.body.dataset.cq !== "travail";
  if (couvert !== fond.couvert) { fond.couvert = couvert; fond.depuis = now; }
  const inutile = document.hidden || (couvert && now - fond.depuis > 800)
    || (S.reduit && fond.grille && fond.fige === fond.grille);                  // Économie : fond fixe, dessiné une seule fois
  planifier(dessinerFond, inutile ? 250 : 66, !inutile);                        // 15 images/s : le mouvement est très lent
  if (inutile) return;
  const pas = Math.min(4, (now - fond.dernier) / 33);                           // même vitesse quel que soit le nombre d'images
  fond.dernier = now;
  const g = fond.g, w = fond.w, h = fond.h, t = (now - fond.t0) / 1000;
  if (!fond.grille) {
    const c = document.createElement("canvas"); c.width = w; c.height = h; const k = c.getContext("2d");
    k.fillStyle = cssVar("--bg"); k.fillRect(0, 0, w, h);
    let r = k.createRadialGradient(w * .78, h * .18, 0, w * .78, h * .18, Math.max(w, h) * .55); r.addColorStop(0, cssVar("--bg2")); r.addColorStop(1, hexA(cssVar("--bg2"), 0)); k.fillStyle = r; k.fillRect(0, 0, w, h);
    k.strokeStyle = cssVar("--grille"); k.lineWidth = 1; k.globalAlpha = enClair() ? .55 : .75;
    for (let x = 0; x < w; x += 44) { k.beginPath(); k.moveTo(x + .5, 0); k.lineTo(x + .5, h); k.stroke(); }
    for (let y = 0; y < h; y += 44) { k.beginPath(); k.moveTo(0, y + .5); k.lineTo(w, y + .5); k.stroke(); }
    k.globalAlpha = 1; fond.grille = c;
  }
  g.drawImage(fond.grille, 0, 0);
  fond.fige = S.reduit ? fond.grille : null;
  if (S.reduit) return;
  // nappes de lumière qui dérivent
  const acc = cssVar("--accent");
  for (const [fx, fy, rr, a] of (enClair() ? [[.2, .85, .5, .025], [.8, .15, .45, .03]] : [[.2, .85, .5, .05], [.8, .15, .45, .06]])) {
    const x = w * (fx + .04 * Math.sin(t * .15 + fx * 9)), y = h * (fy + .04 * Math.cos(t * .12 + fy * 7));
    const r = g.createRadialGradient(x, y, 0, x, y, Math.max(w, h) * rr); r.addColorStop(0, hexA(acc, a)); r.addColorStop(1, hexA(acc, 0));
    g.fillStyle = r; g.fillRect(0, 0, w, h);
  }
  // particules
  g.fillStyle = acc;
  for (const p of fond.parts) {
    p.x += p.vx * pas; p.y += p.vy * pas; if (p.y < -5) { p.y = h + 5; p.x = Math.random() * w; } if (p.x < -5) p.x = w + 5; if (p.x > w + 5) p.x = -5;
    g.globalAlpha = p.a * (.6 + .4 * Math.sin(t * 1.3 + p.x)); g.beginPath(); g.arc(p.x, p.y, p.r, 0, 6.2832); g.fill();
  }
  g.globalAlpha = 1;
}
function hexA(hex, a) { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; }

// ============================================================
// CHAT (flux, effet machine à écrire)
// ============================================================
const flux = $("#flux");
let suggestions = null, collé = true;
flux.addEventListener("scroll", () => { collé = flux.scrollTop + flux.clientHeight >= flux.scrollHeight - 40; });
const versLeBas = () => { if (collé) flux.scrollTop = flux.scrollHeight; };
new ResizeObserver(versLeBas).observe(flux);

function creerBulle(role, texte, heure) {
  const rang = document.createElement("div"); rang.className = "rang " + role;
  const b = document.createElement("div"); b.className = "bulle " + role;
  const nom = role === "jarvis" ? S.nom.toUpperCase() : role === "toi" ? "TOI" : "";
  b.innerHTML = `<div class="nom"><span></span><em></em></div><div class="corps"></div>`;
  b.querySelector(".nom span").textContent = nom; b.querySelector("em").textContent = heure || "";
  b.querySelector(".corps").textContent = texte;
  rang.appendChild(b);
  if (suggestions) flux.insertBefore(rang, suggestions); else flux.appendChild(rang);
  while (flux.querySelectorAll(".rang").length > MAX_BULLES) flux.querySelector(".rang").remove();
  if (role === "toi") collé = true;
  versLeBas();
  return b.querySelector(".corps");
}
const ideesDuMode = () => HappyModes.etat.suggestions || S.suggestions || [];
function retirerSuggestions() { if (suggestions) { suggestions.remove(); suggestions = null; } }
function afficherSuggestions(liste) {
  retirerSuggestions();
  suggestions = document.createElement("div"); suggestions.className = "suggestions";
  liste.forEach(t => { const b = document.createElement("button"); b.textContent = t; b.onclick = () => envoyer(t); suggestions.appendChild(b); });
  flux.appendChild(suggestions); versLeBas();
}

function recevoirMessage(m) {
  document.dispatchEvent(new CustomEvent("happy-message", { detail: m }));          // « Ma maison » montre la réponse sous sa barre
  S.file.push({ ...m, pos: 0, corps: null, instant: m.role !== "jarvis" });
  S.typage = S.file.some(x => x.role === "jarvis" && !x.instant) || S.typage;
  majEtatVisuel();
}
setInterval(() => {
  const item = S.file[0];
  if (!item) { if (S.typage) { S.typage = false; majEtatVisuel(); } return; }
  if (!item.corps) {
    item.corps = creerBulle(item.role, item.instant ? item.texte : "", item.heure);
    if (item.role === "toi") { retirerSuggestions(); archiverEchange(); sousTitre("q", item.texte); sousTitre("r", ""); allumerPanneaux(item.texte); }
    if (item.role === "jarvis") { sousTitre("r", ""); allumerPanneaux(item.texte); definirTon(analyserTon(item.texte), 4000 + Math.min(8000, item.texte.length * 45)); }
    if (item.instant) item.pos = item.texte.length;
  } else {
    item.pos = Math.min(item.pos + 3, item.texte.length);
    item.corps.textContent = item.texte.slice(0, item.pos);
    if (item.role === "jarvis") sousTitre("r", item.texte.slice(0, item.pos));
    versLeBas();
  }
  if (item.pos >= item.texte.length) S.file.shift();
}, 14);

async function envoyer(texte) {
  texte = (texte ?? $("#entree").value).trim();
  if (!texte || S.traitement && !/^\W*(happy\W+)?(stop|stoppe|arr[êe]te[- ]toi|tais[- ]toi|silence|chut)\W*$/i.test(texte)) return;   // « stop » passe toujours
  if (texte === $("#entree").value.trim()) $("#entree").value = "";
  await api("envoyer", { texte });
}

// ============================================================
// ÉTATS, STATS, PASTILLES
// ============================================================
function majEtatVisuel() {
  const e = etatEffectif(), d = ETATS[e], couleur = `var(${e === "veille" ? "--muted" : d.c})`;
  const pe = $("#p-etat"); pe.textContent = d.lib; pe.style.color = couleur;
  $("#legende").textContent = d.lib; $("#legende").style.color = couleur;
  const act = $("#activite");
  act.innerHTML = e === "veille" ? "" : `<span class="pts"><i></i><i></i><i></i></span><span></span>`;
  if (e !== "veille") { act.querySelector("span:last-child").textContent = d.court.replace(/^Happy/, S.nom.charAt(0) + S.nom.slice(1).toLowerCase()); act.style.color = couleur; }
  sphereMini && sphereMini.definirEtat(e); sphereVocale && sphereVocale.definirEtat(e);
  $("#vocal-etat").style.color = couleur; $("#vocal-etat").dataset.etat = S.micro && e === "veille" ? "micro" : e; $("#vocal-etat-txt").textContent = S.veille && e === "veille" ? "Veille · dis « " + (S.motReveil || "Happy") + " »" : d.vocal;
  $("#e-mode").textContent = S.micro ? "Micro coupé" : S.veille ? "Veille" : "Texte";
  if (S.micro && e === "veille") $("#vocal-etat-txt").textContent = "Micro coupé";
}
function majBoutonMuet() {
  ["#b-muet", "#v-muet"].forEach(sel => {
    const b = $(sel); if (!b) return;
    b.classList.toggle("on", S.muet);
    b.firstChild.textContent = S.muet ? "🔈 " : "🔇 ";
    b.querySelector(".lib").textContent = S.muet ? "Voix coupée" : "Mute";
    b.title = S.muet ? "Voix coupée : clique pour la rétablir" : "Mute : coupe la voix de HAPPY (il répond par écrit)";
  });
}
function majBoutonMicro() {
  ["#b-micro", "#v-micro"].forEach(sel => {
    const b = $(sel); if (!b) return;
    b.classList.toggle("on", S.micro);
    b.querySelector(".lib").textContent = S.micro ? "Micro coupé" : "Micro";
    b.title = S.micro ? "Micro coupé : clique pour le réactiver" : "Micro : coupe le micro (plus d'écoute, même en veille)";
  });
  majEtatVisuel();
}
async function arreterHappy() {
  const r = await api("stop", {});
  if (r && r.message) toast(r.message, "info");
}
// ---- Minuteurs en cours : décompte local, resynchronisé à chaque « stats » ----
const MINUT = { liste: [], horloge: null };
function majMinuteurs(liste) {
  const maintenant = Date.now();
  MINUT.liste = (liste || []).map(m => ({ ...m, fin: maintenant + m.reste_s * 1000 }));
  rendreMinuteurs();
  if (MINUT.liste.length && !MINUT.horloge) MINUT.horloge = setInterval(rendreMinuteurs, 1000);
  if (!MINUT.liste.length && MINUT.horloge) { clearInterval(MINUT.horloge); MINUT.horloge = null; }
}
function formatDuree(s) {
  s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60, p = n => String(n).padStart(2, "0");
  return h ? `${h}:${p(m)}:${p(x)}` : `${p(m)}:${p(x)}`;
}
function rendreMinuteurs() {
  const zone = $("#minuteurs"); if (!zone) return;
  zone.classList.toggle("cache", !MINUT.liste.length && !zone.querySelector(".mission"));
  const vus = new Set();
  for (const m of MINUT.liste) {
    vus.add(String(m.id));
    let el = zone.querySelector(`.minut[data-id="${m.id}"]`);
    if (!el) {
      el = document.createElement("div"); el.className = "minut"; el.dataset.id = m.id;
      el.innerHTML = `<span class="ic">⏱</span><div><b class="tps"></b><span class="lib"></span></div><button type="button" title="Annuler ce minuteur">✕</button><i class="prog"></i>`;
      el.querySelector(".lib").textContent = m.libelle || "Minuteur";
      el.querySelector("button").onclick = async () => { el.remove(); MINUT.liste = MINUT.liste.filter(x => x.id !== m.id); rendreMinuteurs(); await api("minuteur/annuler", { id: m.id }); };
      zone.appendChild(el);
    }
    const reste = (m.fin - Date.now()) / 1000;
    el.querySelector(".tps").textContent = formatDuree(reste);
    el.querySelector(".prog").style.width = `${m.duree_s ? Math.max(0, Math.min(100, reste / m.duree_s * 100)) : 0}%`;
    el.classList.toggle("fin", reste <= 10);
  }
  zone.querySelectorAll(".minut").forEach(el => { if (!vus.has(el.dataset.id)) el.remove(); });
}

// ---- Missions autonomes : cartes dans la même pile que les minuteurs ----
const MISSIONS_VUES = (() => { try { return new Set(JSON.parse(localStorage.getItem("jarvis_missions_vues") || "[]")); } catch { return new Set(); } })();
function memoriserVue(id) { MISSIONS_VUES.add(id); try { localStorage.setItem("jarvis_missions_vues", JSON.stringify([...MISSIONS_VUES].slice(-50))); } catch {} }
function majMissions(liste) {
  const zone = $("#minuteurs"); if (!zone) return;
  const vus = new Set();
  for (const m of liste || []) {
    if (m.etat !== "en_cours" && MISSIONS_VUES.has(m.id)) continue;
    vus.add(String(m.id));
    let el = zone.querySelector(`.mission:not(.tf)[data-id="${m.id}"]`);
    if (!el) {
      el = document.createElement("div"); el.className = "mission"; el.dataset.id = m.id;
      el.innerHTML = `<span class="ic">◈</span><div><b class="obj"></b><span class="lib"></span></div><span class="act"></span><i class="prog"></i>`;
      zone.prepend(el);
    }
    el.querySelector(".obj").textContent = `Mission ${m.id} · ${m.objectif}`; el.title = m.objectif;
    const finie = m.etat === "terminee", ratee = ["echec", "annulee", "interrompue"].includes(m.etat);
    el.classList.toggle("finie", finie); el.classList.toggle("ratee", ratee);
    el.querySelector(".ic").textContent = finie ? "✔" : ratee ? "✕" : "◈";
    el.querySelector(".lib").textContent = finie ? "Rapport prêt · clique pour le lire" : ratee ? (m.erreur || ({ annulee: "Annulée", interrompue: "Interrompue" }[m.etat] || "Échec"))
      : `${m.etape || "…"} · ${m.nb_etapes} étape${m.nb_etapes > 1 ? "s" : ""}`;
    const act = el.querySelector(".act"), cle = m.etat;
    if (act.dataset.etat !== cle) {
      act.dataset.etat = cle; act.textContent = "";
      const bouton = (lib, titre, fn) => { const b = document.createElement("button"); b.type = "button"; b.textContent = lib; b.title = titre; b.onclick = e => { e.stopPropagation(); fn(); }; act.appendChild(b); };
      if (m.etat === "en_cours") bouton("■", "Arrêter la mission", async () => { await api("mission/annuler", { id: m.id }); });
      else {
        if (finie) bouton("Lire", "Lire le rapport", () => ouvrirRapport(m.id));
        if (m.etat === "interrompue" && m.reprise_possible) bouton("↻", "Reprendre cette mission depuis le début", async () => {
          const r = await api("mission/reprendre", { id: m.id });
          if (r && r.message) toast(r.message, r.ok ? "info" : "alerte");
        });
        bouton("✕", "Masquer", () => { memoriserVue(m.id); el.remove(); rendreMinuteurs(); });
      }
    }
    el.onclick = finie ? () => ouvrirRapport(m.id) : null;
  }
  zone.querySelectorAll(".mission:not(.tf)").forEach(el => { if (!vus.has(el.dataset.id)) el.remove(); });
  zone.classList.toggle("cache", !zone.children.length);
}
async function ouvrirRapport(id) {
  const m = await api("mission?id=" + encodeURIComponent(id)); if (!m || !m.id) return;
  const corps = document.createElement("div"); corps.style.cssText = "display:flex;flex-direction:column;gap:10px";
  const meta = document.createElement("div"); meta.className = "rapport-meta";
  const duree = m.fin ? Math.max(1, Math.round((m.fin - m.debut) / 60)) : 0;
  meta.textContent = `${m.objectif} · ${m.nb_etapes} étapes${duree ? ` · ${duree} min` : ""}`;
  corps.appendChild(meta);
  if (m.resume) { const r = document.createElement("div"); r.className = "rapport-resume"; r.textContent = m.resume; corps.appendChild(r); }
  const md = document.createElement("div"); md.className = "md"; md.innerHTML = rendreMarkdown(m.rapport || "_Rapport vide._"); corps.appendChild(md);
  if (m.journal && m.journal.length) {
    const d = document.createElement("details"); d.className = "rapport-journal"; const sm = document.createElement("summary"); sm.textContent = "Ce que HAPPY a fait";
    const ol = document.createElement("ol"); m.journal.forEach(t => { const li = document.createElement("li"); li.textContent = t; ol.appendChild(li); });
    d.append(sm, ol); corps.appendChild(d);
  }
  memoriserVue(m.id);
  const choix = await modale({ titre: `Rapport · mission ${m.id}`, corps, large: true, boutons: [{ lib: "Copier", valeur: "copier" }, { lib: "Fermer", classe: "primaire", valeur: null }] });
  if (choix === "copier") { try { await navigator.clipboard.writeText((m.resume ? m.resume + "\n\n" : "") + (m.rapport || "")); toast("Rapport copié.", "info"); } catch {} }
  majMissions(S.stats.missions);
}

// ---- Tâches de fond : HAPPY travaille seul (plan, avancement, « oui » avant tout geste visible ou irréversible) ----
const TF_VUES = (() => { try { return new Set(JSON.parse(localStorage.getItem("happy_taches_fond_vues") || "[]")); } catch { return new Set(); } })();
function memoriserTfVue(id) { TF_VUES.add(id); try { localStorage.setItem("happy_taches_fond_vues", JSON.stringify([...TF_VUES].slice(-50))); } catch {} }
function majTachesFond(liste) {
  const zone = $("#minuteurs"); if (!zone) return;
  const vus = new Set();
  for (const t of liste || []) {
    const active = ["file", "en_cours", "attend_oui"].includes(t.etat);
    if (!active && TF_VUES.has(t.id)) continue;
    vus.add(String(t.id));
    let el = zone.querySelector(`.tf[data-id="${t.id}"]`);
    if (!el) {
      el = document.createElement("div"); el.className = t.agent ? "mission tf agent" : "mission tf"; el.dataset.id = t.id;
      el.innerHTML = `<span class="ic">◈</span><div><b class="obj"></b><span class="lib"></span></div><span class="act"></span><div class="tf-q"></div><i class="prog"></i>`;
      zone.prepend(el);
    }
    const finie = t.etat === "terminee", ratee = ["echec", "annulee", "interrompue"].includes(t.etat), oui = t.etat === "attend_oui";
    el.classList.toggle("finie", finie); el.classList.toggle("ratee", ratee); el.classList.toggle("attend", oui); el.classList.toggle("file", t.etat === "file");
    el.querySelector(".obj").textContent = `Tâche ${t.id} · ${t.titre || t.objectif}`; el.title = t.objectif;
    el.querySelector(".ic").textContent = finie ? "✔" : ratee ? "✕" : oui ? "?" : "◈";
    const plan = t.plan || [], faites = plan.filter(e => e.etat === "fait").length;
    el.querySelector(".lib").textContent = finie ? (t.resume || "Terminée") + " · clique pour lire"
      : ratee ? (t.erreur || ({ annulee: "Annulée", interrompue: "Interrompue" }[t.etat] || "Échec"))
      : oui ? "Attend ton « oui »" : t.etat === "file" ? (t.etape || "En attente de son tour…")
      : `${plan.length ? `Étape ${Math.min(faites + 1, plan.length)}/${plan.length} · ` : ""}${t.etape || "…"}`;
    const prog = el.querySelector(".prog"); prog.style.width = `${t.pct || 0}%`;
    const q = el.querySelector(".tf-q"); q.hidden = !oui;
    if (oui && t.question && q.dataset.t !== String(t.question.t)) {
      q.dataset.t = String(t.question.t); q.textContent = "";
      const lib = document.createElement("span"); lib.textContent = `Je peux ${t.question.libelle} ?`;
      if (t.question.genre === "irreversible") lib.className = "irr";
      const b = (txt, ouiNon, cls) => { const x = document.createElement("button"); x.type = "button"; x.textContent = txt; x.className = cls;
        x.onclick = async e => { e.stopPropagation(); const r = await api("tache_fond/repondre", { id: t.id, oui: ouiNon }); if (r && r.message) toast(r.message, r.ok ? "info" : "alerte"); };
        return x; };
      q.append(lib, b("Oui", true, "oui"), b("Non", false, "non"));
    }
    const act = el.querySelector(".act"), cle = t.etat;
    if (act.dataset.etat !== cle) {
      act.dataset.etat = cle; act.textContent = "";
      const bouton = (lib, titre, fn) => { const x = document.createElement("button"); x.type = "button"; x.textContent = lib; x.title = titre; x.onclick = e => { e.stopPropagation(); fn(); }; act.appendChild(x); };
      if (active) bouton("■", "Arrêter cette tâche", async () => { const r = await api("tache_fond/annuler", { id: t.id }); if (r && r.message) toast(r.message, "info"); });
      else {
        if (finie || t.etat === "echec") bouton("Lire", "Voir le résultat", () => ouvrirTacheFond(t.id));
        if (ratee) bouton("↻", "Relancer cette tâche depuis le début", async () => { const r = await api("tache_fond/relancer", { id: t.id }); if (r && r.message) toast(r.message, r.ok ? "info" : "alerte"); });
        bouton("✕", "Masquer", () => { memoriserTfVue(t.id); el.remove(); rendreMinuteurs(); });
      }
    }
    el.onclick = !active ? () => ouvrirTacheFond(t.id) : null;
  }
  zone.querySelectorAll(".tf").forEach(el => { if (!vus.has(el.dataset.id)) el.remove(); });
  zone.classList.toggle("cache", !zone.children.length);
}
async function ouvrirTacheFond(id) {
  const t = await api("tache_fond?id=" + encodeURIComponent(id)); if (!t || !t.id) return;
  const corps = document.createElement("div"); corps.style.cssText = "display:flex;flex-direction:column;gap:10px";
  const meta = document.createElement("div"); meta.className = "rapport-meta";
  const duree = t.fin ? Math.max(1, Math.round((t.fin - t.debut) / 60)) : 0;
  meta.textContent = `${t.objectif} · ${t.nb_actions} action${t.nb_actions > 1 ? "s" : ""}${duree ? ` · ${duree} min` : ""}${t.verification ? ` · ${t.verification}` : ""}`;
  corps.appendChild(meta);
  if ((t.plan || []).length) {
    const ol = document.createElement("ol"); ol.className = "tf-plan";
    t.plan.forEach(e => { const li = document.createElement("li"); li.textContent = e.titre; li.className = e.etat; ol.appendChild(li); });
    corps.appendChild(ol);
  }
  const md = document.createElement("div"); md.className = "md"; md.innerHTML = rendreMarkdown(t.resultat || t.erreur || "_Pas encore de résultat._"); corps.appendChild(md);
  if (t.journal && t.journal.length) {
    const d = document.createElement("details"); d.className = "rapport-journal"; const sm = document.createElement("summary"); sm.textContent = "Ce que HAPPY a fait";
    const ol = document.createElement("ol"); t.journal.forEach(x => { const li = document.createElement("li"); li.textContent = x; ol.appendChild(li); });
    d.append(sm, ol); corps.appendChild(d);
  }
  memoriserTfVue(t.id);
  const choix = await modale({ titre: `Tâche de fond ${t.id}`, corps, large: true, boutons: [{ lib: "Copier", valeur: "copier" }, { lib: "Fermer", classe: "primaire", valeur: null }] });
  if (choix === "copier") { try { await navigator.clipboard.writeText(t.resultat || ""); toast("Résultat copié.", "info"); } catch {} }
  majTachesFond(S.stats.taches_fond);
}

let agentLecture = false;
let agentFileRecherches = null;
function agentSerieEnCours() { return !!agentFileRecherches && agentFileRecherches.etat === "en_cours"; }
function afficherRapportAgent(texte) {
  const zone = $("#agent-resultat"), rapport = String(texte || "");
  if (zone.dataset.rapport !== rapport) {
    zone.dataset.rapport = rapport;
    zone.innerHTML = rapport ? rendreMarkdown(rapport) : `<span translate="yes">Le rapport apparaîtra ici lorsque HAPPY aura terminé sa mission.</span>`;
  }
  $("#agent-copier").disabled = !rapport;
}
function rapportFileAgent(q) {
  const lignes = [`# Série de recherches — ${q.resultats.length}/${q.sujets.length} sujet(s) terminé(s)`, ""];
  if (q.etat === "en_cours") lignes.push(`État : sujet ${Math.min(q.index + 1, q.sujets.length)}/${q.sujets.length} — ${q.sujets[q.index] || "préparation"}`, "");
  else if (q.etat === "arretee") lignes.push("État : série arrêtée par l’utilisateur. Les sujets non terminés restent à faire.", "");
  else lignes.push("État : série terminée.", "");
  for (const [i, item] of q.resultats.entries()) {
    const titre = String(item.sujet || "Sujet").replace(/[\\`*_{}\[\]()#+.!|>~-]/g, "\\$&");
    lignes.push(`## ${i + 1}. ${titre}`, "", String(item.rapport || "Aucun rapport reçu."), "");
  }
  if (q.etat === "en_cours" && q.index < q.sujets.length) lignes.push("Les rapports apparaissent ici au fur et à mesure.");
  if (q.etat === "terminee" && q.resultats.length < q.sujets.length) lignes.push("Certains sujets n’ont pas pu être lancés ; leur raison est indiquée ci-dessus.");
  return lignes.join("\n").trim();
}
function sujetsDepuisTexteAgent(texte) {
  const brut = String(texte || "").trim();
  const correspondance = brut.match(/\bsujets?\s*:\s*([\s\S]*)$/i);
  if (!correspondance) return [];
  const vus = new Set();
  return correspondance[1].split(/[;\r\n]+/).map(s => s
    .replace(/^\s*(?:(?:\d{1,2})\s*[.)]|[-*•])\s*/, "")
    .replace(/&#x20;/gi, " ").replace(/&nbsp;/gi, " ").trim())
    .filter(s => s.length >= 2 && s.length <= 180)
    .filter(s => { const cle = s.toLocaleLowerCase(HappyLangue.code()); if (vus.has(cle)) return false; vus.add(cle); return true; });
}
function missionSujetAgent(sujet) {
  return `Recherche le sujet « ${sujet} ». Ouvre une page fiable, vérifie que son titre et son contenu correspondent, puis relève le titre affiché, le lien direct et un fait visible. N’invente rien ; si aucune page ne convient, indique-le.`;
}
function majAgent(r) {
  if (!r) {
    $("#agent-etat").textContent = "Connexion interrompue";
    $("#agent-message").textContent = "HAPPY ne répond pas pour le moment.";
    return;
  }
  const actif = !!r.actif, attente = !!r.attente;
  if (r.invisible !== undefined) ouiNon($("#na-invisible"), r.invisible);
  const cerveau = r.cerveau || null;
  const badgeCerveau = $("#agent-cerveau"), detailModele = $("#agent-modele");
  if (!cerveau || cerveau.mode !== "local") {
    badgeCerveau.dataset.etat = "inconnu";
    badgeCerveau.textContent = "PILOTAGE LOCAL NON CONFIRMÉ";
    detailModele.textContent = "Le statut du cerveau local n'est pas reçu. Vérifie que le correctif est intégré puis recompile HAPPY.";
  } else {
    const modele = cerveau.modele || {};
    const exemples = Number(cerveau.experiences_locales || 0);
    const positives = Number(cerveau.transitions_reussies ?? exemples);
    const abstentions = Number(cerveau.abstentions_apprises || 0);
    const echecsMoteurs = Number(cerveau.echecs_moteurs || 0);
    const echecsActions = Number(cerveau.echecs_actions || 0);
    const choix = cerveau.choix ? `Modèle de choix : ${cerveau.choix.message} · ` : "";
    const bilanEssais = `${choix}${positives} clic(s) menant à une source · ${abstentions} abstention(s) apprise(s) · ${echecsMoteurs} échec(s) moteur · ${echecsActions} clic(s) en échec`;
    badgeCerveau.dataset.etat = "local";
    badgeCerveau.textContent = "NAVIGATION : CERVEAU LOCAL HAPPY · SANS GROQ/QWEN";
    if (modele.pret) {
      const version = modele.version ? ` · ${modele.version}` : "";
      const examen = modele.examen ? ` · validation ${modele.examen}` : "";
      detailModele.textContent = `Modèle appris HAPPY disponible${version}${examen} · ${bilanEssais} ; les résultats ajustent l'ordre des moteurs.`;
    } else if (modele.en_cours) {
      detailModele.textContent = `Règles locales actives · entraînement en cours (${bilanEssais}).`;
    } else {
      detailModele.textContent = `Règles locales actives · ${bilanEssais} ; les résultats ajustent l'ordre des moteurs. Le modèle appris n'est pas encore validé.`;
    }
  }
  const serie = agentFileRecherches;
  const serieActive = agentSerieEnCours();
  const etatBase = attente ? "Ton accord est requis" : actif ? `En cours · étape ${r.etape || 1}` : r.resultat ? "Mission terminée" : "Prêt";
  $("#agent-etat").textContent = serieActive ? (attente ? `Sujet ${serie.index + 1}/${serie.sujets.length} · accord requis` : actif ? `Sujet ${serie.index + 1}/${serie.sujets.length} · étape ${r.etape || 1}` : `Sujet ${serie.index + 1}/${serie.sujets.length} · suivant…`) : serie?.etat === "terminee" ? "Série terminée" : serie?.etat === "arretee" ? "Série arrêtée" : etatBase;
  $("#agent-message").textContent = !r.bibliotheque ? "Le navigateur n'est pas prêt. Relance build_exe.bat pour intégrer Playwright." : serieActive ? (attente ? r.attente : `Sujet ${serie.index + 1}/${serie.sujets.length} : ${serie.sujets[serie.index] || "préparation"}`) : attente ? r.attente : actif ? (r.message || "HAPPY parcourt la page…") : r.resultat ? "HAPPY a terminé. Le rapport est affiché à droite." : "Donne une mission à HAPPY pour commencer.";
  $("#agent-demarrer").disabled = actif || serieActive;
  $("#agent-serie").disabled = actif || serieActive;
  $("#agent-stop").hidden = !actif && !serieActive;
  $("#agent-validation").hidden = !attente;
  $("#agent-demande").textContent = attente ? `HAPPY demande l'autorisation pour : ${r.attente}` : "";
  $("#agent-etape").textContent = actif ? `${r.etape || 0} / 40` : "";

  const journal = $("#agent-journal");
  const suivreFin = journal.scrollHeight - journal.scrollTop - journal.clientHeight < 28;
  journal.replaceChildren();
  if (Array.isArray(r.journal) && r.journal.length) {
    for (const ligne of r.journal) {
      const li = document.createElement("li"); li.textContent = ligne; journal.appendChild(li);
    }
  } else {
    const li = document.createElement("li"); li.className = "agent-vide";
    li.textContent = actif ? (r.message || "Ouverture du navigateur…") : "Aucune étape de navigation à afficher.";
    journal.appendChild(li);
  }
  if (suivreFin) journal.scrollTop = journal.scrollHeight;

  afficherRapportAgent(serie ? rapportFileAgent(serie) : String(r.resultat || ""));
  if (serieActive && !serie.demarrage && serie.missionLancee && !actif && !attente && r.mission === serie.missionCourante) void avancerFileAgent(r);
}
async function chargerAgent() {
  if (agentLecture) return;
  agentLecture = true;
  try { majAgent(await api("navigateur")); }
  finally { agentLecture = false; }
}
async function lancerAgentMission(objectif) {
  if (agentSerieEnCours()) { toast("Arrête d’abord la série de recherches en cours.", "alerte"); return false; }
  objectif = String(objectif || "").trim();
  if (!objectif) { toast("Décris d'abord la mission de l'agent.", "alerte"); return false; }
  agentFileRecherches = null;
  $("#agent-mission").value = objectif;
  const r = await api("navigateur", { action: "naviguer", mission: objectif });
  if (!r) { toast("Impossible de joindre l'agent navigateur.", "alerte"); return false; }
  if (r.message) toast(r.message, r.ok ? "info" : "alerte");
  majAgent(r);
  return !!r.ok;
}
async function demarrerSujetFileAgent(q) {
  if (!q || q.etat !== "en_cours") return;
  if (q.index >= q.sujets.length) {
    q.etat = "terminee";
    afficherRapportAgent(rapportFileAgent(q));
    $("#agent-etat").textContent = "Série terminée";
    $("#agent-message").textContent = `HAPPY a traité ${q.resultats.length} sujet(s). Le rapport complet est à droite.`;
    $("#agent-demarrer").disabled = false; $("#agent-serie").disabled = false; $("#agent-stop").hidden = true;
    toast("Série de recherches terminée.", "info");
    return;
  }
  q.demarrage = true;
  const sujet = q.sujets[q.index], mission = missionSujetAgent(sujet);
  q.missionCourante = mission;
  $("#agent-mission").value = q.texteOriginal;
  $("#agent-etat").textContent = `Lancement · sujet ${q.index + 1}/${q.sujets.length}`;
  $("#agent-message").textContent = sujet;
  const r = await api("navigateur", { action: "naviguer", mission });
  q.demarrage = false;
  if (q.etat !== "en_cours") return;
  if (r && r.ok && r.actif) {
    q.missionLancee = true;
    majAgent(r);
    return;
  }
  const raison = !r ? "Connexion interrompue ; sujet non lancé." : !r.bibliotheque ? "Playwright n’est pas disponible ; sujet non lancé. Relance build_exe.bat." : (r.message || "Le navigateur n’a pas lancé cette mission.");
  q.resultats.push({ sujet, rapport: `Non vérifié — ${raison}` });
  q.index++;
  q.missionLancee = false;
  if (!r || !r.bibliotheque || r.actif) {
    while (q.index < q.sujets.length) q.resultats.push({ sujet: q.sujets[q.index++], rapport: `Non lancé — ${raison}` });
    q.etat = "terminee";
    majAgent(r || { bibliotheque: false, actif: false, journal: [], resultat: "" });
    return;
  }
  afficherRapportAgent(rapportFileAgent(q));
  setTimeout(() => demarrerSujetFileAgent(q), 400);
}
async function avancerFileAgent(r) {
  const q = agentFileRecherches;
  if (!q || q.etat !== "en_cours" || q.transition) return;
  q.transition = true;
  const resultat = String(r.resultat || "Aucun rapport reçu pour ce sujet.");
  q.resultats.push({ sujet: q.sujets[q.index], rapport: resultat });
  q.index++;
  q.missionLancee = false;
  if (/mission arrêtée/i.test(resultat)) {
    q.etat = "arretee";
    q.transition = false;
    majAgent(r);
    return;
  }
  afficherRapportAgent(rapportFileAgent(q));
  setTimeout(() => { q.transition = false; demarrerSujetFileAgent(q); }, 500);
}
async function lancerSerieAgent(texte) {
  if (agentSerieEnCours()) { toast("Une série de recherches est déjà en cours.", "alerte"); return false; }
  const sujets = sujetsDepuisTexteAgent(texte);
  if (sujets.length < 2) { toast("Ajoute « Sujets : » puis au moins deux sujets séparés par des points-virgules ou des retours à la ligne.", "alerte"); return false; }
  if (sujets.length > 24) { toast("La série est limitée à 24 sujets pour rester lisible et contrôlable.", "alerte"); return false; }
  const initial = await api("navigateur");
  if (!initial) { toast("Impossible de joindre le navigateur HAPPY.", "alerte"); return false; }
  if (initial.actif) { toast("Le navigateur est déjà occupé. Attends la fin ou arrête sa mission avant de lancer la série.", "alerte"); return false; }
  if (!initial.bibliotheque) { toast("Le navigateur n’est pas prêt. Relance build_exe.bat pour intégrer Playwright.", "alerte"); return false; }
  const q = agentFileRecherches = { etat: "en_cours", texteOriginal: String(texte || ""), sujets, index: 0, resultats: [], demarrage: false, missionLancee: false, transition: false, missionCourante: "" };
  afficherRapportAgent(rapportFileAgent(q));
  await demarrerSujetFileAgent(q);
  return true;
}
async function lancerMission(objectif) {
  aller("agent");
  return lancerAgentMission(objectif);
}
$("#agent-demarrer").onclick = () => lancerAgentMission($("#agent-mission").value);
$("#agent-serie").onclick = () => lancerSerieAgent($("#agent-mission").value);
$("#agent-mission").onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); lancerAgentMission(e.currentTarget.value); } };
$("#agent-stop").onclick = async () => {
  if (agentSerieEnCours()) {
    agentFileRecherches.etat = "arretee";
    agentFileRecherches.missionLancee = false;
    afficherRapportAgent(rapportFileAgent(agentFileRecherches));
  }
  const r = await api("navigateur", { action: "regler", cle: "arreter" }); majAgent(r);
};
$("#agent-autoriser").onclick = async () => { const r = await api("navigateur", { action: "regler", cle: "accord" }); majAgent(r); };
$("#agent-refuser").onclick = async () => { const r = await api("navigateur", { action: "regler", cle: "refus" }); majAgent(r); };
$("#na-invisible").onclick = async () => majAgent(await api("navigateur", { action: "regler", cle: "invisible", valeur: !$("#na-invisible").dataset.v }));
$("#agent-copier").onclick = async () => {
  try { await navigator.clipboard.writeText($("#agent-resultat").innerText); toast("Rapport copié.", "info"); }
  catch { toast("La copie n'a pas fonctionné. Sélectionne le rapport puis fais Ctrl+C.", "alerte"); }
};
setInterval(() => { if ((S.page === "agent" || agentSerieEnCours()) && !document.hidden) chargerAgent(); }, 2200);
function majStats(s) {
  S.stats = s;
  majMinuteurs(s.minuteurs);
  majMissions(s.missions);
  majTachesFond(s.taches_fond);
  const jauge = (id, v) => { const el = $(id); el.style.setProperty("--p", v ?? 0); el.querySelector("b").textContent = v == null ? "—" : v; el.style.setProperty("--c", v > 88 ? "var(--red)" : v > 70 ? "var(--gold)" : "var(--accent)"); };
  jauge("#j-ram", s.ram); jauge("#j-cpu", s.cpu);
  const oui = (id, v, t1 = "Prêt", t0 = "Indispo.") => { const el = $(id); el.textContent = v ? t1 : t0; el.className = v ? "ok" : "ko"; };
  oui("#e-alertes", s.alertes, "Activées", "Désactivées"); oui("#e-voix", s.voix, "Prête", "Indispo."); oui("#e-micro", s.micro, "Prêt", "Indispo.");
  $("#e-safe").textContent = s.safe ? "Actif" : "Inactif"; $("#e-safe").className = s.safe ? "ko" : "";
  $("#e-mem").textContent = s.souvenirs == null ? "—" : `${s.souvenirs} souvenir${s.souvenirs > 1 ? "s" : ""}`;
  $("#e-act").textContent = s.activite || "—"; $("#e-disc").textContent = s.discretion || "—";
  $("#e-bat").textContent = s.batterie ? `${s.batterie.pct} %${s.batterie.secteur ? " ⚡" : ""}` : "Secteur";
  const pi = $("#p-ia"), ind = indicateur(PASSERELLE.etat, s.ia); pi.textContent = ind.texte; pi.style.color = ind.couleur;   // 7.1 : « IA active : Gemini » + pastille
  const ri = $("#rail-ia"); ri.textContent = s.ia ? "Moteur IA en ligne" : "Moteur IA hors ligne"; ri.classList.toggle("ok", !!s.ia);
  if (s.livraison) { $("#rail-version").textContent = "Version du " + new Date(s.livraison).toLocaleString(HappyLangue.locale(), { dateStyle: "short", timeStyle: "short" }); $("#rail-version").title = s.dossier || ""; }
  const ro = s.routage, rail = $("#rail-modele"); rail.textContent = "";
  // IA principale autre que Groq (Gemini…) : on affiche elle, pas le modèle de Groq.
  const actifIA = PASSERELLE.etat && PASSERELLE.etat.actif, autreIA = actifIA && actifIA !== "Groq" && actifIA !== "l'IA de ce PC" && !(ro && ro.moteur === "local");
  if (autreIA) {
    const lg = ((PASSERELLE.etat.fournisseurs) || []).find(l => l.nom === actifIA);
    const b = document.createElement("span"); b.className = "moteur-cloud"; b.textContent = "☁ " + actifIA + (lg && lg.modele ? " · " + String(lg.modele).split("/").pop() : ""); rail.appendChild(b);
  } else if (ro) { const b = document.createElement("span"); b.className = "moteur-" + ro.moteur; b.textContent = (ro.moteur === "local" ? "⌂ local · " : "☁ groq · ") + String(ro.modele || "").split("/").pop(); b.title = "Dernière réponse : " + ro.raison; rail.appendChild(b); }
  else rail.textContent = (s.modele || "").split("/").pop();
  $("#b-alertes").classList.toggle("coupe", !s.alertes); $("#b-alertes .lib").textContent = s.alertes ? "Alertes" : "Alertes coupées";
  $("#hs-cpu").textContent = s.cpu == null ? "—" : s.cpu + " %"; $("#hs-ram").textContent = s.ram == null ? "—" : s.ram + " %"; $("#hs-dsk").textContent = s.disque == null ? "—" : s.disque + " %";
  $("#hs-ram-happy").textContent = s.ram_happy_mb == null ? "—" : `${s.ram_happy_mb} Mo`;
  $("#hb-cpu").style.width = (s.cpu || 0) + "%"; $("#hb-ram").style.width = (s.ram || 0) + "%"; $("#hb-dsk").style.width = (s.disque || 0) + "%";
  majPuces(s.puces || {});
}
const PUCES = [["memoire_auto", "Mémoire", "--green"], ["vision_ecran_active", "Vision", "--accent"], ["conversation_continue", "Conversation", "--gold"],
               ["proactif_actif", "Proactif", "--amber"], ["_silence", "Silence", "--red"]];
function initPuces() {
  const zone = $("#puces");
  PUCES.forEach(([cle, lib]) => { const b = document.createElement("button"); b.className = "puce"; b.dataset.cle = cle; b.textContent = lib;
    b.onclick = () => { const v = !b.classList.contains("on"); b.classList.toggle("on", v); api("puce", { cle, valeur: v }); }; zone.appendChild(b); });
}
function majPuces(p) { PUCES.forEach(([cle, , c]) => { const b = $(`.puce[data-cle="${cle}"]`); b.style.setProperty("--c", `var(${c})`); b.classList.toggle("on", !!p[cle]); }); }

function majHorloge() {
  const d = new Date(), p = n => String(n).padStart(2, "0");
  $("#heure").textContent = `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
  $("#date").textContent = d.toLocaleDateString(HappyLangue.locale(), { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const s = Math.floor((Date.now() - S.debutSession) / 1000);
  $("#session").textContent = `${p(Math.floor(s / 3600))}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}`;
  $("#hh-heure").textContent = `${p(d.getHours())}:${p(d.getMinutes())}`;
  $("#hh-date").textContent = d.toLocaleDateString(HappyLangue.locale(), { weekday: "long", day: "numeric", month: "long" });
  const an = new Date(d.getFullYear(), 0, 0), jour = Math.floor((d - an) / 864e5);
  $("#hh-detail").textContent = `Jour ${jour} de l'année`;
}

// niveaux (barres VU)
const vuNoyau = $("#vu-noyau"), vuSaisie = $("#vu-saisie");
for (let i = 0; i < 28; i++) vuNoyau.appendChild(document.createElement("i"));
for (let i = 0; i < 14; i++) vuSaisie.appendChild(document.createElement("i"));
function majVU(niveau) {
  const e = etatEffectif();
  const actifs = e === "ecoute" || e === "parle";
  [vuNoyau, vuSaisie].forEach((zone, k) => [...zone.children].forEach((b, i) => {
    const base = actifs ? (niveau ?? (0.3 + 0.25 * Math.sin(performance.now() / 160 + i))) : 0.05;
    const h = Math.max(0.05, Math.min(1, base * (0.55 + 0.45 * Math.abs(Math.sin(performance.now() / 230 + i * 0.9 + k)))));
    b.style.height = (k === 0 ? 4 + h * 10 : 3 + h * 13) + "px";
  }));
}
setInterval(() => majVU(S.niveau), 70);

// ============================================================
// SONS DISCRETS (synthétisés, aucun fichier) ET TON DE LA SPHÈRE
// ============================================================
const Sons = {
  ctx: null, actif: true, volume: 0.35,
  charger() { try { this.actif = localStorage.getItem("jarvis_sons") !== "0"; const v = parseFloat(localStorage.getItem("jarvis_sons_vol")); if (!isNaN(v)) this.volume = Math.max(0, Math.min(1, v)); } catch (e) {} },
  sauver() { try { localStorage.setItem("jarvis_sons", this.actif ? "1" : "0"); localStorage.setItem("jarvis_sons_vol", String(this.volume)); } catch (e) {} },
  armer() { try { if (!this.ctx) { const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return; this.ctx = new AC(); } if (this.ctx.state === "suspended") this.ctx.resume(); } catch (e) {} },
  /** `t` : le timbre du mode de vie (modes.js). */
  note(freq, debut, duree, t) {
    const c = this.ctx, o = c.createOscillator(), g = c.createGain(); o.type = t.onde; o.frequency.value = freq * t.ton;
    const x = c.currentTime + debut * t.longueur, fin = x + t.montee + duree * t.longueur, pic = t.force * this.volume * 0.25;
    g.gain.setValueAtTime(0.0001, x); g.gain.exponentialRampToValueAtTime(Math.max(0.0002, pic), x + t.montee); g.gain.exponentialRampToValueAtTime(0.0001, fin);
    o.connect(g); g.connect(c.destination); o.start(x); o.stop(fin + 0.02);
  },
  /** `toujours` : un minuteur ou une urgence, joué dans tous les modes de vie. */
  jouer(nom, toujours = false) {
    const t = HappyModes.timbre(nom, toujours); if (!this.actif || this.volume <= 0 || !t) return;
    this.armer(); if (!this.ctx || this.ctx.state !== "running") return;
    const mel = { ecoute: [[660, 0, .11], [880, .09, .14]], fin: [[740, 0, .1], [554, .09, .16]], alerte: [[988, 0, .12], [988, .18, .12], [1318, .36, .2]],
                  erreur: [[262, 0, .14], [196, .14, .2]], test: [[660, 0, .11], [880, .09, .14]], entree: t.entree }[nom];
    if (mel) for (const [f, d, l] of mel) this.note(f, d, l, t);
  },
};
Sons.charger();
for (const ev of ["pointerdown", "keydown"]) addEventListener(ev, () => Sons.armer(), { once: false, passive: true });

const TONS = {
  erreur:   { c: "--red",   vit: 0.6,  pic: 0.0,  lib: "désolé" },
  joie:     { c: "--green", vit: 1.7,  pic: 0.22, lib: "enthousiaste" },
  question: { c: "--gold",  vit: 1.0,  pic: 0.1,  lib: "question" },
  alerte:   { c: "--amber", vit: 1.4,  pic: 0.18, lib: "attention" },
};
const tonCourant = { nom: null, jusque: 0 };
function analyserTon(texte) {
  const t = (texte || "").toLowerCase();
  if (/d[ée]sol[ée]|impossible|je n'ai pas (?:pu|r[ée]ussi|trouv)|[ée]chec|erreur|probl[èe]me|n'arrive pas|introuvable|refus/.test(t)) return "erreur";
  if (/attention|urgent|danger|alerte|n'oubli|rappel\s*:|batterie (?:faible|critique)|surchauf/.test(t)) return "alerte";
  if (/bravo|super\b|g[ée]nial|parfait|excellent|formidable|avec plaisir|f[ée]licitations|c'est fait|c'est not[ée]|bonne (?:nouvelle|journ[ée]e)|enchant[ée]/.test(t) || (t.match(/!/g) || []).length >= 2) return "joie";
  if (/\?\s*$/.test(t.trim())) return "question";
  return null;
}
function definirTon(nom, duree = 6000) { if (!nom || !TONS[nom]) return; tonCourant.nom = nom; tonCourant.jusque = performance.now() + duree; }
function tonActif() { return tonCourant.nom && performance.now() < tonCourant.jusque ? TONS[tonCourant.nom] : null; }

// ============================================================
// TOASTS
// ============================================================
// 6.0 : assistant de première installation / « Quoi de neuf » (web/bienvenue.js)
function bienvenue(etat) { try { lancerBienvenue(etat, { api, P, appliquerTheme, aller, toast }); } catch (e) { console.error(e); } }
function toast(texte, genre = "info", urgent = false) {
  const c = { info: "--accent", alerte: "--gold", erreur: "--red", minuteur: "--amber" }[genre] || "--accent";
  const ic = { info: "◈", alerte: "▲", erreur: "✕", minuteur: "⏱" }[genre] || "◈";
  const el = document.createElement("div"); el.className = "toast"; el.style.setProperty("--c", `var(${c})`);
  el.innerHTML = "<b></b><span></span>"; el.querySelector("b").textContent = ic; el.querySelector("span").textContent = texte;
  $("#toasts").appendChild(el); setTimeout(() => el.remove(), 6500);
  noterNotification(texte, genre);
  if (genre === "alerte" || genre === "minuteur") { Sons.jouer("alerte", urgent || genre === "minuteur"); definirTon("alerte", 5000); } else if (genre === "erreur") { Sons.jouer("erreur"); definirTon("erreur", 4000); }
  while ($("#toasts").children.length > 4) $("#toasts").firstChild.remove();
}

// ============================================================
// NAVIGATION, MODE VOCAL, PANNEAUX HOLO
// ============================================================
const PASSERELLE = { etat: null };          // 7.1 : état de la passerelle IA (rafraîchi toutes les 15 s)
async function rafraichirPasserelle() { const r = await api("passerelle"); if (r && r.dispo !== false) PASSERELLE.etat = r; }
setInterval(rafraichirPasserelle, 15000); rafraichirPasserelle();

let consoleLogEnCours = false;
async function actualiserConsoleLogs() {
  const zone = $("#console-log-output");
  if (!zone || consoleLogEnCours) return;
  consoleLogEnCours = true;
  const suivait = zone.scrollHeight - zone.scrollTop - zone.clientHeight < 60;
  try {
    const r = await api("diagnostic", { action: "journal_lire" });
    if (!r || !r.ok) {
      $("#console-log-statut").textContent = r?.message || "Journal indisponible.";
      return;
    }
    zone.textContent = r.texte || "Aucune ligne dans le journal pour l'instant.";
    $("#console-log-statut").textContent = `${r.lignes || 0} ligne(s) · actualisé à ${new Date().toLocaleTimeString(HappyLangue.locale())}`;
    if (suivait) zone.scrollTop = zone.scrollHeight;
  } finally { consoleLogEnCours = false; }
}
$("#console-log-actualiser").onclick = actualiserConsoleLogs;
setInterval(() => { if (S.page === "console") actualiserConsoleLogs(); }, 2500);

// Une entrée du menu peut réunir plusieurs vues : la première est celle du menu, chacune garde sa page et son code.
const VUES_PAGE = [
  [["equipe", "Équipe"], ["agent", "Navigateur Edge"]],
  [["mesia", "Mes IA"], ["maison", "IA maison"]],
  [["docteur", "Docteur PC"], ["diagnostic", "Diagnostic"], ["console", "Console"]],
];
function sousNav(vues, page) {
  const z = $("#sous-nav"); z.hidden = !vues; if (!vues) { z.textContent = ""; return; }
  if (z.dataset.vues !== vues[0][0] || !z.firstChild) {
    z.dataset.vues = vues[0][0];
    z.replaceChildren(...vues.map(([p, nom]) => { const b = document.createElement("button"); b.type = "button"; b.dataset.vue = p; b.textContent = nom; b.onclick = () => aller(p); return b; }));
    pastilleMaj();
  }
  z.querySelectorAll("button").forEach(b => b.dataset.vue === page ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
}
/** Mise à jour disponible : la pastille du menu, et le même rappel sur la vue Diagnostic. */
function pastilleMaj() {
  const dispo = !!MAJ.etat && MAJ.etat.etat === "disponible";
  $("#nav-maj").classList.toggle("cache", !dispo);
  $('#sous-nav [data-vue="diagnostic"]')?.classList.toggle("maj", dispo);
}

function aller(page) {
  if (page === "suivi") page = "agent";
  if (page === "vocal") { document.body.classList.add("vocal"); } else { document.body.classList.remove("vocal"); }
  S.page = page; document.body.dataset.page = page;
  $$(".page").forEach(p => p.classList.toggle("actif", p.id === "p-" + page));
  const vues = VUES_PAGE.find(g => g.some(([p]) => p === page));
  $$(".nav button").forEach(b => b.classList.toggle("actif", b.dataset.page === (vues ? vues[0][0] : page)));
  sousNav(vues, page);
  if (page === "memoire") chargerSouvenirs();
  if (page === "agent") chargerAgent();
  if (page === "agenda") chargerAgenda();
  if (page === "diagnostic") chargerDiagnostic();
  if (page === "mesia") { chargerMesIA({ api }); chargerModeles(); }
  if (page === "maison") api("modele").then(majModele);
  if (page === "equipe") chargerEquipe({ api, visible: () => S.page === "equipe" && !document.hidden });
  if (page === "domotique") chargerMaison3D({ api, visible: () => S.page === "domotique" && !document.hidden, reglages: (o, c) => { aller("reglages"); ongletReglages(o, c); }, envoyer: async t => { if (S.traitement) return false; await envoyer(t); return true; } });
  if (page === "docteur") chargerDocteur();
  if (page === "signalements") chargerRetours();
  if (page === "mcp") { api("mcp").then(r => majMcp(r)); api("serveur_mcp").then(r => majServeurMcp(r)); api("github").then(r => majGithub(r)); }
  if (page === "revision") chargerRevision();
  if (page === "applis") chargerApplis();
  pageHologramme(page === "hologramme");
  if (page === "reglages") ouvrirVolet();
  if (page === "vocal") { rafraichirPanneaux(); setTimeout(() => sphereVocale && sphereVocale.redim(), 30); }
  ouvrirPage(page);
  if (page === "chat") setTimeout(() => { sphereMini && sphereMini.redim(); const f = $("#ch-fil"); if (f) f.scrollTop = f.scrollHeight; }, 30);
  if (page === "console") actualiserConsoleLogs();
}
async function entrerVocal() {
  if (S.page === "vocal") return;
  const r = await api("vocal", { actif: true });
  if (!r || !r.actif) return;
  S.pageAvantVocal = S.page; $("#st-q").textContent = ""; $("#st-r").textContent = ""; $("#st-histo").textContent = ""; aller("vocal");
  $$(".holo").forEach((h, i) => { h.style.opacity = 0; setTimeout(() => h.style.opacity = "", 250 + i * 120); });
}
async function quitterVocal() {
  if (S.page !== "vocal") return;
  // on quitte l'écran tout de suite : si le serveur met du temps à couper la voix et l'écoute, l'interface ne reste pas bloquée
  const retour = S.pageAvantVocal && S.pageAvantVocal !== "vocal" ? S.pageAvantVocal : "console";
  aller(retour);
  api("vocal", { actif: false });
}
function sousTitre(k, t) { $(k === "q" ? "#st-q" : "#st-r").textContent = t; }
// 9.6 Mode Présence : les deux échanges précédents restent visibles, en retrait, au-dessus du sous-titre.
function archiverEchange() {
  const q = $("#st-q").textContent.trim(), r = $("#st-r").textContent.trim(), h = $("#st-histo");
  if (!h || (!q && !r)) return;
  const e = document.createElement("div"); e.className = "st-echange";
  if (q) { const b = document.createElement("b"); b.textContent = q; e.appendChild(b); }
  if (r) { const s = document.createElement("span"); s.textContent = r.length > 160 ? r.slice(0, 157) + "…" : r; e.appendChild(s); }
  h.appendChild(e); while (h.children.length > 2) h.firstChild.remove();
}

const SUJETS = {
  meteo: /m[ée]t[ée]o|temp[ée]rature|pluie|pleuvoir|soleil|d[ée]gr[ée]s?|vent\b|nuage|ciel|orage|neige|il fait (?:chaud|froid)|temps (?:qu|fait|sera)/i,
  taches: /t[âa]ches?|to-?do|[àa] faire|rappel|agenda|rendez-vous|liste/i,
  agenda: /agenda|rendez-vous|rappel|planning|r[ée]union|[ée]v[ée]nement|demain|semaine|programme/i,
  media: /musique|spotify|chanson|morceau|youtube|lecture|pause|suivant|pr[ée]c[ée]dent|volume/i,
  systeme: /processeur|cpu|m[ée]moire vive|\bram\b|disque|batterie|syst[èe]me|performance|ordinateur|pc\b|charge/i,
  horloge: /\bheures?\b|\bdate\b|quel jour|horloge|minuteur|alarme|demain|aujourd'hui|midi|minuit|\bmatin\b|\bsoir\b/i,
};
const PANNEAUX = { meteo: "#h-meteo", taches: "#h-taches", systeme: "#h-systeme", horloge: "#h-horloge", agenda: "#h-agenda", media: "#h-media" };
const minuteurs = {};
function allumerPanneaux(texte) {
  for (const [nom, re] of Object.entries(SUJETS)) if (re.test(texte || "")) {
    const el = $(PANNEAUX[nom]); el.classList.add("allume"); clearTimeout(minuteurs[nom]); minuteurs[nom] = setTimeout(() => el.classList.remove("allume"), 14000);
    if (nom === "meteo") chargerMeteo(true); if (nom === "taches") chargerTaches(); if (nom === "agenda") chargerPanneauAgenda(); if (nom === "media") chargerMedia();
  }
}
let derniereMeteo = 0;
async function chargerMeteo(force) {
  if (!force && Date.now() - derniereMeteo < 600000) return; derniereMeteo = Date.now();
  const m = await api("meteo"); if (!m) return;
  $("#hm-ville").textContent = (m.ville || "").toUpperCase(); $("#hm-temp").textContent = m.temp || "—";
  $("#hm-cond").textContent = m.cond || "Pas de donnée"; $("#hm-detail").textContent = m.detail || "";
}
async function chargerTaches() {
  const t = await api("taches"); if (!t) return;
  $("#ht-entete").textContent = (t.restantes.length || t.faites) ? `${t.restantes.length} à faire · ${t.faites} terminée${t.faites > 1 ? "s" : ""}` : "Aucune tâche";
  $("#ht-liste").innerHTML = ""; t.restantes.slice(0, 4).forEach(x => { const d = document.createElement("div"); d.className = "t"; d.textContent = "▫  " + x; $("#ht-liste").appendChild(d); });
}
const notifications = [];
function noterNotification(texte, genre) {
  notifications.unshift({ texte: String(texte).slice(0, 90), genre, quand: new Date() }); notifications.length = Math.min(notifications.length, 5);
  majNotifications(); const el = $("#h-notifs"); if (!el) return;
  el.classList.add("allume"); clearTimeout(minuteurs.notifs); minuteurs.notifs = setTimeout(() => el.classList.remove("allume"), 14000);
}
function majNotifications() {
  const z = $("#hn-liste"); z.textContent = "";
  $("#hn-entete").textContent = notifications.length ? `${notifications.length} récente${notifications.length > 1 ? "s" : ""}` : "Aucune notification";
  for (const n of notifications.slice(0, 4)) { const d = document.createElement("div"); d.className = "lig"; const b = document.createElement("b"); b.textContent = n.quand.toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" }); d.append(b, n.texte); z.appendChild(d); }
}
async function chargerPanneauAgenda() {
  const d = await api("agenda"); if (!d || !d.dispo) return;
  const a = d.agenda.filter(e => !e.passe).slice(0, 3), z = $("#hag-liste"); z.textContent = "";
  $("#hag-entete").textContent = a.length ? `${a.length} à venir` : "Rien de prévu";
  for (const e of a) { const l = document.createElement("div"); l.className = "lig"; const b = document.createElement("b"); b.textContent = e.quand_fr; l.append(b, e.titre); z.appendChild(l); }
}
async function chargerMedia() {
  const m = await api("media"); if (!m) return;
  $("#hmd-source").textContent = m.titre ? m.source.toUpperCase() : "Aucune lecture"; $("#hmd-titre").textContent = m.titre || "";
  const el = $("#h-media"); if (m.titre) { el.classList.add("allume"); clearTimeout(minuteurs.media); minuteurs.media = setTimeout(() => el.classList.remove("allume"), 14000); }
}
function rafraichirPanneaux() { chargerMeteo(false); chargerTaches(); chargerPanneauAgenda(); chargerMedia(); }

// ============================================================
// MÉMOIRE
// ============================================================
const CATS = { preference: ["PRÉFÉRENCE", "--gold"], habitude: ["HABITUDE", "--green"], projet: ["PROJET", "--accent"], personne: ["PERSONNE", "--amber"], objectif: ["OBJECTIF", "--soft"], fait: ["FAIT", "--muted"] };
let souvenirs = [];
let propositionsSouvenirs = [];
async function chargerSouvenirs() {
  [souvenirs, propositionsSouvenirs] = await Promise.all([api("souvenirs"), api("souvenirs/proposees")]);
  souvenirs = souvenirs || []; propositionsSouvenirs = propositionsSouvenirs || [];
  afficherPropositionsSouvenirs(); afficherSouvenirs(); chargerStatsContexteMemoire(); chargerConsignes(); chargerBilan(); chargerVigie();
}
async function chargerStatsContexteMemoire() {
  const s = await api("souvenirs/statistiques-contexte");
  const el = $("#m-contexte-stats"); if (!el || !s || !s.budget_caracteres) return;
  el.textContent = `Contexte mémoire : ${s.dernier_caracteres} caractères · ≈ ${s.dernier_jetons_estimes} jetons au dernier échange · budget ${s.budget_caracteres} caractères · ${s.appels} appels mesurés (depuis le démarrage).`;
}
function afficherPropositionsSouvenirs() {
  const zone = $("#liste-propositions"), titre = $("#m-propositions-titre");
  if (!zone || !titre) return;
  zone.innerHTML = ""; const presentes = propositionsSouvenirs.length > 0;
  zone.hidden = titre.hidden = !presentes;
  for (const p of propositionsSouvenirs) {
    const el = document.createElement("div"); el.className = "souv-proposition";
    const categorie = document.createElement("span"); categorie.className = "cat";
    categorie.textContent = (CATS[p.categorie] || ["FAIT"])[0];
    const tx = document.createElement("div"); tx.className = "tx";
    const texte = document.createElement("span"); texte.textContent = p.texte || "";
    const meta = document.createElement("small"); meta.textContent = "Extrait automatiquement · à confirmer";
    tx.append(texte, meta);
    const accepter = document.createElement("button"); accepter.className = "btn primaire"; accepter.textContent = "Garder";
    accepter.onclick = () => traiterPropositionSouvenir(p.id, "confirmer");
    const refuser = document.createElement("button"); refuser.className = "btn"; refuser.textContent = "Refuser";
    refuser.onclick = () => traiterPropositionSouvenir(p.id, "refuser");
    el.append(categorie, tx, accepter, refuser); zone.appendChild(el);
  }
}
async function traiterPropositionSouvenir(id, action) {
  const r = await api(`souvenir/proposition/${action}`, { id });
  memoMsg(r ? r.message : "Erreur.");
  if (r && r.ok) chargerSouvenirs();
}
let filtreCat = "";
function dessinerFiltres() {
  const z = $("#m-filtres"); if (!z) return;
  const n = {}; souvenirs.forEach(s => { n[s.categorie] = (n[s.categorie] || 0) + 1; });
  const epingles = souvenirs.filter(s => s.epingle).length;
  const boutons = [["", `TOUT · ${souvenirs.length}`]].concat(epingles ? [["*", `★ ÉPINGLÉS · ${epingles}`]] : [],
    Object.keys(CATS).filter(k => n[k]).map(k => [k, `${CATS[k][0]} · ${n[k]}`]));
  z.innerHTML = ""; boutons.forEach(([k, lib]) => { const b = document.createElement("button"); b.textContent = lib; b.classList.toggle("actif", k === filtreCat);
    b.onclick = () => { filtreCat = filtreCat === k ? "" : k; afficherSouvenirs(); }; z.appendChild(b); });
}
function jourLisible(iso) { const d = new Date(iso); if (isNaN(d)) return ""; const j = Math.floor((Date.now() - d) / 864e5); return j <= 0 ? "aujourd'hui" : j === 1 ? "hier" : j < 60 ? `il y a ${j} j` : d.toLocaleDateString(HappyLangue.locale()); }
function afficherSouvenirs() {
  const q = $("#m-recherche").value.trim().toLowerCase(), zone = $("#liste-souv");
  dessinerFiltres();
  const liste = souvenirs.filter(s => (!q || s.texte.toLowerCase().includes(q) || (CATS[s.categorie] || [""])[0].toLowerCase().includes(q))
    && (!filtreCat || (filtreCat === "*" ? s.epingle : s.categorie === filtreCat)))
    .sort((a, b) => (b.epingle ? 1 : 0) - (a.epingle ? 1 : 0));
  $("#m-compteur").textContent = `${souvenirs.length} / 150`; zone.innerHTML = "";
  if (!liste.length) { zone.innerHTML = `<div class="vide"></div>`; zone.firstChild.innerHTML = q ? "Aucun souvenir ne correspond." : "Je ne sais encore rien sur toi.<br>Dis « souviens-toi que… » ou ajoute un souvenir ci-dessous."; return; }
  for (const s of liste) {
    const [lib, c] = CATS[s.categorie] || [String(s.categorie || "FAIT").toUpperCase(), "--muted"];
    const el = document.createElement("div"); el.className = "souv";
    el.innerHTML = `<span class="cat"></span><div class="tx"><span></span><small></small></div><button class="edit epingler${s.epingle ? " on" : ""}" title="${s.epingle ? "Désépingler" : "Épingler : HAPPY s'en servira toujours"}">★</button><button class="edit" title="Corriger">✎</button><button class="oubli" title="Oublier">✕</button>`;
    if (s.epingle) el.classList.add("epingle");
    const cat = el.querySelector(".cat"); cat.textContent = lib; cat.style.color = `var(${c})`; cat.style.borderColor = `color-mix(in srgb, var(${c}) 45%, transparent)`;
    el.querySelector(".tx span").textContent = s.texte;
    el.querySelector("small").textContent = `${jourLisible(s.date)} · ${s.source === "auto" ? "extrait automatiquement des échanges utilisateur" : s.source === "utilisateur" ? "source utilisateur" : "origine non précisée"}`;
    if (s.vu) { const v = document.createElement("span"); v.className = "vu"; v.textContent = ` · utilisé ${ilYa(s.vu, Date.now() / 1000)}`; el.querySelector("small").appendChild(v); }
    el.querySelector(".epingler").onclick = async () => { const r = await api("souvenir/epingler", { id: s.id, epingle: !s.epingle }); memoMsg(r ? r.message : "Erreur."); chargerSouvenirs(); };
    el.querySelector(".oubli").onclick = async () => { await api("souvenir/supprimer", { id: s.id }); memoMsg("Souvenir oublié."); chargerSouvenirs(); };
    el.querySelector(".edit:not(.epingler)").onclick = () => editerSouvenir(el, s);
    zone.appendChild(el);
  }
}
function editerSouvenir(el, s) {
  const tx = el.querySelector(".tx"), zone = document.createElement("div"); zone.className = "edition";
  const champ = document.createElement("input"); champ.className = "champ"; champ.value = s.texte; champ.maxLength = 300;
  const rangee = document.createElement("div"); rangee.className = "rangee";
  const sel = document.createElement("select"); sel.className = "champ";
  for (const [k, v] of Object.entries(CATS)) { const o = document.createElement("option"); o.value = k; o.textContent = v[0]; if (k === s.categorie) o.selected = true; sel.appendChild(o); }
  const ok = document.createElement("button"); ok.className = "btn primaire"; ok.textContent = "Enregistrer";
  const non = document.createElement("button"); non.className = "btn"; non.textContent = "Annuler";
  rangee.append(sel, ok, non); zone.append(champ, rangee); tx.replaceWith(zone); champ.focus();
  const valider = async () => { const r = await api("souvenir/modifier", { id: s.id, texte: champ.value, categorie: sel.value }); memoMsg(r ? r.message : "Erreur."); if (r && r.ok) chargerSouvenirs(); };
  ok.onclick = valider; non.onclick = afficherSouvenirs;
  champ.onkeydown = e => { if (e.key === "Enter") valider(); if (e.key === "Escape") afficherSouvenirs(); };
}
// ---------- 6.0 : mémoire des conversations ----------
const AR = { etat: null, minuteur: null };
function surligner(texte, q) {
  let h = echapper(texte);
  for (const m of (q || "").split(/\s+/).filter(x => x.length >= 3).slice(0, 6))
    h = h.replace(new RegExp("(" + m.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "gi"), "<mark>$1</mark>");
  return h;
}
function afficherEchanges(lignes, q, titre) {
  const z = $("#ar-liste");
  z.innerHTML = `<button class="btn" id="ar-retour">← Toutes les journées</button>` + (titre || "") + (lignes.length ? "" : `<p class="m-intro">Rien de tel dans les conversations archivées.</p>`);
  for (const l of lignes) {
    const el = document.createElement("div"); el.className = "ar-ech";
    el.innerHTML = `<small>${echapper(l.titre)} · ${new Date(l.t * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" })} · ${echapper(l.source)}</small>
      <div class="q">${surligner(l.question.slice(0, 500), q)}</div><div class="r">${surligner(l.reponse.slice(0, 700), q)}</div>`;
    z.appendChild(el);
  }
  $("#ar-retour").onclick = () => { $("#ar-recherche").value = ""; chargerArchives(); };
}
async function chargerArchives() {
  const r = await api("archives"); if (!r || !r.dispo) return; AR.etat = r;
  $("#ar-info").textContent = `${r.total} échange${r.total > 1 ? "s" : ""} archivé${r.total > 1 ? "s" : ""} sur ce PC`;
  ouiNon($("#ar-actif"), r.actif); $("#ar-jours").value = String(r.jours_conserves);
  if ($("#ar-recherche").value.trim()) return;
  const z = $("#ar-liste"); z.innerHTML = r.jours.length ? "" : `<p class="m-intro">Aucune conversation archivée pour l'instant. Chaque échange avec HAPPY (PC, voix, téléphone) sera retrouvable ici et à la voix : « de quoi on a parlé hier ? ».</p>`;
  for (const j of r.jours) {
    const el = document.createElement("div"); el.className = "ar-jour";
    el.innerHTML = `<span>${j.n} échange${j.n > 1 ? "s" : ""}</span><b></b><p></p>`;
    el.querySelector("b").textContent = j.titre; el.querySelector("p").textContent = j.resume || (j.jour === new Date().toISOString().slice(0, 10) ? "Aujourd'hui (résumé demain)." : "Résumé en préparation…");
    el.onclick = async () => { const x = await api("archives", { action: "regler", cle: "jour", valeur: j.jour });
      if (x) afficherEchanges(x.resultats, "", x.resume ? `<div class="ar-jour"><b>${echapper(j.titre)}</b><p>${echapper(x.resume)}</p></div>` : ""); };
    z.appendChild(el);
  }
}
function initArchives() {
  $$(".m-onglets button").forEach(b => b.onclick = () => {
    $$(".m-onglets button").forEach(x => x.classList.toggle("actif", x === b));
    $$(".m-vue").forEach(v => v.hidden = v.dataset.mo !== b.dataset.mo);
    if (b.dataset.mo === "conversations") chargerArchives();
  });
  $("#ar-recherche").oninput = () => { clearTimeout(AR.minuteur); AR.minuteur = setTimeout(async () => {
    const q = $("#ar-recherche").value.trim(); if (!q) { chargerArchives(); return; }
    const r = await api("archives", { action: "regler", cle: "chercher", valeur: q }); if (r) afficherEchanges(r.resultats, q); }, 300); };
  $("#ar-actif").onclick = async () => { if (AR.etat.actif && !confirm("Ne plus archiver les conversations ? (celles déjà archivées restent, tu peux les effacer)")) return;
    await api("archives", { action: "regler", cle: "actif", valeur: !AR.etat.actif }); chargerArchives(); };
  $("#ar-jours").onchange = async e => { await api("archives", { action: "regler", cle: "jours", valeur: +e.target.value }); chargerArchives(); };
  $("#ar-effacer").onclick = async () => { if (!confirm("Effacer DÉFINITIVEMENT toutes les conversations archivées ?")) return;
    const r = await api("archives", { action: "regler", cle: "effacer" }); toast(r ? r.message : "Erreur.", "info"); chargerArchives(); };
}
// ---------- 6.0 : consignes permanentes + heures calmes ----------
const CS = { etat: null };
async function chargerConsignes() {
  const r = await api("consignes"); if (!r || !r.dispo) return; CS.etat = r;
  $("#cs-compteur").textContent = `${r.consignes.length} / ${r.max}`;  // (affiché en ltr : voir style.css)
  const z = $("#cs-liste"); z.innerHTML = "";
  if (!r.consignes.length) z.innerHTML = `<p class="m-intro">Aucune consigne. Choisis un exemple ou écris la tienne.</p>`;
  r.consignes.forEach((c, i) => {
    const el = document.createElement("div"); el.className = "cs-item" + (c.actif === false ? " pause" : "");
    el.innerHTML = `<span class="n">${i + 1}</span><span class="t"></span><button title="${c.actif === false ? "Réactiver" : "Mettre en pause"}">${c.actif === false ? "▶" : "❚❚"}</button><button class="suppr" title="Supprimer">✕</button>`;
    el.querySelector(".t").textContent = c.texte;
    const [pause, suppr] = el.querySelectorAll("button");
    pause.onclick = () => reglerConsigne("modifier", { id: c.id, actif: c.actif === false });
    suppr.onclick = () => reglerConsigne("supprimer", c.id);
    z.appendChild(el);
  });
  const ex = $("#cs-exemples"); ex.innerHTML = "";
  r.exemples.filter(e => !r.consignes.some(c => c.texte === e)).slice(0, 4).forEach(e => {
    const b = document.createElement("button"); b.textContent = "＋ " + e; b.onclick = () => reglerConsigne("ajouter", e); ex.appendChild(b); });
  ouiNon($("#cs-calme"), r.calme_actif);
  if (document.activeElement !== $("#cs-debut")) $("#cs-debut").value = r.calme_debut;
  if (document.activeElement !== $("#cs-fin")) $("#cs-fin").value = r.calme_fin;
}
async function reglerConsigne(cle, valeur) {
  const r = await api("consignes", { action: "regler", cle, valeur });
  $("#cs-msg").textContent = r && r.message ? r.message : ""; setTimeout(() => $("#cs-msg").textContent = "", 5000);
  await chargerConsignes(); return r;
}
// ---------- 6.0 : bilan de la semaine ----------
const BS = { etat: null };
function dureeCourte(m) { m = Math.round(m || 0); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? " " + String(m % 60).padStart(2, "0") : ""}`; }
function ecartPct(a, b) { if (!b || b < 30) return ""; const e = Math.round(100 * (a - b) / b); return e ? `<em class="${e > 0 ? "plus" : "moins"}">${e > 0 ? "+" : ""}${e} %</em>` : ""; }
function afficherBilan(b) {
  const z = $("#bs-corps");
  if (!b) { z.innerHTML = `<p class="m-intro">Pas encore de bilan : il arrive tout seul le dimanche soir, ou clique « Faire le point maintenant ».</p>`; $("#bs-periode").textContent = ""; return; }
  const d = x => new Date(x + "T12:00").toLocaleDateString(HappyLangue.locale(), { day: "numeric", month: "short" });
  $("#bs-periode").textContent = `${d(b.du)} → ${d(b.au)}`;
  const a = b.activite, c = b.concentration, t = b.taches, max = Math.max(1, ...a.categories.map(x => x.minutes));
  z.innerHTML = `<div class="bs-chiffres">
      <div class="bs-chiffre"><b>${dureeCourte(a.total)}</b><span>sur le PC${ecartPct(a.total, a.total_avant)}</span></div>
      <div class="bs-chiffre"><b>${dureeCourte(c.minutes)}</b><span>de concentration${ecartPct(c.minutes, c.minutes_avant)}</span></div>
      <div class="bs-chiffre"><b>${t.nb_faites}</b><span>tâche${t.nb_faites > 1 ? "s" : ""} faite${t.nb_faites > 1 ? "s" : ""} · ${t.nb_restantes} en attente</span></div></div>
    ${a.categories.length ? `<div class="bs-titre">Où passe ton temps</div><div class="bs-barres">${a.categories.map(x =>
      `<div class="bs-barre"><span>${echapper(x.nom)}</span><i><b style="width:${Math.round(100 * x.minutes / max)}%"></b></i><span>${dureeCourte(x.minutes)}</span></div>`).join("")}</div>` : ""}
    ${b.points.length ? `<div class="bs-titre">À retenir</div><ul class="bs-points">${b.points.map(p => `<li>${echapper(p)}</li>`).join("")}</ul>` : ""}
    ${b.a_venir.length ? `<div class="bs-titre">La semaine qui vient</div><ul class="bs-points">${b.a_venir.map(p => `<li>${echapper(p)}</li>`).join("")}</ul>` : ""}
    ${b.souvenirs.length ? `<div class="bs-titre">Appris sur toi cette semaine</div><ul class="bs-points">${b.souvenirs.map(p => `<li>${echapper(p)}</li>`).join("")}</ul>` : ""}`;
}
async function chargerBilan() {
  const r = await api("bilan"); if (!r || !r.dispo) return; BS.etat = r;
  const sel = $("#bs-historique"), v = sel.value; sel.innerHTML = "";
  r.historique.forEach((b, i) => { const o = document.createElement("option"); o.value = i; o.textContent = b.semaine.replace("-S", " · semaine "); sel.appendChild(o); });
  sel.hidden = r.historique.length < 2; if (v && sel.options[v]) sel.value = v;
  afficherBilan(r.historique[+sel.value || 0]);
  ouiNon($("#bs-actif"), r.actif); $("#bs-jour").value = String(r.jour);
  if (document.activeElement !== $("#bs-heure")) $("#bs-heure").value = r.heure;
}
// ---------- 6.0 : vigie (« surveille pour moi ») ----------
async function chargerVigie() {
  const r = await api("vigie"); if (!r || !r.dispo) return;
  const z = $("#vg-liste"); z.innerHTML = r.regles.length ? "" : `<p class="m-intro">Rien de surveillé pour l'instant.</p>`;
  r.regles.forEach(x => {
    const el = document.createElement("div"); el.className = "cs-item";
    el.innerHTML = `<span class="n">${x.chiffree ? "#" : "IA"}</span><span class="t"></span><button class="suppr" title="Retirer">✕</button>`;
    el.querySelector(".t").textContent = x.texte + (x.dernier_declenchement ? ` — dernière alerte ${ilYa(x.dernier_declenchement, Date.now() / 1000)}` : "");
    el.querySelector(".n").title = x.chiffree ? "Vérifiée sans IA (mesure directe)" : "Jugée par l'IA (mails, agenda, activité)";
    el.querySelector("button").onclick = async () => { await api("vigie", { action: "regler", cle: "supprimer", valeur: x.id }); chargerVigie(); };
    z.appendChild(el);
  });
  const ex = $("#vg-exemples"); ex.innerHTML = "";
  r.exemples.filter(e => !r.regles.some(x => x.texte === e)).slice(0, 3).forEach(e => { const b = document.createElement("button"); b.textContent = "＋ " + e;
    b.onclick = async () => { const x = await api("vigie", { action: "regler", cle: "ajouter", valeur: e }); $("#cs-msg").textContent = x ? x.message : ""; chargerVigie(); }; ex.appendChild(b); });
  $("#vg-minutes").value = String(r.minutes);
  $("#vg-dernier").textContent = r.dernier ? `Dernière vérification ${ilYa(r.dernier, Date.now() / 1000)} : ${r.resultat}.` : "";
}
function initToi() {
  $("#vg-ok").onclick = async () => { const v = $("#vg-ajout").value.trim(); if (!v) return; const x = await api("vigie", { action: "regler", cle: "ajouter", valeur: v });
    $("#cs-msg").textContent = x ? x.message : ""; if (x && x.ok) $("#vg-ajout").value = ""; chargerVigie(); };
  $("#vg-ajout").onkeydown = e => { if (e.key === "Enter") $("#vg-ok").click(); };
  $("#vg-verifier").onclick = async () => { $("#vg-verifier").disabled = true; const x = await api("vigie", { action: "regler", cle: "verifier" }); $("#vg-verifier").disabled = false;
    $("#cs-msg").textContent = x ? "Vérification : " + x.message : ""; chargerVigie(); };
  $("#vg-minutes").onchange = e => api("vigie", { action: "regler", cle: "minutes", valeur: +e.target.value });
  $("#cs-ok").onclick = async () => { const v = $("#cs-ajout").value.trim(); if (!v) return; const r = await reglerConsigne("ajouter", v); if (r && r.ok) $("#cs-ajout").value = ""; };
  $("#cs-ajout").onkeydown = e => { if (e.key === "Enter") $("#cs-ok").click(); };
  $("#cs-calme").onclick = () => reglerConsigne("calme_actif", !CS.etat.calme_actif);
  $("#cs-debut").onchange = e => reglerConsigne("calme_debut", e.target.value);
  $("#cs-fin").onchange = e => reglerConsigne("calme_fin", e.target.value);
  $("#bs-maintenant").onclick = async () => { $("#bs-maintenant").disabled = true; const r = await api("bilan", { action: "regler", cle: "maintenant" }); $("#bs-maintenant").disabled = false; if (r && r.bilan) { $("#bs-historique").value = "0"; await chargerBilan(); } };
  $("#bs-historique").onchange = e => afficherBilan(BS.etat.historique[+e.target.value]);
  $("#bs-actif").onclick = async () => { await api("bilan", { action: "regler", cle: "actif", valeur: !BS.etat.actif }); chargerBilan(); };
  $("#bs-jour").onchange = async e => { await api("bilan", { action: "regler", cle: "jour", valeur: +e.target.value }); chargerBilan(); };
  $("#bs-heure").onchange = async e => { await api("bilan", { action: "regler", cle: "heure", valeur: e.target.value }); chargerBilan(); };
}
function memoMsg(t) { $("#m-msg").textContent = t; setTimeout(() => $("#m-msg").textContent = "", 5000); }
async function ajouterSouvenir() {
  const t = $("#m-ajout").value.trim(); if (!t) return;
  const r = await api("souvenir", { texte: t }); if (r) { memoMsg(r.resultat); if (/^C'est retenu|^Je le savais|^J'ai retenu/.test(r.resultat)) $("#m-ajout").value = ""; chargerSouvenirs(); }
}
let effacementArme = false;
async function effacerTout() {
  const b = $("#m-btn-effacer");
  if (!effacementArme) { effacementArme = true; b.textContent = "Confirmer l'effacement ?"; setTimeout(() => { effacementArme = false; b.textContent = "Tout effacer"; }, 4000); return; }
  effacementArme = false; b.textContent = "Tout effacer"; await api("souvenirs/effacer", {}); memoMsg("Mémoire vidée."); chargerSouvenirs();
}

// ============================================================
// AGENDA, TÂCHES, NOTES
// ============================================================
function agMsg(t) { $("#ag-msg").textContent = t || ""; clearTimeout(agMsg.t); agMsg.t = setTimeout(() => $("#ag-msg").textContent = "", 6000); }
function ligneAg(classe, texte, detail, gauche, onx) {
  const l = document.createElement("div"); l.className = "ag-ligne " + classe;
  if (gauche) l.appendChild(gauche);
  const tx = document.createElement("div"); tx.className = "tx"; const sp = document.createElement("span"); sp.textContent = texte; tx.appendChild(sp);
  if (detail) { const sm = document.createElement("small"); sm.textContent = detail; tx.appendChild(sm); }
  const x = document.createElement("button"); x.className = "x"; x.textContent = "✕"; x.title = "Supprimer"; x.onclick = onx;
  l.append(tx, x); return l;
}
// Ce qui est affiché en ce moment, pour ne redessiner la page Agenda que si les données ont changé
let agendaAffiche = "";
const signatureAgenda = d => JSON.stringify([d.agenda, d.taches, d.notes]);
function majAgenda(d) {
  if (!d) return;
  agendaAffiche = signatureAgenda(d);
  const REP = { quotidien: "chaque jour", ouvres: "du lundi au vendredi", hebdomadaire: "chaque semaine", mensuel: "chaque mois" };
  const zA = $("#ag-liste"), zT = $("#ta-liste"), zN = $("#no-liste"); zA.textContent = zT.textContent = zN.textContent = "";
  const vide = (z, t) => { const v = document.createElement("div"); v.className = "vide"; v.textContent = t; z.appendChild(v); };
  if (!d.dispo) { vide(zA, "Le module agenda n'est pas chargé."); return; }
  const actifs = d.agenda.filter(e => !e.passe);
  $("#ag-compteur").textContent = actifs.length ? `${actifs.length} à venir` : "";
  if (!d.agenda.length) vide(zA, "Rien de prévu. Ajoute un rappel ci-dessous, ou dis « rappelle-moi demain à 8h… ».");
  for (const e of d.agenda) {
    const det = [e.avant ? `préavis ${e.avant >= 1440 ? "la veille" : e.avant >= 60 ? (e.avant / 60) + " h" : e.avant + " min"}` : "", REP[e.repete] || ""].filter(Boolean).join(" · ");
    const l = ligneAg(e.passe ? "passe" : "", e.titre, det, null, async () => { const r = await api("agenda", { action: "evenement_supprimer", id: e.id }); agMsg(r && r.message); majAgenda(r); });
    const q = document.createElement("div"); q.className = "quand"; q.textContent = e.quand_fr; l.querySelector(".tx").prepend(q); zA.appendChild(l);
  }
  const restantes = d.taches.filter(t => !t.fait).length; $("#ta-compteur").textContent = d.taches.length ? `${restantes} à faire` : "";
  if (!d.taches.length) vide(zT, "Aucune tâche.");
  $("#ta-vider").hidden = !d.taches.some(t => t.fait);
  const RANG = { haute: 0, normale: 1, basse: 2 };
  const tri = [...d.taches].sort((a, b) => (a.fait - b.fait) || (b.en_retard - a.en_retard) || (RANG[a.priorite] - RANG[b.priorite]) || String(a.echeance || "9999").localeCompare(String(b.echeance || "9999")));
  const modifier = async (t, champs) => { const r = await api("agenda", { action: "tache_modifier", id: t.id, ...champs }); if (r && !r.ok) agMsg(r.message); majAgenda(r); };
  for (const t of tri) {
    const c = document.createElement("button"); c.className = "coche"; c.textContent = t.fait ? "✓" : ""; c.title = t.fait ? "Rouvrir" : "Terminer"; c.setAttribute("aria-label", c.title);
    c.onclick = async () => majAgenda(await api("agenda", { action: "tache_basculer", id: t.id, i: t.i }));
    const l = ligneAg(t.fait ? "fait" : "", t.texte, "", c, async () => majAgenda(await api("agenda", { action: "tache_supprimer", id: t.id, i: t.i })));
    if (!t.fait) {
      const tx = l.querySelector(".tx"), badge = (cls, txt, titre, fn) => { const b = document.createElement("button"); b.className = "tabadge " + cls; b.textContent = txt; b.title = titre; b.onclick = fn; tx.appendChild(b); };
      badge(t.en_retard ? "retard" : "", t.echeance ? (t.en_retard ? "en retard · " : "") + jourCourt(t.echeance) : "+ échéance", "Changer l'échéance (AAAA-MM-JJ, vide pour l'enlever)", () => {
        const v = prompt("Échéance (AAAA-MM-JJ, vide pour l'enlever) :", t.echeance || ""); if (v !== null) modifier(t, { echeance: v.trim() }); });
      const SUIV = { normale: "haute", haute: "basse", basse: "normale" };
      badge(t.priorite === "haute" ? "haute" : "", { haute: "▲ haute", normale: "priorité normale", basse: "▽ basse" }[t.priorite] || "priorité normale", "Changer la priorité", () => modifier(t, { priorite: SUIV[t.priorite] || "haute" }));
    }
    const ed = document.createElement("button"); ed.className = "modif"; ed.textContent = "✎"; ed.title = "Modifier le texte"; ed.setAttribute("aria-label", "Modifier le texte");
    ed.onclick = () => { const v = prompt("Modifier la tâche :", t.texte); if (v && v.trim()) modifier(t, { texte: v.trim() }); };
    if (!t.fait) {
      const go = document.createElement("button"); go.className = "modif lancer"; go.textContent = "▶"; go.title = "Lancer cette tâche dans Edge : HAPPY visite des sites et rédige un rapport"; go.setAttribute("aria-label", "Lancer cette tâche dans Edge");
      go.onclick = async () => { go.disabled = true; await lancerMission(t.texte); go.disabled = false; };
      l.insertBefore(go, l.querySelector(".x"));
    }
    l.insertBefore(ed, l.querySelector(".x"));
    zT.appendChild(l);
  }
  $("#no-compteur").textContent = d.notes.length ? String(d.notes.length) : "";
  if (!d.notes.length) vide(zN, "Aucune note.");
  for (const n of [...d.notes].reverse()) zN.appendChild(ligneAg("", n.texte, jourLisible(n.date), null, async () => majAgenda(await api("agenda", { action: "note_supprimer", i: n.i }))));
}
async function chargerAgenda() { majAgenda(await api("agenda")); }
function initAgenda() {
  // Une tâche ajoutée à la voix, par l'IA ou depuis le téléphone apparaît sans changer d'onglet
  setInterval(async () => {
    if (document.body.dataset.page !== "agenda" || document.hidden) return;
    const d = await api("agenda");
    if (d && d.dispo && signatureAgenda(d) !== agendaAffiche) majAgenda(d);
  }, 3000);
  const ajoutEvenement = async () => {
    const titre = $("#ag-titre").value.trim(), quand = $("#ag-quand").value.trim();
    if (!titre || !quand) { agMsg("Il faut un titre et une date."); return; }
    const r = await api("agenda", { action: "evenement", titre, quand, repete: $("#ag-repete").value, avant: Number($("#ag-avant").value) });
    if (!r) return; agMsg(r.message); if (r.ok) { $("#ag-titre").value = ""; $("#ag-quand").value = ""; } majAgenda(r);
  };
  $("#ag-ajout").onclick = ajoutEvenement;
  for (const id of ["#ag-titre", "#ag-quand"]) $(id).onkeydown = e => { if (e.key === "Enter") ajoutEvenement(); };
  const simple = (action, champ, bouton) => {
    const f = async () => { const texte = $(champ).value.trim(); if (!texte) return; const r = await api("agenda", { action, texte }); if (r) { if (r.ok) $(champ).value = ""; else agMsg(r.message); majAgenda(r); } };
    $(bouton).onclick = f; $(champ).onkeydown = e => { if (e.key === "Enter") f(); };
  };
  simple("note", "#no-saisie", "#no-ajout");
  const ajoutTache = async () => {
    const texte = $("#ta-saisie").value.trim(); if (!texte) return;
    const r = await api("agenda", { action: "tache", texte, echeance: $("#ta-echeance").value, priorite: $("#ta-priorite").value });
    if (!r) return;
    if (r.ok) { $("#ta-saisie").value = ""; $("#ta-echeance").value = ""; $("#ta-priorite").value = "normale"; } else agMsg(r.message);
    majAgenda(r);
  };
  $("#ta-ajout").onclick = ajoutTache; $("#ta-saisie").onkeydown = e => { if (e.key === "Enter") ajoutTache(); };
  $("#ta-vider").onclick = async () => { if (!confirm("Retirer toutes les tâches terminées ?")) return; const r = await api("agenda", { action: "taches_vider" }); if (r) { agMsg(r.message); majAgenda(r); } };
}

// ============================================================
// DIAGNOSTIC ET MISES À JOUR
// ============================================================
const MAJ = { etat: null };
function dgMsg(t) { $("#dg-msg").textContent = t || ""; clearTimeout(dgMsg.t); dgMsg.t = setTimeout(() => $("#dg-msg").textContent = "", 9000); }
function majDiagnostic(d) {
  const z = $("#dg-liste"); z.textContent = "";
  if (!d) { return; }
  if (!d.dispo) { const v = document.createElement("div"); v.className = "vide"; v.textContent = "Le module de diagnostic n'est pas chargé."; z.appendChild(v); return; }
  const r = d.resume || {}; $("#dg-resume").textContent = r.probleme ? `${r.probleme} problème${r.probleme > 1 ? "s" : ""}` : r.attention ? `${r.attention} à surveiller` : "Tout va bien";
  const ordre = { probleme: 0, attention: 1, ok: 2 };
  for (const c of [...d.controles].sort((a, b) => ordre[a.statut] - ordre[b.statut])) {
    const l = document.createElement("div"); l.className = "dg-ligne " + c.statut;
    const pt = document.createElement("span"); pt.className = "pt"; const tx = document.createElement("div"); tx.className = "tx";
    const t = document.createElement("span"); t.textContent = c.libelle; tx.appendChild(t);
    if (c.detail) { const s = document.createElement("small"); s.textContent = c.detail; tx.appendChild(s); }
    if (c.aide && c.statut !== "ok") { const s = document.createElement("small"); s.className = "aide"; s.textContent = "→ " + c.aide; tx.appendChild(s); }
    l.append(pt, tx);
    if (c.action) {
      const b = document.createElement("button"); b.type = "button"; b.className = "btn"; b.textContent = c.bouton;
      b.onclick = async () => { b.disabled = true; const r = await api("diagnostic", { action: c.action }); await chargerDiagnostic(); dgMsg(r && r.message); };
      l.appendChild(b);
    }
    z.appendChild(l);
  }
  $("#mj-version").textContent = d.version || "—"; majMaj(d.maj);
}
function majMaj(m) {
  if (!m) return; MAJ.etat = m;
  const e = $("#mj-etat"), b = $("#mj-bouton"), barre = $("#mj-barre");
  const msg = { inconnu: "Pas encore vérifié.", verification: "Recherche en cours…" }[m.etat] || m.message || "";
  e.textContent = msg; e.className = "dg-etat " + (m.etat === "disponible" ? "dispo" : m.etat === "erreur" ? "erreur" : m.etat === "a_jour" ? "ok" : "");
  $("#mj-notes").textContent = m.etat === "disponible" ? (m.notes || "") : "";
  const occupe = ["verification", "telechargement", "installation"].includes(m.etat);
  barre.classList.toggle("cache", !["telechargement", "installation"].includes(m.etat)); barre.firstElementChild.style.width = (m.progression || 0) + "%";
  b.disabled = occupe;
  b.textContent = m.etat === "disponible" ? (m.installable ? `⬇ Installer la version ${m.version}` : `Ouvrir la page de la version ${m.version}`) : "Vérifier maintenant";
  b.dataset.mode = m.etat === "disponible" ? "installer" : "verifier";
  pastilleMaj();
}
async function chargerDiagnostic() { const d = await api("diagnostic"); majDiagnostic(d); chargerSanteIA(); }

// ---------- 6.0 : santé du cerveau ----------
const RAISONS_IA = { quota: "limite atteinte", serveur: "panne du serveur", reseau: "pas de réseau", modele: "modèle retiré",
                     cle: "clé refusée", contexte: "demande trop longue", requete: "requête refusée", autre: "erreur" };
function ilYa(t, maintenant) {
  if (!t) return "jamais"; const s = Math.max(0, Math.round(maintenant - t));
  return s < 60 ? `il y a ${s} s` : s < 3600 ? `il y a ${Math.round(s / 60)} min` : s < 86400 ? `il y a ${Math.round(s / 3600)} h` : `il y a ${Math.round(s / 86400)} j`;
}
async function chargerSanteIA() {
  const r = await api("sante_ia"); if (!r) return;
  const n = r.maintenant, moteurs = [];
  const carte = (nom, etat, ms, detail, jauge) => `<div class="si-moteur"><i class="si-point ${etat}"></i><b>${nom}</b><span class="si-ms">${ms ? ms + " ms" : "—"}</span>
    <div class="si-detail">${detail}</div>${jauge || ""}</div>`;
  // Groq
  const g = r.groq, gd = g.dernier || {}, q = g.quota || {};
  let ge = !g.cle ? "ko" : gd.ok === false ? (["quota", "serveur", "reseau"].includes(gd.categorie) ? "alerte" : "ko") : gd.ok ? "ok" : "";
  let gdet = !g.cle ? "Pas de clé : ajoute-la dans Mes IA." :
    `${echapper(g.modele)} · ${g.stats.appels || 0} appels aujourd'hui${g.stats.erreurs ? `, ${g.stats.erreurs} en échec` : ""}`;
  if (gd.ok === false) gdet += `<br>Dernier échec ${ilYa(gd.t, n)} : ${RAISONS_IA[gd.categorie] || "erreur"}.`;
  if (g.sature_jusqua > n) gdet += `<br>En pause jusqu'à ${new Date(g.sature_jusqua * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" })}.`;
  let gj = "";
  if (q.pourcent != null) { gdet += `<br>Quota du jour : ${q.pourcent} % utilisé.`; gj = `<div class="si-jauge"><i class="${q.pourcent >= 90 ? "ko" : q.pourcent >= 70 ? "alerte" : ""}" style="width:${Math.min(100, q.pourcent)}%"></i></div>`; }
  moteurs.push(carte("Groq", ge, g.stats.ms_moyen, (r.actif === "Groq" ? "<b>IA active</b> · " : "") + gdet, gj));
  // Les autres IA connectées (onglet Mes IA)
  const ETATS_IA = { ok: ["ok", "Prête."], pause: ["alerte", "En pause (limite atteinte)."], reconnecter: ["ko", "À reconnecter dans Mes IA."] };
  const services = r.services || [];
  services.forEach(s => {
    const [point, texte] = ETATS_IA[s.etat] || ["", ""];
    moteurs.push(carte(echapper(s.nom), point, 0, (s.nom === r.actif ? "<b>IA active</b> · " : "") + texte));
  });
  $("#si-moteurs").innerHTML = moteurs.join("");
  const prets = [g.cle && ge !== "ko", ...services.map(s => s.etat === "ok")].filter(Boolean).length;
  $("#si-resume").textContent = `${prets}/${services.length + (g.cle ? 1 : 0)} prêtes`;
  $("#si-resume").title = prets >= 2 ? "Protégé contre les pannes : si un moteur tombe, un autre répond." : prets === 1 ? "Un seul moteur prêt : s'il tombe, HAPPY ne peut plus répondre." : "Aucun moteur prêt.";
  $("#si-bascules").innerHTML = r.bascules.length ? r.bascules.map(b =>
    `<div><span>${new Date(b.t * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" })}</span>${echapper(b.de)} → ${echapper(b.vers)} (${RAISONS_IA[b.raison] || echapper(b.raison)})</div>`).join("")
    : "Aucune depuis le démarrage : tout répond normalement.";
  const mesures = r.comparaison?.lignes || [];
  $("#si-comparaison").innerHTML = mesures.length ? mesures.map(m =>
    `<div><span>${echapper(m.tache)} · ${echapper(m.fournisseur)}</span><b>${echapper(m.modele)}</b> — ${m.appels} appels, ${m.taux_reussite_pct}% réussis, médiane ${m.latence_mediane_ms} ms, ${m.jetons_moyens} jetons${m.cout_estime_usd == null ? "" : ", coût estimé " + m.cout_estime_usd.toFixed(4) + " $"}${m.echantillon_suffisant ? "" : " · échantillon trop petit"}</div>`).join("")
    : "Pas encore de données observées sur les 30 derniers jours.";
  const c = r.couts || {};
  const coutJour = c.cout_estime_usd == null ? "Coût quotidien non calculable : configure les tarifs des modèles utilisés."
    : `Estimation sur 24 h : ${c.cout_estime_usd.toFixed(4)} $.`;
  const alerteBudget = c.budget_journalier_usd > 0 && c.cout_estime_usd != null && c.cout_estime_usd >= c.budget_journalier_usd
    ? " Budget indicatif atteint." : "";
  $("#si-cout").textContent = coutJour + alerteBudget + (c.modeles_sans_tarif ? ` ${c.modeles_sans_tarif} groupe(s) sans tarif configuré.` : "");
}

function initDiagnostic() {
  $("#dg-relancer").onclick = async () => { $("#dg-resume").textContent = "Analyse…"; chargerDiagnostic(); };
  $("#dg-rapport").onclick = async () => {
    const r = await api("diagnostic", { action: "rapport" }); if (!r) return;
    dgMsg(r.ok ? `${r.message} Fichier : ${r.nom}. Il ne contient ni tes conversations, ni souvenirs, notes, agenda, mails ou clés : envoie-le-moi pour qu'on regarde.` : r.message);
  };
  $("#dg-journal").onclick = async () => { const r = await api("diagnostic", { action: "journal" }); if (r && !r.ok) dgMsg(r.message); };
  $("#mj-bouton").onclick = async () => {
    const mode = $("#mj-bouton").dataset.mode;
    const r = await api("maj", { action: mode === "installer" ? "installer" : "verifier" });
    if (r && mode === "installer" && r.message) dgMsg(r.message);
    if (r && mode !== "installer") majMaj(r);
  };
  const auto = $("#mj-auto");
  auto.onclick = async () => { const r = await api("systeme", { cle: "maj_verifier_au_demarrage", valeur: !(SYS.etat && SYS.etat.maj_verifier_au_demarrage) }); if (r) { majSysteme(r); auto.textContent = r.maj_verifier_au_demarrage ? "Activé" : "Désactivé"; } };
  api("systeme").then(e => { if (e) { majSysteme(e); auto.textContent = e.maj_verifier_au_demarrage ? "Activé" : "Désactivé"; } });
  api("maj").then(majMaj);
}

// ============================================================
// RÉGLAGES
// ============================================================
function initReglages() {
  initSysteme(); initRecherche(); initRoutines(); initSpotify(); initAuto(); initProfils(); initMail(); initSauvegarde(); initAudio(); initSons(); initMaison(); initFichiers(); initCerveau(); initConnexions(); initModele(); initAccueil(); initPersonnalite(); initConnaissances(); initHud(); initDev(); initCopilote(); initHologramme(); initLocuteurs(); initVisages(); initTempsReel(); monterVideo({ api, toast }, $("#ex-zone")); initAllumage(); initReveil(); initGestes(); initSocial(); initVague4(); initEvolution(); initEmploi();
  dessinerThemes(); initAtelier(); initToi(); initPlan(); initDocteur(); initArchives(); initRevision(); initApplis();
  $("#v-bienvenue").onclick = async () => { await api("bienvenue", { action: "revoir" }); const r = await api("etat"); if (r) bienvenue(r.bienvenue); };
  $("#b-reglages").onclick = () => aller("reglages");
  $$(".rg-onglets button").forEach(b => b.onclick = () => ongletReglages(b.dataset.rg));
  initPagesReglages(section => { if (section === "couts") { chargerCoutsQualite(); chargerLenteurs(); } });
  $("#v-contraste").onclick = () => { S.contraste = !S.fort; majContraste(); appliquerTheme(themeActif); api("theme", { contraste: S.contraste }); };
  $("#v-reduit").onclick = () => economie.basculer();
  $("#v-mode").onclick = () => {
    definirMode(S.mode === "clair" ? "sombre" : "clair", true);
    if (HappyModes.lumiere(S.mode) !== S.mode) toast("Noté. Le mode Nuit reste sombre : tu verras le mode clair en le quittant.", "info");
  };
  $("#v-quitter-app").onclick = () => api("quitter", {});
  $("#v-cle-ok").onclick = async () => {
    const cle = $("#v-cle").value.trim(); if (!cle) return;
    const r = await api("cle", { cle }); $("#v-cle").value = "";
    toast(r && r.ok ? "Clé enregistrée : le moteur IA est en ligne." : "Clé refusée ou invalide.", r && r.ok ? "info" : "erreur"); chargerModeles();
  };
  $("#v-ia-principale").onchange = async e => {
    const msg = $("#v-ia-principale-msg"), v = e.target.value; msg.textContent = "Test de " + e.target.selectedOptions[0].textContent + "…";
    const opt = e.target.selectedOptions[0]; let cle = "";
    if (opt.dataset.ok !== "1") {
      cle = (prompt("Colle ta clé " + opt.dataset.nom + " (à créer gratuitement ici : " + opt.dataset.lien + ")") || "").trim();
      if (!cle) { msg.textContent = "Pas de clé : changement annulé."; chargerModeles(); return; }
    }
    const r = await api("modele_ia", { ia_principale: v, cle });
    if (r && r.ok) { msg.textContent = "IA principale : " + e.target.selectedOptions[0].textContent + " ✓ (testée, outils compris)"; toast("IA principale : " + e.target.selectedOptions[0].textContent, "info");
      await rafraichirPasserelle(); if (S.stats) majStats(S.stats); }   // l'en-tête change tout de suite, sans attendre les 15 s
    else { toast((r && r.message) || "Impossible de changer d'IA.", "erreur"); msg.textContent = (r && r.message) || ""; chargerModeles(); }
  };
  $("#v-modele").onchange = async e => { await api("modele_ia", { nom: e.target.value }); $("#v-modele-msg").textContent = "Modèle : " + e.target.value; };
}
function majSons() {
  $("#v-sons").textContent = Sons.actif ? "Activés" : "Désactivés"; $("#v-sons-vol").value = Math.round(Sons.volume * 100); $("#v-sons-val").textContent = Math.round(Sons.volume * 100) + " %";
}
function initSons() {
  majSons();
  $("#v-sons").onclick = () => { Sons.actif = !Sons.actif; Sons.sauver(); majSons(); Sons.jouer("test"); };
  $("#v-sons-vol").oninput = e => { Sons.volume = Number(e.target.value) / 100; $("#v-sons-val").textContent = e.target.value + " %"; };
  $("#v-sons-vol").onchange = () => { Sons.sauver(); Sons.jouer("test"); };
}
const AUDIO = { etat: null };
function audioMsg(t) { $("#a-msg").textContent = t || ""; }
function majAudio(e) {
  if (!e) return; AUDIO.etat = e; if (S.motReveil !== e.mot_reveil) { S.motReveil = e.mot_reveil; majEtatVisuel(); }
  const sm = $("#a-micro"); sm.textContent = "";
  const d0 = document.createElement("option"); d0.value = "defaut"; d0.textContent = "Micro par défaut de Windows"; sm.appendChild(d0);
  for (const m of e.micros) { const o = document.createElement("option"); o.value = m.i; o.textContent = m.nom; sm.appendChild(o); }
  sm.value = e.micro_index == null ? "defaut" : String(e.micro_index);
  $("#a-sens").value = e.micro_sensibilite; $("#a-sens-val").textContent = e.micro_sensibilite < 40 ? "· peu sensible" : e.micro_sensibilite > 60 ? "· très sensible" : "· normale";
  if (document.activeElement !== $("#a-mot")) $("#a-mot").value = e.mot_reveil;
  if (document.activeElement !== $("#a-nom")) $("#a-nom").value = e.nom_assistant || "";
  $("#a-moteur").value = e.moteur_voix;
  const ko = e.kokoro;
  $("#a-kokoro-zone").hidden = !ko || e.moteur_voix !== "kokoro";
  if (ko) { $("#a-kokoro-etat").textContent = ko.telechargement ? (ko.message || "Téléchargement…") : !ko.bibliotheque ? "Il manque la bibliothèque kokoro-onnx : relance build_exe.bat. Piper parle en attendant."
      : !ko.modele ? "Modèle Kokoro absent : télécharge-le (une seule fois)." : ko.actif ? `Voix Kokoro active (${ko.voix}).` + (ko.message ? " " + ko.message : "") : ko.message || "";
    $("#a-kokoro-dl").hidden = !!ko.modele || !!ko.telechargement;
    clearTimeout(majAudio.tk); if (ko.telechargement) majAudio.tk = setTimeout(async () => majAudio(await api("audio")), 3000); }
  if (e.musique) { $("#a-musique").value = e.musique.choix; $("#a-musique-etat").textContent = e.musique.texte; $("#a-musique-zone").hidden = e.musique.choix !== "auto"; }
  if (e.film) {
    const f = e.film; $("#a-film").textContent = f.en_cours ? "Annuler" : "Créer la vidéo"; $("#a-film-voir").hidden = f.en_cours || !f.fichier; $("#a-film-courte").hidden = f.en_cours;
    const z = $("#a-film-etat"), dit = document.createElement("span"), part = document.createElement("span"); dit.textContent = f.message; part.textContent = f.en_cours ? ` ${Math.round(f.progression * 100)} %` : ""; z.replaceChildren(dit, part);
    clearTimeout(majAudio.tf); if (f.en_cours) majAudio.tf = setTimeout(async () => majAudio(await api("audio")), 2000);
  }
  const vh = e.homme, homme = e.moteur_voix === "homme";
  $("#a-homme-zone").hidden = !vh || !vh.possible || !homme; $("#a-effet-zone").hidden = !homme; $("#a-effet").value = e.voix_effet;
  if (vh) { $("#a-homme-etat").textContent = vh.telechargement ? `Téléchargement de la voix naturelle : ${vh.pourcent || 0} %. Piper parle en attendant.` : vh.modele ? "Voix naturelle installée : générée sur ton PC, sans Internet." : vh.message || "Voix naturelle absente : télécharge-la (une seule fois). Piper parle en attendant.";
    $("#a-homme-dl").hidden = !!vh.modele || !!vh.telechargement;
    clearTimeout(majAudio.th); if (homme && vh.telechargement && S.page === "reglages") majAudio.th = setTimeout(async () => majAudio(await api("audio")), 2000); }
  const pt = e.piper_telechargement || {};
  $("#a-piper-etat").textContent = !e.piper ? "Piper n'est pas installé (lance build_exe.bat) : voix Windows utilisée."
    : pt.en_cours ? `${pt.message} ${pt.pourcent || 0} %` : e.piper_voix ? `Voix Piper : ${e.piper_voix}` + (pt.message ? " — " + pt.message : "")
    : (pt.message || "Voix Piper absente : HAPPY parle avec la voix Windows. Télécharge-la (une seule fois).");
  $("#a-piper-zone").hidden = !e.piper || !!e.piper_voix || !!pt.en_cours;
  clearTimeout(majAudio.tp); if (pt.en_cours && S.page === "reglages") majAudio.tp = setTimeout(async () => majAudio(await api("audio")), 1500);
  $("#a-vit").value = e.voix_vitesse; $("#a-vit-val").textContent = "× " + e.voix_vitesse.toFixed(2);
  $("#a-micro").disabled = !e.voix_ok; $("#a-sens").disabled = !e.voix_ok;
  $("#a-reveil").classList.toggle("primaire", !!e.reveil_local); $("#a-reveil-fr").classList.toggle("primaire", !e.reveil_local && !e.reveil_porcupine);
  $("#a-reveil-pv").classList.toggle("primaire", !!e.reveil_porcupine); $("#a-reveil-pv-zone").hidden = !e.reveil_porcupine;
  $("#a-pv-etat").textContent = (e.porcupine_cle_ok ? "Clé enregistrée · " : "Clé manquante · ") + (e.porcupine_modele ? "mot : " + e.porcupine_modele : "fichier .ppn manquant") + (e.porcupine_langue ? " · langue : " + e.porcupine_langue : "") + ". Mise en place : console.picovoice.ai (compte gratuit) › Porcupine › entraîne « Happy » › télécharge le .ppn Windows.";
  $("#a-reveil-hey").hidden = !e.reveil_local;
  $("#a-reveil-explication").textContent = e.reveil_porcupine
    ? "« Happy » détecté par Porcupine : un détecteur de mot unique sur le PC, instantané et précis, sans transcription. Nécessite une clé gratuite Picovoice et un fichier .ppn."
    : e.reveil_local
    ? "« Hey Jarvis » prononcé à l'anglaise (« hé djarviss ») : un petit modèle sur le PC, ultra-léger et instantané. Il ne comprend pas la prononciation française."
    : "Dis simplement « Happy » (ou « Happy, quelle heure est-il ? »), à la française : chaque phrase entendue en veille est transcrite par Whisper sur le PC si l'option locale est activée.";
  const ec = e.ecoute || {};
  $("#a-ec").textContent = ec.active || ec.locale_obligatoire ? "Activé" : "Désactivé";
  $("#a-ec").disabled = !ec.installe && !ec.locale_obligatoire;
  if (ec.whisper_modele) $("#a-ec-modele").value = ec.whisper_modele;
  if (ec.moteur_reglage) $("#a-ec-moteur").value = ec.moteur_reglage;
  $("#a-ec-moteur").title = ec.parakeet_installe ? "" : "Parakeet n'est pas installé : pip install \"onnx-asr[cpu,hub]\" (Python 3.11 ou plus)";
  $("#a-ec-etat").textContent = !ec.installe ? (ec.locale_obligatoire
    ? "faster-whisper n'est pas installé. La transcription locale est obligatoire : aucun audio ne sera envoyé en ligne. Désactive l'option pour utiliser Google."
    : "faster-whisper n'est pas installé : la voix est transcrite en ligne (Google).")
    : !ec.active ? "Désactivé : la voix est transcrite en ligne (Google)."
    : ec.chargement ? "Chargement du modèle… (la première fois, téléchargement de plusieurs centaines de Mo)"
    : ec.pret && !ec.erreur ? `Prêt : modèle ${ec.modele} sur ${ec.appareil === "cuda" ? "la carte graphique" : "le processeur"} (chargé en ${ec.charge_s} s)` + (ec.dernier_ms ? ` · dernière transcription : ${(ec.dernier_ms / 1000).toFixed(1)} s` : "")
    : ec.erreur ? "⚠ " + ec.erreur + (ec.locale_obligatoire
      ? "\nÉchec local : l'audio n'est pas envoyé en ligne."
      : "\nLa voix est transcrite en ligne en attendant.") : "Pas encore chargé (il le sera au premier usage).";
  clearTimeout(majAudio.t); if (ec.chargement && S.page === "reglages") majAudio.t = setTimeout(chargerAudio, 2000);
  if (e.reveil_local_seuil != null) { $("#a-seuil").value = e.reveil_local_seuil; $("#a-seuil-val").textContent = "· " + Number(e.reveil_local_seuil).toFixed(2); }
  if (!e.voix_ok) audioMsg("Reconnaissance vocale non installée : micro et mot de réveil sans effet.");
}
async function chargerAudio() { majAudio(await api("audio")); }
async function regleAudio(cle, valeur) { const r = await api("audio", { cle, valeur }); if (r) { majAudio(r); audioMsg(r.message); } }
function initAudio() {
  $("#a-micro").onchange = e => regleAudio("micro_index", e.target.value);
  $("#a-sens").oninput = e => { $("#a-sens-val").textContent = e.target.value < 40 ? "· peu sensible" : e.target.value > 60 ? "· très sensible" : "· normale"; };
  $("#a-sens").onchange = e => regleAudio("micro_sensibilite", Number(e.target.value));
  $("#a-mot-ok").onclick = () => regleAudio("mot_reveil", $("#a-mot").value);
  const regleNom = () => regleAudio("nom_assistant", { nom: $("#a-nom").value, reveil: $("#a-nom-reveil").checked });
  $("#a-nom-ok").onclick = regleNom; $("#a-nom").onkeydown = e => { if (e.key === "Enter") regleNom(); };
  $("#a-mot").onkeydown = e => { if (e.key === "Enter") regleAudio("mot_reveil", $("#a-mot").value); };
  $("#a-moteur").onchange = e => regleAudio("moteur_voix", e.target.value);
  $("#a-vit").oninput = e => { $("#a-vit-val").textContent = "× " + Number(e.target.value).toFixed(2); };
  $("#a-vit").onchange = e => regleAudio("voix_vitesse", Number(e.target.value));
  $("#a-test").onclick = () => api("voix/test", {});
  $("#a-reveil").onclick = () => regleAudio("reveil_moteur", "jarvis");
  $("#a-reveil-fr").onclick = () => regleAudio("reveil_moteur", "texte");
  $("#a-reveil-pv").onclick = () => regleAudio("reveil_moteur", "porcupine");
  $("#a-pv-ok").onclick = () => regleAudio("porcupine_reglages", { cle: $("#a-pv-cle").value, modele: $("#a-pv-ppn").value, langue: $("#a-pv-pv").value }).then(() => { $("#a-pv-cle").value = ""; });
  $("#a-pv-test").onclick = async () => {
    const b = $("#a-pv-test"); b.disabled = true; audioMsg("J'écoute 6 secondes : dis « Happy »…");
    const r = await api("audio", { cle: "porcupine_test" }); b.disabled = false; if (r) { majAudio(r); audioMsg(r.message); }
  };
  $("#a-ec").onclick = () => {
    const ec = AUDIO.etat && AUDIO.etat.ecoute || {}, locale = ec.active || ec.locale_obligatoire;
    if (!locale || !ec.accord_requis) return regleAudio("transcription_locale", !locale);
    if (confirm("Envoyer ta voix sur Internet ? Ce que le micro entend partira chez Google ou Groq pour être écrit, même pendant l'attente du mot « Happy ». Si tu refuses, tout reste sur ton PC.")) regleAudio("audio_en_ligne", true);
  };
  $("#a-ec-modele").onchange = e => regleAudio("whisper_modele", e.target.value);
  $("#a-ec-moteur").onchange = e => regleAudio("moteur_voix", e.target.value);
  $("#a-ec-charger").onclick = () => regleAudio("whisper_charger", true);
  $("#a-piper-dl").onclick = () => regleAudio("piper_telecharger", true);
  $("#a-effet").onchange = e => regleAudio("voix_effet", e.target.value);
  $("#a-musique").onchange = e => regleAudio("presentation_musique", e.target.value);
  $("#a-musique-choisir").onclick = () => $("#a-musique-fichier").click();
  $("#a-musique-fichier").onchange = async e => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return; if (f.size > 26e6) return audioMsg("Ce fichier est trop lourd (25 Mo au plus) : prends plutôt un mp3.");
    audioMsg("Copie de la musique…"); const donnees = await new Promise(ok => { const l = new FileReader(); l.onload = () => ok(l.result); l.onerror = () => ok(""); l.readAsDataURL(f); });
    const r = await api("audio/musique", { nom: f.name, donnees }); if (r) { majAudio(r); audioMsg(r.message); }
  };
  $("#a-film").onclick = () => regleAudio(AUDIO.etat && AUDIO.etat.film && AUDIO.etat.film.en_cours ? "film_annuler" : "film_lancer", true);
  $("#a-film-courte").onclick = () => regleAudio("film_lancer_courte", true);
  $("#a-film-voir").onclick = () => regleAudio("film_montrer", true);
  $("#a-homme-dl").onclick = () => regleAudio("homme_telecharger", true);
  $("#a-kokoro-dl").onclick = () => regleAudio("kokoro_telecharger", true);
  $("#a-seuil").oninput = e => { $("#a-seuil-val").textContent = "· " + Number(e.target.value).toFixed(2); };
  $("#a-seuil").onchange = e => regleAudio("reveil_local_seuil", Number(e.target.value));
  $("#a-reveil-test").onclick = async () => {
    const b = $("#a-reveil-test"); b.disabled = true; audioMsg("J'écoute 6 secondes : dis « Hey Jarvis »… (le premier test télécharge les modèles)");
    const r = await api("audio", { cle: "reveil_local_test" }); b.disabled = false;
    if (r) { majAudio(r); audioMsg(r.message); }
  };
}

// ---- Cerveau local (Ollama) : retiré (trop lourd pour le processeur). L'IA maison prendra le relais. ----
function majCerveau() {}
async function chargerCerveau() {}
function initCerveau() {
  // 9.6 : seul le suivi des coûts revient de l'ancien écran « Cerveau local » ; Ollama reste retiré.
  $("#ce-cout-enregistrer").onclick = async () => {
    const r = await api("cerveau", { action: "tarifs", modele: $("#ce-cout-modele").value.trim(),
      entree_usd_million: $("#ce-cout-entree").value, sortie_usd_million: $("#ce-cout-sortie").value,
      budget_journalier_usd: $("#ce-budget").value || 0 });
    $("#ce-cout-msg").textContent = r?.message || "Impossible d'enregistrer les tarifs.";
    if (r) majCoutsIA(r);
    chargerSanteIA(); chargerCoutsQualite();
  };
  $("#cq-actualiser").onclick = e => { e.preventDefault(); chargerCoutsQualite(); chargerLenteurs(); };
  $("#pl-profiler").onclick = async () => {
    const enCours = $("#pl-profiler").dataset.enCours === "1";
    majLenteurs(await api("lenteurs", enCours ? { action: "arreter" } : { secondes: 60 }));
    setTimeout(chargerLenteurs, 1500);
  };
  // Rafraîchi toutes les 30 s, seulement quand la section est ouverte à l'écran.
  setInterval(() => { if (ouverte("couts") && !document.hidden) chargerCoutsQualite(); }, 30000);
  api("cerveau").then(majCoutsIA);
}
function majCoutsIA(r) {
  if (!r) return;
  const couts = r.couts || {}, tarif = couts.tarif || {};
  if (document.activeElement !== $("#ce-cout-modele")) $("#ce-cout-modele").value = couts.modele || "";
  if (document.activeElement !== $("#ce-cout-entree")) $("#ce-cout-entree").value = tarif.entree_usd_million ?? "";
  if (document.activeElement !== $("#ce-cout-sortie")) $("#ce-cout-sortie").value = tarif.sortie_usd_million ?? "";
  if (document.activeElement !== $("#ce-budget")) $("#ce-budget").value = couts.budget_journalier_usd || "";
}

// ---- Réglages › Coûts et qualité : l'essentiel en haut, le détail replié ----
const fmtNb = n => Number(n || 0).toLocaleString(HappyLangue.locale());
const fmtUsd = v => v == null ? "—" : v > 0 && v < 0.0001 ? "< 0,0001 $"
  : Number(v).toLocaleString(HappyLangue.locale(), { minimumFractionDigits: 2, maximumFractionDigits: v > 0 && v < 1 ? 4 : 2 }) + " $";
const fmtMs = ms => ms == null ? "—" : ms >= 1000 ? (ms / 1000).toLocaleString(HappyLangue.locale(), { maximumFractionDigits: 1 }) + " s" : ms + " ms";
const fmtS = s => s == null ? "—" : Number(s).toLocaleString(HappyLangue.locale(), { maximumFractionDigits: 1 }) + " s";
const fmtPct = p => String(Math.round(p || 0)) + " %";
const tuile = (val, lib, note, etat) => `<div class="cq-tuile ${etat || ""}"><b>${val}</b><span>${lib}</span>${note ? `<i>${note}</i>` : ""}</div>`;
const tableau = (entetes, lignes) => `<div class="cq-ligne cq-entete" style="--cols:${entetes.length}">${entetes.map(e => `<span>${e}</span>`).join("")}</div>`
  + lignes.map(l => `<div class="cq-ligne" style="--cols:${entetes.length}">${l.map(c => `<span>${c}</span>`).join("")}</div>`).join("");
function jaugeCQ(pct) { const p = Math.max(0, Math.min(100, pct || 0));
  return `<div class="si-jauge"><i class="${p >= 90 ? "ko" : p >= 70 ? "alerte" : ""}" style="width:${p}%"></i></div>`; }
function resteGroq(g) {        // part du quota gratuit Groq encore disponible (la plus basse des deux limites du jour)
  const parts = [];
  if (g.requetes_limite) parts.push(100 * (g.requetes_restantes ?? g.requetes_limite) / g.requetes_limite);
  if (g.jetons_jour_limite) parts.push(100 - (g.jetons_jour_pourcent || 0));
  return parts.length ? Math.max(0, Math.min(...parts)) : null;
}
async function chargerCoutsQualite() {
  const r = await api("compteur_ia"); if (!r) return;
  if (!r.ok) { $("#cq-resume").textContent = r.message || "Compteur indisponible."; return; }
  const a = r.aujourdhui || { fournisseurs: [] }, q = r.qualite || { fournisseurs: [] }, g = r.groq || {};
  const reponses = a.fournisseurs.reduce((s, f) => s + f.appels, 0);
  const reste = g.cle ? resteGroq(g) : null;
  const fiab = q.appels ? 100 - q.taux_echec_pct : null;
  // Une phrase qui dit si tout va bien
  let phrase;
  if (!q.appels) phrase = "Pas encore de mesures : elles arrivent dès la première réponse de HAPPY.";
  else if (reste != null && reste < 10) phrase = "Groq est presque à sec pour aujourd'hui : HAPPY passera par tes autres IA.";
  else if (fiab != null && fiab < 80) phrase = "Beaucoup d'appels échouent en ce moment : regarde « Qualité par service ».";
  else if (r.budget_journalier_usd > 0 && a.cout_usd >= r.budget_journalier_usd) phrase = "Ton budget indicatif du jour est atteint.";
  else phrase = "Tout va bien" + (reste != null ? ", Groq a encore de la marge" : "") + " et tu ne paies rien avec les offres gratuites.";
  $("#cq-resume").textContent = phrase;
  $("#cq-tuiles").innerHTML =
      tuile(fmtNb(reponses), "réponses aujourd'hui", fmtNb(a.jetons) + " jetons")
    + tuile(reste == null ? "—" : fmtPct(reste), "de Groq gratuit restant", g.cle ? "" : "pas de clé Groq", reste != null && reste < 10 ? "ko" : reste != null && reste < 30 ? "alerte" : "")
    + tuile(fmtMs(q.mediane_ms || null), "pour répondre", "en général")
    + tuile(fiab == null ? "—" : fmtPct(fiab), "de réponses réussies", "sur 7 jours", fiab != null && fiab < 80 ? "alerte" : "");
  // Jetons et coûts
  $("#cq-aujourdhui").innerHTML = a.fournisseurs.length
    ? tableau(["Aujourd'hui", "Réponses", "Jetons", "En payant"], a.fournisseurs.map(f =>
        [echapper(f.nom), fmtNb(f.appels), fmtNb(f.entree + f.sortie), f.sans_tarif && !f.cout_usd ? "inconnu" : fmtUsd(f.cout_usd)]))
    : `<p class="sous">Aucun appel aujourd'hui.</p>`;
  const jours = (r.par_jour || []).slice().reverse(), max = Math.max(1, ...jours.map(j => j.jetons));
  $("#cq-jours").innerHTML = jours.map(j => {
    const lib = j.aujourdhui ? "Auj." : new Date(j.date + "T12:00:00").toLocaleDateString(HappyLangue.locale(), { weekday: "short" });
    const detail = j.fournisseurs.map(f => `${f.nom} : ${fmtNb(f.entree + f.sortie)} jetons`).join("\n") || "Aucun appel";
    return `<div class="cq-jour" title="${echapper(detail)}"><span>${lib}</span><div class="cq-barre"><i style="width:${j.jetons ? Math.max(1.5, 100 * j.jetons / max) : 0}%"></i></div><b>${j.jetons ? fmtNb(j.jetons) : ""}</b></div>`;
  }).join("");
  $("#cq-tarifs-note").textContent = `Sur 7 jours, ces jetons auraient coûté ${fmtUsd(r.cout_periode_usd)} sans offre gratuite (tarifs publics de ${r.tarifs?.verifies || "décembre 2026"}). Survole un jour pour le détail.`;
  // Quota Groq
  const cartes = [];
  if (!g.cle) cartes.push(`<p class="sous">Pas de clé Groq : ajoute-la dans Mes IA.</p>`);
  else {
    const util = g.requetes_limite ? 100 - Math.round(100 * (g.requetes_restantes ?? g.requetes_limite) / g.requetes_limite) : null;
    cartes.push(`<div class="si-moteur"><b>Requêtes du jour</b><span></span><span class="si-ms">${util == null ? "après la prochaine réponse" : `${fmtNb(g.requetes_restantes)} sur ${fmtNb(g.requetes_limite)}`}</span>${util == null ? "" : jaugeCQ(util)}</div>`);
    cartes.push(`<div class="si-moteur"><b>Jetons sur 24 h</b><span></span><span class="si-ms">${fmtNb(g.jetons_jour_restants)} sur ${fmtNb(g.jetons_jour_limite)}</span>${jaugeCQ(g.jetons_jour_pourcent)}</div>`);
  }
  $("#cq-groq").innerHTML = cartes.join("");
  // Qualité
  $("#cq-qualite").innerHTML = q.fournisseurs.length
    ? tableau(["Service", "Part", "Temps", "Échecs"], q.fournisseurs.map(f => {
        const raisons = Object.entries(f.raisons || {}).map(([k, v]) => `${RAISONS_IA[k] || k} ×${v}`).join(", ");
        return [echapper(f.nom), fmtPct(f.part_reponses_pct), fmtMs(f.mediane_ms), `<span title="${echapper(raisons)}">${fmtPct(f.taux_echec_pct)}</span>`];
      }))
    : `<p class="sous">Pas encore de mesures.</p>`;
  $("#cq-derniers").innerHTML = (r.derniers || []).length ? tableau(["Heure", "Service", "Temps", ""], r.derniers.slice(0, 6).map(d =>
      [new Date(d.t * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" }), echapper(d.nom), fmtMs(d.ms),
       d.ok ? "✓" : `<span class="cq-ko">${echapper(RAISONS_IA[d.raison] || "erreur")}</span>`]))
    : `<p class="sous">Aucun appel enregistré.</p>`;
}
async function chargerLenteurs() { majLenteurs(await api("lenteurs")); }
let _plMinuteur = null;
function majLenteurs(r) {
  if (!r || !r.demarrage) return;
  const d = r.demarrage, p = r.profil || {}, res = p.resultat;
  $("#pl-tuiles").innerHTML = tuile(fmtS(d.total_s), "pour démarrer") + tuile(fmtMs(Math.round(d.modules_ms)), "pour charger les modules")
    + (res ? tuile(fmtPct(res.cpu_un_coeur_pct), "d'un cœur utilisé", "pendant la mesure") : "");
  $("#pl-modules").innerHTML = d.modules.length ? tableau(["Module", "Durée"], d.modules.slice(0, 5).map(m =>
      [echapper(m.nom.replace(/^happy_/, "")), fmtMs(Math.round(m.ms))])) : `<p class="sous">Mesuré au prochain démarrage.</p>`;
  $("#pl-taches").innerHTML = (r.taches || []).length ? tableau(["Tâche", "Processeur"], r.taches.slice(0, 5).map(t =>
      [echapper(t.nom), fmtS(t.cpu_s)])) : `<p class="sous">Indisponible.</p>`;
  const b = $("#pl-profiler");
  b.dataset.enCours = p.en_cours ? "1" : "0";
  b.textContent = p.en_cours ? "Arrêter" : "Mesurer 60 s";
  $("#pl-profil-etat").textContent = p.en_cours ? `Mesure en cours, encore ${p.reste_s} s. Utilise HAPPY normalement.`
    : res ? `Dernière mesure à ${new Date(res.fin * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" })}.`
    : "Mesure où part le calcul pendant 60 s.";
  $("#pl-verdict").textContent = res ? res.verdict : "";
  $("#pl-verdict").hidden = !res;
  $("#pl-fonctions").innerHTML = res && res.fonctions.length ? tableau(["Fonction", "Part du calcul"], res.fonctions.slice(0, 5).map(f =>
      [`${echapper(f.module.replace(/^happy_/, ""))}.${echapper(f.fonction)}`, fmtPct(f.pct)])) : "";
  clearTimeout(_plMinuteur);
  if (p.en_cours) _plMinuteur = setTimeout(chargerLenteurs, 5000);
}

// ---- Maison (Home Assistant) et index des fichiers ----
function majMaison(r) {
  if (!r) return;
  if (r.dispo === false) { $("#ha-etat").textContent = "Module domotique absent de cette version."; return; }
  const auto = r.auto || {}, occupe = !!auto.actif;
  if (r.connecte !== undefined) {
    connecte("maison", r.connecte);
    $("#ha-non").hidden = !!r.connecte && !occupe && r.ok !== false; $("#ha-oui").hidden = !r.connecte;
    $("#ha-auto").disabled = $("#ha-ok").disabled = occupe; $("#ha-annuler").hidden = !occupe;
  }
  if (document.activeElement !== $("#ha-url") && r.url) $("#ha-url").value = r.url;
  $("#ha-jeton").placeholder = r.jeton ? "Jeton enregistré (laisser vide pour le garder)" : "Jeton d'accès longue durée";
  $("#ha-etat").textContent = occupe ? auto.message : r.message || (!auto.ok && auto.message) || "";
  if (!occupe && !r.connecte && auto.message && !auto.ok) $("#ha-avance").open = true;       // introuvable : l'adresse se tape juste en dessous
  if (r.appareils) { majAppareils(r); $("#ha-avance").open = false; }
  clearTimeout(majMaison.t);
  if (occupe) majMaison.t = setTimeout(async () => { const e = await api("maison"); if (e && e.connecte && !(e.auto || {}).actif) chargerMaison(); else majMaison(e); }, 1200);
}
const PHRASES_MAISON = { light: n => `« allume ${n} »`, switch: n => `« éteins ${n} »`, climate: n => `« mets ${n} à 20 »`, cover: n => `« ferme ${n} »`, scene: n => `« lance la scène ${n} »` };
function majAppareils(r) {
  $("#ha-phrases").hidden = !r.phrases.length; 
  $("#ha-phrases").innerHTML = "<span>Essaie de dire</span> : " + r.phrases.map(p => `<span>${echapper(PHRASES_MAISON[p.type](p.nom))}</span>`).join(", ");
  $("#ha-reste").hidden = !r.reste; $("#ha-reste").textContent = `Et ${r.reste} autres, à la voix.`;
  $("#ha-appareils").replaceChildren(...r.appareils.map(a => {
    const ligne = document.createElement("div"), nom = document.createElement("span"), b = document.createElement("button");
    ligne.className = "bascule"; nom.textContent = a.nom; nom.setAttribute("translate", "no"); b.className = "btn"; b.type = "button";
    const montrer = () => { b.textContent = a.allume ? "Éteindre" : "Allumer"; b.setAttribute("aria-label", a.allume ? `Éteindre ${a.nom}` : `Allumer ${a.nom}`); };
    montrer();
    b.onclick = async () => {
      b.disabled = true; const e = await api("maison", { action: "basculer", entite: a.id }); b.disabled = false;
      if (e && e.ok) { a.allume = !a.allume; montrer(); } else $("#ha-etat").textContent = (e && e.message) || "Pas de réponse.";
    };
    ligne.append(nom, b); return ligne;
  }));
}
async function chargerMaison() {
  const e = await api("maison"); majMaison(e);
  if (e && e.connecte && !(e.auto || {}).actif) majMaison(await api("maison", { action: "apercu" }));
}
function initMaison() {
  $("#ha-auto").onclick = async () => { $("#ha-auto").disabled = true; const r = await api("maison", { action: "auto", url: $("#ha-url").value.trim() }); if (r && r.ok) delete r.message; majMaison(r);   // la suite est dans « auto »
    if (!r) $("#ha-auto").disabled = false; };
  $("#ha-annuler").onclick = async () => majMaison(await api("maison", { action: "annuler" }));
  $("#ha-off").onclick = async () => { if (confirm("Déconnecter la maison ?")) majMaison(await api("maison", { action: "deconnecter" })); };
  $("#ha-ok").onclick = async () => {
    $("#ha-etat").textContent = "Connexion…"; const r = await api("maison", { url: $("#ha-url").value.trim(), jeton: $("#ha-jeton").value.trim() });
    $("#ha-jeton").value = ""; majMaison(r); if (r && r.ok && r.connecte) chargerMaison();
  };
  $("#ha-test").onclick = async () => { $("#ha-etat").textContent = "Je regarde…"; majMaison(await api("maison", { action: "apercu" })); };
}
function majFichiers(r) {
  if (!r) return;
  if (r.dispo === false) { $("#fi-etat").textContent = "Module d'index absent de cette version."; return; }
  $("#fi-actif").textContent = r.actif ? "Activé" : "Désactivé"; $("#fi-actif").dataset.v = r.actif ? "1" : "";
  const quandMaj = r.derniere ? new Date(r.derniere * 1000).toLocaleString(HappyLangue.locale(), { dateStyle: "short", timeStyle: "short" }) : "jamais";
  $("#fi-etat").textContent = r.en_cours ? `Indexation en cours… (${r.fichiers} fichiers déjà indexés)`
    : r.erreur ? "Erreur : " + r.erreur : `${r.fichiers} fichiers indexés · dernière mise à jour : ${quandMaj}`;
  clearTimeout(majFichiers.t); if (r.en_cours && S.page === "reglages") majFichiers.t = setTimeout(chargerFichiers, 3000);
}
async function chargerFichiers() { majFichiers(await api("fichiers")); }
function initFichiers() {
  $("#fi-actif").onclick = async () => majFichiers(await api("fichiers", { action: "activer", valeur: !$("#fi-actif").dataset.v }));
  $("#fi-maj").onclick = async () => majFichiers(await api("fichiers", { action: "reindexer" }));
}
// ---- Connexions : Google, Telegram, MCP ; mémoire par le sens ----
const ouiNon = (b, v) => { b.textContent = v ? "Activé" : "Désactivé"; b.dataset.v = v ? "1" : ""; b.setAttribute("aria-pressed", v ? "true" : "false"); };
function majGoogle(r) {
  if (!r) return;
  if (r.dispo === false) { $("#go-etat").textContent = "Module Google absent de cette version."; return; }
  $("#go-etat").textContent = r.message || (r.connecte ? (r.compte ? `Connecté à ${r.compte}.` : "Connecté.")
    : r.configure ? "Identifiants enregistrés : clique sur « Se connecter à Google »." : "Non configuré : suis l'aide ci-dessous.");
  $("#go-config").hidden = !!r.connecte; connecte("google", r.connecte);
  if (document.activeElement !== $("#go-id")) $("#go-id").value = r.client_id || "";
  $("#go-secret").placeholder = r.configure ? "Code secret enregistré (laisser vide pour le garder)" : "Code secret du client (GOCSPX-…)";
  $("#go-connecter").textContent = r.connecte ? "Reconnecter" : r.en_cours ? "Connexion en cours…" : "Se connecter à Google";
  $("#go-deco").hidden = !r.connecte; $("#go-test").hidden = !r.connecte;
  ouiNon($("#go-copie"), r.agenda_copie); ouiNon($("#go-distant"), r.mails_distant);
  if (document.activeElement !== $("#go-rappel")) $("#go-rappel").value = r.rappel_minutes;
  clearTimeout(majGoogle.t); if (r.en_cours && S.page === "reglages") majGoogle.t = setTimeout(async () => majGoogle(await api("google")), 2000);
}
function majTelegram(r) {
  if (!r) return;
  if (r.dispo === false) { $("#tg-etat").textContent = "Module Telegram absent de cette version."; return; }
  connecte("telegram", r.jeton);
  $("#tg-etat").textContent = !r.jeton ? "Telegram n'est pas encore connecté." : (r.bot ? "@" + r.bot + " — " : "") + (r.erreur && !r.conflit ? r.erreur : r.message || "");
  $("#tg-jeton").placeholder = r.jeton ? "Clé enregistrée (colle-en une nouvelle pour changer d'assistant)" : "Colle ici la clé donnée par BotFather";
  const lien = $("#tg-lien"); lien.hidden = !r.bot; if (r.bot) lien.href = "https://t.me/" + encodeURIComponent(r.bot);
  $("#tg-code").hidden = !r.jeton;
  $("#tg-auto").hidden = !r.auto_dispo || !!r.jeton;
  $("#tg-manuel").open = !r.auto_dispo && !r.jeton;
  const au = r.auto || {};
  if (au.message && (au.etat === "attente" || au.etat === "ok" || au.etat === "erreur" || au.etat === "expire")) $("#tg-auto-msg").textContent = au.message;
  clearTimeout(majTelegram.t);
  if (au.etat === "attente" && S.page === "reglages") majTelegram.t = setTimeout(async () => majTelegram(await api("telegram")), 2000);
  if (r.code) $("#tg-code-msg").textContent = `Dans Telegram, ouvre ton assistant (@${r.bot}) et envoie-lui ce message : /start ${r.code}  (valable 10 minutes)`;
  const z = $("#tg-comptes"); z.textContent = "";
  (r.comptes || []).forEach(c => {
    const l = document.createElement("div"); l.className = "bascule";
    const n = document.createElement("span"); n.textContent = "✓ " + (c.nom || c.id); l.appendChild(n);
    const b = document.createElement("button"); b.className = "btn danger"; b.textContent = "Retirer";
    b.onclick = async () => majTelegram(await api("telegram", { action: "retirer", id: c.id })); l.appendChild(b); z.appendChild(l);
  });
  ouiNon($("#tg-actif"), r.actif); ouiNon($("#tg-alertes"), r.alertes);
  clearTimeout(majTelegram.t); if (S.page === "reglages" && (r.code || r.message === "Connexion à Telegram…")) majTelegram.t = setTimeout(async () => majTelegram(await api("telegram")), 3000);
}
// ---- Outils MCP (9.6) : page dédiée ----
const MCP_ICONES = { consensus: "∑", memoire: "◎", fichiers: "▤", "pages-web": "⌁", heure: "◷", zapier: "⚡" };
// HAPPY comme serveur MCP (happy_serveur_mcp.py) : lecture seule, 127.0.0.1, jeton secret
let SMCP = null;
function majServeurMcp(r) {
  if (!r || r.dispo === false) { $("#smcp-actif").disabled = true; $("#smcp-msg").textContent = "Module absent de cette version."; return; }
  SMCP = r; if (r.message) $("#smcp-msg").textContent = r.message;
  else if (r.erreur) $("#smcp-msg").textContent = r.erreur;
  $("#smcp-val").textContent = r.actif ? `(127.0.0.1:${r.port})` : "";
  $("#smcp-actif").textContent = r.actif ? "Activé" : "Coupé"; $("#smcp-actif").classList.toggle("primaire", !!r.actif);
  $("#smcp-corps").hidden = !r.actif;
  const z = $("#smcp-outils"); z.textContent = "";
  for (const o of r.outils || []) {
    const b = mcpEl("button", "mcp-outil" + (o.actif ? " confiance" : ""), (o.actif ? "✓ " : "✕ ") + o.titre);
    b.title = o.actif ? "Proposé aux IA reliées : clique pour le couper" : "Coupé : clique pour le proposer";
    b.onclick = async () => majServeurMcp(await api("serveur_mcp", { action: "regler", cle: "outil", valeur: { nom: o.nom, actif: !o.actif } }));
    z.appendChild(b);
  }
  const c = r.configurations || {};
  $("#smcp-desktop").hidden = !c.claude_desktop;
  $("#smcp-journal").textContent = (r.journal || []).length
    ? "Dernières lectures : " + r.journal.slice(0, 5).map(e => `${e.quand} ${e.client} › ${e.outil}${e.ok ? "" : " (échec)"}`).join(" · ")
    : "Aucune lecture pour l'instant.";
}
async function copierServeurMcp(cle) {
  const c = (SMCP && SMCP.configurations) || {}; const v = c[cle]; if (!v) return;
  try { await navigator.clipboard.writeText(typeof v === "string" ? v : JSON.stringify(v, null, 2)); toast("Configuration copiée (elle contient ton jeton secret).", "info"); } catch {}
}
(() => {   // module : le DOM est déjà lu
  const b = $("#smcp-actif"); if (!b) return;
  b.onclick = async () => majServeurMcp(await api("serveur_mcp", { action: "regler", cle: "actif", valeur: !(SMCP && SMCP.actif) }));
  $("#smcp-jeton").onclick = async () => majServeurMcp(await api("serveur_mcp", { action: "regler", cle: "nouveau_jeton" }));
  $("#smcp-desktop").onclick = () => copierServeurMcp("claude_desktop");
  $("#smcp-code").onclick = () => copierServeurMcp("claude_code");
  $("#smcp-http").onclick = () => copierServeurMcp("http");
})();
// GitHub Manager (happy_github.py) : jeton chiffré, préparations à relire, publications avec ton « oui »
let GH = null;
async function ghRegler(cle, valeur) {
  const r = await api("github", { action: "regler", cle, valeur });
  if (r && r.message) $("#gh-msg").textContent = r.message;
  return r;
}
function majGithub(r) {
  if (!$("#gh-val")) return;
  if (!r || r.dispo === false) { $("#gh-msg").textContent = "GitHub Manager absent de cette version."; $("#gh-connexion").hidden = true; return; }
  GH = r;
  $("#gh-val").textContent = r.connecte ? `${r.login} (${r.source === "gh" ? "GitHub CLI" : "jeton " + (r.jeton_masque || "")})` : (r.erreur ? "erreur" : r.pseudo ? `lecture seule de ${r.pseudo} (connecte-le pour publier)` : "non connecté");
  if (r.erreur) $("#gh-msg").textContent = r.erreur;
  $("#gh-connexion").hidden = !!r.connecte && r.source === "jeton";
  $("#gh-deco").hidden = r.source !== "jeton";
  const au = r.auto || {};
  $("#gh-auto").hidden = r.auto_dispo === false;
  $("#gh-auto").disabled = !!au.actif;
  $("#gh-manuel").open = r.auto_dispo === false;
  if (au.message && (au.actif || au.ok || !r.connecte)) $("#gh-auto-msg").textContent = au.message;
  clearTimeout(majGithub.t);
  if (au.actif && S.page === "mcp") majGithub.t = setTimeout(async () => majGithub(await api("github")), 2000);
  $("#gh-prives").textContent = r.prives ? "Oui" : "Non"; $("#gh-prives").classList.toggle("primaire", !!r.prives);
  const z = $("#gh-prep"); z.textContent = "";
  for (const p of r.preparation || []) {
    const ligne = mcpEl("div", "bascule");
    const quoi = [...(p.fichiers || []), ...(p.metadonnees || [])].join(", ");
    ligne.appendChild(mcpEl("span", "", `En préparation · ${p.depot}${p.creer_depot ? " (à créer)" : ""} : ${quoi}`));
    const boutons = mcpEl("span", "");
    const voir = mcpEl("button", "btn", "Voir");
    voir.onclick = async () => { const x = await api("github", { action: "regler", cle: "voir", valeur: p.depot }); const d = $("#gh-diff"); d.textContent = (x && x.message) || ""; d.hidden = false; };
    const retirer = mcpEl("button", "btn danger", "Abandonner");
    retirer.onclick = async () => { await ghRegler("retirer", p.depot); $("#gh-diff").hidden = true; majGithub(await api("github")); };
    boutons.append(voir, retirer); ligne.appendChild(boutons); z.appendChild(ligne);
  }
  if ((r.preparation || []).length) z.appendChild(mcpEl("p", "sous", "Pour mettre en ligne, dis à HAPPY « publie sur GitHub » : il te décrit exactement ce qui part et attend ton « oui »."));
  $("#gh-journal").textContent = (r.journal || []).length
    ? "Publications : " + r.journal.slice(0, 5).map(e => `n°${e.numero} ${e.depot} (${e.etat === "publiee" ? "publiée" : e.etat === "annulee" ? "annulée" : e.etat})`).join(" · ")
    : "";
}
(() => {
  const ok = $("#gh-ok"); if (!ok) return;
  ok.onclick = async () => { const v = $("#gh-jeton").value.trim(); if (!v) return; const r = await ghRegler("jeton", v); if (r && r.ok) $("#gh-jeton").value = ""; majGithub(await api("github")); };
  $("#gh-auto").onclick = async () => { const r = await ghRegler("connecter_auto"); if (r && r.message) $("#gh-auto-msg").textContent = r.message; majGithub(await api("github")); };
  $("#gh-deco").onclick = async () => { await ghRegler("deconnecter"); majGithub(await api("github")); };
  $("#gh-prives").onclick = async () => { await ghRegler("prives", !(GH && GH.prives)); majGithub(await api("github")); };
})();
function mcpEl(tag, cls, texte) { const e = document.createElement(tag); if (cls) e.className = cls; if (texte !== undefined) e.textContent = texte; return e; }
async function mcpAction(corps) { const r = await api("mcp", corps); $("#mcp-msg").textContent = (r && r.message) || ""; majMcp(r, true); return r; }
function mcpBadge(texte, cls) { return mcpEl("span", "mcp-badge" + (cls ? " " + cls : ""), texte); }
function majMcp(r, garderTexte) {
  if (!r) return;
  if (r.dispo === false) { $("#mcp-etat").textContent = "Module MCP absent de cette version."; return; }
  const serveurs = r.serveurs || [];
  const prets = serveurs.filter(s => s.etat === "prêt");
  const outils = prets.reduce((n, s) => n + (s.outils_detail || []).length, 0);
  const libres = prets.reduce((n, s) => n + (s.outils_detail || []).filter(o => o.confiance || o.integre).length, 0);
  $("#mcp-n-prets").textContent = `${prets.length}/${serveurs.filter(s => s.active).length}`;
  $("#mcp-n-outils").textContent = outils; $("#mcp-n-libres").textContent = libres;
  $("#mcp-etat").textContent = [!r.node ? "Node.js n'est pas installé : les serveurs « npx » ne démarreront pas." : "", !r.uv ? "uv n'est pas installé : les serveurs « uvx » ne démarreront pas." : ""].filter(Boolean).join(" ");
  const z = $("#mcp-serveurs"); z.textContent = "";
  if (!serveurs.length) z.appendChild(mcpEl("div", "mcp-vide", "Aucun serveur pour l'instant. Choisis un outil dans le catalogue à droite."));
  serveurs.forEach(s => {
    const classe = !s.active ? "off" : s.etat === "prêt" ? "pret" : s.etat === "démarrage" ? "demarrage" : "erreur";
    const carte = mcpEl("div", "mcp-serveur " + classe);
    const tete = mcpEl("div", "mcp-s-tete"); tete.appendChild(mcpEl("span", "mcp-point"));
    const nom = mcpEl("div", "mcp-s-nom"); nom.appendChild(mcpEl("b", "", s.nom)); nom.appendChild(mcpEl("small", "", s.titre || s.source || "")); tete.appendChild(nom);
    const badges = mcpEl("div", "mcp-badges");
    if (s.integre) badges.appendChild(mcpBadge("intégré", "ok"));
    if (s.distant) badges.appendChild(mcpBadge("téléphone", "tel"));
    if (!s.active) badges.appendChild(mcpBadge("désactivé"));
    if (s.prerequis && ((s.prerequis === "Node.js" && !r.node) || (s.prerequis === "uv" && !r.uv))) badges.appendChild(mcpBadge(s.prerequis + " manquant", "alerte"));
    tete.appendChild(badges); carte.appendChild(tete);
    const detail = s.outils_detail || [];
    const etatTexte = !s.active ? "Désactivé : ses outils ne sont pas proposés à HAPPY." : s.etat === "prêt" ? `${detail.length} outil${detail.length > 1 ? "s" : ""} disponible${detail.length > 1 ? "s" : ""}` : s.etat === "démarrage" ? "Démarrage…" : (s.erreur || s.etat);
    carte.appendChild(mcpEl("div", "mcp-s-etat" + (classe === "erreur" ? " ko" : ""), etatTexte));
    if (detail.length) {
      const liste = mcpEl("div", "mcp-outils"); const max = carte.dataset.tout ? detail.length : 10;
      const dessiner = tout => {
        liste.textContent = "";
        detail.slice(0, tout ? detail.length : 10).forEach(o => {
          const b = mcpEl("button", "mcp-outil" + (o.integre ? " integre" : o.confiance ? " confiance" : ""), (o.integre ? "◆ " : o.confiance ? "✓ " : "") + o.nom);
          b.title = (o.description ? o.description + "\n\n" : "") + (o.integre ? "Lecture intégrée : jamais de confirmation." : o.confiance ? "En confiance : s'exécute sans te demander. Clique pour qu'il te soit de nouveau demandé." : "Te sera demandé à chaque fois. Clique pour lui faire confiance.");
          if (!o.integre) b.onclick = () => mcpAction({ action: "confiance", nom: s.nom, outil: o.nom, valeur: !o.confiance });
          liste.appendChild(b);
        });
        if (!tout && detail.length > 10) { const p = mcpEl("button", "mcp-outil plus", `+${detail.length - 10}`); p.title = "Voir tous les outils"; p.onclick = () => dessiner(true); liste.appendChild(p); }
      };
      dessiner(max > 10); carte.appendChild(liste);
    }
    const actions = mcpEl("div", "mcp-s-actions");
    const btn = (texte, cls, corps, titre) => { const b = mcpEl("button", "btn pt" + (cls ? " " + cls : ""), texte); if (titre) b.title = titre; b.onclick = () => mcpAction(corps); return b; };
    actions.appendChild(btn(s.active ? "Désactiver" : "Activer", s.active ? "" : "primaire", { action: "regler", nom: s.nom, cle: "active", valeur: !s.active }));
    actions.appendChild(btn(s.distant ? "Téléphone : autorisé" : "Téléphone : non", s.distant ? "mcp-tel-on" : "", { action: "regler", nom: s.nom, cle: "distant", valeur: !s.distant }, "Utilisable depuis le téléphone et Telegram"));
    if (!s.integre) actions.appendChild(btn("Retirer", "danger", { action: "retirer", nom: s.nom }));
    carte.appendChild(actions); z.appendChild(carte);
  });
  const cat = $("#mcp-catalogue"); cat.textContent = "";
  (r.modeles || []).forEach(m => {
    const b = mcpEl("button", "mcp-modele"); b.disabled = !!m.present;
    b.appendChild(mcpEl("span", "mcp-icone", MCP_ICONES[m.id] || "⬡"));
    const t = mcpEl("span", "mcp-m-texte"); t.appendChild(mcpEl("b", "", m.titre)); t.appendChild(mcpEl("small", "", m.aide));
    const bd = mcpEl("span", "mcp-badges");
    if (m.present) bd.appendChild(mcpBadge("déjà ajouté", "ok"));
    else if (m.prerequis) bd.appendChild(mcpBadge(m.prerequis + ((m.prerequis === "Node.js" ? r.node : r.uv) ? "" : " à installer"), (m.prerequis === "Node.js" ? r.node : r.uv) ? "" : "alerte"));
    if (m.demande === "url") bd.appendChild(mcpBadge("adresse secrète"));
    if (m.demande === "dossier") bd.appendChild(mcpBadge("un dossier"));
    if (bd.childNodes.length) t.appendChild(bd);
    b.appendChild(t);
    b.onclick = () => m.demande ? ouvrirFormulaireMcp(m) : mcpAction({ action: "ajouter", source: m.id });
    cat.appendChild(b);
  });
  afficherAttenteMcp(r.attente);
  if (!garderTexte && document.activeElement !== $("#mcp-config")) $("#mcp-config").value = r.config || "";
  majMcp.exemple = r.exemple;
  clearTimeout(majMcp.t); if (S.page === "mcp" && serveurs.some(s => s.active && s.etat === "démarrage")) majMcp.t = setTimeout(async () => majMcp(await api("mcp"), true), 2500);
}
function ouvrirFormulaireMcp(m) {
  const f = $("#mcp-formulaire"); f.hidden = false; f.dataset.modele = m.id;
  $("#mcp-form-titre").textContent = m.titre; $("#mcp-aide-modele").textContent = m.aide;
  const v = $("#mcp-valeur"); v.value = "";
  v.type = m.demande === "url" ? "password" : "text";
  v.placeholder = m.demande === "url" ? "Adresse de connexion (https://…)" : "Dossier autorisé, par exemple C:\\Users\\toi\\Documents\\Notes";
  f.scrollIntoView({ block: "nearest", behavior: "smooth" }); v.focus();
}
function afficherAttenteMcp(a) {
  const z = $("#mcp-attente"); if (!z) return;
  const actif = !!(a && a.outil);
  z.hidden = !actif; $("#nav-mcp").classList.toggle("cache", !actif);
  if (actif) $("#mcp-attente-texte").textContent = `« ${a.outil} » du serveur « ${a.serveur} » avec ${JSON.stringify(a.arguments || {}).slice(0, 220)}`;
}
let CATALOGUE_OUTILS = { outils: [], permissions: { denied: [], grants: [], temporary: [] } };
const ROLES_OUTILS = { owner: "propriétaire", guest: "invité", remote: "téléphone", agent: "agent" };
const RISQUES_OUTILS = { read: "lecture", write: "écriture", action: "action", critical: "sensible", unknown: "inconnu" };
async function chargerOutilsPermissions() {
  const r = await api("outils"); if (!r) return;
  CATALOGUE_OUTILS = r; afficherOutilsPermissions();
}
function afficherOutilsPermissions() {
  const zone = $("#outils-catalogue"); if (!zone) return;
  const role = $("#outils-role").value, q = $("#outils-recherche").value.trim().toLocaleLowerCase(HappyLangue.code());
  const permissions = CATALOGUE_OUTILS.permissions || {}, denied = permissions.denied || [];
  const grants = permissions.grants || [], temporaires = permissions.temporary || [];
  const liste = (CATALOGUE_OUTILS.outils || []).filter(o => !q || `${o.nom} ${HappyLangue.t(o.description)} ${HappyLangue.t(RISQUES_OUTILS[o.risque] || o.risque)}`.toLocaleLowerCase(HappyLangue.code()).includes(q));
  $("#outils-compteur").textContent = `${liste.length} outil(s) affiché(s) sur ${(CATALOGUE_OUTILS.outils || []).length}.`;
  zone.textContent = "";
  for (const outil of liste) {
    const refuse = denied.some(r => r.role === role && r.tool === outil.nom);
    const accorde = [...grants].reverse().find(r => r.role === role && r.tool === outil.nom);
    const temporaire = temporaires.find(r => r.role === role && r.tool === outil.nom);
    const ligne = document.createElement("div"); ligne.className = "outil-permission";
    const infos = document.createElement("div"); infos.className = "outil-permission-infos";
    const titre = document.createElement("b"); titre.textContent = outil.nom; titre.setAttribute("translate", "no");
    const risque = document.createElement("span"); risque.className = `outil-risque risque-${outil.risque}`; risque.textContent = RISQUES_OUTILS[outil.risque] || outil.risque;
    const description = document.createElement("small"); description.textContent = outil.description || "Aucune description.";
    const etat = document.createElement("small");
    etat.textContent = refuse ? `Bloqué pour ${ROLES_OUTILS[role]}.` : temporaire
      ? `Accès temporaire jusqu'au ${new Date(temporaire.expires * 1000).toLocaleString(HappyLangue.locale())}.`
      : accorde ? `Règle explicite : ${RISQUES_OUTILS[accorde.access] || accorde.access}.` : "Politique par défaut.";
    infos.append(titre, risque, description, etat);
    const bouton = document.createElement("button"); bouton.className = refuse ? "btn" : "btn danger";
    bouton.textContent = refuse ? "Rétablir défaut" : "Refuser";
    bouton.onclick = () => modifierPermissionOutil(outil.nom, role, refuse ? "retablir" : "refuser");
    ligne.append(infos, bouton); zone.appendChild(ligne);
  }
}
async function modifierPermissionOutil(outil, role, action) {
  const libelle = action === "refuser" ? `Refuser « ${outil} » au profil ${ROLES_OUTILS[role]} ?`
    : `Supprimer la règle particulière de « ${outil} » pour ${ROLES_OUTILS[role]} et rétablir les règles par défaut ?`;
  if (!confirm(libelle)) return;
  const r = await api("permissions/outils", { outil, role, action });
  if (r) { CATALOGUE_OUTILS = r; $("#outils-msg").textContent = r.message || ""; afficherOutilsPermissions(); }
}
// ---- IA maison : l'IA propre à HAPPY, créée de zéro ----
function majModele(r) {
  if (!r) return;
  if (r.dispo === false) { $("#mo-etat").textContent = "Module absent de cette version."; return; }
  if (document.activeElement !== $("#mo-mode")) $("#mo-mode").value = r.mode;
  if (!$("#mo-heure").options.length) for (let h = 0; h < 24; h++) $("#mo-heure").add(new Option(`${h} h`, h));
  if (document.activeElement !== $("#mo-heure")) $("#mo-heure").value = r.heure;
  const f = r.fiabilite || {}, m = r.modele;
  const lignes = [`Carnet : ${r.carnet} échange(s) gardé(s) · ${r.exemples} exemple(s) utilisables, dont ${r.examen} réservés à l'examen`
    + (r.repartition && r.repartition.length ? `\nCe qu'elle apprend : ${r.repartition.map(([n, c]) => `${n === "aucun" ? "conversation (pas une commande)" : n} ×${c}`).join(", ")}` : "")];
  if (m && r.installation.calcul) lignes.push(`Entraînement sur : ${r.installation.calcul}`);
  lignes.push(m ? `IA maison en service : version ${m.version} · ${(m.parametres || 0).toLocaleString(HappyLangue.locale())} paramètres (${m.taille}, calculé sur ${m.appareil === "cuda" ? "la carte graphique" : "le processeur"})`
      + (m.examen ? ` · examen ${m.examen}` : "")
    : (r.installation.prete ? `Entraînement installé (calcul sur : ${r.installation.calcul || "?"}). L'IA maison n'est pas encore née : il faut environ 25 exemples dans le carnet. Utilise HAPPY normalement, elle apprendra la nuit suivante.`
                            : "L'IA maison n'est pas encore née. Clique sur « Installer l'entraînement » (PyTorch, ≈ 3 Go, une seule fois)."));
  if (f.n) lignes.push(`Observation : ${f.justes}/${f.n} bonnes réponses · quand elle est sûre d'elle : ${f.surs_justes}/${f.surs}`
      + (f.precision_surs != null ? ` (${Math.round(f.precision_surs * 100)} %)` : ""));
  lignes.push(r.pret ? `Elle n'agit pas encore : ${r.pret}.` : (r.mode === "actif" ? `Elle agit seule pour : ${(r.autonomes || []).join(", ") || "aucun outil pour l'instant"}.` : "Prête à passer en mode actif."));
  if (r.actions && r.actions.n) lignes.push(`Commandes exécutées par l'IA maison : ${r.actions.n} · corrigées par toi : ${r.actions.erreurs}`);
  $("#mo-etat").textContent = lignes.join("\n");
  $("#mo-msg").textContent = r.message || (r.installation.en_cours ? "Installation en cours…" : "");
  const ag = r.agent || {};
  $("#mo-synth").textContent = `${r.synthetiques || 0} exemple(s) fabriqué(s) par l'IA professeur, utilisés seulement pour l'apprentissage (jamais pour l'examen).`
    + ((r.faibles || []).length ? `\nOutils qu'elle devine mal, travaillés en priorité : ${r.faibles.join(", ")}.` : "");
  $("#mo-agent").textContent = ag.dispo === false ? "Modèle de l'agent indisponible dans cette version."
    : `${ag.transitions_reussies || 0} transition(s) positives · ${ag.abstentions_apprises || 0} abstention(s) apprise(s) · ${ag.echecs_moteurs || 0} échec(s) moteur · ${ag.echecs_actions || 0} clic(s) en échec · ${ag.exemples_synthetiques || 0} variante(s) synthétique(s) · ` + (ag.pret ? `modèle en service ${ag.version || ""}${ag.examen ? " · examen réel " + ag.examen : ""}`
      : ag.en_cours ? "entraînement en cours…" : "pas encore validé (règles locales utilisées)") + (ag.erreur ? `\nDernier souci : ${ag.erreur}` : "")
      + (ag.moteurs_ignores_appris?.length ? `\nÉvitera les CAPTCHA répétés sur : ${ag.moteurs_ignores_appris.join(", ")}.` : "");
  $("#mo-agent-simulation").textContent = (ag.simulation || {}).message || "";
  $("#mo-agent-entrainer").disabled = !!ag.en_cours;
  $("#mo-agent-synthetiser").disabled = !!((ag.simulation || {}).en_cours) || !!ag.en_cours;
  $("#mo-installer").hidden = r.installation.prete; $("#mo-installer").disabled = r.installation.en_cours;
  $("#mo-entrainer").hidden = !r.installation.prete || r.en_cours; $("#mo-arreter").hidden = !r.en_cours;
  $("#mo-revenir").hidden = !(r.historique || []).filter(h => h.promu).length || (r.historique || []).filter(h => h.promu).length < 2;
  const z = $("#mo-hist"); z.innerHTML = "";
  (r.historique || []).forEach(h => {
    const l = document.createElement("div"); l.className = "sous";
    l.textContent = h.ok ? `${h.date} · ${h.exemples} exemples · examen ${h.examen}` + (h.ancien ? ` (ancien ${h.ancien})` : "") + (h.promu ? " · mis en service" : " · écarté") + (h.duree_s ? ` · ${Math.round(h.duree_s / 60)} min` : "")
                         : `${h.date} · ${h.message}`;
    z.appendChild(l);
  });
  clearTimeout(majModele.t); if ((r.en_cours || r.installation.en_cours || (r.agent || {}).en_cours || ((r.agent || {}).simulation || {}).en_cours) && S.page === "maison") majModele.t = setTimeout(async () => majModele(await api("modele")), 5000);
}
function initModele() {
  const mo = c => api("modele", c).then(majModele);
  $("#mo-mode").onchange = e => mo({ action: "regler", cle: "mode", valeur: e.target.value });
  $("#mo-heure").onchange = e => mo({ action: "regler", cle: "heure", valeur: parseInt(e.target.value, 10) });
  $("#mo-installer").onclick = () => { if (confirm("Installer l'environnement d'entraînement (Python + PyTorch, ≈ 3 Go) dans ton dossier .happy ?")) mo({ action: "installer" }); };
  $("#mo-entrainer").onclick = () => mo({ action: "entrainer" });
  $("#mo-arreter").onclick = () => mo({ action: "arreter" });
  $("#mo-synthetiser").onclick = () => mo({ action: "synthetiser" });
  $("#mo-agent-entrainer").onclick = () => mo({ action: "entrainer_agent" });
  $("#mo-agent-synthetiser").onclick = () => mo({ action: "simuler_agent" });
  $("#mo-agent-diagnostic").onclick = async () => {
    const bouton = $("#mo-agent-diagnostic"), zone = $("#mo-agent-diagnostic-rapport");
    bouton.disabled = true; $("#mo-agent-diagnostic-etat").textContent = "Analyse des journaux locaux…";
    try {
      const r = await api("navigateur", { action: "diagnostic" });
      if (!r || !r.ok) throw new Error(r?.rapport || "HAPPY n'a pas pu lire son journal de navigation.");
      zone.textContent = r.rapport || "Aucune donnée de diagnostic disponible.";
      zone.hidden = false; $("#mo-agent-diagnostic-copier").disabled = !zone.textContent;
      $("#mo-agent-diagnostic-etat").textContent = "Rapport généré sur ce PC ; aucune IA en ligne n'a été appelée.";
    } catch (e) {
      $("#mo-agent-diagnostic-etat").textContent = String(e?.message || e);
    } finally { bouton.disabled = false; }
  };
  $("#mo-agent-diagnostic-copier").onclick = async () => {
    try { await navigator.clipboard.writeText($("#mo-agent-diagnostic-rapport").textContent); $("#mo-agent-diagnostic-etat").textContent = "Rapport copié."; }
    catch { $("#mo-agent-diagnostic-etat").textContent = "Copie impossible : sélectionne le rapport puis fais Ctrl+C."; }
  };
  $("#mo-revenir").onclick = () => { if (confirm("Remettre en service la version précédente de l'IA maison ?")) mo({ action: "revenir" }); };
}
// ---- HAPPY-DEV : sa propre fenêtre (dev.html) ----
function majDev(r) {
  if (!r) return;
  $("#rg-dev").hidden = r.dispo === false;                                      // réservé au créateur, comme l'analyse du réseau : sinon même le réglage disparaît
  document.body.classList.toggle("dev-bientot", r.dispo === false);             // les utilisateurs : l'onglet, et l'écran « En cours de développement » sans aucun bouton
  document.body.classList.toggle("dev-actif", !!r.actif);                       // coque.css : l'onglet du haut remplace Atelier et Projets dans le menu
  $("#nav-dev").hidden = !r.actif; ouiNon($("#dv-actif"), r.actif);
  const c = window.HAPPY.coque; if (c && r.dispo === false) c.devFermer(); else if (c && c.etat() === "dev") r.actif ? c.devPret() : c.allerA("repos");
}
function initDev() {
  $("#nav-dev").onclick = async () => { const r = await api("dev", { action: "regler", cle: "ouvrir" }); if (r && r.ok && !r.ouvert) window.open("dev.html", "happy-dev"); else if (r && !r.ok) toast(r.message, "alerte"); };
  $("#dv-actif").onclick = async () => { await api("dev", { action: "regler", cle: "actif", valeur: !$("#dv-actif").dataset.v }); majDev(await api("dev")); };
  api("dev").then(majDev);
  document.addEventListener("happy:flux", ev => { if (ev.detail?.type === "reseau" && ev.detail.maj) api("dev").then(majDev); });      // le créateur vient d'être reconnu, ou la session se referme
}
// ---- HUD holographique ----
function majHud(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#hu-actif"), r.actif); ouiNon($("#hu-transp"), r.transparent); ouiNon($("#hu-compact"), r.compact);
  const ark = r.forme === "reacteur"; $("#hu-forme").value = r.forme; $("#hu-reacteur").value = r.taille_reacteur;
  for (const id of ["#hu-reacteur-l", "#hu-reacteur-aide"]) $(id).hidden = !ark;
  for (const id of ["#hu-compact-l", "#hu-transp-l"]) $(id).hidden = ark;
  $("#hu-opacite-l").hidden = ark || !r.transparent; $("#hu-opacite").value = r.opacite; $("#hu-opacite-val").textContent = r.opacite + " %";
  $("#hu-info").textContent = r.application ? "" : "· seulement dans l'application";
}
// ---- HAPPY pilote le PC (souris et clavier) ----
function majCopilote(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#co-actif"), r.active); $("#co-info").textContent = r.raison ? "· " + r.raison : ""; $("#co-essai").disabled = !r.possible || r.en_cours;
}
function initCopilote() {
  $("#co-actif").onclick = () => api("copilote", { action: "regler", cle: "active", valeur: !$("#co-actif").dataset.v }).then(majCopilote);
  $("#co-essai").onclick = async () => {
    const zone = $("#co-essai-liste"); zone.textContent = ""; $("#co-essai").disabled = true;
    $("#co-essai-etat").textContent = "J'ouvre le Bloc-notes : ne touche à rien quelques secondes…";
    const r = await api("copilote", { action: "regler", cle: "essai" }); $("#co-essai").disabled = false;
    const lignes = (r && r.essai) || [];
    $("#co-essai-etat").textContent = lignes.length && lignes.every(l => l.ok) ? "Tout marche. Tu peux fermer la page d'essai sans l'enregistrer." : "Quelque chose ne marche pas sur ce PC.";
    for (const l of lignes) { const p = document.createElement("p"); p.className = "sous"; p.textContent = (l.ok ? "✓ " : "✗ ") + HappyLangue.t(l.nom) + (l.detail ? " · " + l.detail : ""); zone.appendChild(p); }
  };
}
function majHologramme(r) {
  if (!r || r.dispo === false) return;
  $("#ho-val").textContent = r.ouvert ? "· ouvert" : "";
  const vues = [["Atelier", r.mesures && r.mesures.atelier], ["Terre", r.mesures && r.mesures.terre]].filter(v => v[1]);
  $("#ho-mesures").textContent = vues.length ? "Fluidité mesurée sur ce PC : " + vues.map(([nom, m]) => `${nom}, ${m.moyenne} images par seconde (au plus bas ${m.bas})`).join(" ; ") + "."
    : "Fluidité : ouvre l'hologramme une minute, HAPPY mesurera les images par seconde sur ce PC.";
  if (document.activeElement !== $("#ho-cameras")) $("#ho-cameras").value = (r.cameras_brut || []).map(c => `${c.nom} | ${c.url}`).join("\n");
}
function initHologramme() {
  initHologrammes({ api, toast, modale, eco: () => economie.actif });
  $("#ho-ouvrir").onclick = () => api("envoyer", { texte: "affiche l'hologramme" });
  $("#ho-dossier").onclick = () => api("hologramme", { action: "regler", cle: "ouvrir_dossier" });
  $("#ho-cameras-ok").onclick = async () => {
    const liste = $("#ho-cameras").value.split("\n").map(l => l.split("|").map(x => x.trim())).filter(x => x[1] || /^(rtsp|https?):/.test(x[0]))
      .map(x => x[1] ? { nom: x[0], url: x[1] } : { nom: "", url: x[0] });
    majHologramme(await api("hologramme", { action: "regler", cle: "cameras", valeur: liste })); toast("Caméras enregistrées.", "info");
  };
}
function initHud() {
  const hu = c => api("hud_reglages", c).then(majHud);
  $("#hu-actif").onclick = () => hu({ action: "regler", cle: "actif", valeur: !$("#hu-actif").dataset.v });
  $("#hu-forme").onchange = e => hu({ action: "regler", cle: "forme", valeur: e.target.value });
  $("#hu-reacteur").onchange = e => hu({ action: "regler", cle: "taille_reacteur", valeur: e.target.value });
  $("#hu-transp").onclick = () => hu({ action: "regler", cle: "transparent", valeur: !$("#hu-transp").dataset.v });
  $("#hu-compact").onclick = () => hu({ action: "regler", cle: "compact", valeur: !$("#hu-compact").dataset.v });
  $("#hu-opacite").oninput = e => { $("#hu-opacite-val").textContent = e.target.value + " %"; };
  $("#hu-opacite").onchange = e => hu({ action: "regler", cle: "opacite", valeur: +e.target.value });
}
// ---- Dossier « À retenir » ----
function majConnaissances(r) {
  if (!r || r.dispo === false) return;
  $("#kn-val").textContent = `· ${r.fichiers} fichier(s)`;
  $("#kn-etat").textContent = (r.fichiers ? `HAPPY a lu ${r.fichiers} fichier(s) (${r.passages} passages) : ${r.liste.slice(0, 6).join(", ")}${r.fichiers > 6 ? "…" : ""}.`
    : "Dépose dans ce dossier ce que HAPPY doit savoir (fiches, emploi du temps, notes…) : il s'en servira tout seul pour te répondre.")
    + (r.non_lus && r.non_lus.length ? ` Non lisibles : ${r.non_lus.join(", ")}.` : "") + ` Dossier : ${r.dossier}`;
}
function initConnaissances() {
  $("#kn-ouvrir").onclick = () => api("connaissances", { action: "regler", cle: "ouvrir" }).then(majConnaissances);
  $("#kn-maj").onclick = () => { $("#kn-etat").textContent = "Lecture du dossier…"; api("connaissances", { action: "regler", cle: "actualiser" }).then(majConnaissances); };
}
// ---- Notes de cours, protocole sécurité, veilles, agent navigateur (5.5) ----
function majNotes(r) {
  if (!r || r.dispo === false) return;
  $("#no-val").textContent = r.actif ? `· en cours : ${r.sujet} (${r.minutes} min)` : "";
  $("#no-go").textContent = r.actif ? "Arrêter" : "Démarrer"; $("#no-go").dataset.actif = r.actif ? "1" : "";
}
function majSecurite(r) {
  if (!r || r.dispo === false) return;
  $("#se-p-val").textContent = r.arme ? "· ACTIF" : ""; $("#se-p-val").style.color = r.arme ? "var(--red)" : "";
  $("#se-p-arme").textContent = r.arme ? "Désactiver" : "Activer"; $("#se-p-arme").dataset.v = r.arme ? "1" : "";
  ouiNon($("#se-p-verrou"), r.verrouiller); ouiNon($("#se-p-photo"), r.photo); ouiNon($("#se-p-webcam"), r.webcam);
  if (r.message) $("#se-p-etat").textContent = r.message;
}
function majVeille(r) {
  if (!r || r.dispo === false) return;
  const actives = (r.veilles || []).filter(v => v.actif), z = $("#ve-liste"); z.textContent = "";
  $("#ve-val").textContent = actives.length ? `· ${actives.length} active(s)` : "";
  (r.veilles || []).slice(0, 8).forEach(v => {
    const l = document.createElement("div"); l.className = "bascule";
    const t = document.createElement("span"); t.className = "sous";
    t.textContent = (v.actif ? "👁 " : "✓ ") + v.sujet + (v.condition ? " — " + v.condition : "") + (v.etat ? ` (${v.etat})` : "");
    l.appendChild(t);
    if (v.actif) { const b = document.createElement("button"); b.className = "btn danger"; b.textContent = "Arrêter";
      b.onclick = () => api("veille", { action: "regler", cle: "arreter", valeur: v.id }).then(majVeille); l.appendChild(b); }
    z.appendChild(l);
  });
}
function initVague4() {
  $("#no-go").onclick = () => api("notes", { action: "regler", cle: $("#no-go").dataset.actif ? "arreter" : "demarrer", valeur: $("#no-go").dataset.actif ? "" : (prompt("Sujet du cours ?", "") || "") }).then(majNotes);
  $("#no-ouvrir").onclick = () => api("notes", { action: "regler", cle: "ouvrir" });
  const se = c => api("securite", c).then(majSecurite);
  $("#se-p-arme").onclick = () => se({ action: "regler", cle: "arme", valeur: !$("#se-p-arme").dataset.v });
  $("#se-p-verrou").onclick = () => se({ action: "regler", cle: "verrouiller", valeur: !$("#se-p-verrou").dataset.v });
  $("#se-p-photo").onclick = () => se({ action: "regler", cle: "photo", valeur: !$("#se-p-photo").dataset.v });
  $("#se-p-webcam").onclick = () => se({ action: "regler", cle: "webcam", valeur: !$("#se-p-webcam").dataset.v });
  setInterval(async () => { if (S.page === "reglages" && !document.hidden) { majNotes(await api("notes")); majSecurite(await api("securite")); } }, 4000);
}
// ---- Personnalité et mode coach ----
function majPersonnalite(r) {
  if (!r || r.dispo === false) return;
  if (document.activeElement !== $("#pe-humour")) $("#pe-humour").value = r.humour;
  ouiNon($("#pe-coach"), r.coach);
  const iv = $("#pe-intervalle"); if (document.activeElement !== iv) { if (![...iv.options].some(o => +o.value === r.intervalle)) iv.add(new Option(`${r.intervalle} min`, r.intervalle)); iv.value = String(r.intervalle); }
}
function initPersonnalite() {
  const pe = c => api("personnalite", c).then(majPersonnalite);
  $("#pe-humour").onchange = e => pe({ action: "regler", cle: "humour", valeur: e.target.value });
  $("#pe-coach").onclick = () => pe({ action: "regler", cle: "coach", valeur: !$("#pe-coach").dataset.v });
  $("#pe-intervalle").onchange = e => pe({ action: "regler", cle: "intervalle", valeur: parseInt(e.target.value, 10) });
}
// ---- réseaux sociaux : HAPPY prépare, tu valides ----
// ---------- 6.0 : mini-applis ----------
const AP = { liste: [], ouverte: "" };
async function chargerApplis(ouvrir) {
  const r = await api("applis"); if (!r || !r.dispo) return; AP.liste = r.applis; dessinerMoteurs(r.moteurs);
  $("#ap-compteur").textContent = `${r.applis.length} / ${r.max}`;
  const z = $("#ap-liste"); z.innerHTML = "";
  for (const a of r.applis) {
    const el = document.createElement("div"); el.className = "ap-item" + (a.id === AP.ouverte ? " actif" : "");
    el.innerHTML = `<b></b><small></small>`; el.querySelector("b").textContent = a.titre; el.querySelector("small").textContent = a.description;
    el.onclick = () => ouvrirAppli(a.id); z.appendChild(el);
  }
  if (ouvrir) ouvrirAppli(ouvrir); else if (!AP.ouverte && r.applis.length) ouvrirAppli(r.applis[0].id);
}
function dessinerMoteurs(liste) {
  const z = $("#ap-moteurs"); if (!z || !Array.isArray(liste)) return; z.innerHTML = "";
  $("#ap-moteurs-etat").textContent = liste.some(m => m.pret) ? "· " + liste.filter(m => m.pret).map(m => m.nom).join(", ") : "· aucun (Groq seul)";
  for (const m of liste) {
    const el = document.createElement("div"); el.className = "ap-moteur";
    el.innerHTML = `<b></b> <small></small><p class="sous"></p><span class="rangee" style="gap:6px;padding:0"><input class="champ" type="password" autocomplete="off"><button class="btn pt">Enregistrer</button><button class="btn pt">Retirer</button></span>`;
    el.querySelector("b").textContent = m.nom;
    el.querySelector("small").textContent = m.pret ? `prêt · ${m.modele}` : "non configuré";
    el.querySelector("p").textContent = m.erreur ? "⚠ Dernier échec : " + m.erreur : m.aide;
    if (m.erreur) el.querySelector("p").style.color = "var(--amber)";
    const champ = el.querySelector("input"); champ.placeholder = m.pret ? "Clé enregistrée (colle une nouvelle clé pour la changer)" : "Colle la clé ici";
    const [ok, retirer] = el.querySelectorAll("button");
    const envoyer = async cle => { ok.disabled = true; const r = await api("applis", { action: "regler", cle: "moteur", valeur: { moteur: m.id, cle } }); ok.disabled = false;
      if (r) { toast(r.message, r.ok ? "info" : "erreur"); dessinerMoteurs(r.moteurs); } };
    ok.onclick = () => { const c = champ.value.trim(); if (c) envoyer(c); };
    retirer.onclick = () => envoyer(""); retirer.hidden = !m.pret;
    z.appendChild(el);
  }
}
function ouvrirAppli(id) {
  const a = AP.liste.find(x => x.id === id); if (!a) return;
  AP.ouverte = id; $("#ap-titre").textContent = a.titre; $("#ap-outils").hidden = false; AP.erreur = ""; $("#ap-erreur").hidden = true;
  $("#ap-cadre").src = "/appli/" + id + "?v=" + Date.now();
  $$(".ap-item").forEach((el, i) => el.classList.toggle("actif", AP.liste[i] && AP.liste[i].id === id));
}
// 10.2 : HAPPY essaie une appli avant de la montrer. Elle tourne dans un petit cadre visible (caché, le navigateur
// arrêterait ses animations et on ne pourrait rien conclure), dans le même bac à sable que les autres.
function essayerAppli(jeton) {
  const dire = rapport => api("applis", { action: "regler", cle: "essai", valeur: { jeton, rapport } });
  $("#ap-essai")?.remove();
  const boite = document.createElement("div"); boite.id = "ap-essai"; boite.className = "ap-essai"; boite.setAttribute("aria-hidden", "true");
  boite.innerHTML = `<p>HAPPY essaie l'appli…</p><div><iframe sandbox="allow-scripts allow-forms" referrerpolicy="no-referrer" tabindex="-1"></iframe></div>`;
  const cadre = boite.querySelector("iframe");
  const finir = () => { clearTimeout(limite); removeEventListener("message", recevoir); boite.remove(); };
  const recevoir = e => { if (e.source !== cadre.contentWindow || !e.data || e.data.jarvis !== "essai") return; dire(e.data.rapport); finir(); };
  const limite = setTimeout(finir, 16000);
  addEventListener("message", recevoir);
  cadre.src = "/appli/" + encodeURIComponent(jeton); document.body.appendChild(boite); dire(null);
}
function montrerErreurAppli(texte, phrase) {
  if (AP.erreur) return;
  AP.erreur = texte; $("#ap-erreur-debut").textContent = phrase; $("#ap-erreur-texte").textContent = phrase.endsWith(":") ? texte : ""; $("#ap-erreur").hidden = false;
}
function initApplis() {
  $("#ap-creer").onclick = async () => { const d = $("#ap-description").value.trim(); if (!d) return;
    $("#ap-creer").disabled = true; $("#ap-msg").textContent = "HAPPY écrit ton appli, l'essaie et la corrige au besoin… (1 à 3 minutes)";
    const r = await api("applis", { action: "regler", cle: "creer", valeur: { description: d } }); $("#ap-creer").disabled = false;
    $("#ap-msg").textContent = r ? r.message : "Erreur."; if (r && r.id) { $("#ap-description").value = ""; if (AP.ouverte !== r.id) chargerApplis(r.id); } };
  $("#ap-modifier").onclick = async () => { const d = $("#ap-modif").value.trim(); if (!d || !AP.ouverte) return;
    $("#ap-modifier").disabled = true; $("#ap-msg").textContent = "Modification en cours…";
    const r = await api("applis", { action: "regler", cle: "modifier", valeur: { id: AP.ouverte, demande: d } }); $("#ap-modifier").disabled = false;
    $("#ap-msg").textContent = r ? r.message : "Erreur."; $("#ap-modif").value = ""; chargerApplis(AP.ouverte); };
  $("#ap-reparer").onclick = async () => { if (!AP.ouverte || !AP.erreur) return;
    $("#ap-reparer").disabled = true; $("#ap-msg").textContent = "Réparation en cours…";
    const r = await api("applis", { action: "regler", cle: "reparer", valeur: { id: AP.ouverte, erreur: AP.erreur } });
    $("#ap-reparer").disabled = false; $("#ap-msg").textContent = r ? r.message : "Erreur."; chargerApplis(AP.ouverte); };
  $("#ap-revenir").onclick = async () => { const r = await api("applis", { action: "regler", cle: "revenir", valeur: AP.ouverte }); $("#ap-msg").textContent = r ? r.message : ""; ouvrirAppli(AP.ouverte); };
  $("#ap-supprimer").onclick = async () => { const a = AP.liste.find(x => x.id === AP.ouverte); if (!a || !confirm(`Supprimer l'appli « ${a.titre} » et ses données ?`)) return;
    await api("applis", { action: "regler", cle: "supprimer", valeur: a.id }); AP.ouverte = ""; $("#ap-cadre").src = "about:blank"; $("#ap-outils").hidden = true; $("#ap-titre").textContent = "Aucune appli ouverte"; chargerApplis(); };
  // Pont de stockage : SEULEMENT les messages de l'iframe de l'appli ouverte (origine opaque « null »), tailles limitées.
  addEventListener("message", async e => {
    const cadre = $("#ap-cadre"); if (!cadre || e.source !== cadre.contentWindow || !AP.ouverte) return;
    const d = e.data || {}; if (typeof d !== "object" || !d.jarvis) return;
    if (d.jarvis === "dire") { toast(String(d.texte || "").slice(0, 300), "info"); return; }
    if (d.jarvis === "erreur") {                 // 7.0 : l'appli a planté -> on le montre, « Réparer » demande la correction
      montrerErreurAppli(String(d.texte || "").slice(0, 300), "⚠ L'appli a planté :"); return;
    }
    if (d.jarvis === "vide") { montrerErreurAppli("l'écran reste vide", "⚠ L'appli s'ouvre, mais n'affiche rien."); return; }
    if (!["sauver", "lire"].includes(d.jarvis)) return;
    let valeur = null;
    try {
      if (d.jarvis === "sauver") { const r = await api("applis", { action: "regler", cle: "sauver", valeur: { id: AP.ouverte, cle: String(d.cle).slice(0, 60), valeur: d.valeur } }); valeur = !!(r && r.ok); }
      else { const r = await api("applis", { action: "regler", cle: "lire", valeur: { id: AP.ouverte, cle: String(d.cle).slice(0, 60) } }); valeur = r ? r.valeur ?? null : null; }
    } catch (err) { valeur = null; }
    cadre.contentWindow.postMessage({ jarvisRep: true, id: d.id, valeur }, "*");
  });
}
// ---------- 6.0 : révision ----------
const RV = { etat: null, cartes: [], i: 0, bons: 0, rates: [] };
async function chargerRevision() {
  const r = await api("revision"); if (!r || !r.dispo) return; RV.etat = r;
  $("#rv-dues").textContent = r.dues ? `${r.dues} carte${r.dues > 1 ? "s" : ""} à revoir` : "rien de dû";
  $("#nav-rev").textContent = r.dues; $("#nav-rev").classList.toggle("cache", !r.dues);
  $("#rv-tout").disabled = !r.dues;
  const z = $("#rv-paquets"); z.innerHTML = r.paquets.length ? "" : `<p class="m-intro">Aucun paquet. Crée-en un ci-dessous, ou dis « fais-moi un quiz sur le modèle OSI ».</p>`;
  for (const p of r.paquets) {
    const el = document.createElement("div"); el.className = "rv-paquet";
    el.innerHTML = `<b></b><button class="rv-x" title="Supprimer">✕</button><small></small><span class="rv-barre"><i style="width:${p.stats.maitrise}%"></i></span>`;
    el.querySelector("b").textContent = p.titre;
    el.querySelector("small").innerHTML = `${p.stats.cartes} cartes · maîtrise ${p.stats.maitrise} %${p.stats.dues ? ` · <b style="color:var(--accent)">${p.stats.dues} à revoir</b>` : ""} · ${echapper(p.source)}${p.a_verifier ? ' · <span class="rv-verif">à vérifier</span>' : ""}`;
    el.onclick = e => { if (e.target.classList.contains("rv-x")) return; lancerRevision(p.id); };
    el.querySelector(".rv-x").onclick = async () => { if (!confirm(`Supprimer le paquet « ${p.titre} » ?`)) return; await api("revision", { action: "regler", cle: "supprimer", valeur: p.id }); chargerRevision(); };
    z.appendChild(el);
  }
  const sel = $("#rv-cours"); if (!sel.options.length) r.cours.forEach(f => { const o = document.createElement("option"); o.value = o.textContent = f; sel.appendChild(o); });
  if (!r.cours.length) $("#rv-source").options[1].disabled = true;
}
async function lancerRevision(paquet) {
  const r = await api("revision", { action: "regler", cle: "session", valeur: { paquet: paquet || "", n: 10 } });
  if (!r || !r.cartes.length) { $("#rv-scene").innerHTML = `<p class="m-intro">Rien à réviser pour l'instant : reviens plus tard !</p>`; return; }
  Object.assign(RV, { cartes: r.cartes, i: 0, bons: 0, rates: [] }); montrerCarte();
}
function montrerCarte() {
  const c = RV.cartes[RV.i], z = $("#rv-scene");
  $("#rv-progres").textContent = `${RV.i + 1} / ${RV.cartes.length}`;
  z.innerHTML = `<div class="rv-carte"><small>${echapper(c.paquet_titre)} · ${c.type === "qcm" ? "QCM" : "carte"}</small><div class="q"></div>${c.type === "carte" ? '<div class="r" hidden></div>' : ""}</div>`;
  z.querySelector(".q").textContent = c.question;
  const suite = () => { RV.i++; if (RV.i < RV.cartes.length) montrerCarte(); else finRevision(); };
  if (c.type === "qcm") {
    const box = document.createElement("div"); box.className = "rv-choix";
    c.choix.forEach((t, k) => { const b = document.createElement("button"); b.textContent = `${"ABCD"[k]}. ${t}`;
      b.onclick = async () => {
        box.querySelectorAll("button").forEach(x => x.disabled = true);
        const r = await api("revision", { action: "regler", cle: "repondre", valeur: { paquet: c.paquet, carte: c.id, choix: k } }); if (!r) return;
        box.children[r.bonne].classList.add("bonne"); if (!r.reussi) { b.classList.add("fausse"); RV.rates.push(c.question); } else RV.bons++;
        const ex = document.createElement("p"); ex.className = "rv-expl"; ex.textContent = (r.reussi ? "✓ Exact. " : "✕ Raté. ") + (r.explication || ""); z.appendChild(ex);
        const n = document.createElement("button"); n.className = "btn primaire"; n.textContent = RV.i + 1 < RV.cartes.length ? "Suivante →" : "Terminer"; n.onclick = suite; z.appendChild(n); n.focus();
      }; box.appendChild(b); });
    z.appendChild(box);
  } else {
    z.querySelector(".r").textContent = c.reponse;
    const a = document.createElement("div"); a.className = "rv-actions";
    const voir = document.createElement("button"); voir.className = "btn primaire"; voir.textContent = "Voir la réponse";
    voir.onclick = () => { z.querySelector(".r").hidden = false; a.innerHTML = "";
      for (const [lib, ok] of [["✓ Je savais", true], ["✕ À revoir", false]]) { const b = document.createElement("button"); b.className = "btn" + (ok ? " primaire" : "");
        b.textContent = lib; b.onclick = async () => { await api("revision", { action: "regler", cle: "repondre", valeur: { paquet: c.paquet, carte: c.id, reussi: ok } });
          if (ok) RV.bons++; else RV.rates.push(c.question); suite(); }; a.appendChild(b); } };
    a.appendChild(voir); z.appendChild(a); voir.focus();
  }
}
function finRevision() {
  const n = RV.cartes.length, pct = Math.round(100 * RV.bons / n);
  $("#rv-progres").textContent = "terminé";
  $("#rv-scene").innerHTML = `<div class="rv-fin"><b>${RV.bons} / ${n}</b><p>${pct >= 80 ? "Excellent, c'est en train de rentrer." : pct >= 50 ? "Pas mal : les cartes ratées reviennent bientôt." : "On y retourne : les cartes ratées reviennent dans 10 minutes."}</p>
    ${RV.rates.length ? `<ul>${RV.rates.map(q => `<li>${echapper(q)}</li>`).join("")}</ul>` : ""}<div class="rv-actions" style="justify-content:center;margin-top:12px"><button class="btn primaire" id="rv-encore">Encore</button></div></div>`;
  $("#rv-encore").onclick = () => lancerRevision("");
  chargerRevision();
}
function initRevision() {
  $("#rv-source").onchange = e => { const v = e.target.value; $("#rv-sujet").hidden = v !== "sujet"; $("#rv-cours").hidden = v !== "cours"; $("#rv-texte").hidden = v !== "texte"; };
  $("#rv-tout").onclick = () => lancerRevision("");
  $("#rv-creer").onclick = async () => {
    const src = $("#rv-source").value, valeur = { n: +$("#rv-n").value };
    if (src === "sujet") valeur.sujet = $("#rv-sujet").value.trim(); else if (src === "cours") valeur.fichier = $("#rv-cours").value; else valeur.texte = $("#rv-texte").value.trim();
    if (!valeur.sujet && !valeur.fichier && !valeur.texte) return;
    $("#rv-creer").disabled = true; $("#rv-msg").textContent = "HAPPY prépare tes cartes… (15 à 40 secondes)";
    const r = await api("revision", { action: "regler", cle: "creer", valeur }); $("#rv-creer").disabled = false;
    $("#rv-msg").textContent = r ? r.message : "Erreur."; if (r && r.ok) { $("#rv-sujet").value = ""; await chargerRevision(); lancerRevision(r.paquet.id); }
  };
  api("revision").then(r => { if (r && r.dispo) { $("#nav-rev").textContent = r.dues; $("#nav-rev").classList.toggle("cache", !r.dues); } });
}
// ---------- 6.0 : Docteur PC ----------
const DR = { etat: null, choix: new Set() };
const NOMS_CAT = { mesure: "Analyse incomplète", charge: "Ce qui occupe le PC en ce moment", sante: "Santé et stabilité", happy: "Fluidité de HAPPY", disque: "Disque", memoire: "Mémoire et démarrage", reseau: "Réseau", systeme: "Système", pilotes: "Pilotes" };
// Barre de progression des réparations : étapes réelles du script ; le pourcentage n'apparaît que si Windows le donne (DISM, SFC)
function dureeTexte(s) { s = Math.max(0, Math.round(s)); return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`; }
function progressionDocteur(r) {
  const el = $("#dr-progression"), p = r.progression, d = r.dernier;
  if (r.en_cours === "reparation" && p) {
    const total = p.total || 0, i = p.etape || 1, pct = typeof p.pct === "number" ? p.pct : null;
    const segs = total ? Array.from({ length: total }, (_, k) => k + 1 < i ? `<i class="fait"></i>` : k + 1 === i
      ? `<i class="cours${pct == null ? " inconnu" : ""}"><b style="width:${pct == null ? 100 : pct}%"></b></i>` : `<i></i>`).join("") : `<i class="cours inconnu"><b style="width:100%"></b></i>`;
    el.innerHTML = `<div class="dr-prog-tete"><span>${total ? `Étape ${i} sur ${total}` : "En cours"} · ${echapper(p.nom || "")}${pct != null ? ` · <b>${pct} %</b>` : ""}</span>
      <span class="dr-prog-temps" data-depuis="${p.depuis || 0}" data-debut="${p.debut || 0}"></span></div>
      <div class="dr-prog-barre">${segs}</div>
      <p class="dr-prog-note">${p.attente ? "Clique sur « Oui » dans la fenêtre de Windows pour continuer." : pct == null ? "Windows ne donne pas de pourcentage pour cette étape : la barre avance d'une case à la fin de chaque étape." : "Pourcentage donné par Windows."} Tu peux continuer à utiliser le PC ; HAPPY t'annonce la fin.</p>`;
    el.hidden = false; tempsDocteur();
  } else if (d && d.fini && Date.now() / 1000 - d.fini < 1800) {
    const ok = (d.entrees || []).filter(e => e.ok && e.id !== "restauration").length, n = (d.entrees || []).filter(e => e.id !== "restauration").length;
    el.innerHTML = `<div class="dr-prog-tete"><span>✓ Terminé à ${new Date(d.fini * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" })} en ${dureeTexte(d.duree_s || 0)} · ${ok} réparation${ok > 1 ? "s" : ""} réussie${ok > 1 ? "s" : ""} sur ${n}</span></div>
      <div class="dr-prog-barre"><i class="fait"></i></div>`;
    el.hidden = false;
  } else el.hidden = true;
}
function tempsDocteur() {
  const t = document.querySelector("#dr-progression .dr-prog-temps"); if (!t) return;
  const now = Date.now() / 1000, dep = +t.dataset.depuis, deb = +t.dataset.debut;
  t.textContent = `étape : ${dureeTexte(now - dep)}${deb ? ` · total : ${dureeTexte(now - deb)}` : ""}`;
}
setInterval(() => { if (!$("#dr-progression").hidden) tempsDocteur(); }, 1000);
async function chargerDocteur() { const r = await api("docteur"); if (r && r.dispo) afficherDocteur(r); }
function jaugeDocteur(note) {
  const c = $("#dr-jauge"); if (!c) return;
  const cle = note + "|" + cssVar("--line") + "|" + c.width; if (c.dataset.cle === cle) return; c.dataset.cle = cle; // inchangé : on ne redessine pas
  const g = c.getContext("2d"), w = c.width, R = w / 2 - 8;
  g.clearRect(0, 0, w, w); g.lineWidth = 7; g.lineCap = "round";
  g.strokeStyle = cssVar("--line"); g.beginPath(); g.arc(w / 2, w / 2, R, .75 * Math.PI, 2.25 * Math.PI); g.stroke();
  if (note == null) return;
  g.strokeStyle = note >= 75 ? cssVar("--green") : note >= 50 ? cssVar("--amber") : cssVar("--red");
  g.beginPath(); g.arc(w / 2, w / 2, R, .75 * Math.PI, (.75 + 1.5 * note / 100) * Math.PI); g.stroke();
}
function majSelectionDocteur() {
  const a = DR.etat && DR.etat.analyse; if (!a) return;
  let octets = 0, admin = 0;
  for (const c of Object.values(a.categories)) for (const r of c.recos) if (DR.choix.has(r.id)) { octets += r.gain_octets || 0; if (r.admin) admin++; }
  const n = DR.choix.size;
  $("#dr-selection").textContent = n ? `${n} choisie${n > 1 ? "s" : ""}${octets ? " · ≈ " + (octets >= 1073741824 ? (octets / 1073741824).toFixed(1).replace(".", ",") + " Go" : Math.round(octets / 1048576) + " Mo") : ""}` : "";
  $("#dr-appliquer").disabled = !n || !!DR.etat.en_cours;
  $("#dr-appliquer").textContent = n ? `Réparer la sélection (${n})` : "Réparer la sélection";
  $("#dr-appliquer").title = admin ? "Windows demandera une autorisation pour les réparations « admin »." : "";
}
function afficherDocteur(r) {
  // un état plus ancien que celui déjà affiché est ignoré ; pendant une opération, on relit l'état toutes les 3 s
  // (filet de sécurité si un message du serveur se perd)
  if (r.seq != null && DR.seq != null && r.seq < DR.seq && !r.relu) return;
  if (r.seq != null) DR.seq = r.seq;
  clearTimeout(DR.relire);
  if (r.en_cours) DR.relire = setTimeout(async () => { const x = await api("docteur"); if (x && x.dispo) afficherDocteur({ ...x, relu: true }); }, 3000);
  const premier = !DR.etat || (r.analyse && (!DR.etat.analyse || DR.etat.analyse.t !== r.analyse.t));
  DR.etat = r; const a = r.analyse;
  $("#dr-analyser").disabled = !!r.en_cours;
  $("#dr-restauration").checked = r.restauration !== false;
  // version du Microsoft Store : rien qui demande les droits administrateur
  for (const s of ["#dr-restauration", "#dr-pilotes-auto"]) $(s).closest("label").hidden = !!r.sans_admin;
  $("#dr-intro-admin").hidden = !!r.sans_admin; $("#dr-intro-sans-admin").hidden = !r.sans_admin;
  $("#dr-pilotes-auto").checked = r.pilotes_auto !== false;
  $("#dr-veille").checked = r.veille !== false;
  $("#dr-pilotes").disabled = !!r.en_cours;
  $("#dr-adapt-auto").checked = r.adaptation_auto !== false;
  $("#dr-autopilote").checked = r.autopilote !== false;
  $("#dr-boost-auto").checked = r.boost_auto !== false;
  $("#dr-auto-dernier").textContent = r.autopilote_dernier ? "Dernier entretien : " + new Date(r.autopilote_dernier * 1000).toLocaleString(HappyLangue.locale(), { dateStyle: "short", timeStyle: "short" }) : "";
  if (typeof r.effets_reduits === "boolean") economie.recu(r.effets_reduits);
  const page = a && Object.values(a.categories).flatMap(c => c.constats).find(k => k.page);
  $("#dr-fabricant").hidden = !page; if (page) $("#dr-fabricant").textContent = `Page des pilotes ${page.page}`;
  const _dre = $("#dr-etat"), _deja = r.en_cours && _dre.dataset.en === r.en_cours; _dre.dataset.en = r.en_cours || "";
  if (_deja) { /* même opération en cours : on garde l'élément (sinon son animation repart à zéro) */ }
  else if (r.en_cours) _dre.innerHTML = `<span class="dr-analyse">${r.en_cours === "analyse" ? "ANALYSE EN COURS" : r.en_cours === "pilotes" ? "RECHERCHE DE PILOTES (WINDOWS UPDATE, CATALOGUES MICROSOFT ET FABRICANT)" : r.en_cours === "telechargement" ? "TÉLÉCHARGEMENT ET VÉRIFICATION DES PILOTES" : "RÉPARATION EN COURS"}</span>`;
  else if (a) $("#dr-etat").textContent = `Dernière analyse : ${new Date(a.t * 1000).toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" })} · ${a.nb_recos} réparation${a.nb_recos > 1 ? "s" : ""} possible${a.nb_recos > 1 ? "s" : ""}` + (a.gain_espace ? ` · jusqu'à ${a.gain_espace_texte} à récupérer` : "") + (r.windows ? "" : " · (hors Windows : mesures partielles)");
  progressionDocteur(r);
  $("#dr-note").textContent = a && a.score != null ? a.score : "—"; jaugeDocteur(a ? a.score : null);
  const g = $("#dr-grille");
  // ne reconstruit la grille que si l'analyse (ou son état) a changé : sinon chaque message du serveur relançait les animations = clignotement
  const cleGrille = JSON.stringify([a ? a.t : null, a ? a.score : null, r.en_cours ? 1 : 0]);
  if (g.dataset.cle !== cleGrille || premier) { g.dataset.cle = cleGrille; g.innerHTML = "";
  if (a) {
    if (premier) DR.choix = new Set();            // rien n'est coché d'office : c'est l'utilisateur qui choisit (les réparations conseillées sont seulement signalées)
    // Diagnostic : la cause probable de chaque panne, avec ses preuves (tirées des journaux de Windows) et la chronologie
    if ((a.diagnostics || []).length || (a.chronologie || []).length) {
      const carte = document.createElement("div"); carte.className = "carte dr-cat dr-diag";
      carte.innerHTML = `<div class="halo"></div><div class="tete">Diagnostic<span class="extra">${a.diagnostics.length ? `${a.diagnostics.length} problème${a.diagnostics.length > 1 ? "s" : ""} trouvé${a.diagnostics.length > 1 ? "s" : ""}` : "aucune panne trouvée"} · 30 derniers jours</span></div>
        ${(() => { const ids = new Set(Object.values(a.categories).flatMap(c => c.recos.map(x => x.id))); const soins = ["verifier_fichiers_windows", "verifier_disque", "test_memoire"].filter(i => ids.has(i));
          return soins.length ? `<div class="dr-operer"><button class="btn primaire" data-dr-diag="operer">Opérer</button><span>Enchaîne les soins sûrs : point de restauration, ${soins.map(i => ({ verifier_fichiers_windows: "réparation des fichiers de Windows", verifier_disque: "vérification du disque", test_memoire: "test de la mémoire au redémarrage" })[i]).join(", ")}. Les pilotes restent ton choix, dans la liste.</span></div>` : ""; })()}
        <div class="dr-diag-corps"><div class="dr-diag-liste">${a.diagnostics.map(d => `<div class="dr-diag-item ${d.gravite}">
          <b>${echapper(d.titre)}</b><p class="cause">${echapper(d.cause)}</p>
          <ul>${d.preuves.map(p => `<li>${echapper(p)}</li>`).join("")}</ul>
          <p class="conseil">${echapper(d.conseil)}</p>${d.action === "pilotes" && d === a.diagnostics.find(x => x.action === "pilotes") ? `<button class="btn" data-dr-diag="pilotes">Chercher des pilotes</button>` : ""}</div>`).join("") || `<p class="dr-vide">Windows n'a noté aucun écran bleu, arrêt brutal, plantage répété ni erreur de disque.</p>`}</div>
        ${(a.chronologie || []).length ? `<div class="dr-chrono"><div class="sous">Chronologie</div>${a.chronologie.map(c => `<div class="dr-chrono-l ${c.niveau}"><time>${echapper(c.quand)}</time><span>${echapper(c.texte)}</span></div>`).join("")}</div>` : ""}</div>`;
      carte.querySelectorAll("[data-dr-diag=pilotes]").forEach(b => b.onclick = () => $("#dr-pilotes").click());
      carte.querySelectorAll("[data-dr-diag=operer]").forEach(b => b.onclick = async () => {
        if (!confirm("Opérer le PC ? HAPPY crée un point de restauration puis lance les vérifications de Windows (10 à 30 minutes, le PC reste utilisable). Windows va te demander l'autorisation.")) return;
        b.disabled = true; const r = await api("docteur", { action: "regler", cle: "operer" }); toast(r ? r.message : "Erreur.", r && r.ok ? "info" : "erreur"); chargerDocteur(); });
      g.appendChild(carte);
    }
    for (const [cle, c] of Object.entries(a.categories)) {
      const carte = document.createElement("div"); carte.className = "carte dr-cat";
      carte.innerHTML = `<div class="halo"></div><div class="tete">${NOMS_CAT[cle] || cle}</div>` +
        c.constats.map(k => `<div class="dr-constat ${k.niveau}"><i></i><span>${echapper(k.texte)}</span></div>`).join("") +
        (c.recos.length ? "" : `<div class="dr-vide">Rien à réparer ici.</div>`);
      for (const x of c.recos) {
        const el = document.createElement("label"); el.className = "dr-reco" + (DR.choix.has(x.id) ? " choisie" : "");
        el.innerHTML = `<input type="checkbox" ${DR.choix.has(x.id) ? "checked" : ""}><b>${echapper(x.titre)}</b><span class="g">${echapper(x.gain || "")}</span>
          <small>${echapper(x.pourquoi)}</small><span class="badges">${x.admin ? '<span class="dr-badge admin">admin</span>' : ""}${x.coche ? '<span class="dr-badge ann">conseillée</span>' : ""}${x.annulable ? '<span class="dr-badge ann">annulable</span>' : ""}${
          x.risque === "irréversible" ? '<span class="dr-badge irr">irréversible</span>' : x.risque !== "aucun" ? `<span class="dr-badge risque">risque ${echapper(x.risque)}</span>` : ""}</span>`;
        el.querySelector("input").onchange = e => { e.target.checked ? DR.choix.add(x.id) : DR.choix.delete(x.id); el.classList.toggle("choisie", e.target.checked); majSelectionDocteur(); };
        carte.appendChild(el);
      }
      g.appendChild(carte);
    }
  } else g.innerHTML = `<div class="carte dr-cat" style="grid-column:1/-1"><div class="halo"></div><p class="dr-vide">Lance une analyse : 20 à 60 secondes, rien n'est modifié.</p></div>`;
  }
  const d = r.dernier, res = $("#dr-resultat");
  res.hidden = !d;
  const cleRes = JSON.stringify([d, r.journal]);
  if (res.dataset.cle !== cleRes) { res.dataset.cle = cleRes;
  if (d) res.innerHTML = `<b>Résultat</b> ${d.bilan.phrases.map(echapper).join(" ") || ""}<ul>${d.entrees.map(e => `<li>${e.ok ? "✓" : "✕"} ${echapper(e.titre)} : ${echapper(e.resultat)}</li>`).join("")}</ul>`;
  $("#dr-journal").innerHTML = r.journal.length ? "" : `<p class="dr-vide">Aucune réparation pour l'instant.</p>`;
  for (const e of r.journal) {
    const el = document.createElement("div"); el.className = "dr-entree" + (e.ok ? "" : " ko") + (e.annule ? " annulee" : "");
    el.innerHTML = `<span>${e.ok ? "✓" : "✕"} ${echapper(e.titre)}</span><small>${new Date(e.t * 1000).toLocaleString(HappyLangue.locale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })} · ${echapper(e.resultat)}</small>`;
    if (e.annulable && e.ok && !e.annule) { const b = document.createElement("button"); b.textContent = "Annuler";
      b.onclick = async () => { b.disabled = true; const x = await api("docteur", { action: "regler", cle: "annuler", valeur: e.seq }); toast(x ? x.message : "Erreur.", x && x.ok ? "info" : "erreur"); chargerDocteur(); }; el.appendChild(b); }
    $("#dr-journal").appendChild(el);
  }
  }
  afficherQuestionsDocteur(r);
  majSelectionDocteur();
}
// 6.3 : questions au docteur (réponses à partir des mesures ; il n'exécute rien)
function afficherQuestionsDocteur(r) {
  const fil = $("#dr-q-fil"), qs = r.questions || [];
  const cle = qs.map(q => q.t).join(",") + (DR.qAttente || "");
  if (fil.dataset.cle !== cle) {
    fil.dataset.cle = cle; fil.innerHTML = "";
    for (const q of qs) {
      const d = document.createElement("div"); d.className = "dr-q-echange";
      d.innerHTML = `<div class="dr-q-moi"></div><div class="dr-q-rep md"></div>`;
      d.querySelector(".dr-q-moi").textContent = q.question; d.querySelector(".dr-q-rep").innerHTML = rendreMarkdown(q.reponse);
      fil.appendChild(d);
    }
    if (DR.qAttente) { const d = document.createElement("div"); d.className = "dr-q-echange"; d.innerHTML = `<div class="dr-q-moi"></div><div class="dr-q-rep attente">${r.analyse ? "Je regarde tes mesures…" : "J'analyse d'abord ton PC (10 à 30 secondes)…"}</div>`; d.querySelector(".dr-q-moi").textContent = DR.qAttente; fil.appendChild(d); }
    fil.scrollTop = fil.scrollHeight;
  }
  $("#dr-q-effacer").hidden = !qs.length;
  const sg = $("#dr-q-sugg");
  if (!sg.childElementCount && (r.suggestions || []).length) for (const s of r.suggestions) {
    const b = document.createElement("button"); b.textContent = s; b.onclick = () => { $("#dr-q").value = s; poserQuestionDocteur(); }; sg.appendChild(b);
  }
  sg.hidden = qs.length > 0;
}
async function poserQuestionDocteur() {
  const q = $("#dr-q").value.trim(); if (!q || DR.qAttente) return;
  DR.qAttente = q; $("#dr-q").value = ""; $("#dr-q-envoyer").disabled = true; afficherQuestionsDocteur(DR.etat || {});
  const r = await api("docteur", { action: "regler", cle: "question", valeur: q });
  DR.qAttente = ""; $("#dr-q-envoyer").disabled = false;
  if (!r || !r.ok) toast(r ? r.message : "Erreur.", "erreur");
  chargerDocteur();
}
function initDocteur() {
  $("#dr-q-envoyer").onclick = poserQuestionDocteur;
  $("#dr-q").onkeydown = e => { if (e.key === "Enter") poserQuestionDocteur(); };
  $("#dr-q-oublier").onclick = async () => { await api("docteur", { action: "regler", cle: "oublier_questions" }); chargerDocteur(); };
  $("#dr-analyser").onclick = async () => { await api("docteur", { action: "regler", cle: "analyser" }); chargerDocteur(); };
  $("#dr-pilotes").onclick = async () => { const r = await api("docteur", { action: "regler", cle: "pilotes" }); if (r) toast(r.message, r.ok ? "info" : "erreur"); chargerDocteur(); };
  $("#dr-fabricant").onclick = async () => { const r = await api("docteur", { action: "regler", cle: "page_fabricant" }); if (r) toast(r.message, r.ok ? "info" : "erreur"); };
  $("#dr-restauration").onchange = e => api("docteur", { action: "regler", cle: "restauration", valeur: e.target.checked });
  $("#dr-scanner").onclick = () => ouvrirScanner(window.HAPPY);
  $("#dr-pilotes-auto").onchange = e => api("docteur", { action: "regler", cle: "pilotes_auto", valeur: e.target.checked });
  $("#dr-veille").onchange = e => api("docteur", { action: "regler", cle: "veille", valeur: e.target.checked });
  $("#dr-autopilote").onchange = e => api("docteur", { action: "regler", cle: "autopilote", valeur: e.target.checked });
  $("#dr-boost-auto").onchange = e => api("docteur", { action: "regler", cle: "boost_auto", valeur: e.target.checked });
  $("#dr-auto-maintenant").onclick = async () => { const r = await api("docteur", { action: "regler", cle: "auto_maintenant" }); if (r) toast(r.message, r.ok ? "info" : "erreur"); };
  $("#dr-adapt-auto").onchange = async e => {
    const r = await api("docteur", { action: "regler", cle: "adaptation_auto", valeur: e.target.checked });
    if (r && r.message) toast(r.message, "info");
    chargerDocteur();
  };
  $("#dr-appliquer").onclick = async () => {
    const a = DR.etat.analyse, liste = [];
    for (const c of Object.values(a.categories)) for (const x of c.recos) if (DR.choix.has(x.id)) liste.push(x);
    const irr = liste.filter(x => x.risque === "irréversible"), admin = liste.some(x => x.admin);
    if (!confirm(`Réparer ${liste.length} élément${liste.length > 1 ? "s" : ""} ?\n\n${liste.map(x => "• " + x.titre).join("\n")}` +
      (admin ? "\n\nWindows va demander une autorisation : accepte-la." : "") + (irr.length ? "\n\n⚠ Irréversible : " + irr.map(x => x.titre).join(", ") : ""))) return;
    $("#dr-appliquer").disabled = true;
    const r = await api("docteur", { action: "regler", cle: "appliquer", valeur: [...DR.choix] });
    if (r && r.message) toast(r.message, r.ok ? "info" : "erreur");
    chargerDocteur();
  };
}
const NIVEAUX = { lecture: "lecture", ecriture: "écriture", action: "action" };
const ETATS_PLAN = { propose: "Plan à valider", en_cours: "Plan en cours", termine: "Plan terminé", echec: "Plan interrompu",
                     annule: "Plan annulé", expire: "Plan expiré", refuse: "Plan refusé" };
let planFermeture = null;
function afficherPlan(p) {
  const z = $("#plan"); clearTimeout(planFermeture);
  if (!p || !p.etapes) { z.classList.add("cache"); return; }
  const travail = p.mode === "travail", att = p.autorisation;
  z.classList.remove("cache"); z.dataset.id = p.id; z.classList.toggle("travail", travail);
  $("#plan-etat").textContent = att ? "Autorisation demandée" : (ETATS_PLAN[p.etat] || "Plan").replace("Plan", travail ? "Travail" : "Plan");
  $("#plan-titre").textContent = p.titre || "";
  $("#plan-etapes").innerHTML = (travail && !p.etapes.length && p.etat !== "propose" ? `<li class="en_cours"><span>Je réfléchis à la première action…</span><span></span></li>` : "") +
    p.etapes.map(e => `<li class="${e.etat}"><span>${echapper(e.libelle)}</span><span class="niv ${e.niveau}">${NIVEAUX[e.niveau] || e.niveau}</span>${
    e.pensee ? `<small class="pensee">${echapper(e.pensee.slice(0, 200))}</small>` : ""}${e.resultat && e.etat !== "attente" ? `<small>${echapper(e.resultat.slice(0, 220))}</small>` : ""}${e.verification ? `<small>${echapper(({ verifiee: "Vérifiée par relecture", acceptee: "Acceptée par l’outil ; effet non relu", echec: "Échec confirmé", saute: "Action non exécutée" })[e.verification.etat] || "Résultat vérifié" )}</small>` : ""}</li>`).join("");
  if (travail && p.etat === "propose") $("#plan-etapes").innerHTML = `<li><span>Objectif : ${echapper(p.objectif)}</span><span></span><small>Je travaille seul jusqu'à ${p.budget} étapes (15 min) : je lis, j'essaie, je vérifie, je corrige. Je te demande avant toute action visible sur le PC. Un vérificateur relit le résultat à la fin.</small></li>`;
  $("#plan-msg").textContent = att ? `HAPPY veut : ${att.libelle}` : (p.message || "") + (p.verification ? ` (${p.verification})` : "");
  $("#plan-boutons").hidden = p.etat !== "propose" && p.etat !== "en_cours";
  $("#plan-oui").hidden = !(p.etat === "propose" || att);
  $("#plan-oui").textContent = att ? "Autoriser" : travail ? "Démarrer le travail" : "Valider et lancer";
  $("#plan-oui").dataset.mode = att ? "autoriser" : "valider";
  $("#plan-non").textContent = att ? "Refuser" : p.etat === "en_cours" ? "Arrêter" : "Annuler";
  $("#plan-non").dataset.mode = att ? "refuser" : "annuler";
  $("#plan-note").hidden = p.etat !== "propose";
  $("#plan-competence").hidden = !(p.etat === "termine" && !p.competence && !travail);
  $("#plan-enreg").disabled = false; $("#plan-enreg").textContent = "★ Enregistrer comme compétence";
  const liste = $("#plan-etapes"); liste.scrollTop = liste.scrollHeight;
  if (["termine", "annule", "expire", "refuse"].includes(p.etat)) planFermeture = setTimeout(() => z.classList.add("cache"), p.etat === "termine" ? (travail ? 120000 : 20000) : 6000);
}
// ---------- 6.0 : compétences apprises ----------
async function chargerCompetences() {
  const r = await api("competences"); const z = $("#cp-liste"); if (!z || !r || !r.dispo) return;
  z.innerHTML = r.competences.length ? "" : `<p class="sous">Aucune pour l'instant.</p>`;
  for (const c of r.competences) {
    const el = document.createElement("div"); el.className = "cp";
    el.innerHTML = `<b></b><small></small><span class="cp-params"></span><span class="cp-actions"><button>Utiliser</button><button>Renommer</button><button class="suppr">✕</button></span>`;
    el.querySelector("b").textContent = c.nom;
    const origine = c.provenance && c.provenance.type === "plan_valide"
      ? `Source : plan ${c.provenance.plan_id} · preuve : ${c.provenance.niveau_verification === "relecture" ? "relecture" : "retour outil"}`
      : "Ancienne compétence · revalidation à chaque utilisation";
    el.querySelector("small").textContent = `${c.description} · ${c.etapes.length} étapes · proposée ${c.utilisations || 0} fois · ${origine}`;
    el.querySelector(".cp-params").textContent = c.parametres.length ? "à remplir : " + c.parametres.map(p => `{${p.nom}} (ex : ${p.exemple})`).join(", ") : "sans paramètre";
    const [utiliser, renommer, suppr] = el.querySelectorAll("button");
    utiliser.onclick = async () => {
      const valeurs = {};
      for (const p of c.parametres) { const v = prompt(`${c.nom} : ${p.nom} ?`, p.exemple); if (v === null) return; valeurs[p.nom] = v; }
      const x = await api("competences", { action: "regler", cle: "utiliser", valeur: { id: c.id, valeurs } });
      $("#cp-msg").textContent = x ? x.message : ""; if (x && x.ok) aller("console");
    };
    renommer.onclick = async () => { const n = prompt("Nouveau nom :", c.nom); if (!n) return; const x = await api("competences", { action: "regler", cle: "renommer", valeur: { id: c.id, nom: n } }); $("#cp-msg").textContent = x ? x.message : ""; chargerCompetences(); };
    suppr.onclick = async () => { if (!confirm(`Supprimer la compétence « ${c.nom} » ?`)) return; const x = await api("competences", { action: "regler", cle: "supprimer", valeur: c.id }); $("#cp-msg").textContent = x ? x.message : ""; chargerCompetences(); };
    z.appendChild(el);
  }
}
function initPlan() {
  $("#plan-oui").onclick = async () => { const b = $("#plan-oui"); b.disabled = true;
    const r = b.dataset.mode === "autoriser" ? await api("agent", { action: "regler", cle: "autoriser", valeur: true })
                                             : await api("agent", { action: "regler", cle: "valider", valeur: $("#plan").dataset.id });
    b.disabled = false; if (r && r.message) $("#plan-msg").textContent = r.message; };
  $("#plan-non").onclick = async () => { const b = $("#plan-non");
    const r = b.dataset.mode === "refuser" ? await api("agent", { action: "regler", cle: "autoriser", valeur: false }) : await api("agent", { action: "regler", cle: "annuler" });
    if (r && r.message) $("#plan-msg").textContent = r.message; };
  $("#plan-replier").onclick = () => $("#plan").classList.toggle("reduit");
  $("#plan-enreg").onclick = async () => {
    const b = $("#plan-enreg"); b.disabled = true; b.textContent = "Je transforme ce plan en recette…"; clearTimeout(planFermeture);
    const r = await api("competences", { action: "regler", cle: "depuis_plan", valeur: { id: $("#plan").dataset.id } });
    b.textContent = r && r.ok ? "✓ Compétence enregistrée" : "Impossible"; $("#plan-msg").textContent = r ? r.message : "";
    if (r && r.ok) chargerCompetences();
    planFermeture = setTimeout(() => $("#plan").classList.add("cache"), 8000);
  };
  api("agent").then(r => { if (r && r.dispo && r.plan && ["propose", "en_cours"].includes(r.plan.etat)) afficherPlan(r.plan); });
}
function afficherPublication(a) {
  const z = $("#pub-attente"); z.classList.toggle("cache", !(a && a.reseau));
  if (!a || !a.reseau) return;
  $("#pub-reseau").textContent = a.reseau + (a.salon ? " · #" + a.salon : "");
  $("#pub-texte").textContent = a.texte || "";
  $("#pub-image").textContent = a.image ? "🖼 avec l'image " + a.image.split(/[\\/]/).pop() : "";
}
function majSocial(r) {
  if (!r) return;
  if (r.dispo === false) { $("#so-msg").textContent = "Module absent de cette version."; return; }
  $("#so-msg").textContent = r.message || "";
  const d = r.discord || {}, ig = r.instagram || {}; connecte("social", d.relie || ig.relie);
  $("#so-discord-etat").innerHTML = "";
  if (d.relie) {
    $("#so-discord-etat").append("Discord est connecté (bot « " + (d.bot || "?") + " »). ");
    if (d.invitation) { const a = document.createElement("a"); a.href = d.invitation; a.target = "_blank"; a.rel = "noopener"; a.textContent = "Inviter le bot sur mon serveur"; $("#so-discord-etat").append(a); }
  } else $("#so-discord-etat").textContent = "Discord n'est pas encore connecté.";
  $("#so-discord").placeholder = d.relie ? "Clé enregistrée (colle-en une autre pour changer, ou laisse vide et clique sur Connecter pour déconnecter)" : "Colle ici la clé secrète de ton bot Discord";
  $("#so-salon-zone").hidden = $("#so-mentions-zone").hidden = !d.relie;
  ouiNon($("#so-mentions"), d.mentions);
  $("#so-mp-zone").hidden = $("#so-alertes-zone").hidden = !d.relie;
  $("#so-mp-qui").textContent = d.proprietaire ? "· " + d.proprietaire : "· aucun compte lié";
  $("#so-code").textContent = d.proprietaire ? "Changer de compte" : "Lier mon compte";
  ouiNon($("#so-mp"), d.mp); ouiNon($("#so-alertes"), d.alertes); $("#so-alertes-zone").hidden = !d.relie || !d.proprietaire;
  $("#so-code-msg").textContent = d.code ? `Sur ton serveur Discord, dans n'importe quel salon, écris : @${d.bot || "HAPPY"} ${d.code}  (valable 10 minutes). HAPPY t'écrira ensuite en message privé.` : "";
  if (r.salons) {
    const sel = $("#so-salon"); sel.textContent = "";
    r.salons.forEach(x => { const o = document.createElement("option"); o.value = x.id; o.textContent = "#" + x.nom + " (" + x.serveur + ")"; sel.appendChild(o); });
    sel.value = d.salon || (r.salons[0] || {}).id || "";
  }
  $("#so-insta-etat").textContent = ig.relie ? "Instagram est connecté : @" + (ig.compte || "?") : "Instagram n'est pas encore connecté.";
  $("#so-insta").placeholder = ig.relie ? "Clé enregistrée (colle-en une nouvelle pour la remplacer)" : "Colle ici la clé d'accès Instagram";
  const h = $("#so-historique"); h.textContent = "";
  (r.historique || []).forEach(x => { const p = document.createElement("p"); p.className = "sous"; p.textContent = `${new Date(x.t * 1000).toLocaleString(HappyLangue.locale(), { dateStyle: "short", timeStyle: "short" })} · ${x.reseau} : ${x.resultat}`; h.appendChild(p); });
  afficherPublication(r.attente);
}
function initSocial() {
  const so = c => api("social", c).then(majSocial);
  $("#so-discord-ok").onclick = async () => { $("#so-msg").textContent = "Vérification…"; await so({ action: "regler", cle: "discord_jeton", valeur: $("#so-discord").value.trim() }); $("#so-discord").value = ""; so({ action: "regler", cle: "salons" }); };
  $("#so-insta-ok").onclick = async () => { $("#so-msg").textContent = "Vérification…"; await so({ action: "regler", cle: "instagram_jeton", valeur: $("#so-insta").value.trim() }); $("#so-insta").value = ""; };
  $("#so-salon").onchange = e => so({ action: "regler", cle: "discord_salon", valeur: e.target.value });
  $("#so-mentions").onclick = () => so({ action: "regler", cle: "discord_mentions", valeur: !$("#so-mentions").dataset.v });
  $("#so-code").onclick = async () => { await so({ action: "regler", cle: "discord_code" }); const t = setInterval(async () => { const r = await api("social"); majSocial(r); if (!r || !r.discord || !r.discord.code) clearInterval(t); }, 4000); };
  $("#so-mp").onclick = () => so({ action: "regler", cle: "discord_mp", valeur: !$("#so-mp").dataset.v });
  $("#so-alertes").onclick = () => so({ action: "regler", cle: "discord_alertes", valeur: !$("#so-alertes").dataset.v });
  $("#pub-oui").onclick = async () => { $("#pub-oui").disabled = true; const r = await api("social", { action: "regler", cle: "confirmer" }); $("#pub-oui").disabled = false; majSocial(r); if (r && r.message) toast(r.message, /échou/.test(r.message) ? "alerte" : "info"); };
  $("#pub-non").onclick = async () => majSocial(await api("social", { action: "regler", cle: "annuler" }));
}
async function chargerConnexions() {
  const [g, t, m] = await Promise.all([api("google"), api("telegram"), api("mcp")]);
  majGoogle(g); majTelegram(t); majMcp(m);
  await chargerOutilsPermissions();
  majAccueil(await api("accueil")); majPersonnalite(await api("personnalite")); majConnaissances(await api("connaissances")); majHud(await api("hud_reglages")); majCopilote(await api("copilote")); majHologramme(await api("hologramme")); majTempsReel(await api("temps_reel")); majVideo(await api("explication")); majGestes(await api("gestes"));
  majNotes(await api("notes")); majSecurite(await api("securite")); majVeille(await api("veille"));
  const so = await api("social"); majSocial(so); if (so && so.discord && so.discord.relie) api("social", { action: "regler", cle: "salons" }).then(majSocial);
}
function initConnexions() {
  $("#outils-role").onchange = afficherOutilsPermissions;
  $("#outils-recherche").oninput = afficherOutilsPermissions;
  const go = (c, attente) => { if (attente) $("#go-etat").textContent = attente; return api("google", c).then(majGoogle); };
  $("#go-enr").onclick = () => go({ action: "client", id: $("#go-id").value.trim(), secret: $("#go-secret").value.trim() }).then(() => { $("#go-secret").value = ""; });
  $("#go-connecter").onclick = () => go({ action: "connecter" }, "Ouverture de la page Google dans ton navigateur…");
  $("#go-test").onclick = () => go({ action: "tester" }, "Test…");
  $("#go-deco").onclick = () => { if (confirm("Déconnecter HAPPY de ton compte Google ?")) go({ action: "deconnecter" }); };
  $("#go-copie").onclick = () => go({ action: "regler", cle: "agenda_copie", valeur: !$("#go-copie").dataset.v });
  $("#go-distant").onclick = () => go({ action: "regler", cle: "mails_distant", valeur: !$("#go-distant").dataset.v });
  $("#go-rappel").onchange = e => go({ action: "regler", cle: "rappel_minutes", valeur: parseInt(e.target.value || "0", 10) });
  const tg = c => api("telegram", c).then(majTelegram);
  $("#tg-ok").onclick = async () => { $("#tg-etat").textContent = "Vérification en cours…"; const r = await api("telegram", { action: "jeton", jeton: $("#tg-jeton").value.trim() }); $("#tg-jeton").value = ""; if (r && r.message) $("#tg-code-msg").textContent = r.message; majTelegram(r); };
  $("#tg-code").onclick = () => tg({ action: "code" });
  $("#tg-auto").onclick = async () => {
    $("#tg-auto-msg").textContent = "Préparation…";
    const r = await api("telegram", { action: "auto" });
    if (r && r.ok && r.lien) { window.open(r.lien, "_blank", "noopener"); $("#tg-auto-msg").textContent = r.message || ""; }
    else $("#tg-auto-msg").textContent = (r && r.message) || "Impossible de démarrer la connexion.";
    majTelegram(await api("telegram"));
  };
  $("#tg-actif").onclick = () => tg({ action: "regler", cle: "actif", valeur: !$("#tg-actif").dataset.v });
  $("#tg-alertes").onclick = () => tg({ action: "regler", cle: "alertes", valeur: !$("#tg-alertes").dataset.v });
  $("#mcp-aller").onclick = () => aller("mcp");
  $("#mcp-ajouter").onclick = async () => {
    const texte = $("#mcp-source").value.trim(); if (!texte) { $("#mcp-msg").textContent = "Colle d'abord une adresse, une commande ou un extrait JSON."; return; }
    $("#mcp-msg").textContent = "Ajout…";
    const r = await mcpAction({ action: "ajouter", source: texte, nom: $("#mcp-nom").value.trim() });
    if (r && r.ok) { $("#mcp-source").value = ""; $("#mcp-nom").value = ""; }
  };
  $("#mcp-form-ok").onclick = async () => {
    const f = $("#mcp-formulaire");
    const r = await mcpAction({ action: "ajouter", source: f.dataset.modele, valeur: $("#mcp-valeur").value.trim() });
    if (r && r.ok) { f.hidden = true; $("#mcp-valeur").value = ""; }
  };
  $("#mcp-valeur").onkeydown = e => { if (e.key === "Enter") $("#mcp-form-ok").click(); };
  $("#mcp-form-annuler").onclick = () => { $("#mcp-formulaire").hidden = true; $("#mcp-valeur").value = ""; };
  $("#mcp-oui").onclick = () => mcpAction({ action: "confirmer" }); $("#mcp-toujours").onclick = () => mcpAction({ action: "toujours" }); $("#mcp-non").onclick = () => mcpAction({ action: "annuler" });
  $("#mcp-enr").onclick = async () => { $("#mcp-msg").textContent = "Démarrage…"; const r = await api("mcp", { config: $("#mcp-config").value }); $("#mcp-msg").textContent = (r && r.message) || ""; majMcp(r, !(r && r.ok)); };
  $("#mcp-exemple").onclick = () => { const t = $("#mcp-config"); let d = {}; try { d = JSON.parse(t.value || "{}"); } catch (e) { $("#mcp-msg").textContent = "Le texte actuel n'est pas du JSON valide."; return; }
    const ex = JSON.parse(majMcp.exemple || "{}"); d.mcpServers = Object.assign(d.mcpServers || {}, ex.mcpServers || {}); t.value = JSON.stringify(d, null, 2); };
}
// ---- Évolution : HAPPY se perfectionne (avec ton accord) ----
const ev = c => api("evolution", c).then(majEvolution);
function ligneEv(texte, sous, boutons) {
  const l = document.createElement("div"); l.className = "bascule"; l.style.flexWrap = "wrap"; l.style.gap = "6px";
  const t = document.createElement("span"); t.style.flex = "1 1 320px";
  const b = document.createElement("b"); b.textContent = texte; t.appendChild(b);
  if (sous) { const p = document.createElement("div"); p.className = "sous"; p.textContent = sous; t.appendChild(p); }
  l.appendChild(t);
  const z = document.createElement("div"); z.style.display = "flex"; z.style.gap = "6px";
  boutons.forEach(([nom, classe, f]) => { const x = document.createElement("button"); x.className = "btn " + classe; x.textContent = nom; x.onclick = f; z.appendChild(x); });
  l.appendChild(z); return l;
}
function majEvolution(r) {
  if (!r) return;
  if (r.dispo === false) { $("#ev-etat").textContent = "Module d'évolution absent de cette version."; return; }
  if (document.activeElement !== $("#ev-niveau")) $("#ev-niveau").value = r.niveau;
  if (document.activeElement !== $("#ev-heure")) $("#ev-heure").value = r.heure;
  const quand = r.derniere ? "Dernière réflexion : " + r.derniere + ". " : "Pas encore de réflexion. ";
  $("#ev-etat").textContent = r.en_cours ? "Réflexion en cours…" : (r.message && r.ok !== undefined ? r.message + " " : "") + quand + (r.bilan ? "Bilan : " + r.bilan + (r.note != null ? ` (${r.note}/10)` : "") : "");
  const pr = r.progres || {};
  $("#ev-progres").textContent = r.echanges ? `Corrections nécessaires : ${Math.round((pr.recent || 0) * 100)} % cette semaine (${pr.n_recent} échanges)`
    + (pr.n_avant ? ` · ${Math.round((pr.avant || 0) * 100)} % la semaine d'avant` : "")
    + ((r.fragiles || []).length ? " · outils qui échouent souvent : " + r.fragiles.map(f => f.nom).join(", ") : "") : "Le journal est vide pour l'instant : parle à HAPPY, il apprendra de vos échanges.";
  const zp = $("#ev-props"); zp.textContent = "";
  (r.propositions || []).forEach(p => zp.appendChild(ligneEv(p.titre, p.detail, [["Accepter", "primaire", () => ev({ action: "decider", id: p.id, accepter: true })], ["Refuser", "", () => ev({ action: "decider", id: p.id, accepter: false })]])));
  if (!(r.propositions || []).length) zp.innerHTML = '<p class="sous">Aucune proposition en attente.</p>';
  const zl = $("#ev-lecons"); zl.textContent = "";
  (r.lecons || []).forEach(l => { const m = l.mesure && l.mesure.n_apres ? ` · corrections dans ce domaine : ${Math.round(l.mesure.avant * 100)} % avant, ${Math.round(l.mesure.apres * 100)} % depuis` : "";
    zl.appendChild(ligneEv(l.texte, "Depuis le " + new Date(l.depuis * 1000).toLocaleDateString(HappyLangue.locale()) + (l.auto ? " (appliquée d'office)" : "") + m, [["Retirer", "danger", () => ev({ action: "desactiver", id: l.id })]])); });
  if (!(r.lecons || []).length) zl.innerHTML = '<p class="sous">Aucune leçon active.</p>';
  const zh = $("#ev-hist"); zh.textContent = "";
  (r.historique || []).forEach(h => zh.appendChild(ligneEv(h.detail, new Date(h.t * 1000).toLocaleString(HappyLangue.locale(), { dateStyle: "short", timeStyle: "short" }) + (h.annule ? " · annulé" : ""),
    h.annulable && !h.annule ? [["Annuler", "", () => ev({ action: "annuler", index: h.index })]] : [])));
  if (!(r.historique || []).length) zh.innerHTML = '<p class="sous">Rien pour l\'instant.</p>';
  const ze = $("#ev-ecartees"); ze.textContent = "";
  (r.ecartees || []).forEach(x => { const d = document.createElement("p"); d.className = "sous"; d.textContent = `${x.titre} — ${x.raison}`; ze.appendChild(d); });
  clearTimeout(majEvolution.t); if (r.en_cours && S.page === "reglages") majEvolution.t = setTimeout(() => ev(), 2500);
}
async function chargerEvolution() { majEvolution(await api("evolution")); }
function initEvolution() {
  $("#ev-niveau").onchange = e => ev({ action: "regler", cle: "niveau", valeur: e.target.value });
  $("#ev-heure").onchange = e => ev({ action: "regler", cle: "heure", valeur: parseInt(e.target.value || "3", 10) });
  $("#ev-go").onclick = () => { $("#ev-etat").textContent = "Réflexion en cours…"; ev({ action: "reflechir" }); };
  $("#ev-effacer").onclick = () => { if (confirm("Effacer tout le journal d'évolution ? (les leçons et modes déjà acceptés restent)")) ev({ action: "regler", cle: "effacer_journal", valeur: true }); };
}
function definirMode(mode, sauver = false) {
  S.mode = mode === "clair" ? "clair" : "sombre"; appliquerTheme(themeActif); fond.grille = null;
  $("#v-mode").textContent = S.mode === "clair" ? "Clair" : "Sombre";
  if (sauver) api("theme", { mode: S.mode });
}
/** Contraste renforcé : choisi ici, ou demandé par Windows (Accessibilité › Contraste). */
function majContraste() {
  S.fort = S.contraste || !!(window.matchMedia && matchMedia("(prefers-contrast: more)").matches);
  $("#v-contraste").textContent = S.fort ? "Activé" : "Désactivé"; $("#v-contraste").setAttribute("aria-pressed", S.fort);
}
/** Mode Économie allumé ou coupé (economie.js décide ; voir ses raisons). */
function majReduit(v, pourquoi) {
  $("#v-reduit").textContent = v ? "Activé" : "Désactivé"; $("#v-reduit").setAttribute("aria-pressed", v);
  $("#v-reduit-raison").textContent = v ? pourquoi : "";
  if (v === S.reduit) return;
  S.reduit = v; fond.grille = null; for (const n of sphères) n.qualite?.(v);
}
async function chargerModeles() {
  $("#v-cle-etat").textContent = S.stats.ia ? "Moteur IA en ligne." : "Aucune clé valide : le moteur IA est hors ligne.";
  const r = await api("modeles"); if (!r) return; const sel = $("#v-modele"); sel.innerHTML = "";
  const sp = $("#v-ia-principale");
  if (sp) {
    sp.innerHTML = "";
    (r.ia_choix || [["groq", "Groq", true, ""]]).forEach(([id, nom, ok, lien]) => { const o = document.createElement("option"); o.value = id; o.dataset.lien = lien || ""; o.dataset.nom = nom; o.dataset.ok = ok ? "1" : ""; o.textContent = ok ? nom : nom + " (clé à ajouter)"; if (id === r.ia_principale) o.selected = true; sp.appendChild(o); });
  }
  const liste = r.liste.length ? r.liste : [r.actuel];
  liste.forEach(m => { const o = document.createElement("option"); o.value = m; o.textContent = m; if (m === r.actuel) o.selected = true; sel.appendChild(o); });
  $("#v-modele-msg").textContent = r.erreur || (r.precedent ? "Version précédente : " + r.precedent : "");
  ouiNon($("#v-maj-auto"), r.maj_auto);
  api("conseil").then(c => { if (!c || !c.dispo) return; ouiNon($("#v-conseil"), c.auto);
    $("#v-conseil").onclick = async () => { await api("conseil", { action: "regler", cle: "auto", valeur: !c.auto }); chargerModeles(); };
    if (c.relecteur) $("#v-conseil-msg").textContent = `Un modèle rédige, un AUTRE le relit (en ce moment : ${c.relecteur.split(":").pop()}) et le premier corrige : réponses plus sûres, mais 2 à 3 fois plus de quota et de temps. Toujours possible à la demande : « réfléchis bien », « mode expert ».`; });
  $("#v-maj-auto").onclick = async () => { await api("modele_ia", { maj_auto: !r.maj_auto }); setTimeout(chargerModeles, 600); };
  if (r.maj_auto && r.epingle && r.epingle === r.actuel)
    $("#v-modele-msg").textContent = "Tu as choisi cette version à la main : HAPPY ne la change pas tout seul (sauf si Groq la retire).";
}
let reglagesModes = null;                                              // Réglages › Modes de vie, dessinés par modes.js
function ongletReglages(nom, cible) {
  [nom, cible] = trouver(nom, cible); viderRecherche();                  // un onglet mémorisé a pu déménager
  $$(".rg-onglets button").forEach(b => b.classList.toggle("actif", b.dataset.rg === nom));
  $$(".rg-vol").forEach(v => v.classList.toggle("actif", v.dataset.rg === nom));
  try { localStorage.setItem("jarvis_rg", nom); } catch (e) {}
  const c = $("#p-reglages .rg-corps"); if (c) c.scrollTop = 0;
  if (nom === "modes" && reglagesModes) reglagesModes.montrer();
  montrer(cible);
}
function ouvrirVolet() { try { ongletReglages(localStorage.getItem("jarvis_rg") || "general"); } catch (e) {} chargerCompetences(); chargerSysteme(); chargerRecherche(); chargerRoutines(); chargerSpotify(); chargerAuto(); chargerProfils(); chargerMail(); chargerSauvegarde(); chargerAudio(); chargerTelephone(); chargerMaison(); chargerFichiers(); chargerCerveau(); chargerConnexions(); chargerEvolution(); chargerEmploi(); }

function majRecherche(e) {
  if (!e) return;
  connecte("recherche", e.cle);
  $("#v-rech-etat").textContent = !e.dispo ? "Module de recherche absent." : e.cle ? "Recherche web active : HAPPY lit les résultats." : "Pas de clé : la recherche ouvre seulement Google.";
}
async function chargerRecherche() { majRecherche(await api("recherche")); }
// ---- Routines : liste + éditeur à modèles ----
const TYPES_ETAPE = {
  lancer_application: ["Ouvrir une application", "nom", "ex : Spotify"],
  ouvrir_projet: ["Ouvrir un projet dans VS Code", "dossier", "ex : D:\\Dev Jarvis"],
  lancer_playlist: ["Lancer une playlist Spotify", "lien", "colle le lien de la playlist (Partager › Copier le lien)"],
  ouvrir_site: ["Ouvrir un site", "site", "ex : youtube.com"],
  fermer_programme: ["Fermer un programme", "nom", "ex : Spotify"],
  regler_volume: ["Régler le volume (0 à 100)", "niveau", "ex : 30"],
  controle_media: ["Musique : lecture, pause, suivant", "action", "ex : lecture"],
  attendre: ["Attendre (secondes)", "secondes", "ex : 3"],
  eteindre_pc: ["Éteindre le PC (dernière étape, délai en s)", "delai", "ex : 60 (15 à 300, annulable)"],
  dire: ["Dire une phrase", "texte", "ex : Bon travail !"],
  briefing: ["Dire le briefing (météo, agenda, tâches, mails, actus)", null, "aucune valeur à saisir"],
};
const A = (nom) => ({ outil: "lancer_application", arguments: { nom } });
const MODELES_RT = {
  "Je suis rentré": { nom: "accueil", etapes: [A("Spotify"), { outil: "attendre", arguments: { secondes: 3 } }, { outil: "regler_volume", arguments: { action: "regler", niveau: 40 } }, { outil: "controle_media", arguments: { action: "lecture" } }] },
  "Travail": { nom: "travail", etapes: [A("Visual Studio Code"), A("Spotify"), { outil: "attendre", arguments: { secondes: 5 } }, { outil: "regler_volume", arguments: { action: "regler", niveau: 30 } }] },
  "Matin": { nom: "matin", etapes: [{ outil: "regler_volume", arguments: { action: "regler", niveau: 35 } }, { outil: "briefing", arguments: {} }] },
  "Détente": { nom: "detente", etapes: [A("Spotify"), { outil: "regler_volume", arguments: { action: "regler", niveau: 40 } }, { outil: "dire", arguments: { texte: "Bonne détente." } }] },
  "Soirée film": { nom: "film", etapes: [{ outil: "ouvrir_site", arguments: { site: "netflix.com" } }, { outil: "regler_volume", arguments: { action: "regler", niveau: 55 } }] },
  "Fin de journée": { nom: "fin de journee", etapes: [{ outil: "fermer_programme", arguments: { nom: "Visual Studio Code" } }, { outil: "fermer_programme", arguments: { nom: "Spotify" } }, { outil: "dire", arguments: { texte: "Bonne soirée !" } }, { outil: "eteindre_pc", arguments: { delai: 60 } }] },
};
let rtEtapes = [];
const rtValeur = e => { const cle = TYPES_ETAPE[e.outil] && TYPES_ETAPE[e.outil][1]; return cle ? String(e.arguments[cle] ?? "") : ""; };
function rtDessiner() {
  const zone = $("#rt-etapes"); zone.textContent = "";
  if (!rtEtapes.length) { const p = document.createElement("p"); p.className = "sous"; p.textContent = "Aucune étape : ajoute-en ci-dessous, ou choisis un modèle."; zone.appendChild(p); return; }
  rtEtapes.forEach((e, i) => {
    const l = document.createElement("div"); l.className = "bascule";
    const t = document.createElement("span"); t.textContent = (i + 1) + ". " + ((TYPES_ETAPE[e.outil] || [e.outil])[0]) + (rtValeur(e) ? " : " + rtValeur(e) : "");
    const x = document.createElement("button"); x.className = "btn pt danger"; x.textContent = "✕"; x.title = "Retirer l'étape"; x.onclick = () => { rtEtapes.splice(i, 1); rtDessiner(); };
    l.append(t, x); zone.appendChild(l);
  });
}
function rtCharger(nom, etapes) { $("#rt-nom").value = nom; rtEtapes = JSON.parse(JSON.stringify(etapes || [])); $("#rt-msg").textContent = ""; rtDessiner(); }
function rtArguments(outil, val) {
  if (outil === "regler_volume") return { action: "regler", niveau: Math.max(0, Math.min(100, parseInt(val, 10) || 0)) };
  if (outil === "eteindre_pc") return { delai: Math.max(15, Math.min(300, parseInt(val, 10) || 60)) };
  if (outil === "attendre") return { secondes: Math.max(1, Math.min(10, parseInt(val, 10) || 1)) };
  if (!TYPES_ETAPE[outil][1]) return {};
  return { [TYPES_ETAPE[outil][1]]: val };
}
function initRoutines() {
  const sel = $("#rt-type"); for (const [k, v] of Object.entries(TYPES_ETAPE)) sel.add(new Option(v[0], k));
  const maj = () => { $("#rt-val").placeholder = TYPES_ETAPE[sel.value][2]; $("#rt-val").disabled = !TYPES_ETAPE[sel.value][1]; }; sel.onchange = maj; maj();
  const m = $("#rt-modeles"); for (const nom of Object.keys(MODELES_RT)) { const b = document.createElement("button"); b.className = "btn pt"; b.textContent = nom; b.onclick = () => rtCharger(MODELES_RT[nom].nom, MODELES_RT[nom].etapes); m.appendChild(b); }
  $("#rt-add").onclick = () => {
    const val = $("#rt-val").value.trim(); if (!val && TYPES_ETAPE[sel.value][1]) { $("#rt-msg").textContent = "Remplis la valeur de l'étape."; return; }
    rtEtapes.push({ outil: sel.value, arguments: rtArguments(sel.value, val) }); $("#rt-val").value = ""; $("#rt-msg").textContent = ""; rtDessiner();
  };
  $("#rt-val").addEventListener("keydown", e => { if (e.key === "Enter") $("#rt-add").click(); });
  $("#rt-clear").onclick = () => rtCharger("", []);
  $("#rt-annuler").onclick = async () => { const r = await api("routines", { action: "annuler", nom: "" }); toast(r ? r.message : "Erreur.", "info"); };
  $("#rt-save").onclick = async () => {
    const nom = $("#rt-nom").value.trim(); if (!nom) { $("#rt-msg").textContent = "Donne un nom à la routine (ex : travail)."; return; }
    const r = await api("routines", { action: "creer", nom, etapes: rtEtapes });
    $("#rt-msg").textContent = r ? r.message : "Erreur."; if (r && r.routines) majRoutines(r.routines);
    if (r && r.ok) toast("Routine enregistrée.", "info");
  };
  rtDessiner();
}
function majRoutines(liste) {
  const zone = $("#v-routines"); zone.textContent = "";
  if (!Array.isArray(liste) || !liste.length) { const p = document.createElement("p"); p.className = "sous"; p.textContent = "Aucune routine pour le moment."; zone.appendChild(p); return; }
  for (const r of liste) {
    const ligne = document.createElement("div"); ligne.className = "bascule"; ligne.style.alignItems = "flex-start";
    const info = document.createElement("span"); const nom = document.createElement("b"); nom.textContent = r.nom;
    const det = document.createElement("div"); det.className = "sous"; det.textContent = r.etapes.join(" · ");
    info.append(nom, det);
    const act = document.createElement("span"); act.style.cssText = "display:flex;gap:4px;flex:none";
    const go = document.createElement("button"); go.className = "btn primaire"; go.textContent = "Lancer";
    go.onclick = async () => { await api("routines", { action: "lancer", nom: r.nom }); toast("Routine « " + r.nom + " » lancée.", "info"); };
    const ed = document.createElement("button"); ed.className = "btn"; ed.textContent = "✎"; ed.title = "Modifier";
    ed.onclick = () => { rtCharger(r.nom, r.brut || []); $("#rt-nom").scrollIntoView({ block: "center" }); };
    const sup = document.createElement("button"); sup.className = "btn danger"; sup.textContent = "✕"; sup.title = "Supprimer";
    sup.onclick = async () => { const x = await api("routines", { action: "supprimer", nom: r.nom }); if (x) majRoutines(x.routines); };
    act.append(go, ed, sup); ligne.append(info, act); zone.appendChild(ligne);
  }
}
async function chargerRoutines() { majRoutines(await api("routines")); }
// ---- Sauvegarde / restauration ----
function majSauvegarde(e) {
  if (!e || e.dispo === false) { if (e && e.message) $("#sv-msg").textContent = e.message; return; }
  $("#sv-auto").textContent = e.auto ? "Activée" : "Désactivée";
  $("#sv-cles").textContent = e.chiffre
    ? "Tes clés et tes connexions y sont chiffrées pour ton compte Windows : sur un autre PC, copie le .zip dans le dossier de sauvegardes, restaure-le, puis reconnecte tes services."
    : "Tes clés et tes connexions n'y sont pas copiées : sur un autre PC, copie le .zip dans le dossier de sauvegardes, restaure-le, puis reconnecte tes services.";
  const vieilles = e.a_nettoyer || 0;                    // sauvegardes d'avant la 10.1 : leurs clés se lisent encore
  $("#sv-nettoyage").hidden = !vieilles;
  $("#sv-nettoyage-titre").textContent = vieilles > 1 ? `${vieilles} anciennes sauvegardes laissent encore lire tes clés.` : "Une ancienne sauvegarde laisse encore lire tes clés.";
  $("#sv-nettoyage-texte").textContent = (e.chiffre ? "HAPPY peut les y chiffrer pour ton compte Windows." : "HAPPY peut les en retirer.") + " Le reste de la sauvegarde ne change pas, et tes connexions d'aujourd'hui restent en place.";
  $("#sv-ancien").hidden = !e.ancien_dossier;
  $("#sv-ancien-texte").textContent = `Il vient de l'ancienne version (${e.ancien_dossier || ""}). Si tu ne t'en sers plus, tu peux le supprimer : HAPPY n'en a plus besoin.`;
  const zone = $("#sv-liste"); zone.innerHTML = "";
  if (!(e.sauvegardes || []).length) { const p = document.createElement("p"); p.className = "sous"; p.textContent = "Aucune sauvegarde pour l'instant."; zone.appendChild(p); }
  for (const s of (e.sauvegardes || []).slice(0, 12)) {
    const l = document.createElement("div"); l.className = "rangee"; l.style.padding = "3px 0";
    const i = document.createElement("span"); i.style.flex = "1";
    i.textContent = new Date(s.date * 1000).toLocaleString(HappyLangue.locale(), { dateStyle: "short", timeStyle: "short" }) + " · " + (s.type === "auto" ? "auto" : s.type === "avant" ? "avant restauration" : "manuelle") + " · " + Math.max(1, Math.round(s.taille / 1024)) + " Ko";
    const r = document.createElement("button"); r.className = "btn"; r.textContent = "Restaurer";
    r.onclick = async () => { if (confirm("Restaurer cette sauvegarde ? Tes données actuelles seront remplacées (une copie de sécurité est faite avant). HAPPY devra être relancé.")) majSauvegarde(await api("sauvegarde", { action: "restaurer", nom: s.nom })); };
    const x = document.createElement("button"); x.className = "btn danger"; x.textContent = "✕";
    x.onclick = async () => { if (confirm("Supprimer cette sauvegarde ?")) majSauvegarde(await api("sauvegarde", { action: "supprimer", nom: s.nom })); };
    l.append(i, r, x); zone.appendChild(l);
  }
  $("#sv-msg").textContent = e.message || "";
}
async function chargerSauvegarde() { majSauvegarde(await api("sauvegarde")); }
function initSauvegarde() {
  $("#sv-creer").onclick = async () => { $("#sv-msg").textContent = "Sauvegarde en cours…"; majSauvegarde(await api("sauvegarde", { action: "creer" })); };
  $("#sv-dossier").onclick = async () => majSauvegarde(await api("sauvegarde", { action: "dossier" }));
  $("#sv-ancien-ouvrir").onclick = async () => majSauvegarde(await api("sauvegarde", { action: "ancien_dossier" }));
  $("#sv-nettoyer").onclick = async () => {
    if (!confirm("Nettoyer les anciennes sauvegardes ? Elles sont refaites sans clé lisible, puis vérifiées. C'est définitif.")) return;
    $("#sv-nettoyer").disabled = true; $("#sv-msg").textContent = "Nettoyage en cours…";
    majSauvegarde(await api("sauvegarde", { action: "nettoyer" }));
    $("#sv-nettoyer").disabled = false; $("#sv-creer").focus();
  };
  $("#sv-auto").onclick = async () => { const e = await api("sauvegarde"); majSauvegarde(await api("sauvegarde", { action: "auto", valeur: !(e && e.auto) })); };
}
// ---- Mail (boîte aux lettres : lecture + brouillons) ----
let mlServeurs = null;                                                 // trouvés par HAPPY pour une adresse à son propre nom de domaine
function majMail(e) {
  if (!e) return;
  const auto = e.auto || {}, occupe = !!auto.actif;
  connecte("mail", e.configure);
  $("#ml-form").hidden = !!e.configure; $("#ml-relie").hidden = !e.configure;
  $("#ml-compte").textContent = e.configure ? "Connecté : " + e.adresse : "";
  $("#ml-etat").textContent = e.dispo === false ? "Module mail absent." : e.message || (!auto.ok && auto.message) || "";
  $("#ml-auto").disabled = $("#ml-adr").disabled = occupe; $("#ml-annuler").hidden = !occupe;
  if (e.saisir) { $("#ml-main").hidden = false; mlServeurs = e.serveurs || null; }
  if (e.demander_serveurs) $("#ml-serveurs").hidden = false;
  clearTimeout(majMail.t); if (occupe) majMail.t = setTimeout(async () => majMail(await api("mail")), 1500);
}
async function chargerMail() { majMail(await api("mail")); }
function initMail() {
  $("#ml-auto").onclick = async () => {
    $("#ml-main").hidden = $("#ml-serveurs").hidden = true; $("#ml-etat").textContent = "Je regarde…"; $("#ml-auto").disabled = true;
    const r = await api("mail", { action: "auto", adresse: $("#ml-adr").value.trim() });
    majMail(r && r.ok ? { ...r, auto: { actif: true, message: r.message } } : r); if (!r) $("#ml-auto").disabled = false;
    if (r && r.saisir) $("#ml-mdp").focus();
  };
  $("#ml-adr").onkeydown = e => { if (e.key === "Enter") $("#ml-main").hidden ? $("#ml-auto").click() : $("#ml-mdp").focus(); };
  $("#ml-mdp").onkeydown = e => { if (e.key === "Enter") $("#ml-ok").click(); };
  $("#ml-annuler").onclick = async () => majMail(await api("mail", { action: "annuler" }));
  $("#ml-montrer").onclick = e => { e.preventDefault(); $("#ml-main").hidden = false; ($("#ml-adr").value ? $("#ml-mdp") : $("#ml-adr")).focus(); };
  $("#ml-ok").onclick = async () => {
    $("#ml-etat").textContent = "Vérification…";
    const [imap, smtp, port] = $("#ml-serveurs").hidden && mlServeurs ? mlServeurs : [$("#ml-imap").value.trim(), $("#ml-smtp").value.trim(), 0];
    const r = await api("mail", { action: "connecter", adresse: $("#ml-adr").value.trim(), mdp: $("#ml-mdp").value, imap, smtp, port });
    if (r && r.ok) $("#ml-mdp").value = "";
    majMail(r);
  };
  $("#ml-off").onclick = async () => { if (confirm("Déconnecter la boîte mail ?")) majMail(await api("mail", { action: "deconnecter" })); };
}
// ---- Profils (une mémoire et une conversation par personne) ----
let PROFILS = null;
function majProfils(e) {
  if (!e || e.dispo === false) return;
  PROFILS = e;
  const zone = $("#pf-liste"); zone.innerHTML = "";
  for (const p of e.profils || []) {
    const ligne = document.createElement("div"); ligne.className = "rangee"; ligne.style.padding = "4px 0";
    const info = document.createElement("span"); info.style.flex = "1";
    info.textContent = (p.id === e.actif ? "● " : "○ ") + p.nom + (p.prenom && p.prenom !== p.nom ? " (" + p.prenom + ")" : "") + " — " + p.souvenirs + " souvenir" + (p.souvenirs > 1 ? "s" : "");
    const go = document.createElement("button"); go.className = "btn" + (p.id === e.actif ? " primaire" : ""); go.textContent = p.id === e.actif ? "Actif" : "Activer";
    go.disabled = p.id === e.actif; go.onclick = async () => majProfils(await api("profils", { action: "activer", id: p.id }));
    const pn = document.createElement("button"); pn.className = "btn"; pn.textContent = "Prénom"; pn.title = "Comment HAPPY t'appelle";
    pn.onclick = async () => { const v = prompt("Comment HAPPY doit-il appeler cette personne ?", p.prenom || ""); if (v !== null) majProfils(await api("profils", { action: "prenom", id: p.id, prenom: v })); };
    ligne.append(info, go, pn);
    if (p.id !== "principal") {
      const sup = document.createElement("button"); sup.className = "btn danger"; sup.textContent = "✕"; sup.title = "Supprimer (efface sa mémoire, son visage et sa voix)"; sup.setAttribute("aria-label", "Supprimer le profil " + p.nom);
      sup.onclick = async () => { if (confirm("Supprimer le profil « " + p.nom + " », toute sa mémoire, son visage et sa voix ?")) majProfils(await api("profils", { action: "supprimer", id: p.id })); };
      ligne.appendChild(sup);
    }
    zone.appendChild(ligne);
  }
  $("#pf-msg").textContent = e.message || "";
  if (e.message || e.profils) rafraichirListeTel();
}
async function chargerProfils() { majProfils(await api("profils")); majLocuteurs(await api("locuteurs")); majVisages(await api("visage")); }
// ---- Reconnaissance du visage (happy_visage) : configuration comme sur un téléphone ----
function majVisages(r) {
  if (!r || r.dispo === false) return;
  $("#vi-bloc").hidden = !!r.reservee;                       // visage : réservé au créateur, rien à montrer chez les autres
  if (r.reservee) return;
  $("#vi-resume").textContent = "À ta voix ou à ton visage";
  ouiNon($("#vi-ouverture"), r.ouverture); ouiNon($("#vi-nouveaux"), r.nouveaux);
  $("#vi-val").textContent = r.bibliotheque ? "" : "· OpenCV absent (relance build_exe.bat)";
  const vus = Object.fromEntries((r.visages || []).map(v => [v.profil, v])), z = $("#vi-liste"); z.textContent = "";
  for (const p of (PROFILS && PROFILS.profils) || []) {
    const l = document.createElement("div"); l.className = "bascule";
    const t = document.createElement("span"); t.className = "sous"; t.textContent = `🙂 ${p.nom} : ` + (vus[p.id] ? "visage configuré" : "visage non configuré");
    const b = document.createElement("button"); b.className = "btn" + (vus[p.id] ? " danger" : ""); b.disabled = !r.bibliotheque;
    b.textContent = vus[p.id] ? "Effacer le visage" : "Configurer";
    b.onclick = async () => {
      if (vus[p.id]) return majVisages(await api("visage", { action: "regler", cle: "oublier", valeur: p.nom }));
      await configurerVisage(api, p.nom); majVisages(await api("visage"));
    };
    l.append(t, b); z.appendChild(l);
  }
}
// ---- Reconnaître qui parle (happy_locuteurs) ----
function majLocuteurs(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#lo-actif"), r.actif); ouiNon($("#lo-invite"), r.invite); if ("voix_connues" in r) ouiNon($("#lo-connues"), r.voix_connues);
  $("#lo-val").textContent = !r.bibliotheque ? "· sherpa-onnx absent (relance build_exe.bat)" : r.telechargement ? "· téléchargement du modèle (40 Mo)…" : "";
  const voix = Object.fromEntries((r.voix || []).map(v => [v.id, v])), z = $("#lo-liste"); z.textContent = "";
  for (const p of (PROFILS && PROFILS.profils) || []) {
    const l = document.createElement("div"); l.className = "bascule";
    const t = document.createElement("span"); t.className = "sous"; t.textContent = `🎙 ${p.nom} : ` + (voix[p.id] ? "voix enregistrée" : "voix non enregistrée");
    const b = document.createElement("button"); b.className = "btn" + (voix[p.id] ? " danger" : "");
    b.textContent = voix[p.id] ? "Effacer la voix" : "Apprendre sa voix";
    b.onclick = async () => majLocuteurs(await api("locuteurs", { action: "regler", cle: voix[p.id] ? "oublier" : "apprendre", valeur: voix[p.id] ? p.id : p.nom }));
    l.append(t, b); z.appendChild(l);
  }
  if (r.inscription) $("#lo-msg").textContent = `Inscription de la voix de ${r.inscription.nom} : parle au micro du PC (${r.inscription.phrases} phrase(s) sur 3).`;
}
function majTempsReel(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#tr-naturelle"), r.interruption_naturelle);
  if (document.activeElement !== $("#tr-fin")) $("#tr-fin").value = r.fin_de_phrase_s;
  $("#tr-fin-val").textContent = Number(r.fin_de_phrase_s).toFixed(1).replace(".", ",") + " s";
  if (r.latence_moyenne_s != null) $("#tr-latence").textContent = `Latence (fin de ta phrase → premier son de HAPPY) : dernière ${String(r.latence_derniere_s).replace(".", ",")} s, moyenne ${String(r.latence_moyenne_s).replace(".", ",")} s sur ${r.mesures} réponse(s).`;
}
function majCalibrageReveil(c) {
  if (!c) return;
  $("#a-reveil-calib-msg").textContent = c.etape === "mot" ? "🎙 PHASE 1/2 : " + c.message : c.etape === "fond" ? "🗣 PHASE 2/2 : " + c.message : (c.message || "");
  $("#a-reveil-appliquer").hidden = !(c.etape === "fini" && c.resultat && c.resultat.seuil_conseille);
  $("#a-reveil-calib").disabled = c.etape === "mot" || c.etape === "fond";
}
function initTempsReel() {
  const tr = c => api("temps_reel", c).then(majTempsReel);
  $("#tr-naturelle").onclick = () => tr({ action: "regler", cle: "interruption_naturelle", valeur: !$("#tr-naturelle").dataset.v });
  $("#tr-fin").oninput = e => { $("#tr-fin-val").textContent = Number(e.target.value).toFixed(1).replace(".", ",") + " s"; };
  $("#tr-fin").onchange = e => tr({ action: "regler", cle: "fin_de_phrase_s", valeur: parseFloat(e.target.value) });
  setInterval(async () => { if (S.page === "reglages" && !document.hidden) majTempsReel(await api("temps_reel")); }, 5000);
  $("#a-reveil-calib").onclick = async () => {
    majCalibrageReveil((await api("temps_reel", { action: "regler", cle: "calibrer_reveil" }) || {}).calibrage_reveil);
    const t = setInterval(async () => { const r = await api("temps_reel"); const c = r && r.calibrage_reveil; majCalibrageReveil(c); if (!c || c.etape === "fini" || !c.etape) clearInterval(t); }, 1000);
  };
  $("#a-reveil-appliquer").onclick = async () => { await api("temps_reel", { action: "regler", cle: "appliquer_seuil_reveil" }); toast("Seuil du réveil appliqué.", "info"); chargerAudio(); $("#a-reveil-appliquer").hidden = true; };
}
function initVisages() {
  $("#vi-nouveaux").onclick = async () => majVisages(await api("visage", { action: "regler", cle: "nouveaux", valeur: !$("#vi-nouveaux").dataset.v }));
  $("#vi-ouverture").onclick = async () => majVisages(await api("visage", { action: "regler", cle: "ouverture", valeur: !$("#vi-ouverture").dataset.v }));
}
function initLocuteurs() {
  const lo = c => api("locuteurs", c).then(majLocuteurs);
  $("#lo-actif").onclick = () => lo({ action: "regler", cle: "actif", valeur: !$("#lo-actif").dataset.v });
  $("#lo-invite").onclick = () => lo({ action: "regler", cle: "invite", valeur: !$("#lo-invite").dataset.v });
  $("#lo-connues").onclick = () => lo({ action: "regler", cle: "voix_connues", valeur: !$("#lo-connues").dataset.v });
  setInterval(async () => { if (S.page === "reglages" && !document.hidden) { const r = await api("locuteurs"); if (r && r.inscription) majLocuteurs(r); } }, 3000);
}
function initProfils() {
  $("#pf-add").onclick = async () => { const n = $("#pf-nom").value.trim(); if (!n) return; const r = await api("profils", { action: "creer", nom: n }); if (r && r.ok) $("#pf-nom").value = ""; majProfils(r); };
}
// ---- Automatisations (routines lancées à heure fixe ou selon la présence du téléphone) ----
function majAuto(e) {
  if (!e) return;
  const sel = $("#au-mode"), ancien = sel.value;
  sel.innerHTML = ""; for (const m of e.modes || []) { const o = document.createElement("option"); o.value = o.textContent = m; sel.appendChild(o); }
  if (ancien) sel.value = ancien;
  const zone = $("#au-liste"); zone.innerHTML = "";
  if (!(e.regles || []).length) { const p = document.createElement("p"); p.className = "sous"; p.textContent = "Aucune automatisation."; zone.appendChild(p); }
  for (const r of e.regles || []) {
    const ligne = document.createElement("div"); ligne.className = "rangee"; ligne.style.padding = "4px 0";
    const info = document.createElement("span"); info.style.flex = "1"; info.style.opacity = r.actif ? "1" : ".5";
    info.textContent = r.demande ? "🗓 " + r.texte.replace(/^demande /, "Demande ") : r.rappel ? "Rappel " + r.texte : "Routine « " + r.mode + " » " + r.texte;
    if (r.resultat) info.title = `Dernier résultat (${r.resultat.t}) :\n${r.resultat.texte}`;
    const bas = document.createElement("button"); bas.className = "btn"; bas.textContent = r.actif ? "Actif" : "Pause";
    bas.onclick = async () => majAuto(await api("auto", { action: "basculer", id: r.id }));
    const sup = document.createElement("button"); sup.className = "btn danger"; sup.textContent = "✕";
    sup.onclick = async () => majAuto(await api("auto", { action: "supprimer", id: r.id }));
    ligne.append(info, bas, sup); zone.appendChild(ligne);
  }
  if (e.message) $("#au-msg").textContent = e.message;
  else $("#au-msg").textContent = e.presence ? "Présence : " + (e.presence === "maison" ? "à la maison" : "absent") + "." : "";
}
async function chargerAuto() {
  majAuto(await api("auto"));
  const e = await api("auto", { action: "appareils" });
  if (!e) return;
  const sel = $("#au-tel"); sel.innerHTML = "";
  const aucun = document.createElement("option"); aucun.value = ""; aucun.textContent = "— aucun —"; sel.appendChild(aucun);
  for (const a of e.appareils || []) { const o = document.createElement("option"); o.value = a.nom; o.textContent = a.nom + (a.os ? " (" + a.os + ")" : ""); sel.appendChild(o); }
  sel.value = e.telephone || "";
}
function initAuto() {
  const maj = () => { const t = $("#au-type").value; $("#au-heure-zone").hidden = !["heure", "demande"].includes(t);
    $("#au-demande-zone").hidden = t !== "demande"; $("#au-mode").hidden = t === "demande"; };
  $("#au-type").onchange = maj; maj();
  $("#au-add").onclick = async () => {
    $("#au-msg").textContent = "";
    const t = $("#au-type").value, demande = t === "demande" ? $("#au-demande").value.trim() : "";
    if (t === "demande" && !demande) { $("#au-msg").textContent = "Écris la demande à faire."; return; }
    majAuto(await api("auto", { action: "creer", mode: $("#au-mode").value, type: t === "demande" ? "heure" : t, demande, heure: $("#au-heure").value, jours: $("#au-jours").value.split(",").map(Number) }));
    if (demande) $("#au-demande").value = "";
  };
  $("#au-tel").onchange = async () => majAuto(await api("auto", { action: "telephone", nom: $("#au-tel").value }));
}
// ---- Spotify (connexion officielle pour lancer les playlists) ----
let spTimer = null;
function majSpotify(e) {
  if (!e) return;
  const el = $("#sp-etat"); connecte("spotify", e.connecte);
  el.textContent = e.dispo === false ? "Module Spotify absent." : e.connecte
    ? "Connecté" + (e.nom ? " : " + e.nom : "") + (e.premium === false ? " — attention : compte gratuit, la lecture automatique exige Premium." : ".")
    : (e.message || "Non connecté.");
  $("#sp-off").hidden = !e.connecte; $("#sp-ok").hidden = !!e.connecte; $("#sp-id").hidden = !!e.connecte; $("#sp-aide").hidden = !!e.connecte;
  clearTimeout(spTimer); if (e.en_cours) spTimer = setTimeout(chargerSpotify, 2000);
}
async function chargerSpotify() { majSpotify(await api("spotify")); }
function initSpotify() {
  $("#sp-ok").onclick = async () => { majSpotify(await api("spotify", { action: "connecter", client_id: $("#sp-id").value.trim() })); };
  $("#sp-off").onclick = async () => { majSpotify(await api("spotify", { action: "deconnecter" })); };
}
async function suivreRecherche() {           // tant que HAPPY travaille, on affiche où il en est
  const e = await api("recherche");
  if (!e || !e.auto) { $("#v-rech-auto").disabled = false; return; }
  if (e.auto.actif) { $("#v-rech-etat").textContent = e.auto.message; setTimeout(suivreRecherche, 1500); return; }
  $("#v-rech-auto").disabled = false; majRecherche(e); $("#v-rech-etat").textContent = e.auto.message;
}
function initRecherche() {
  $("#v-rech-auto").onclick = async () => {
    $("#v-rech-auto").disabled = true;
    const r = await api("recherche", { auto: true });
    if (r && r.ok) { $("#v-rech-etat").textContent = r.message; suivreRecherche(); return; }
    $("#v-rech-auto").disabled = false; $("#v-rech-etat").textContent = (r && r.message) || "Erreur.";
  };
  $("#v-rech-ok").onclick = async () => {
    const cle = $("#v-rech").value.trim(); $("#v-rech-etat").textContent = "Vérification…";
    const r = await api("recherche", { cle }); $("#v-rech").value = "";
    if (r) { majRecherche(r); if (r.message) $("#v-rech-etat").textContent = r.message; }
  };
}


// ============================================================
// TÉLÉPHONE (assistant de connexion + appairage)
// ============================================================
const TEL = { etat: null, sondage: null, fin: 0, qr2: false };
function dessinerQR(texte, canvas) {
  if (!canvas || typeof qrcode !== "function") return false;
  const q = qrcode(0, "M"); q.addData(texte); q.make();
  const n = q.getModuleCount(), g = canvas.getContext("2d"), taille = canvas.width, cell = Math.max(1, Math.floor((taille - 16) / n)), off = Math.floor((taille - cell * n) / 2);
  g.fillStyle = "#fff"; g.fillRect(0, 0, taille, taille); g.fillStyle = "#000";
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) g.fillRect(off + c * cell, off + r * cell, cell, cell);
  return true;
}
function quand(t) { const m = Math.round((Date.now() / 1000 - t) / 60); return m < 1 ? "à l'instant" : m < 60 ? `il y a ${m} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`; }
function majTelephone(e) {
  if (!e || e.dispo === false) { $("#t-etat").textContent = "Module téléphone absent de cette version."; return; }
  if (!e.tailscale && TEL.etat) { e.tailscale = TEL.etat.tailscale; e.assistant = e.assistant || TEL.etat.assistant; }
  if (e.groupe === undefined && TEL.etat) e.groupe = TEL.etat.groupe;
  TEL.etat = e;
  majGroupe(e.groupe);
  $("#t-actif").textContent = e.actif ? "Activé" : "Désactivé";
  $("#t-detail").hidden = !e.actif;
  $("#t-etat").textContent = e.erreur ? e.erreur : e.actif ? "Suis les étapes ci-dessous : HAPPY s'occupe du reste." : "Désactivé : rien n'est accessible depuis l'extérieur.";
  const a = e.assistant, ts = e.tailscale;
  if (a) {
    $$("#t-etapes li").forEach((li, i) => { li.classList.toggle("fait", !!a.etapes[i]); li.classList.toggle("courant", a.etape === i + 1 && !a.etapes[i]); });
    const job = a.job || {}, occupe = job.etat === "en_cours";
    const b = $("#t-suite"); b.textContent = occupe ? "En cours…" : a.bouton; b.disabled = occupe;
    $("#t-job").textContent = occupe ? (job.message || ({ installation: "Installation de Tailscale… Windows peut te demander l'autorisation.", connexion: "Connexion à Tailscale… une page de connexion va s'ouvrir.", publication: "Activation de l'accès sécurisé…" }[job.nom] || "…"))
      : job.etat === "echec" ? "⚠ " + (job.message || "L'étape n'a pas abouti.") : "";
    $("#t-ts-off").hidden = !(ts && ts.serve_actif);
    if (!TEL.qr2) TEL.qr2 = dessinerQR("https://tailscale.com/download", $("#t-qr2"));
    // tant qu'une étape est en cours ou qu'il en reste une, on rafraîchit
    clearInterval(TEL.sondage); TEL.sondage = null;
    if (e.actif && S.page === "reglages" && (occupe || a.etape < 4 || e.code)) TEL.sondage = setInterval(rafraichirTelephone, 3000);
  }
  const zone = $("#t-appareils"); zone.textContent = "";
  for (const ap of e.appareils || []) {
    const l = document.createElement("div"); l.className = "t-appareil";
    const i = document.createElement("span"), nom = document.createElement("b"), pt = document.createElement("small");
    nom.textContent = ap.nom; pt.textContent = "vu " + quand(ap.vu); i.append(nom, pt);
    const b = document.createElement("button"); b.className = "btn danger"; b.textContent = "Révoquer";
    b.onclick = async () => majTelephone(await api("telephone", { action: "revoquer", id: ap.id }));
    const sel = document.createElement("select"); sel.className = "champ court"; sel.title = "Profil utilisé par ce téléphone"; sel.style.maxWidth = "120px";
    for (const p of (PROFILS && PROFILS.profils) || []) { const o = document.createElement("option"); o.value = p.id; o.textContent = p.nom; sel.appendChild(o); }
    sel.value = (PROFILS && PROFILS.appareils && PROFILS.appareils[ap.id]) || "principal";
    sel.onchange = async () => majProfils(await api("profils", { action: "appareil", appareil: ap.id, id: sel.value }));
    l.append(i, sel, b); zone.appendChild(l);
  }
  if (e.code) {
    const brut = e.code.code.replace("-", "");
    $("#t-appairage").hidden = false; $("#t-code-val").textContent = e.code.code;
    const url = ts && ts.serve_actif ? ts.url + "#code=" + brut : "";
    $("#t-qr").style.display = url && dessinerQR(url, $("#t-qr")) ? "block" : "none";
    $("#t-url").textContent = url ? "Sur iPhone : ouvre " + ts.url + " dans Safari, ajoute-la à l'écran d'accueil, puis tape ce code dans l'appli. Sur Android : scanne le QR code. Valable 5 minutes, une seule fois."
      : "Termine d'abord les étapes ci-dessus.";
    TEL.fin = Date.now() + e.code.expire_dans * 1000;
  } else $("#t-appairage").hidden = true;
}
// ---- Plusieurs PC (groupe) ----
function majGroupe(g, msg) {
  const zone = $("#t-groupe"); if (!zone) return;
  zone.hidden = !g; if (!g) return;
  if (msg !== undefined) $("#g-msg").textContent = msg || "";
  const liste = $("#g-membres"); liste.textContent = "";
  const ligne = (nom, detail, etat, bouton) => {
    const l = document.createElement("div"); l.className = "g-pc";
    const pt = document.createElement("i"); if (etat !== null) pt.className = etat ? "ok" : "ko";
    const t = document.createElement("span"), b = document.createElement("b"), s = document.createElement("small");
    b.textContent = nom; s.textContent = detail; t.append(b, s); l.append(pt, t); if (bouton) l.append(bouton); liste.appendChild(l);
  };
  if (g.actif) {
    ligne((g.moi.nom || "Ce PC") + " (ce PC)", g.moi.url || "adresse Tailscale inconnue", true);
    for (const m of g.membres) {
      const b = document.createElement("button"); b.className = "btn danger"; b.textContent = "Retirer";
      b.onclick = async () => { if (!confirm(`Retirer « ${m.nom} » du groupe ?`)) return; const r = await api("telephone", { action: "groupe_retirer", id: m.id }); if (r) { majTelephone(r); majGroupe(r.groupe, r.message); } };
      const etat = m.en_ligne === true ? "en ligne" : m.en_ligne === false ? "hors ligne" + (m.vu ? ` · vu ${quand(m.vu)}` : "") : (m.vu ? `vu ${quand(m.vu)}` : "pas encore joint");
      ligne(m.nom, `${etat} · ${m.url}`, m.en_ligne === null || m.en_ligne === undefined ? null : m.en_ligne, b);
    }
    // relais OneDrive : quand les PC ne sont pas allumés en même temps
    const r = g.relais || {};
    if (r.dossier) ligne("Relais OneDrive (chiffré)", r.message || (r.t ? `dernier passage ${quand(r.t)} · ${r.dossier}` : `en attente · ${r.dossier}`), r.message ? false : (r.t ? true : null));
    else ligne("Relais OneDrive", r.message || "coupé : les PC s'échangent seulement quand ils sont allumés en même temps", null);
  }
  $("#g-sync").hidden = $("#g-quitter").hidden = !g.actif;
  const cle = g.cle;
  $("#g-cle-zone").hidden = !cle;
  if (cle) { $("#g-cle-val").textContent = cle.texte; $("#g-cle-aide").textContent = `Colle cette clé sur l'autre PC (Réglages › Téléphone › Plusieurs PC). Valable ${Math.max(1, Math.round(cle.expire_dans / 60))} min, une seule fois.`; }
}
// ---- Emploi du temps du lycée (happy_emploi) ----
async function chargerEmploi() { majEmploi(await api("emploi")); }
function majEmploi(r, msg) {
  if (!r || r.dispo === false || !$("#em-etat")) return;
  connecte("agenda", r.lien || r.perso?.lien || r.ecoledirecte?.relie);
  $("#em-etat").textContent = r.lien ? `Relié à ${r.hote} · ${r.nb} cours ou événements` + (r.maj ? ` · lu ${quand(r.maj)}` : "") : "Aucun emploi du temps relié.";
  $("#em-retirer").hidden = !r.lien; $("#em-maj").hidden = !r.relie;
  const pe = r.perso;
  if (pe && $("#em-perso-etat")) {
    $("#em-perso-etat").textContent = pe.lien ? `Agenda perso relié (${pe.hote}) · ${pe.nb} événements` + (pe.message ? ` · ${pe.message}` : "") : "Agenda perso (Apple, Google, Outlook) : non relié. iPhone : Calendrier › Calendriers › ⓘ › Calendrier public › Envoyer le lien.";
    $("#em-perso-retirer").hidden = !pe.lien;
  }
  const ed = r.ecoledirecte;
  if (ed && $("#em-ed")) {
    $("#em-ed").textContent = ed.relie ? `EcoleDirecte : connecté (${ed.identifiant}${ed.etab ? " · " + ed.etab : ""})` + (r.lien ? " · le lien iCal passe en premier" : "") : "EcoleDirecte : non connecté.";
    const sc = r.scolaire;
    if (ed.relie && sc && sc.maj) $("#em-ed").textContent += ` · ${sc.nb_devoirs} devoir${sc.nb_devoirs > 1 ? "s" : ""} à faire, ${sc.nb_notes} note${sc.nb_notes > 1 ? "s" : ""} · rappel la veille à ${sc.rappel_h} h`;
    $("#em-ed-ok").hidden = !!ed.relie; $("#em-ed-oublier").hidden = !ed.relie;
  }
  $("#em-preavis").value = String(r.preavis);
  $("#em-detect").textContent = r.detection ? "Activé" : "Désactivé"; $("#em-detect").dataset.v = r.detection ? "1" : "";
  $("#em-msg").textContent = msg ?? r.message ?? "";
}
function initEmploi() {
  if (!$("#em-ok")) return;
  const regler = async (cle, valeur, attente) => { if (attente) $("#em-msg").textContent = attente; const r = await api("emploi", { action: "regler", cle, valeur }); majEmploi(r, r && r.message); };
  $("#em-ok").onclick = () => { const v = $("#em-lien").value.trim(); if (!v) { $("#em-msg").textContent = "Colle d'abord le lien iCal."; return; } $("#em-lien").value = ""; regler("lien", v, "Lecture de l'emploi du temps…"); };
  $("#em-maj").onclick = () => regler("actualiser", null, "Lecture…");
  // la connexion se fait dans le briefing de la conversation (identifiant, mot de passe, question de sécurité)
  $("#em-ed-ok").onclick = async () => { $("#em-msg").textContent = "Le formulaire EcoleDirecte s'ouvre dans la conversation."; await api("emploi", { action: "regler", cle: "journee_relier", valeur: "" }); };
  $("#em-perso-ok").onclick = () => { const v = $("#em-perso-lien").value.trim(); if (!v) { $("#em-msg").textContent = "Colle d'abord le lien de ton agenda."; return; } $("#em-perso-lien").value = ""; regler("perso_lien", v, "Lecture de ton agenda perso…"); };
  $("#em-perso-retirer").onclick = () => { if (confirm("Retirer ton agenda perso de HAPPY ?")) regler("perso_lien", ""); };
  $("#em-ed-oublier").onclick = () => { if (confirm("Déconnecter EcoleDirecte et effacer l'identifiant et le mot de passe de ce PC ?")) regler("ed_oublier"); };
  $("#em-retirer").onclick = () => { if (confirm("Retirer l'emploi du temps de HAPPY ?")) regler("lien", ""); };
  $("#em-preavis").onchange = e => regler("preavis", Number(e.target.value));
  $("#em-detect").onclick = () => regler("detection", !$("#em-detect").dataset.v);
}
function initGroupe() {
  const action = async (corps, attente) => { $("#g-msg").textContent = attente || ""; const r = await api("telephone", corps); if (r) { majTelephone(r); majGroupe(r.groupe, r.message); } return r; };
  $("#g-cle").onclick = () => action({ action: "groupe_cle" });
  $("#g-sync").onclick = () => action({ action: "groupe_sync" }, "Synchronisation…");
  $("#g-quitter").onclick = () => { if (confirm("Ce PC quitte le groupe : le téléphone ne pourra plus l'utiliser en secours. Continuer ?")) action({ action: "groupe_quitter" }); };
  $("#g-relier").onclick = async () => {
    const cle = $("#g-saisie").value.trim(); if (!cle) { $("#g-msg").textContent = "Colle d'abord la clé générée sur l'autre PC."; return; }
    $("#g-relier").disabled = true; const r = await action({ action: "groupe_rejoindre", cle }, "Liaison avec l'autre PC…"); $("#g-relier").disabled = false;
    if (r && r.ok) $("#g-saisie").value = "";
  };
  $("#g-copier").onclick = async () => { try { await navigator.clipboard.writeText($("#g-cle-val").textContent); $("#g-msg").textContent = "Clé copiée."; } catch { $("#g-msg").textContent = "Sélectionne la clé et copie-la (Ctrl+C)."; } };
}
function rafraichirListeTel() { if (TEL.etat) majTelephone(TEL.etat); }
async function rafraichirTelephone() {
  if (S.page !== "reglages") { clearInterval(TEL.sondage); TEL.sondage = null; return; }
  const n = await api("telephone"); if (!n) return;
  if (n.code && Date.now() > TEL.fin) n.code = null;
  if (TEL.etat && TEL.etat.tailscale) { n.tailscale = TEL.etat.tailscale; n.assistant = TEL.etat.assistant; }
  majTelephone(n);
}
async function chargerTelephone() { const e = await api("telephone"); if (e) majTelephone(e); }
function initTelephone() {
  initGroupe();
  $("#t-actif").onclick = async () => { const a = !(TEL.etat && TEL.etat.actif); majTelephone(await api("telephone", { action: "activer", valeur: a })); };
  $("#t-suite").onclick = async () => { const b = $("#t-suite"); b.disabled = true; const r = await api("telephone", { action: "suite" }); b.disabled = false; if (r) majTelephone(r); };
  $("#t-ts-off").onclick = async () => { if (!confirm("Couper l'accès à distance (Tailscale Serve) ? Ton téléphone ne pourra plus joindre HAPPY.")) return;
    $("#t-job").textContent = "Arrêt…"; const r = await api("telephone", { action: "tailscale_desactiver" }); if (r) majTelephone(r); };
}

// ============================================================
// SYSTÈME (démarrage Windows, micro, caméra, veille, mode silencieux)
// ============================================================
const SYS = { etat: null };
function majSysteme(e) {
  if (!e || typeof e !== "object") return;
  SYS.etat = e;
  // bascules « Activé / Désactivé » : un bouton .bascule [data-cle="..."] par réglage booléen du serveur
  $$(".bascule button[data-cle]").forEach(b => { const v = e[b.dataset.cle]; if (typeof v === "boolean") ouiNon(b, v); });
  // lignes réservées à Windows (démarrage auto, barre des tâches, raccourci global)
  $$("[data-win]").forEach(el => { el.hidden = e.windows === false; });
  const rac = $("#v-raccourci");
  if (rac) rac.textContent = e.raccourci_actif ? (e.raccourci_libelle || e.raccourci)
    : e.raccourci ? `${e.raccourci_libelle || e.raccourci} (indisponible${e.raccourci_erreur ? " : " + e.raccourci_erreur : ""})` : "désactivé";
}
async function chargerSysteme() { majSysteme(await api("systeme")); }
function initSysteme() {
  $$(".bascule button[data-cle]").forEach(b => {
    if (b.id === "mj-auto") return;                       // câblé avec la page Diagnostic
    b.onclick = async () => {
      const cle = b.dataset.cle, r = await api("systeme", { cle, valeur: !(SYS.etat && SYS.etat[cle]) });
      if (!r) return toast("HAPPY ne répond pas.", "erreur");
      majSysteme(r);
      if (r.ok === false) toast("Ce réglage n'a pas pu être appliqué.", "erreur");
    };
  });
  const changer = $("#v-rac-changer"), couper = $("#v-rac-off");
  if (changer) changer.onclick = () => {
    changer.textContent = "Appuie sur la combinaison…"; changer.disabled = true;
    const fin = () => { document.removeEventListener("keydown", pris, true); changer.textContent = "Changer"; changer.disabled = false; };
    const pris = async ev => {
      ev.preventDefault(); ev.stopPropagation();
      if (ev.key === "Escape") return fin();
      if (["Control", "Alt", "Shift", "Meta"].includes(ev.key)) return;            // on attend la vraie touche
      const k = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key.toLowerCase().replace("arrow", "");
      const combo = [ev.ctrlKey && "ctrl", ev.altKey && "alt", ev.metaKey && "win", ev.shiftKey && "shift", k].filter(Boolean).join("+");
      fin();
      const r = await api("raccourci", { combo });
      if (r) { majSysteme(r); if (r.ok === false) toast(r.erreur || "Combinaison refusée (il faut Ctrl, Alt ou Win).", "erreur"); }
    };
    document.addEventListener("keydown", pris, true);
  };
  if (couper) couper.onclick = async () => { const r = await api("raccourci", { combo: "" }); if (r) majSysteme(r); };
}

// ============================================================
// FLUX D'ÉVÉNEMENTS (SSE) + DÉMARRAGE
// ============================================================
const lien = coupe => document.dispatchEvent(new CustomEvent("happy:lien", { detail: { coupe } }));      // HAPPY répond, ou ne répond plus
function majBoutonVeille() {
  $("#b-veille").classList.toggle("on", S.veille);
  $("#b-veille span").textContent = S.veille ? "En veille" : "Écoute";
  majEtatVisuel();
}
function basculerVocal(actif) {
  if (actif === (S.page === "vocal")) return;
  if (actif) { S.pageAvantVocal = S.page; $("#st-q").textContent = ""; $("#st-r").textContent = ""; $("#st-histo").textContent = ""; aller("vocal"); }
  else aller(S.pageAvantVocal || "console");
  $("#b-vocal").classList.toggle("on", actif);
}
function connecterFlux() {
  const es = new EventSource("/events?t=" + encodeURIComponent(JETON));
  es.onmessage = ev => {
    const m = JSON.parse(ev.data);
    if (m.type === "etat") {
      const prec = S.etat; S.etat = m.etat;
      if (m.veille !== undefined) S.veille = !!m.veille;
      if (m.traitement !== undefined) S.traitement = !!m.traitement;
      if (m.vocal !== undefined) basculerVocal(!!m.vocal);
      if (prec !== "ecoute" && S.etat === "ecoute") Sons.jouer("ecoute");
      else if (prec === "ecoute" && S.etat !== "ecoute") Sons.jouer("fin");
      $("#b-veille").classList.toggle("on", S.veille);
      $("#b-veille span").textContent = S.veille ? "En veille" : "Écoute";
      $("#b-vocal").classList.toggle("on", S.page === "vocal");
      majEtatVisuel();
    } else if (m.type === "veille") { S.veille = !!m.actif; majBoutonVeille();
    } else if (m.type === "muet") { S.muet = !!m.actif; majBoutonMuet();
    } else if (m.type === "micro") { S.micro = !!m.actif; majBoutonMicro();
    } else if (m.type === "traitement") { S.traitement = !!m.actif; majEtatVisuel();
    } else if (m.type === "vocal") { basculerVocal(!!m.actif);
    } else if (m.type === "message") { const { type, ...msg } = m.message || m; recevoirMessage(msg);
    } else if (m.type === "suggestions") { afficherSuggestions(m.liste);
    } else if (m.type === "niveau") { S.niveau = m.valeur !== undefined ? m.valeur : m.v;
    } else if (m.type === "stats") { majStats(m.stats || m);
    } else if (m.type === "agenda") { majAgenda(m.agenda); chargerPanneauAgenda();
    } else if (m.type === "docteur") { afficherDocteur(m.docteur || m);
    } else if (m.type === "economie") { economie.recu(m.actif);
    } else if (m.type === "plan" || m.type === "agent") { afficherPlan(m.plan);
    } else if (m.type === "publication") { afficherPublication(m.publication); if (m.publication && m.publication.reseau) toast("Publication prête à valider : " + m.publication.reseau, "alerte");
    } else if (m.type === "maj") { majMaj(m.maj || m);
    } else if (m.type === "explication") { majVideo(m.explication || m);
    } else if (m.type === "appli") {
      const coque = window.HAPPY?.coque;                       // « créée et ouverte » : on y va, d'où qu'on soit
      if (m.ouvrir && coque && coque.etat() !== "travail") coque.allerA("travail");
      if (m.ouvrir && S.page !== "applis") aller("applis");
      $("#ap-msg").textContent = ""; chargerApplis(m.id);
    } else if (m.type === "appli_essai") { essayerAppli(m.jeton);
    } else if (m.type === "appli_etape") { $("#ap-msg").textContent = m.texte;
    } else if (m.type === "carres") { import("./carres.js").then(c => c.montrerCarres(!!m.actif));      // à scanner avec le téléphone
    } else if (m.type === "toast") { toast(m.texte, m.genre, m.urgent);
    } else if (m.type === "notification") { noterNotification(m.texte, m.genre);      // mise de côté par le mode de vie : gardée, sans bulle ni son
    } else if (m.type === "mode") { HappyModes.recevoir(m);
    } else if (m.type === "mcp") { afficherAttenteMcp(m.attente); if (m.attente && m.attente.outil) toast(`Action MCP en attente de ton accord : ${m.attente.outil}`, "alerte");
    } else if (m.type === "effacer") { flux.innerHTML = ""; S.file = []; suggestions = null;
    } else if (m.type === "ia") { evenementIA(m);
    } else if (m.type === "portfolio") { evenementPortfolio(m.portfolio || m);
    } else if (m.type === "langue") { majLangue(m);
    } else if (m.type === "theme") { if (m.mode) definirMode(m.mode, false); if (m.nom) appliquerTheme(m.nom, false); }
  };
  es.onerror = () => { $("#p-ia").textContent = "Reconnexion…"; $("#p-ia").style.color = "var(--amber)"; lien(true); };
  es.onopen = () => lien(false);
  // copie de chaque message pour la nouvelle interface (coque.js), après le traitement ci-dessus
  es.addEventListener("message", ev => { try { document.dispatchEvent(new CustomEvent("happy:flux", { detail: JSON.parse(ev.data) })); } catch (e) {} });
}

function initAllumage() {
  const b = $("#al-actif"); if (!b) return;
  b.onclick = () => api("allumage", { action: "regler", cle: "actif", valeur: !b.dataset.v }).then(majAllumage);
  $("#al-dossier").onclick = () => api("allumage", { action: "regler", cle: "ouvrir" });
  api("allumage").then(majAllumage);
}
// ---- Réveil à distance (Téléphone) : mode repos, le seul réveil possible depuis le téléphone ----
function initReveil() {
  if (!$("#t-reveil")) return;
  const regler = (cle, valeur) => api("allumage", { action: "regler", cle, valeur }).then(majReveil);
  $("#al-repos").onclick = () => regler("repos", true);
  $("#al-verrouiller").onclick = e => regler("verrouiller", !e.currentTarget.dataset.v);
  $("#al-notifier").onclick = e => regler("notifier", !e.currentTarget.dataset.v);
  api("allumage").then(majReveil);
}
function majReveil(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#al-verrouiller"), r.verrouiller); ouiNon($("#al-notifier"), r.notifier);
  $("#al-msg").textContent = r.message || "";
}
function majAllumage(r) {
  if (!r || r.dispo === false) return;
  ouiNon($("#al-actif"), r.actif);
  $("#al-info").textContent = !r.actif ? "· désactivé" : r.video ? `· ${r.video} (${r.duree_s} s)` : `· dépose une vidéo dans ${r.dossier}`;
}
let noyauDemarrage = null;   // le noyau animé de l'écran de démarrage (demarrage.js)

// ---- Plein écran + commandes de fenêtre (réduire / quitter le plein écran / fermer) ----
// Dans l'appli (pywebview) on passe par le pont natif ; dans un navigateur, par l'API Fullscreen.
const PleinEcran = {
  actif: false,
  natif() { return window.pywebview && window.pywebview.api && window.pywebview.api.plein_ecran ? window.pywebview.api : null; },
  appliquer(actif) {
    this.actif = !!actif;
    document.body.classList.toggle("plein-ecran", this.actif);
    const b = $("#b-plein"); if (b) b.classList.toggle("on", this.actif);
    const reduire = $("#fen-reduire"), fermer = $("#fen-fermer");   // en plein écran navigateur, seul « quitter » a un sens
    if (reduire) reduire.style.display = this.natif() ? "" : "none";
    if (fermer) fermer.style.display = this.natif() ? "" : "none";
  },
  async basculer() {
    const n = this.natif();
    try {
      if (n) { this.appliquer(await n.plein_ecran()); return; }
      if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen();
    } catch (e) { toast("Plein écran indisponible ici.", "erreur"); }
  },
  init() {
    $("#b-plein").onclick = () => this.basculer();
    $("#fen-plein").onclick = () => this.basculer();
    $("#fen-reduire").onclick = () => { const n = this.natif(); if (n) n.reduire(); };
    $("#fen-fermer").onclick = () => { const n = this.natif(); if (n) n.fermer().then(() => this.appliquer(false)); };
    document.addEventListener("fullscreenchange", () => { if (!this.natif()) this.appliquer(!!document.fullscreenElement); });
    addEventListener("keydown", e => { if (e.key === "F11") { e.preventDefault(); this.basculer(); } });
    // fenêtre native : si le plein écran change autrement que par nos boutons (Win+↑, double-clic…), on se remet d'accord
    let minuterie = null;
    addEventListener("resize", () => {
      const n = this.natif(); if (!n || !n.noter_plein) return;
      clearTimeout(minuterie);
      minuterie = setTimeout(async () => {
        const reel = innerWidth >= screen.width - 2 && innerHeight >= screen.height - 2;
        if (reel === this.actif) return;
        this.appliquer(reel);
        try { await n.noter_plein(reel); } catch (e) {}
      }, 350);
    });
    this.appliquer(false);
  },
};

async function demarrer() {
  const debutDemarrage = performance.now();
  const ecranDemarrage = $("#demarrage");
  // le noyau est décoratif : s'il ne peut pas démarrer, le chargement continue sans lui
  try {
    const barre = $("#demarrage-barre"), pct = $("#demarrage-pct");
    noyauDemarrage = new NoyauDemarrage($("#demarrage-noyau"), { onProgres: (v, p) => {
      if (barre) barre.style.width = (v * 100).toFixed(1) + "%";
      if (pct) pct.textContent = p + "%";
    }, clair: () => document.documentElement.dataset.mode === "clair" });
    if (!noyauDemarrage.ok) noyauDemarrage = null;
  } catch (e) { console.warn("Noyau de démarrage indisponible", e); noyauDemarrage = null; }
  const terminerDemarrage = () => {
    if (!ecranDemarrage || ecranDemarrage.classList.contains("fin")) return;
    ecranDemarrage.classList.add("fin");
    setTimeout(() => { if (noyauDemarrage) noyauDemarrage.arreter(); ecranDemarrage.remove(); }, 1100);
  };
  const afficherEtapeDemarrage = (etape, etat, progression) => {
    const message = $("#demarrage-message");
    const indicateur = $("#demarrage-etat");
    if (message) message.textContent = etape;
    if (indicateur) indicateur.textContent = etat;
    if (noyauDemarrage && progression != null) noyauDemarrage.progres(progression);
  };
  afficherEtapeDemarrage("Initialisation de l’interface", "EN ATTENTE DU CŒUR", 0.12);

  initPuces(); initFond(); initReglages(); initTelephone(); initAgenda(); initDiagnostic();
  // noyau vivant (même rendu que l'écran de démarrage, cœur incandescent, cadre HUD) ; l'ancien orbe reste en secours
  const nouveauNoyau = (sel, hud) => {
    try {
      const n = new NoyauVivant($(sel), { hud,
        couleurDe: etat => { try { const c = new THREE.Color(cssVar(etat === "veille" ? "--accent" : ETATS[etat].c) || cssVar("--accent")); return [Math.round(c.r * 255), Math.round(c.g * 255), Math.round(c.b * 255)]; } catch (x) { return null; } },
        niveau: () => S.niveau, clair: enClair });
      if (n.ok) { sphères.push(n); if (S.reduit) n.qualite(true); return n; }
    } catch (e) { console.warn("Noyau vivant indisponible, ancien orbe utilisé", e); }
    return new AnneauxJarvis($(sel));
  };
  sphereMini = nouveauNoyau("#sphere-mini", true);
  sphereVocale = nouveauNoyau("#sphere-vocal", true);
  requestAnimationFrame(boucle3D); requestAnimationFrame(dessinerFond);
  majHorloge(); setInterval(majHorloge, 1000);

  // événements
  $$(".nav button[data-page]").forEach(b => b.onclick = () => { if (b.dataset.page === "vocal") entrerVocal(); else aller(b.dataset.page); });
  $("#b-vocal").onclick = entrerVocal;
  $("#v-quitter").onclick = quitterVocal;
  $("#v-parler").onclick = () => api("ecouter", {});
  $("#v-stop").onclick = arreterHappy;
  $("#b-stop").onclick = arreterHappy;
  $("#v-muet").onclick = () => api("muet", {});
  $("#b-muet").onclick = () => api("muet", {});
  $("#v-micro").onclick = () => api("micro", {});
  $("#b-micro").onclick = () => api("micro", {});
  $("#b-veille").onclick = () => api("veille", {});
  $("#v-veille").onclick = () => api("veille", {});
  $("#b-alertes").onclick = () => api("alertes", {});
  $("#b-envoyer").onclick = () => envoyer();
  PleinEcran.init();
  addEventListener("pywebviewready", async () => {   // la fenêtre démarre en plein écran : on lit l'état réel
    const n = PleinEcran.natif();
    let actif = PleinEcran.actif;
    try { if (n && n.etat_plein) actif = await n.etat_plein(); } catch (e) {}
    PleinEcran.appliquer(actif);
  });
  $("#entree").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); envoyer(); } });
  $("#m-recherche").oninput = afficherSouvenirs;
  $("#m-btn-ajout").onclick = ajouterSouvenir;
  $("#m-ajout").addEventListener("keydown", e => { if (e.key === "Enter") ajouterSouvenir(); });
  $("#m-btn-effacer").onclick = effacerTout;

  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && modaleActive()) return;
    if (e.key === "Escape" && S.page === "vocal") { quitterVocal(); return; }
    if (e.key === "Escape" && S.traitement) arreterHappy();
    if (e.ctrlKey && e.code === "Space") { e.preventDefault(); api("ecouter", {}); }
  });

  // halo discret qui suit la souris sur les cartes
  document.addEventListener("pointermove", e => {
    const c = e.target.closest(".carte"); if (!c) return;
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", ((e.clientX - r.left) / r.width * 100) + "%");
    c.style.setProperty("--my", ((e.clientY - r.top) / r.height * 100) + "%");
  }, { passive: true });

  // chargement de l'état initial
  // Garder le démarrage affiché jusqu'à la réponse réelle du cœur Python.
  // En cas de démarrage lent, réessayer au lieu d'ouvrir une interface désynchronisée.
  afficherEtapeDemarrage("Connexion au cœur HAPPY…", "SYNCHRONISATION EN COURS", 0.34);
  let etat = await api("etat");
  while (!etat) {
    await new Promise(resolve => setTimeout(resolve, 1200));
    etat = await api("etat");
  }
  afficherEtapeDemarrage("Chargement de votre session…", "CŒUR CONNECTÉ", 0.62);
  if (etat) {
    S.nom = etat.nom || "HAPPY";
    initLangue({ api, toast }); await majLangue(etat.langue);
    { const v = $("#version"); if (v && etat.version) v.textContent = "v" + etat.version; }
    document.querySelectorAll(".brand b, .noyau-titre").forEach(el => { if (el.textContent === "H.A.P.P.Y.") el.textContent = S.nom.split("").join("."); });
    S.etat = etat.etat; S.veille = etat.veille; S.muet = !!etat.muet; S.micro = !!etat.micro_coupe;
    if (etat.themes_perso) P.definirPerso(etat.themes_perso);
    themeActif = P.existe(etat.theme_couleur) ? etat.theme_couleur : "stark";
    S.contraste = !!etat.contraste_fort; majContraste();
    HappyModes.recevoir(etat.mode_vie);
    definirMode(etat.theme_mode, false);
    HappyModes.suivre((mode, avant) => {
      economie.nuit(mode.actuel === "nuit");                         // la nuit, moins d'animations
      if (avant === null) return;
      appliquerTheme(themeActif); fond.grille = null;
      if (suggestions) afficherSuggestions(ideesDuMode());
      if (avant !== mode.actuel) Sons.jouer("entree");
    });
    reglagesModes = HappyModes.reglages($("#mv-zone"), {
      theme: () => [themeActif, S.mode, S.fort], dire: (texte, ok) => toast(texte, ok ? "info" : "erreur"),
      envoyer: async corps => { const r = await api("modes", corps); if (r && r.actuel) HappyModes.recevoir(r); return r; } });
    dessinerThemes();
    // jusqu'à la 10.0, ce choix n'était gardé que dans la page : il est repris une fois, puis rangé dans HAPPY
    const ancienChoix = localStorage.getItem("jarvis_reduit") === "1"; localStorage.removeItem("jarvis_reduit");
    economie.demarrer(etat.effets_reduits, actif => api("economie", { actif }));
    economie.suivre(majReduit);
    if (ancienChoix && !etat.effets_reduits) economie.choisir(true);
    majStats(etat.stats); majEtatVisuel();
    $("#b-veille").classList.toggle("on", S.veille);
    $("#b-veille span").textContent = S.veille ? "En veille" : "Écoute";
    majBoutonMuet(); majBoutonMicro();
    // page rechargée ou fenêtre rouverte : la conversation en cours revient (au démarrage, il n'y a encore rien à reprendre)
    const repris = (etat.historique || []).some(m => m.role === "toi") ? etat.historique : [];
    repris.forEach(m => creerBulle(m.role, m.texte, m.heure)); window.HAPPY.messagesInitiaux = repris;
    S.prenom = (etat.bienvenue && etat.bienvenue.prenom) || "";
    S.suggestions = etat.suggestions || [];                      // les habituelles ; un mode de vie peut avoir les siennes
    if (ideesDuMode().length) afficherSuggestions(ideesDuMode());
    bienvenue(etat.bienvenue);
    initRetours({ api, toast });
  }
  nommerReglages("#p-reglages, #p-memoire, #p-mcp, #p-diagnostic, #p-docteur, #p-mesia, #p-maison, #p-agent");
  initCode({ api, toast, aller, recevoirMessage, S, ia: etat.ia_en_cours });      // ouvre aussi la page en cours une fois prête
  connecterFlux();
  window.HAPPY.pret = true; document.dispatchEvent(new Event("happy:pret"));   // la nouvelle interface (coque.js) démarre ici
  afficherEtapeDemarrage("Tout est prêt", "SYSTÈMES EN LIGNE", 1);
  // le noyau a besoin de ~3 s pour se former ; ensuite il s'embrase et l'écran se fond dans l'interface
  const dureeRestante = Math.max(0, 3000 - (performance.now() - debutDemarrage));
  if (dureeRestante) await new Promise(resolve => setTimeout(resolve, dureeRestante));
  if (noyauDemarrage) await noyauDemarrage.eclat();
  terminerDemarrage();
}

// Pont vers la nouvelle interface (coque.js) : elle réutilise ces fonctions au lieu de les dupliquer.
window.HAPPY = { api, S, aller, toast, envoyer: t => envoyer(t), arreter: () => arreterHappy(), quitterVocal: () => quitterVocal(),
                 jourCourt, vues: VUES_PAGE, reglages: (onglet, cible) => { aller("reglages"); ongletReglages(onglet, cible); }, etatEffectif, modaleActive, messagesInitiaux: [], pret: false };

demarrer().catch(erreur => {
  console.error("Démarrage de HAPPY incomplet", erreur);
  const message = $("#demarrage-message");
  const indicateur = $("#demarrage-etat");
  const detail = $("#demarrage-erreur");
  const boutonJournal = $("#demarrage-journal");
  if (noyauDemarrage) noyauDemarrage.echec();   // le noyau passe au rouge
  if (message) message.textContent = "Le démarrage a rencontré une erreur";
  if (indicateur) indicateur.textContent = "UN RAPPORT PEUT AIDER À RÉSOUDRE LE PROBLÈME";
  if (detail) {
    detail.hidden = false;
    detail.textContent = String(erreur?.stack || erreur || "Erreur inconnue").slice(0, 1800);
  }
  if (boutonJournal) {
    boutonJournal.hidden = false;
    boutonJournal.onclick = async () => {
      boutonJournal.disabled = true;
      boutonJournal.textContent = "Création du rapport…";
      if (message) message.textContent = "Préparation du journal des problèmes…";
      try {
        const rapport = await api("diagnostic", {
          action: "rapport",
          details_demarrage: String(erreur?.stack || erreur || "Erreur inconnue").slice(0, 4000),
        });
        if (rapport?.ok) {
          if (message) message.textContent = `Rapport créé : ${rapport.nom}. Le dossier est ouvert.`;
          if (indicateur) indicateur.textContent = "JOURNAL PRÊT À ÊTRE PARTAGÉ";
          boutonJournal.textContent = "Rapport créé";
        } else {
          if (message) message.textContent = rapport?.message || "Impossible de créer le rapport.";
          boutonJournal.disabled = false;
          boutonJournal.textContent = "Réessayer la création du journal";
        }
      } catch (e) {
        if (message) message.textContent = "Le serveur est indisponible pour créer le rapport.";
        boutonJournal.disabled = false;
        boutonJournal.textContent = "Réessayer la création du journal";
      }
    };
  }
});
