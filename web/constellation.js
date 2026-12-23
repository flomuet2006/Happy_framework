// Le cerveau de HAPPY (vue « Constellation de la mémoire ») : chaque souvenir est un neurone, placé dans la
// région du cerveau de sa catégorie et relié par des axones, où circulent des influx, aux souvenirs qui parlent de la même chose (par le sens si la mémoire sémantique est active, sinon par
// les mots en commun ; en rouge, les contradictions possibles). Vue 3D en Canvas 2D, sans bibliothèque.
// Données : GET /api/souvenirs/constellation (happy_constellation.py). Actions : épingler, oublier.

const TAU = Math.PI * 2;
const CATS = {
  preference: ["Préférences", "--gold"], habitude: ["Habitudes", "--green"], projet: ["Projets", "--accent"],
  personne: ["Personnes", "--amber"], objectif: ["Objectifs", "--soft"], fait: ["Faits", "--muted"],
};
const ORDRE = Object.keys(CATS);
const echapper = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const sansAccent = s => String(s).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;

// petit générateur pseudo-aléatoire stable : une étoile garde sa place d'une ouverture à l'autre
function hasard(graine) { let s = (graine * 2654435761) >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

let H, opts, racine, cv, ctx, donnees = null, etoiles = [], liens = [], ancres = {};
let cam = { lacet: 1.25, tangage: -0.22, dist: 500, cible: [0, 0, 0], vers: [0, 0, 0] };
let survol = -1, choisi = -1, cachees = new Set(), recherche = [], sale = true, boucle = 0, sprites = {}, couleurs = {}, clair = false;
let glisse = null, ouvert = false, aOublier = null;

function construire() {
  racine = document.createElement("div");
  racine.id = "cq-ciel"; racine.hidden = true;
  racine.innerHTML = `
    <canvas id="cq-ciel-c"></canvas>
    <header class="cq-ciel-haut">
      <div><h2>Le cerveau de HAPPY</h2><p id="cq-ciel-info">Chargement…</p></div>
      <input id="cq-ciel-cherche" type="search" placeholder="Chercher dans mes souvenirs…" autocomplete="off">
      <button id="cq-ciel-fermer" title="Fermer (Échap)">✕</button>
    </header>
    <nav class="cq-ciel-legende" id="cq-ciel-legende"></nav>
    <aside class="cq-ciel-fiche" id="cq-ciel-fiche" hidden></aside>
    <div class="cq-ciel-bulle" id="cq-ciel-bulle" hidden></div>
    <div class="cq-ciel-vide" id="cq-ciel-vide" hidden>Ce cerveau attend son premier souvenir.<br>Dis « souviens-toi que… » : un premier neurone s'allumera ici.</div>
    <p class="cq-ciel-aide">Glisser : tourner · Molette : zoom · Clic : ouvrir un souvenir · Double-clic : recentrer · Échap : fermer</p>`;
  document.body.appendChild(racine);
  cv = racine.querySelector("#cq-ciel-c"); ctx = cv.getContext("2d");
  const q = s => racine.querySelector(s);
  q("#cq-ciel-fermer").onclick = fermer;
  q("#cq-ciel-cherche").oninput = e => { recherche = sansAccent(e.target.value).split(/\s+/).filter(w => w.length > 1); sale = true; majInfo(); };
  q("#cq-ciel-legende").onclick = e => {
    const b = e.target.closest("button[data-cat]"); if (!b) return;
    cachees.has(b.dataset.cat) ? cachees.delete(b.dataset.cat) : cachees.add(b.dataset.cat);
    b.classList.toggle("off", cachees.has(b.dataset.cat)); sale = true;
  };
  q("#cq-ciel-fiche").onclick = actionFiche;
  cv.addEventListener("pointerdown", e => { glisse = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY }; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener("pointermove", e => {
    if (glisse) {
      cam.lacet += (e.clientX - glisse.x) * 0.005; cam.tangage = Math.max(-1.4, Math.min(1.4, cam.tangage + (e.clientY - glisse.y) * 0.005));
      glisse.x = e.clientX; glisse.y = e.clientY; sale = true;
    }
    const i = viser(e.clientX, e.clientY);
    if (i !== survol) { survol = i; sale = true; cv.style.cursor = i >= 0 ? "pointer" : "grab"; }
    bulle(e.clientX, e.clientY);
  });
  cv.addEventListener("pointerup", e => {
    const bouge = glisse && Math.hypot(e.clientX - glisse.x0, e.clientY - glisse.y0) > 4; glisse = null;
    if (!bouge) choisir(viser(e.clientX, e.clientY));
  });
  cv.addEventListener("pointerleave", () => { survol = -1; bulle(); sale = true; });
  cv.addEventListener("wheel", e => { e.preventDefault(); cam.dist = Math.max(220, Math.min(1400, cam.dist * Math.exp(e.deltaY * 0.001))); sale = true; }, { passive: false });
  cv.addEventListener("dblclick", () => { choisir(-1); cam.vers = [0, 0, 0]; cam.dist = 500; });
  addEventListener("resize", () => { if (ouvert) taille(); });
  document.addEventListener("keydown", e => { if (ouvert && e.key === "Escape") { e.stopImmediatePropagation(); choisi >= 0 ? choisir(-1) : fermer(); } }, true);
}

/* ---------- couleurs : celles du thème en cours ---------- */
function lireCouleurs() {
  const st = getComputedStyle(document.documentElement);
  for (const c of ORDRE) couleurs[c] = st.getPropertyValue(CATS[c][1]).trim() || "#5ad8ff";
  couleurs.lien = st.getPropertyValue("--accent").trim() || "#5ad8ff";
  couleurs.conflit = st.getPropertyValue("--red").trim() || "#ff5a4d";
  couleurs.texte = st.getPropertyValue("--soft").trim() || "#cdf3ff";
  const outil = document.createElement("canvas").getContext("2d");
  const alpha = (c, a) => {          // n'importe quelle couleur CSS -> rgba(…, a)
    outil.fillStyle = "#000"; outil.fillStyle = c; const v = outil.fillStyle;
    if (v[0] === "#") return `rgba(${parseInt(v.slice(1, 3), 16)},${parseInt(v.slice(3, 5), 16)},${parseInt(v.slice(5, 7), 16)},${a})`;
    return v.replace(/rgba?\(([^)]+)\)/, (_, x) => `rgba(${x.split(",").slice(0, 3).join(",")},${a})`);
  };
  sprites = {};
  clair = document.documentElement.dataset.mode === "clair";
  for (const c of [...ORDRE, "conflit"]) {          // halo pré-dessiné une fois par couleur (rapide à copier ensuite)
    const s = document.createElement("canvas"); s.width = s.height = 64; const g = s.getContext("2d");
    const d = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    d.addColorStop(0, clair ? couleurs[c] : "#ffffff"); d.addColorStop(0.12, couleurs[c]); d.addColorStop(0.35, alpha(couleurs[c], 0.33)); d.addColorStop(1, alpha(couleurs[c], 0));
    g.fillStyle = d; g.fillRect(0, 0, 64, 64); sprites[c] = s;
  }
}

/* ---------- le cerveau : deux hémisphères plissés, le cervelet et le tronc, en nuage de points ---------- */
// Axes : x gauche → droite, y haut ↓ bas (comme l'écran), z arrière → avant (le front est vers +z).
const HEMI = { rx: 70, ry: 108, rz: 165, cx: 74, cy: -12 };
const CERVELET = { c: [0, 72, -118], r: [92, 40, 52] };
const dit = t => HappyLangue.t(t);          // un texte dessiné n'est pas dans la page : c'est ici qu'il est traduit
const LOBES = {                       // où vit chaque catégorie, et le nom de la région
  objectif: { p: [-62, -48, 108], lobe: "lobe frontal" }, preference: { p: [62, -48, 108], lobe: "lobe frontal" },
  habitude: { p: [0, -92, -25], lobe: "lobe pariétal" }, personne: { p: [-112, 30, 40], lobe: "lobe temporal" },
  fait: { p: [112, 30, 40], lobe: "lobe temporal" }, projet: { p: [0, -15, -140], lobe: "lobe occipital" },
};
let tissu = [], influx = [], etincelles = [], dendrites = new Map(), dernierInflux = 0;

const plis = (x, y, z) =>            // relief des circonvolutions (somme de sinus, stable)
  1 + 0.055 * Math.sin(x * 0.11 + Math.sin(z * 0.05) * 2) * Math.sin(y * 0.09 + z * 0.07) + 0.03 * Math.sin(z * 0.16 + x * 0.05);
function surfaceCerveau(h) {
  const t = h();
  const u = h() * 2 - 1, a = h() * TAU, r = Math.sqrt(1 - u * u), d = [Math.cos(a) * r, u, Math.sin(a) * r];
  if (t < 0.84) {                    // hémisphères (le bas est aplati, les tempes descendent)
    const cote = d[0] < 0 ? -1 : 1;
    let x = cote * HEMI.cx + d[0] * HEMI.rx * (d[0] * cote < -0.55 ? 0.35 : 1), y = HEMI.cy + d[1] * HEMI.ry * (d[1] > 0 ? 0.72 : 1), z = d[2] * HEMI.rz;
    if (d[1] > 0.2 && d[2] > -0.3 && d[2] < 0.6) y += 18 * d[1];          // lobes temporaux
    const k = plis(x, y, z);
    if (h() > (k - 0.95) / 0.1) return surfaceCerveau(h);      // plus dense sur les crêtes : les plis se dessinent
    return [cote * HEMI.cx + (x - cote * HEMI.cx) * k, HEMI.cy + (y - HEMI.cy) * k, z * k];
  }
  if (t < 0.96) {                    // cervelet, finement strié
    const k = 1 + 0.06 * Math.sin(d[1] * 40);
    return [CERVELET.c[0] + d[0] * CERVELET.r[0] * k, CERVELET.c[1] + d[1] * CERVELET.r[1] * k, CERVELET.c[2] + d[2] * CERVELET.r[2] * k];
  }
  const s = h();                     // tronc cérébral
  return [Math.cos(a) * 20, 60 + s * 120, -62 + Math.sin(a) * 20 - s * 18];
}
function dansCerveau(p) {            // ramène un neurone à l'intérieur de son hémisphère
  const cote = p[0] < 0 ? -1 : 1, x = (p[0] - cote * HEMI.cx) / HEMI.rx, y = (p[1] - HEMI.cy) / (HEMI.ry * (p[1] > HEMI.cy ? 0.75 : 1)), z = p[2] / HEMI.rz;
  const d = Math.hypot(x, y, z), max = 0.8;
  if (d > max) { const k = max / d; p[0] = cote * HEMI.cx + x * k * HEMI.rx; p[1] = HEMI.cy + y * k * HEMI.ry * (p[1] > HEMI.cy ? 0.75 : 1); p[2] = z * k * HEMI.rz; }
  if (Math.abs(p[0]) < 10) p[0] = cote * 10;             // pas dans la scissure entre les hémisphères
}

function disposer(anciennes = {}) {
  for (const c of ORDRE) ancres[c] = LOBES[c].p;
  for (const e of etoiles) {
    const v = anciennes[e.id];
    if (v) { e.p = v.slice(); continue; }
    const h = hasard(Number(e.id) || e.texte.length), a = ancres[e.categorie] || [0, 0, 0];
    e.p = [a[0] + (h() - 0.5) * 70, a[1] + (h() - 0.5) * 70, a[2] + (h() - 0.5) * 70]; dansCerveau(e.p);
  }
  const N = etoiles.length, tours = anciennes && Object.keys(anciennes).length ? 80 : 240;
  for (let t = 0; t < tours; t++) {
    const chaleur = 1 - t / tours, f = etoiles.map(() => [0, 0, 0]);
    for (let i = 0; i < N; i++) for (let j = i + 1; j < N; j++) {
      const a = etoiles[i].p, b = etoiles[j].p, dx = a[0] - b[0], dy = a[1] - b[1], dz = a[2] - b[2];
      const d2 = dx * dx + dy * dy + dz * dz + 25, k = Math.min(5, 1100 / d2), d = Math.sqrt(d2);
      f[i][0] += dx / d * k; f[i][1] += dy / d * k; f[i][2] += dz / d * k;
      f[j][0] -= dx / d * k; f[j][1] -= dy / d * k; f[j][2] -= dz / d * k;
    }
    for (const l of liens) {
      const a = etoiles[l.a].p, b = etoiles[l.b].p, dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2];
      const d = Math.hypot(dx, dy, dz) + 0.01, k = (d - 55) * 0.012 * (l.nature === "conflit" ? 0.3 : l.force);
      f[l.a][0] += dx / d * k; f[l.a][1] += dy / d * k; f[l.a][2] += dz / d * k;
      f[l.b][0] -= dx / d * k; f[l.b][1] -= dy / d * k; f[l.b][2] -= dz / d * k;
    }
    etoiles.forEach((e, i) => {
      const a = ancres[e.categorie] || [0, 0, 0];
      for (let x = 0; x < 3; x++) e.p[x] += Math.max(-8, Math.min(8, (f[i][x] + (a[x] - e.p[x]) * 0.03) * (0.4 + chaleur)));
      dansCerveau(e.p);
    });
  }
  if (!tissu.length) { const h = hasard(11); tissu = Array.from({ length: 4200 }, () => surfaceCerveau(h)); }
  dendrites = new Map();             // quelques ramifications par neurone (fixes)
  for (const e of etoiles) {
    const h = hasard((Number(e.id) || 1) * 31), br = [];
    for (let k = 0; k < 4; k++) {
      const u = h() * 2 - 1, a = h() * TAU, r = Math.sqrt(1 - u * u), L = 9 + h() * 10;
      const d = [Math.cos(a) * r * L, u * L, Math.sin(a) * r * L];
      br.push([d, [d[0] * 1.6 + (h() - 0.5) * 8, d[1] * 1.6 + (h() - 0.5) * 8, d[2] * 1.6 + (h() - 0.5) * 8]]);
    }
    dendrites.set(e, br);
  }
  influx = []; etincelles = [];
}

