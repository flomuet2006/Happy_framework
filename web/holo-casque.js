// H.A.P.P.Y. — Hologramme : le casque, vu de l'intérieur. Ton visage en gros plan, éclairé par les écrans, et les données de HAPPY qui flottent devant.
// Tout ce qui est écrit est vrai : l'état du PC, ton agenda, la météo, tes minuteurs, l'orientation de ta tête. Rien n'est enregistré.
import { eclairer } from "./holo-matiere.js";

const NS = "http://www.w3.org/2000/svg", FERMER = 420, DEMARRER = 2600;      // ms : les mâchoires qui se ferment ; les écrans qui s'allument
const TOUR = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109, 10];
const TRAITS = [TOUR, [33, 160, 158, 133, 153, 144, 33], [362, 385, 387, 263, 373, 380, 362], [70, 63, 105, 66, 107], [336, 296, 334, 293, 300], [168, 6, 197, 195, 5, 4], [98, 97, 2, 326, 327], [61, 39, 0, 269, 291, 405, 17, 181, 61]];
const el = (balise, classe, texte) => { const e = document.createElement(balise); if (classe) e.className = classe; if (texte != null) e.textContent = texte; return e; };
const svg = (nom, a) => { const e = document.createElementNS(NS, nom); for (const k in a) e.setAttribute(k, a[k]); return e; };
const mi = (...p) => [0, 1].map(k => p.reduce((s, q) => s + q[k], 0) / p.length), ecart = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const entre = (a, b, k) => a + (b - a) * k, borne = (x, a, b) => Math.max(a, Math.min(b, x));

/** La tête, lue dans la matrice de MediaPipe (rangée par colonnes) : lacet, tangage, roulis, en degrés, comme tu te vois dans un miroir. */
export function teteDe(m) { const d = 180 / Math.PI; return !m ? { lacet: 0, tangage: 0, roulis: 0 } : { lacet: -Math.atan2(m[8], m[10]) * d, tangage: -Math.asin(borne(-m[9], -1, 1)) * d, roulis: -Math.atan2(m[1], m[5]) * d }; }
/** Le cadrage : où poser l'image (miroir) pour que le visage occupe `part` de la hauteur. Rend { x, y, e } : e pixels d'écran par pixel d'image, x, y le coin. */
export function cadrer(points, l, h, L, H, part = .74) {
  const q = i => [points[i][0] * l, points[i][1] * h], [x, y] = mi(q(10), q(152), q(234), q(454)), haut = Math.max(ecart(q(10), q(152)), ecart(q(234), q(454)) * 1.25) || h, e = Math.max(L / l, H / h, H * part / haut); return { x: borne(L / 2 - (l - x) * e, L - l * e, 0), y: borne(H * .52 - y * e, H - h * e, 0), e };      // jamais de bord vide
}

