// H.A.P.P.Y. — Hologramme : l'analyse. Tu montres un objet, un trait de lumière le balaie, ses contours s'allument, et ce que HAPPY en sait s'écrit autour.
// L'objet est cherché sur le PC (holo-voir.js). Une seule photo, recadrée sur lui, part chez l'IA qui voit, et seulement parce que tu viens de le demander.
const CHERCHER = 1700, MARGE = .16, COTE = 900, GARDER = 30_000, ATTENDRE = 45_000;      // ms pour trouver l'objet ; bord gardé autour ; taille de la photo ; ms à l'écran ; ms laissées à l'IA
const entre = (a, b, k) => a + (b - a) * k, borne = (x, a, b) => Math.max(a, Math.min(b, x));
const el = (balise, classe, texte) => { const e = document.createElement(balise); if (classe) e.className = classe; if (texte != null) e.textContent = texte; return e; };

/** Lequel montres-tu ? Ni toi, ni le meuble du fond : ce qui est près de ta main, grand et au milieu. `mains` : leurs points, de 0 à 1. Tout est en parts de l'image. */
export function choisir(objets, mains = [], nom = "") {
  let mieux = null, note = 0;
  for (const o of objets) {
    if (o.nom === "person" || o.l * o.h < .002 || o.l * o.h > .7) continue;
    const x = o.x + o.l / 2, y = o.y + o.h / 2, pres = mains.some(m => m.some(p => p[0] > o.x - .04 && p[0] < o.x + o.l + .04 && p[1] > o.y - .05 && p[1] < o.y + o.h + .05));
    const n = o.score * (.4 + Math.sqrt(o.l * o.h)) * (1.2 - Math.min(1, Math.hypot(x - .5, y - .5))) * (pres ? 3 : 1) * (o.nom === nom ? 2 : 1); if (n > note) { note = n; mieux = o; }
  }
  return mieux;
}
/** Rien de connu : ce que tient la main, ou le milieu de l'image. */
export function parDefaut(mains = [], format = 16 / 9) {
  const m = mains[0]; if (!m) return { nom: "", x: .29, y: .18, l: .42, h: .64 };
  const b = [4, 8, 12, 5, 9], x = b.reduce((s, i) => s + m[i][0], 0) / 5, y = b.reduce((s, i) => s + m[i][1], 0) / 5, t = Math.max(.1, Math.hypot((m[0][0] - m[9][0]), (m[0][1] - m[9][1]) / format)) * 1.9, l = Math.min(.9, t * 1.3), h = Math.min(.95, t * format * 1.3);
  return { nom: "", x: borne(x - l / 2, 0, 1 - l), y: borne(y - h * .6, 0, 1 - h), l, h };
}
/** Les contours d'une image, en traits de lumière (Sobel). */
function contours(source, l, h) {
  const t = Object.assign(el("canvas"), { width: l, height: h }), g = t.getContext("2d", { willReadFrequently: true }); g.drawImage(source, 0, 0, l, h); const im = g.getImageData(0, 0, l, h), d = im.data, v = new Float32Array(l * h); for (let i = 0; i < v.length; i++) v[i] = d[i * 4] * .3 + d[i * 4 + 1] * .59 + d[i * 4 + 2] * .11;
  for (let y = 0; y < h; y++) for (let x = 0; x < l; x++) { const i = y * l + x; let n = 0; if (x && y && x < l - 1 && y < h - 1) n = Math.hypot(v[i + 1] * 2 + v[i + 1 - l] + v[i + 1 + l] - v[i - 1] * 2 - v[i - 1 - l] - v[i - 1 + l], v[i + l] * 2 + v[i + l - 1] + v[i + l + 1] - v[i - l] * 2 - v[i - l - 1] - v[i - l + 1]); const bord = Math.min(1, Math.min(x, y, l - 1 - x, h - 1 - y) / 8), f = borne((n - 70) / 190, 0, 1) * bord; d[i * 4] = 130 + 110 * f; d[i * 4 + 1] = 232; d[i * 4 + 2] = 255; d[i * 4 + 3] = 255 * f; }
  g.putImageData(im, 0, 0); return t;
}