/* ---------- projection ---------- */
let W = 0, Hh = 0, dpr = 1, decalage = 0;      // décalage : laisse la place à la fiche ouverte à droite
function taille() { dpr = Math.min(2, devicePixelRatio || 1); W = innerWidth; Hh = innerHeight; cv.width = W * dpr; cv.height = Hh * dpr; cv.style.width = W + "px"; cv.style.height = Hh + "px"; sale = true; }
function projeter(p) {
  const c = cam.cible;
  let x = p[0] - c[0], y = p[1] - c[1], z = p[2] - c[2];
  const cl = Math.cos(cam.lacet), sl = Math.sin(cam.lacet), ct = Math.cos(cam.tangage), stg = Math.sin(cam.tangage);
  [x, z] = [x * cl - z * sl, x * sl + z * cl];
  [y, z] = [y * ct - z * stg, y * stg + z * ct];
  const prof = z + cam.dist; if (prof < 40) return null;
  const e = Math.min(W, Hh) * 0.9 / prof;
  return { x: W / 2 - decalage + x * e, y: Hh / 2 + y * e, e, prof };
}
const visible = e => !cachees.has(e.categorie);
const trouvee = e => !recherche.length || recherche.every(w => sansAccent(e.texte + " " + dit(CATS[e.categorie]?.[0])).includes(w));
function rayon(e) {
  const recent = e.vu ? Math.max(0, 1 - (Date.now() / 1000 - e.vu) / (14 * 86400)) : 0;    // utilisé ces 14 derniers jours
  return 2.6 + recent * 2.4 + (e.epingle ? 2.2 : 0) + (e.source === "utilisateur" ? 0.8 : 0);
}
function viser(x, y) {
  let meilleur = -1, d0 = Infinity;
  etoiles.forEach((e, i) => {
    if (!visible(e) || !e.s) return;
    const d = Math.hypot(e.s.x - x, e.s.y - y);
    if (d < Math.max(10, rayon(e) * e.s.e * 1.8) && d < d0) { d0 = d; meilleur = i; }
  });
  return meilleur;
}
// un axone : courbe qui plonge vers le centre du cerveau, comme les faisceaux de substance blanche
const CENTRE = [0, 10, 0];
function axone(l) {
  const a = etoiles[l.a].p, b = etoiles[l.b].p;
  return [a, [(a[0] + b[0]) / 2 * 0.55 + CENTRE[0] * 0.45, (a[1] + b[1]) / 2 * 0.55 + CENTRE[1] * 0.45, (a[2] + b[2]) / 2 * 0.55 + CENTRE[2] * 0.45], b];
}
const surCourbe = (c, t) => [0, 1, 2].map(k => (1 - t) * (1 - t) * c[0][k] + 2 * (1 - t) * t * c[1][k] + t * t * c[2][k]);