/** @param {{ boite: HTMLElement, api: (u: string) => Promise<any>, stats: () => any, locale: () => string }} o */
export function creerCasque({ boite, api, stats, locale }) {
  boite.innerHTML = '<canvas class="cq-image"></canvas><canvas class="cq-traits"></canvas><div class="cq-coque"></div><div class="cq-hud"></div><div class="cq-machoire haut"></div><div class="cq-machoire bas"></div><p class="cq-aide">Mets ton visage face à la webcam.</p>';
  const $ = q => boite.querySelector(q), toile = $(".cq-image"), g = toile.getContext("2d"), fils = $(".cq-traits"), f = fils.getContext("2d"), hud = $(".cq-hud");
  const C = { actif: false, vu: 0, tete: { lacet: 0, tangage: 0, roulis: 0 }, cadre: null }; let vise = null, points = null, l = 0, h = 0, depuis = 0, niveau = 0, agenda = null, meteo = "", lu = 0, minuterie = 0;

  // ---------------------------------------------------------------- les écrans, chacun à sa distance
  const plan = (classe, z) => { const e = el("div", "cq-plan " + classe); e.style.setProperty("--z", z + "px"); hud.append(e); return e; };
  const gauche = plan("gauche", 60), droite = plan("droite", 60), haut = plan("haut", 20), bas = plan("bas", 90), oeil = plan("oeil", 0);
  const arc = (r, part) => `M ${200 + r * Math.cos(Math.PI * .72)} ${200 + r * Math.sin(Math.PI * .72)} A ${r} ${r} 0 0 1 ${200 + r * Math.cos(Math.PI * (.72 + .56 * part))} ${200 + r * Math.sin(Math.PI * (.72 + .56 * part))}`;
  const jauges = [["Processeur", "cpu", 180], ["Mémoire", "ram", 156], ["Disque", "disque", 132]].map(([nom, cle, r]) => ({ nom, cle, r }));
  { const s = svg("svg", { viewBox: "0 0 210 400" }); for (const j of jauges) { s.append(svg("path", { d: arc(j.r, 1), class: "fond" })); j.trait = svg("path", { d: arc(j.r, 1), class: "plein", pathLength: 1, "stroke-dasharray": "0 2" }); s.append(j.trait); } gauche.append(s);
    const t = el("div", "cq-liste"); for (const j of jauges) { const z = el("p"); j.val = el("b", "", "—"); j.val.translate = false; z.append(el("span", "", j.nom), j.val); t.append(z); } gauche.append(t); }
  const heure = el("b", "cq-heure"), jour = el("span", "cq-jour"), ruban = el("div", "cq-ruban"), bande = el("i"); heure.translate = jour.translate = false; ruban.append(bande); haut.append(ruban, heure, jour);
  const fiches = el("div", "cq-fiches"); droite.append(fiches);
  const onde = el("div", "cq-onde"); for (let i = 0; i < 41; i++) onde.append(el("i")); const etat = el("b", "cq-etat", "Casque en ligne"), dit = el("p", "cq-dit"); dit.translate = false; bas.append(onde, etat, dit);
  { const s = svg("svg", { viewBox: "0 0 400 400" }); for (const [c, r, t] of [["a", 190, "2 7"], ["b", 168, "150 40 60 1000"], ["c", 150, "8 14"], ["d", 118, "300 1000"]]) s.append(svg("circle", { cx: 200, cy: 200, r, class: c, "stroke-dasharray": t })); for (const a of [0, 90, 180, 270]) s.append(svg("path", { d: "M 200 22 v 26", transform: `rotate(${a} 200 200)`, class: "t" })); const ligne = svg("path", { d: "M 318 200 h 70 l 40 -52 h 120", class: "t" }); s.append(ligne); oeil.append(s); }
  const cap = el("p", "cq-cap"); cap.translate = false; oeil.append(cap);

  const deux = n => String(n).padStart(2, "0");
  function ecrire() {
    const d = new Date(), s = stats() || {}; heure.textContent = d.toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" }); jour.textContent = d.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
    for (const j of jauges) { const v = s[j.cle]; j.val.textContent = v == null ? "—" : Math.round(v) + " %"; j.trait.setAttribute("stroke-dasharray", `${borne((v || 0) / 100, 0, 1)} 2`); j.trait.classList.toggle("haute", v > 85); }
    const l = [], prochain = [...(agenda?.agenda || []).filter(e => !e.passe), ...(agenda?.cours || [])].sort((a, b) => a.quand < b.quand ? -1 : 1).slice(0, 2);
    if (meteo) l.push(["Dehors", meteo]); for (const e of prochain) l.push([e.quand_fr, e.titre, true]); if (agenda && !prochain.length) l.push(["Agenda", "Rien de prévu"]); for (const m of (s.minuteurs || []).slice(0, 2)) l.push([`${Math.floor(m.reste_s / 60)}:${deux(m.reste_s % 60)}`, m.libelle || "", true]); if (s.batterie != null) l.push(["Batterie", s.batterie + (/%/.test(s.batterie) ? "" : " %"), true]);
    const cle = JSON.stringify(l); if (fiches.dataset.cle === cle) return; fiches.dataset.cle = cle; fiches.replaceChildren(...l.map(([a, b, donnee]) => { const z = el("p"), x = el("b", "", a), y = el("span", "", b); if (donnee) x.translate = false; if (b !== "Rien de prévu") y.translate = false; z.append(x, y); return z; }));
  }
  async function lire() { lu = Date.now(); const [a, m] = await Promise.all([api("agenda"), api("hud")]); if (a) agenda = a; if (m) meteo = m.meteo || ""; if (C.actif) ecrire(); }

  /** Ce qui est écrit au milieu tant qu'aucun visage n'est trouvé. */
  C.aider = t => { $(".cq-aide").textContent = t; };
  C.mettre = oui => {
    if (oui === C.actif) return; C.actif = oui; clearTimeout(minuterie); boite.classList.remove("ouvre"); boite.hidden = false; void boite.offsetWidth; boite.classList.add("ferme");
    if (oui) { C.aider("Mets ton visage face à la webcam."); C.cadre = vise = points = null; C.vu = 0; C.debut = performance.now(); boite.classList.remove("la"); lire(); ecrire(); minuterie = setTimeout(() => { depuis = performance.now(); boite.classList.remove("ferme"); boite.classList.add("la", "ouvre"); }, FERMER + 120); }
    else minuterie = setTimeout(() => { boite.classList.remove("la", "ferme"); boite.classList.add("ouvre"); minuterie = setTimeout(() => { boite.hidden = true; boite.classList.remove("ouvre"); }, FERMER); }, FERMER);
  };
  /** Le visage trouvé dans la webcam : { points, matrice } ou null. */
  C.visage = (v, t = performance.now()) => { if (!v) return; points = v.points; C.vu = t; C.lue = teteDe(v.matrice); if (l) vise = cadrer(points, l, h, innerWidth, innerHeight); };
  C.dire = m => {
    if (m.type === "niveau") niveau = Math.max(niveau, Math.min(1, (m.v || 0) * 1.4));
    else if (m.type === "etat") { const e = m.traitement && m.etat === "veille" ? "reflechit" : m.etat; etat.textContent = { ecoute: "Je t'écoute", reflechit: "Je réfléchis", traitement: "Je réfléchis", parle: "Je te réponds" }[e] || "Casque en ligne"; boite.dataset.etat = e || ""; }
    else if (m.type === "message" && (m.role === "toi" || m.role === "jarvis")) { dit.textContent = (m.role === "toi" ? "› " : "") + String(m.texte || "").replace(/!\[[^\]]*\]\([^)]*\)|[*_`#]/g, "").slice(0, 220); dit.classList.add("la"); clearTimeout(dit.fin); dit.fin = setTimeout(() => dit.classList.remove("la"), 9000 + dit.textContent.length * 40); }
  };

  /** Une image de la webcam : le visage en gros plan, éclairé par les écrans. */
  C.image = image => {
    if (!C.actif || boite.hidden) return; l = image.videoWidth || image.width; h = image.videoHeight || image.height; const L = innerWidth, H = innerHeight; if (toile.width !== L || toile.height !== H) { toile.width = L; toile.height = H; C.cadre = null; if (points) vise = cadrer(points, l, h, L, H); }
    const c = C.cadre || { e: Math.max(L / l, H / h), x: 0, y: 0 }; if (!C.cadre) { c.x = (L - l * c.e) / 2; c.y = (H - h * c.e) / 2; }
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "source-over"; g.fillStyle = "#04080c"; g.fillRect(0, 0, L, H); g.setTransform(-1, 0, 0, 1, 2 * c.x + l * c.e, 0); g.drawImage(image, c.x, c.y, l * c.e, h * c.e); g.setTransform(1, 0, 0, 1, 0, 0);
    // la pièce disparaît : il ne reste que la lumière froide des écrans, de chaque côté et sous le menton
    g.globalCompositeOperation = "multiply"; g.fillStyle = "#a3b6c6"; g.fillRect(0, 0, L, H); const n = .75 + .25 * niveau, x = C.tete.lacet * 4;
    eclairer(g, [{ x: L * .16 + x, y: H * .55, r: H * .34, force: 1.25 * n }, { x: L * .84 + x, y: H * .55, r: H * .34, force: n }, { x: L * .5, y: H * 1.02, r: H * .26, force: .7 * n }], [], L, H, 0);
    g.globalCompositeOperation = "source-over"; const v = g.createRadialGradient(0, 0, .5, 0, 0, 1); v.addColorStop(0, "rgba(2, 5, 9, 0)"); v.addColorStop(.58, "rgba(2, 5, 9, 0)"); v.addColorStop(.8, "rgba(2, 5, 9, .72)"); v.addColorStop(1, "rgba(2, 5, 9, .985)"); g.save(); g.translate(L / 2, H * .5); g.scale(H * .5, H * .64); g.fillStyle = v; g.fillRect(-9, -9, 18, 18); g.restore();
  };
  const surEcran = i => { const c = C.cadre; return [c.x + (1 - points[i][0]) * l * c.e, c.y + points[i][1] * h * c.e]; };
  let trace = false;
  C.animer = (dt, t = performance.now()) => {
    if (!C.actif) return; if (t - lu > 0 && Date.now() - lu > 30_000) lire(); if (Math.floor(t / 1000) !== C.seconde) { C.seconde = Math.floor(t / 1000); ecrire(); }
    const ici = points && t - C.vu < 700, a = 1 - Math.exp(-dt * 7); boite.classList.toggle("seul", !ici && t - Math.max(C.vu, C.debut + 2500) > 1200);
    if (vise) { if (!C.cadre) C.cadre = { ...vise }; else for (const k of ["x", "y", "e"]) C.cadre[k] = entre(C.cadre[k], vise[k], a); }
    if (C.lue) for (const k in C.tete) C.tete[k] = entre(C.tete[k], C.lue[k], 1 - Math.exp(-dt * 10)); niveau *= Math.exp(-dt * 6);
    const { lacet, tangage, roulis } = C.tete; hud.style.transform = `rotateY(${borne(lacet * .55, -18, 18).toFixed(2)}deg) rotateX(${borne(-tangage * .4, -12, 12).toFixed(2)}deg)`; $(".cq-coque").style.transform = `translate(${borne(lacet * -.9, -26, 26).toFixed(1)}px, ${borne(tangage * -.8, -20, 20).toFixed(1)}px) scale(1.06)`;
    bande.style.transform = `translateX(${(-lacet * 9 % 90).toFixed(1)}px)`; [...onde.children].forEach((e, i) => { const k = 1 - Math.abs(i - 20) / 21; e.style.transform = `scaleY(${(.06 + k * k * (.05 + niveau * (.6 + .4 * Math.sin(t / 60 + i * 1.7)))).toFixed(3)})`; });
    // le viseur suit l'œil, et le tracé du visage se dessine une fois, de haut en bas, quand le casque s'allume
    if (ici && C.cadre) { const o = surEcran(points.length > 468 ? 468 : 159), ec = ecart(surEcran(33), surEcran(263)); oeil.style.setProperty("--x", o[0].toFixed(1) + "px"); oeil.style.setProperty("--y", o[1].toFixed(1) + "px"); oeil.style.setProperty("--t", (ec * .95).toFixed(1) + "px"); oeil.style.setProperty("--r", roulis.toFixed(1) + "deg"); cap.textContent = `${lacet >= 0 ? "+" : "−"}${deux(Math.abs(Math.round(lacet)))}° · ${tangage >= 0 ? "+" : "−"}${deux(Math.abs(Math.round(tangage)))}°`; }
    oeil.classList.toggle("la", !!ici);
    const k = depuis ? (t - depuis) / DEMARRER : 0; if (!(ici && C.cadre && k > 0)) { if (trace) { f.clearRect(0, 0, fils.width, fils.height); trace = false; } return; }
    if (fils.width !== innerWidth || fils.height !== innerHeight) { fils.width = innerWidth; fils.height = innerHeight; } f.clearRect(0, 0, fils.width, fils.height); trace = true; const P = points.map((_, i) => surEcran(i)), y0 = P[10][1] - 30, y1 = P[152][1] + 30, y = entre(y0, y1, borne(k * 1.4, 0, 1)), fin = borne((k - .75) * 4, 0, 1);
    f.save(); f.beginPath(); f.rect(0, 0, fils.width, y); f.clip(); f.strokeStyle = `rgba(120, 225, 255, ${.75 - .63 * fin})`; f.lineWidth = 1.2; f.beginPath(); for (const s of TRAITS) s.forEach((i, n) => n ? f.lineTo(...P[i]) : f.moveTo(...P[i])); f.stroke();
    if (fin < 1) { f.fillStyle = `rgba(190, 242, 255, ${.8 * (1 - fin)})`; for (const p of P) f.fillRect(p[0] - .8, p[1] - .8, 1.6, 1.6); } f.restore();
    if (k < .72) { const d = f.createLinearGradient(0, y - 46, 0, y); d.addColorStop(0, "rgba(90, 216, 255, 0)"); d.addColorStop(1, "rgba(150, 235, 255, .28)"); const x0 = P[234][0], x1 = P[454][0]; f.fillStyle = d; f.fillRect(Math.min(x0, x1) - 30, y - 46, Math.abs(x1 - x0) + 60, 46); }
  };
  return C;
}