/** @param {{ boite: HTMLElement, regard: object, video: () => HTMLVideoElement | null, mains: () => number[][][], envoyer: (url: string) => Promise<any>, versEcran: (x: number, y: number) => [number, number], etat: (t: string) => void, naitre?: (c: number[][]) => void }} o */
export function creerAnalyse({ boite, regard, video, mains, envoyer, versEcran, etat, naitre = () => { } }) {
  boite.innerHTML = '<canvas></canvas><div class="an-fiches"></div><p class="an-titre"></p><p class="an-etat"></p>';
  const toile = boite.querySelector("canvas"), g = toile.getContext("2d"), fiches = boite.querySelector(".an-fiches"), titre = boite.querySelector(".an-titre"), ligne = boite.querySelector(".an-etat"); titre.translate = fiches.translate = false;
  const A = { phase: "", cible: null }; let objets = [], vus = [], debut = 0, traits = null, cadre = null, vers = null, fin = 0, tour = 0, minuterie = 0, lues = 0;

  A.vue = (r, t = performance.now()) => {
    lues++; objets = r.objets || []; if (A.phase === "cherche") { const o = choisir(objets, mains()); if (o) vus.push(o); }
    else if (A.phase && A.cible) { const o = A.cible.nom && choisir(objets.filter(q => q.nom === A.cible.nom), mains(), A.cible.nom); if (o) vers = o; }
  };
  A.lancer = async () => {
    const mien = ++tour; clearTimeout(minuterie); A.phase = "cherche"; A.cible = traits = cadre = vers = null; vus = []; objets = []; lues = 0; debut = performance.now(); fiches.replaceChildren(); titre.textContent = ""; boite.hidden = false; boite.dataset.phase = "cherche"; dire("Montre-moi l'objet");
    const raison = await Promise.race([regard.ouvrir(), new Promise(ok => setTimeout(() => ok("lent"), 12_000))]); if (mien !== tour) return; if (!raison) debut = performance.now();
    while (mien === tour && (performance.now() - debut < CHERCHER || !video()?.videoWidth || (!raison && !lues && performance.now() - debut < 5000))) { if (performance.now() - debut > 15_000) return A.erreur("Je n'ai pas l'image de la webcam."); await new Promise(ok => setTimeout(ok, 60)); } if (mien !== tour) return;
    // celui qu'on a vu le plus souvent ; sinon ce que tient la main
    const compte = {}; for (const o of vus) compte[o.nom] = (compte[o.nom] || 0) + o.score; const nom = Object.keys(compte).sort((a, b) => compte[b] - compte[a])[0]; A.cible = vus.findLast(o => o.nom === nom) || parDefaut(mains(), video().videoWidth / video().videoHeight); vers = A.cible;
    const v = video(), L = v.videoWidth, H = v.videoHeight, o = A.cible, x = Math.max(0, o.x - o.l * MARGE) * L, y = Math.max(0, o.y - o.h * MARGE) * H, l = Math.min(L - x, o.l * (1 + 2 * MARGE) * L), h = Math.min(H - y, o.h * (1 + 2 * MARGE) * H), k = Math.min(1, COTE / Math.max(l, h));
    const photo = Object.assign(el("canvas"), { width: Math.max(8, Math.round(l * k)), height: Math.max(8, Math.round(h * k)) }); photo.getContext("2d").drawImage(v, x, y, l, h, 0, 0, photo.width, photo.height);
    const serre = Object.assign(el("canvas"), { width: 260, height: Math.max(20, Math.min(400, Math.round(260 * (o.h * H) / (o.l * L)))) }); serre.getContext("2d").drawImage(v, o.x * L, o.y * H, o.l * L, o.h * H, 0, 0, serre.width, serre.height); traits = contours(serre, serre.width, serre.height);
    A.phase = boite.dataset.phase = "analyse"; debut = performance.now(); dire("Analyse en cours"); minuterie = setTimeout(() => A.erreur("L'analyse n'a pas répondu. Réessaie dans un instant."), ATTENDRE);
    const r = await envoyer(photo.toDataURL("image/jpeg", .86)); if (mien === tour && A.phase === "analyse" && !r?.ok) A.erreur(r?.message || "Le PC ne répond pas.");
  };
  const dire = t => { ligne.textContent = t; };
  /** Ce que l'IA a reconnu : { nom, points: [{ titre, texte }] }, ou { erreur }. */
  A.recevoir = r => {
    if (A.phase !== "analyse") return; clearTimeout(minuterie); if (r.erreur) return A.erreur(r.erreur);
    const attendre = Math.max(0, 900 - (performance.now() - debut)), mien = tour; setTimeout(() => { if (mien !== tour || A.phase !== "analyse") return;
      A.phase = boite.dataset.phase = "dit"; debut = performance.now(); fin = debut + GARDER; titre.textContent = r.nom; dire(""); fiches.replaceChildren(...(r.points || []).slice(0, 4).map((p, i) => { const e = el("div", "an-fiche"); e.style.setProperty("--i", i); e.append(el("b", "", p.titre), el("span", "", p.texte)); return e; })); if (cadre) naitre(coins()); }, attendre);
  };
  A.erreur = t => { clearTimeout(minuterie); dire(""); A.fermer(); etat(t); };
  A.fermer = () => { tour++; clearTimeout(minuterie); A.phase = ""; A.cible = null; boite.hidden = true; delete boite.dataset.phase; regard.fermer(); };
  const coins = () => [[cadre.x, cadre.y], [cadre.x + cadre.l, cadre.y], [cadre.x + cadre.l, cadre.y + cadre.h], [cadre.x, cadre.y + cadre.h]];
  /** La lumière du balayage sur l'image. */
  A.lampes = () => A.phase && cadre ? [{ x: cadre.x + cadre.l / 2, y: cadre.y + cadre.h / 2, r: Math.hypot(cadre.l, cadre.h) / 2, force: A.phase === "analyse" ? .75 + .2 * Math.sin(performance.now() / 160) : .55 }] : [];
  A.animer = (dt, t = performance.now()) => {
    if (!A.phase) return; const L = innerWidth, H = innerHeight; if (toile.width !== L || toile.height !== H) { toile.width = L; toile.height = H; } g.clearRect(0, 0, L, H);
    if (A.phase === "dit" && t > fin) return A.fermer();
    if (A.phase === "cherche") { const k = (t - debut) % 1400 / 1400, y = H * (k < .5 ? k * 2 : 2 - k * 2), d = g.createLinearGradient(0, y - 90, 0, y + 90); d.addColorStop(0, "rgba(90, 216, 255, 0)"); d.addColorStop(.5, "rgba(150, 236, 255, .34)"); d.addColorStop(1, "rgba(90, 216, 255, 0)"); g.fillStyle = d; g.fillRect(0, y - 90, L, 180); g.fillStyle = "#d9f8ff"; g.fillRect(0, y - 1, L, 2);
      g.strokeStyle = "rgba(111, 220, 255, .55)"; g.lineWidth = 1.5; for (const o of objets) { if (o.nom === "person") continue; const z = rect(o); angles(z, 16); } return; }
    const z = rect(vers); if (!cadre) cadre = { x: z.x - z.l * .5, y: z.y - z.h * .5, l: z.l * 2, h: z.h * 2 }; const a = 1 - Math.exp(-dt * 9); for (const k in cadre) cadre[k] = entre(cadre[k], z[k], a);
    const c = cadre, analyse = A.phase === "analyse", passe = (t - debut) / 1100, k = analyse ? passe % 2 < 1 ? passe % 1 : 1 - passe % 1 : 1, y = c.y + c.h * k;
    g.save(); g.globalCompositeOperation = "lighter"; if (analyse) { g.fillStyle = "rgba(70, 200, 255, .07)"; g.fillRect(c.x, c.y, c.l, c.h); } g.beginPath(); g.rect(c.x, c.y, c.l, passe > 1 || !analyse ? c.h : c.h * k); g.clip(); g.globalAlpha = analyse ? .85 : Math.max(.3, .85 - (t - debut) / 2500); if (traits) { g.translate(2 * c.x + c.l, 0); g.scale(-1, 1); g.drawImage(traits, c.x, c.y, c.l, c.h); } g.restore();      // en miroir, comme l'image
    if (analyse) { const haut = passe % 2 < 1 ? -70 : 70, d = g.createLinearGradient(0, y + haut, 0, y); d.addColorStop(0, "rgba(90, 216, 255, 0)"); d.addColorStop(1, "rgba(140, 235, 255, .42)"); g.fillStyle = d; g.fillRect(c.x, Math.min(y, y + haut), c.l, 70); g.fillStyle = "#effcff"; g.shadowColor = "#5ad8ff"; g.shadowBlur = 18; g.fillRect(c.x - 14, y - 1.5, c.l + 28, 3); g.shadowBlur = 0; }
    g.strokeStyle = analyse ? "#ffd27a" : "#8fe9ff"; g.lineWidth = 3; angles(c, Math.min(46, Math.min(c.l, c.h) * .25));
    // les fiches, de chaque côté, reliées par un trait qui se tire
    const p = titre, tl = p.offsetWidth; p.style.transform = `translate(${borne(c.x + c.l / 2 - tl / 2, 16, L - tl - 16).toFixed(1)}px, ${Math.max(64, c.y - 74).toFixed(1)}px)`; ligne.style.transform = `translate(${borne(c.x + c.l / 2 - ligne.offsetWidth / 2, 16, L - ligne.offsetWidth - 16).toFixed(1)}px, ${Math.min(H - 60, c.y + c.h + 18).toFixed(1)}px)`;
    if (A.phase !== "dit") return; const parCote = Math.ceil(fiches.children.length / 2), place = [c.x, L - c.x - c.l];
    [...fiches.children].forEach((e, i) => {
      let droite = i % 2 === 1; if (place[droite ? 1 : 0] < e.offsetWidth + 50 && place[droite ? 0 : 1] > place[droite ? 1 : 0]) droite = !droite; const rang = Math.floor(i / 2), l = e.offsetWidth, h = e.offsetHeight, x = droite ? Math.min(L - l - 20, c.x + c.l + 70) : Math.max(20, c.x - 70 - l), yy = borne(c.y + c.h * ((rang + .5) / parCote) - h / 2 + (droite !== (i % 2 === 1) ? h + 14 : 0), 70, H - h - 30);
      e.style.transform = `translate(${x.toFixed(1)}px, ${yy.toFixed(1)}px)`; const q = borne((t - debut - i * 220) / 380, 0, 1); if (!q) return; const x0 = droite ? c.x + c.l : c.x, y0 = c.y + c.h * ((rang + .5) / parCote), x1 = droite ? x : x + l, y1 = yy + 22, m = (x0 + x1) / 2;
      g.strokeStyle = "rgba(143, 233, 255, .9)"; g.lineWidth = 1.5; g.setLineDash([400 * q, 800]); g.beginPath(); g.moveTo(x0, y0); g.lineTo(m, y1); g.lineTo(x1, y1); g.stroke(); g.setLineDash([]); g.fillStyle = "#dffaff"; g.beginPath(); g.arc(x0, y0, 3.5, 0, 7); g.fill();
    });
  };
  function rect(o) { const [x0, y0] = versEcran(o.x, o.y), [x1, y1] = versEcran(o.x + o.l, o.y + o.h); return { x: Math.min(x0, x1), y: y0, l: Math.abs(x1 - x0), h: y1 - y0 }; }
  function angles({ x, y, l, h }, n) { g.beginPath(); for (const [a, b, u, v] of [[x, y, 1, 1], [x + l, y, -1, 1], [x + l, y + h, -1, -1], [x, y + h, 1, -1]]) { g.moveTo(a + u * n, b); g.lineTo(a, b); g.lineTo(a, b + v * n); } g.stroke(); }
  return A;
}