/* ---------- dessin ---------- */
function dessiner(t) {
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, Hh);
  // tissu cérébral : points holographiques, un balayage lumineux descend lentement
  const balayage = -190 + ((t * 40) % 420);
  ctx.fillStyle = couleurs.lien;
  for (const p of tissu) {
    const s = projeter(p); if (!s) continue;
    const pres = Math.max(0, 1 - Math.abs(p[1] - p[2] * 0.35 - balayage) / 10);     // plan incliné
    ctx.globalAlpha = Math.min(0.9, Math.max(0.14, (380 / s.prof) ** 2 * 0.5) + pres * 0.5);
    const r = 1.2 + pres * 1.1; ctx.fillRect(s.x - r / 2, s.y - r / 2, r, r);
  }
  for (const e of etoiles) e.s = projeter(e.p);
  const voisins = new Set(), foyer = choisi >= 0 ? choisi : survol;
  if (foyer >= 0) for (const l of liens) { if (l.a === foyer) voisins.add(l.b); if (l.b === foyer) voisins.add(l.a); }
  // étincelles spontanées à la surface (le cerveau « vit » même sans souvenir)
  for (const k of etincelles) {
    const s = projeter(k.p); if (!s) continue;
    const v = Math.sin(Math.min(1, (t - k.t0) / 0.9) * Math.PI);
    ctx.globalAlpha = v * 0.8; ctx.drawImage(sprites[k.c], s.x - 9, s.y - 9, 18, 18);
  }
  // noms des régions
  const mono = getComputedStyle(document.body).getPropertyValue("--mono") || "monospace";
  ctx.textAlign = "center";
  for (const c of ORDRE) {
    if (cachees.has(c) || !etoiles.some(e => e.categorie === c)) continue;
    const p = ancres[c], s = projeter([p[0] * 1.45, p[1] * 1.3 - 20, p[2] * 1.25]); if (!s) continue;
    ctx.globalAlpha = clair ? 1 : Math.max(0.2, Math.min(0.75, 380 / s.prof));       // sur fond clair, un texte estompé ne se lit plus
    ctx.fillStyle = couleurs[c]; ctx.font = `600 11px ${mono}`; ctx.fillText(dit(CATS[c][0]).toUpperCase().split("").join(" "), s.x, s.y);
    ctx.fillStyle = couleurs.texte; ctx.globalAlpha *= clair ? 0.8 : 0.55; ctx.font = `10px ${mono}`; ctx.fillText(dit(LOBES[c].lobe), s.x, s.y + 14);
  }
  // axones
  for (const l of liens) {
    const a = etoiles[l.a], b = etoiles[l.b];
    if (!a.s || !b.s || !visible(a) || !visible(b)) continue;
    const fort = foyer >= 0 && (l.a === foyer || l.b === foyer), terne = foyer >= 0 && !fort || recherche.length && !(trouvee(a) && trouvee(b));
    const c = projeter(axone(l)[1]); if (!c) continue;
    ctx.strokeStyle = l.nature === "conflit" ? couleurs.conflit : couleurs[a.categorie];
    ctx.globalAlpha = (fort ? 0.85 : terne ? 0.05 : 0.14 + 0.22 * l.force) * Math.min(1, 420 / ((a.s.prof + b.s.prof) / 2));
    ctx.lineWidth = fort ? 1.5 : 0.8; ctx.setLineDash(l.nature === "conflit" ? [5, 4] : []);
    // la courbe 3D est projetée par son point de contrôle (assez juste à cette distance)
    ctx.beginPath(); ctx.moveTo(a.s.x, a.s.y); ctx.quadraticCurveTo(c.x, c.y, b.s.x, b.s.y); ctx.stroke();
  }
  ctx.setLineDash([]);
  // influx nerveux : des éclairs qui filent le long des axones
  for (const f of influx) {
    const l = liens[f.l]; if (!l || !visible(etoiles[l.a]) || !visible(etoiles[l.b])) continue;
    const courbe = axone(l), col = sprites[l.nature === "conflit" ? "conflit" : etoiles[f.sens ? l.b : l.a].categorie] || sprites.fait;
    for (let q = 0; q < 5; q++) {
      const tt = f.t - q * 0.035; if (tt < 0 || tt > 1) continue;
      const s = projeter(surCourbe(courbe, f.sens ? 1 - tt : tt)); if (!s) continue;
      const r = (q ? 7 : 11) * Math.min(1.6, s.e * 1.2);
      ctx.globalAlpha = (1 - q / 5) * (foyer >= 0 && !(l.a === foyer || l.b === foyer) ? 0.25 : 1);
      ctx.drawImage(col, s.x - r, s.y - r, r * 2, r * 2);
    }
  }
  // neurones, des plus lointains aux plus proches
  const ordre = etoiles.map((e, i) => i).filter(i => etoiles[i].s && visible(etoiles[i])).sort((i, j) => etoiles[j].s.prof - etoiles[i].s.prof);
  for (const i of ordre) {
    const e = etoiles[i], s = e.s, r = rayon(e) * s.e * (e.epingle ? 1 + 0.1 * Math.sin(t * 2.4 + i) : 1);
    const eteinte = (foyer >= 0 && i !== foyer && !voisins.has(i)) || !trouvee(e);
    const alpha = (eteinte ? 0.16 : 1) * Math.max(0.35, Math.min(1, 520 / s.prof));
    ctx.strokeStyle = couleurs[e.categorie]; ctx.lineWidth = 0.7; ctx.globalAlpha = alpha * 0.55;
    ctx.beginPath();
    for (const [d1, d2] of dendrites.get(e) || []) {
      const p1 = projeter([e.p[0] + d1[0], e.p[1] + d1[1], e.p[2] + d1[2]]), p2 = projeter([e.p[0] + d2[0], e.p[1] + d2[1], e.p[2] + d2[2]]);
      if (!p1 || !p2) continue; ctx.moveTo(s.x, s.y); ctx.lineTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y);
    }
    ctx.stroke();
    ctx.globalAlpha = alpha; ctx.drawImage(sprites[e.categorie] || sprites.fait, s.x - r * 3, s.y - r * 3, r * 6, r * 6);
    if (i === choisi || i === survol) {
      ctx.globalAlpha = 1; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(s.x, s.y, r * 2.2 + 3, 0, TAU); ctx.stroke();
    }
    if (e.epingle && !eteinte) { ctx.globalAlpha = 0.9; ctx.fillStyle = couleurs.texte; ctx.font = `${Math.max(9, 11 * s.e)}px sans-serif`; ctx.fillText("★", s.x, s.y - r * 2.4 - 2); }
  }
  // texte des voisins du souvenir ouvert
  if (choisi >= 0) {
    ctx.font = "12px system-ui, sans-serif"; ctx.textAlign = "left";
    for (const i of voisins) {
      const e = etoiles[i]; if (!e.s || !visible(e)) continue;
      ctx.globalAlpha = 0.85; ctx.fillStyle = couleurs.texte;
      ctx.fillText(e.texte.length > 46 ? e.texte.slice(0, 45) + "…" : e.texte, e.s.x + 12, e.s.y + 4);
    }
  }
  ctx.globalAlpha = 1;
}

function vivre(t) {                  // fait naître et avancer les influx et les étincelles
  if (liens.length && t - dernierInflux > (choisi >= 0 ? 0.12 : 0.22)) {
    dernierInflux = t;
    const autour = choisi >= 0 ? liens.map((l, k) => (l.a === choisi || l.b === choisi) ? k : -1).filter(k => k >= 0) : [];
    const k = autour.length && Math.random() < 0.8 ? autour[Math.floor(Math.random() * autour.length)] : Math.floor(Math.random() * liens.length);
    influx.push({ l: k, t: 0, v: 0.012 + Math.random() * 0.01, sens: choisi >= 0 ? liens[k].b === choisi : Math.random() < 0.5 });
  }
  for (const f of influx) f.t += f.v;
  influx = influx.filter(f => f.t < 1.2).slice(-40);
  if (tissu.length && Math.random() < 0.12) etincelles.push({ p: tissu[Math.floor(Math.random() * tissu.length)], t0: t, c: ORDRE[Math.floor(Math.random() * ORDRE.length)] });
  etincelles = etincelles.filter(k => t - k.t0 < 0.9);
}

function animer() {
  if (!ouvert) return;
  boucle = requestAnimationFrame(animer);
  const eco = opts.eco && opts.eco(), t = performance.now() / 1000;
  let bouge = false;
  const voulu = choisi >= 0 && W > 900 ? 190 : 0;
  if (Math.abs(voulu - decalage) > 0.5) { decalage += (voulu - decalage) * 0.1; bouge = true; }
  for (let x = 0; x < 3; x++) { const d = cam.vers[x] - cam.cible[x]; if (Math.abs(d) > 0.5) { cam.cible[x] += d * 0.08; bouge = true; } }
  if (!glisse && choisi < 0 && survol < 0 && !calme && !eco) { cam.lacet += 0.0015; bouge = true; }
  if (!calme && !eco) { vivre(t); bouge = true; }
  if (bouge || sale) { dessiner(t); sale = false; }
}

/* ---------- textes ---------- */
function quand(iso) {
  if (!iso) return "";
  const d = new Date(iso); if (isNaN(d)) return iso;
  return d.toLocaleDateString(HappyLangue.locale(), { day: "numeric", month: "long", year: "numeric" });
}
function ilya(sec) {
  if (!sec) return "jamais encore";
  const m = (Date.now() / 1000 - sec) / 60;
  return m < 60 ? `il y a ${Math.max(1, Math.round(m))} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`;
}
function majInfo() {
  const el = racine.querySelector("#cq-ciel-info"); if (!donnees) return;
  const n = etoiles.length, nb = liens.filter(l => l.nature !== "conflit").length, nc = liens.filter(l => l.nature === "conflit").length;
  const trouves = recherche.length ? etoiles.filter(trouvee).length : null;
  el.textContent = `${n} souvenir${n > 1 ? "s" : ""} · ${nb} lien${nb > 1 ? "s" : ""}` +
    (nc ? ` · ${nc} contradiction${nc > 1 ? "s" : ""} possible${nc > 1 ? "s" : ""}` : "") +
    (donnees.sens ? " · reliés par le sens" : " · reliés par les mots en commun") +
    (trouves !== null ? ` · ${trouves} trouvé${trouves > 1 ? "s" : ""}` : "");
}
function legende() {
  const n = {}; etoiles.forEach(e => { n[e.categorie] = (n[e.categorie] || 0) + 1; });
  racine.querySelector("#cq-ciel-legende").innerHTML = ORDRE.filter(c => n[c]).map(c =>
    `<button data-cat="${c}" class="${cachees.has(c) ? "off" : ""}" title="Afficher / masquer"><i style="background:${couleurs[c]};box-shadow:0 0 8px ${couleurs[c]}"></i>${CATS[c][0]} <b>${n[c]}</b></button>`).join("");
}
function bulle(x, y) {
  const b = racine.querySelector("#cq-ciel-bulle");
  if (survol < 0 || survol === choisi || x === undefined) { b.hidden = true; return; }
  const e = etoiles[survol];
  b.innerHTML = `<small style="color:${couleurs[e.categorie]}">${CATS[e.categorie]?.[0] || ""}${e.epingle ? " · ★ épinglé" : ""}</small>${echapper(e.texte)}`;
  b.hidden = false; b.style.left = Math.min(x + 16, innerWidth - 300) + "px"; b.style.top = (y + 14) + "px";
}

/* ---------- fiche d'un souvenir ---------- */
function choisir(i) {
  choisi = i; aOublier = null; sale = true; bulle();
  const f = racine.querySelector("#cq-ciel-fiche");
  if (i < 0) { f.hidden = true; return; }
  const e = etoiles[i];
  cam.vers = e.p.slice(); if (cam.dist > 430) cam.dist = 430;
  const lies = liens.filter(l => l.a === i || l.b === i).map(l => ({ j: l.a === i ? l.b : l.a, l })).sort((a, b) => b.l.force - a.l.force);
  const conflits = lies.filter(x => x.l.nature === "conflit"), proches = lies.filter(x => x.l.nature !== "conflit");
  const ligne = x => `<li><button data-aller="${x.j}"><i style="background:${couleurs[etoiles[x.j].categorie]}"></i>${echapper(etoiles[x.j].texte)}</button></li>`;
  f.innerHTML = `
    <div class="cq-ciel-cat" style="color:${couleurs[e.categorie]}">${CATS[e.categorie]?.[0] || e.categorie}${e.epingle ? " · ★ épinglé" : ""}</div>
    <p class="cq-ciel-texte">${echapper(e.texte)}</p>
    <dl><dt>Retenu le</dt><dd>${quand(e.date) || "—"}</dd>
      <dt>Origine</dt><dd>${e.source === "utilisateur" ? "Tu me l'as dit" : e.source === "auto" ? "Appris en discutant" : "Noté par HAPPY"}</dd>
      <dt>Dernier usage</dt><dd>${ilya(e.vu)}</dd></dl>
    ${conflits.length ? `<h3 class="alerte">⚠ Peut contredire</h3><ul>${conflits.map(ligne).join("")}</ul>` : ""}
    <h3>Souvenirs liés</h3>${proches.length ? `<ul>${proches.map(ligne).join("")}</ul>` : `<p class="cq-ciel-rien">Aucun lien pour l'instant.</p>`}
    <div class="cq-ciel-actions">
      <button data-act="epingler">${e.epingle ? "Désépingler" : "★ Épingler"}</button>
      <button data-act="memoire">Modifier dans Mémoire</button>
      <button data-act="oublier" class="danger">Oublier</button>
    </div>`;
  f.hidden = false;
}
async function actionFiche(ev) {
  const aller = ev.target.closest("button[data-aller]"); if (aller) { choisir(+aller.dataset.aller); return; }
  const b = ev.target.closest("button[data-act]"); if (!b || choisi < 0) return;
  const e = etoiles[choisi];
  if (b.dataset.act === "epingler") {
    const r = await H.api("souvenir/epingler", { id: e.id, epingle: !e.epingle });
    if (r && r.ok !== false) { e.epingle = !e.epingle; choisir(choisi); } H.toast((r && r.message) || (r ? "C'est fait." : "Erreur."), r && r.ok !== false ? "info" : "alerte");
  }
  if (b.dataset.act === "memoire") { fermer(); opts.allerMemoire && opts.allerMemoire(); }
  if (b.dataset.act === "oublier") {
    if (aOublier !== e.id) { aOublier = e.id; b.textContent = "Sûr ? Clique encore"; return; }
    const r = await H.api("souvenir/supprimer", { id: e.id });
    if (r && r.ok) { H.toast("Souvenir oublié.", "info"); choisir(-1); await charger(); } else H.toast("Impossible d'oublier ce souvenir.", "alerte");
  }
}

/* ---------- ouverture ---------- */
async function charger() {
  const anciennes = {}; etoiles.forEach(e => { anciennes[e.id] = e.p; });
  const r = await H.api("souvenirs/constellation");
  if (!r || r.ok === false) { racine.querySelector("#cq-ciel-info").textContent = (r && r.message) || "Mémoire inaccessible pour l'instant."; return; }
  donnees = r; etoiles = r.etoiles || []; liens = r.liens || [];
  racine.querySelector("#cq-ciel-vide").hidden = etoiles.length > 0;
  disposer(anciennes); legende(); majInfo(); sale = true;
}
export async function ouvrirConstellation(api, options = {}) {
  H = api; opts = options;
  if (!racine) construire();
  ouvert = true; racine.hidden = false; document.body.classList.add("cq-ciel-ouvert");
  lireCouleurs(); taille(); choisir(-1);
  cancelAnimationFrame(boucle); animer();
  await charger();
}
export function fermer() {
  if (!ouvert) return;
  ouvert = false; racine.hidden = true; document.body.classList.remove("cq-ciel-ouvert");
  cancelAnimationFrame(boucle); survol = -1; bulle();
}
export const constellationOuverte = () => ouvert;
