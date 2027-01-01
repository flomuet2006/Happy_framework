// H.A.P.P.Y. — Hologramme : ce qui quitte la feuille. Une page naît sur les carrés, on la pince, on la tire, et elle flotte où on la laisse :
// la feuille peut partir. Le modèle 3D sort de la vitre de la même façon. Toujours les mêmes gestes :
//   pincer            : prendre, poser ; un panneau reposé sur la feuille y retourne
//   pincer à deux mains : agrandir, jusqu'à l'écran géant ; tout petit, il se range
//   lâcher en plein élan : jeter
// Aucune image ici : des mains entrent (holo-gestes.js), des coins sortent. La souris compte comme une main.
import { ECRAN, matriceCSS } from "./holo-plan.js";
import { dansQuad } from "./holo-vfx.js";

const MAX = 4, RECUL = 1600;                              // panneaux en l'air à la fois ; distance de l'œil, en pixels : la perspective des panneaux
const ARRACHER = .12, LIBRE = 160;                        // part de la largeur à tirer pour décrocher ; ms où la main a été vue ouverte avant de pincer (celle qui tient la feuille ne l'est jamais)
const ELAN = 1.1, JET = 700;                              // vitesse d'un jet, en largeurs d'écran par seconde ; ms pour disparaître
const PETIT = .13, GEANT = .72;                           // part de la largeur de l'écran : en dessous il se range, au-dessus il remplit tout
const mi = c => [0, 1].map(k => c.reduce((s, p) => s + p[k], 0) / 4), entre = (a, b, k) => a + (b - a) * k, long = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

/** Les quatre coins, à l'écran, d'un rectangle l × h centré en x, y et tourné de rx, ry, rz. */
export function coinsLibres({ x, y, l, h, rx = 0, ry = 0, rz = 0 }) {
  const [cx, sx, cy, sy, cz, sz] = [rx, rx, ry, ry, rz, rz].map((a, i) => i % 2 ? Math.sin(a) : Math.cos(a));
  return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => {
    const a = u * l / 2, b = v * h / 2, X = a * cz - b * sz, Y = a * sz + b * cz, Y2 = Y * cx, Z = Y * sx, X2 = X * cy + Z * sy, Z2 = Z * cy - X * sy, k = RECUL / Math.max(200, RECUL - Z2); return [x + X2 * k, y + Y2 * k];
  });
}

/** @param {{ mere: object, creer: (boite: HTMLElement, depart: object) => object, etat: (t: string) => void, objet: () => ({x: number, y: number, h: number} | null), surObjet: (g: object) => void, mainOuverte: (m: object) => ({x: number, y: number, l: number} | null) }} o
 *  `mere` : la tablette sur la feuille. `creer` : une autre tablette, dans sa propre boîte. `objet` : où est le modèle 3D sur la vitre, s'il y est. */
export function creerVols({ mere, creer, etat, objet, surObjet, mainOuverte }) {
  const V = { liste: [], actif: null }, vues = new Map(); let souris = null, tenues = [], essai = null, main = [];
  const large = () => innerWidth, dedans = (v, x, y, marge = 0) => dansQuad(v.coins)(x, y) > -marge;
  const plusGrand = () => Math.min(innerWidth * .9, (innerHeight - 190) / (ECRAN.h / ECRAN.l));
  const pose = v => coinsLibres({ ...v, h: v.l * v.format });
  function devant(v) { V.actif = v; for (const w of V.liste) if (w.boite) w.boite.style.zIndex = w === v ? 8 : 7; }

  /** Un nouveau panneau, à la place exacte de la page qu'on arrache. */
  function decrocher(page = mere.page) {
    if (V.liste.filter(v => v.boite).length >= MAX) jeter(V.liste.find(v => v.boite && !v.fin), 0, -1);          // le plus ancien laisse sa place
    const c = mere.coins || coinsLibres({ x: innerWidth / 2, y: innerHeight / 2, l: innerWidth * .4, h: innerWidth * .4 * ECRAN.h / ECRAN.l }), [x, y] = mi(c);
    const boite = document.createElement("section"); boite.className = "tb-vol"; boite.setAttribute("aria-label", "Panneau"); boite.innerHTML = '<i class="tb-lueur"></i><div class="tb-verre"><div class="tb-corps"></div><p class="tb-dit" translate="no"></p><nav></nav></div>'; document.querySelector("#tablette").after(boite);
    const T = creer(boite, mere.copie()), v = { T, boite, x, y, l: (long(c[0], c[1]) + long(c[3], c[2])) / 2, format: ECRAN.h / ECRAN.l, rx: 0, ry: 0, rz: Math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]), de: c, de0x: x, de0y: y, k: 0, vx: 0, vy: 0, coins: c };
    v.vers = { x, y, l: v.l, rz: 0 }; T.ouvrir(page); T.verre(true); boite.classList.add("la"); T.sens = () => v.axes; V.liste.push(v); placer(v, 0); devant(v);
    if (mere.page !== "accueil") mere.montrer("accueil"); mere.renaitre(); return v;
  }
  /** Le modèle sort de la vitre : il flotte, sans panneau autour. */
  function sortir() {
    const o = objet(); if (!o || V.objet) return null;
    const v = { T: null, boite: null, x: o.x, y: o.y, l: o.h, format: 1, rx: 0, ry: 0, rz: 0, vx: 0, vy: 0, k: 1 }; v.vers = { x: o.x, y: o.y, l: o.h, rz: 0 }; v.coins = pose(v); V.liste.push(v); V.objet = v; V.actif = v; return v;
  }
  function retirer(v) { const i = V.liste.indexOf(v); if (i < 0) return; V.liste.splice(i, 1); v.T?.fermer(); v.boite?.remove(); if (V.objet === v) V.objet = null; if (V.actif === v) V.actif = V.liste.at(-1) || null; tenues = tenues.filter(z => z.v !== v); }
  function jeter(v, dx, dy) { if (!v || v.fin) return; const n = Math.hypot(dx, dy) || 1, f = Math.max(ELAN * large(), n); v.vx = dx / n * f; v.vy = dy / n * f; v.fin = { t: 0, jet: true }; lacherTout(v); }
  /** Il se range : dans la feuille si on la voit, sinon sur place. */
  function ranger(v) { if (!v || v.fin) return; v.fin = { t: 0, vers: v.boite && mere.coins ? mere.coins : null, de: v.coins }; lacherTout(v); }
  const lacherTout = v => { tenues = tenues.filter(z => z.v !== v); v.boite?.classList.remove("tenu"); };

  // ---------------------------------------------------------------- prendre, tirer, lâcher
  const tient = v => tenues.filter(z => z.v === v);
  function ancrer(v) {                                    // le départ du geste, à une ou deux mains : tout se mesure depuis là
    const m = tient(v); m.forEach(z => { z.x0 = z.m.px; z.y0 = z.m.py; }); v.ancre = { x: v.vers.x, y: v.vers.y, l: v.vers.l, rz: v.vers.rz };
    if (m.length > 1) { const [a, b] = m; v.ancre.d = Math.max(60, Math.hypot(b.x0 - a.x0, b.y0 - a.y0)); v.ancre.a = Math.atan2(b.y0 - a.y0, b.x0 - a.x0); v.ancre.mx = (a.x0 + b.x0) / 2; v.ancre.my = (a.y0 + b.y0) / 2; }
  }
  function prendre(v, m) { if (v.fin) return; v.sur = null; v.vx = v.vy = 0; tenues.push({ v, m, trace: [] }); v.boite?.classList.add("tenu"); devant(v); ancrer(v); }
  function lacher(z, t) {
    tenues = tenues.filter(q => q !== z); const v = z.v; if (v.fin) return; if (tient(v).length) { ancrer(v); return; }        // l'autre main la garde
    v.boite?.classList.remove("tenu"); v.vers.rz = 0; const W = large();
    const fin = z.trace.at(-1)?.t || t, l = z.trace.filter(q => fin - q.t < 320); let vx = 0, vy = 0, n = 0; for (let i = 0; i < l.length; i++) for (let j = i + 1; j < l.length; j++) { const d = l[j].t - l[i].t; if (d < 60 || d > (j === i + 1 ? 320 : 180)) continue; const x = (l[j].x - l[i].x) / d * 1000, y = (l[j].y - l[i].y) / d * 1000; if (Math.hypot(x, y) > n) { n = Math.hypot(x, y); vx = x; vy = y; } }
    if (n > ELAN * W && !z.deux) return v === V.objet ? ranger(v) : jeter(v, vx, vy);
    if (v.vers.l < PETIT * W) return ranger(v);
    if (!v.boite) return;
    const c = mere.coins; if (c && long(mi(c), [v.vers.x, v.vers.y]) < long(c[0], c[1]) * .22 && v.vers.l < long(c[0], c[1]) * 1.7) { mere.montrer(v.T.page); return ranger(v); }        // reposé sur la feuille
    if (v.vers.l > GEANT * W) agrandir(v); else borner(v);
  }
  const borner = v => { const m = Math.min(v.vers.l * .3, 150); v.vers.x = Math.max(m, Math.min(innerWidth - m, v.vers.x)); v.vers.y = Math.max(m * .7, Math.min(innerHeight - m * .7, v.vers.y)); };
  function agrandir(v) { v.vers = { x: innerWidth / 2, y: innerHeight / 2, l: plusGrand(), rz: 0 }; }

  /** Les mains de l'image. Rend celles qui tiennent quelque chose : elles ne cliquent pas. */
  V.mains = (liste, t = performance.now()) => { main = liste; lire(t); return new Set([...tenues.map(z => z.m.cle), ...(essai ? [essai.m.cle] : [])]); };
  function lire(t) {
    const mains = souris ? [...main, souris] : main;
    for (const m of mains) { const v = vues.get(m.cle) || { libre: 0, t }; if (m.vue === "libre") v.libre += Math.min(100, t - v.t); v.t = t; v.pret ||= v.libre >= LIBRE; vues.set(m.cle, v); }
    for (const [cle, v] of vues) if (t - v.t > 1500) vues.delete(cle);
    for (const z of [...tenues]) { const m = mains.find(m => m.cle === z.m.cle); if (!m || m.forme !== z.m0) lacher(z, t); else z.m = m; }
    // une pince qui vient de se fermer
    for (const m of mains) {
      if (m.forme !== "pince" || tenues.some(z => z.m.cle === m.cle) || essai?.m.cle === m.cle || m.saisi === m.depuis) continue;
      const { x, y } = m.depart || m, une = tenues.find(z => !tenues.some(q => q !== z && q.v === z.v)), v = une?.v || [...V.liste].sort((a, b) => (b === V.actif) - (a === V.actif) || !!a.boite - !!b.boite).find(v => !v.fin && dedans(v, x, y, 24));
      m.saisi = m.depuis; if (v) { prendre(v, m); tenues.at(-1).m0 = "pince"; if (tient(v).length > 1) tient(v).forEach(z => z.deux = true); continue; }
      const c = mere.coins; if (essai || !c || !(m.cle === "souris" || vues.get(m.cle)?.pret) || dansQuad(c)(x, y) < 0) continue;
      const o = mere.page === "modele" && !V.objet && objet(); essai = { m, depuis: m.depuis, x: m.px, y: m.py, c, modele: !!o && Math.hypot(x - o.x, y - o.y) < o.h * .45 }; mere.tenir(true);
    }
    // ce qu'on tire de la feuille : la main doit s'éloigner D'ELLE, pas bouger avec elle
    if (essai) {
      const m = mains.find(m => m.cle === essai.m.cle), c = mere.coins;
      if (!m || m.forme !== "pince" || !c) { essai = null; mere.tenir(false); }
      else if (m.sure !== false) {
        const a = mi(essai.c), b = mi(c), la = long(essai.c[0], essai.c[1]), lb = long(c[0], c[1]), dx = (m.px - b[0]) / lb - (essai.x - a[0]) / la, dy = (m.py - b[1]) / lb - (essai.y - a[1]) / la;
        if (Math.hypot(dx, dy) > ARRACHER) { const v = essai.modele ? sortir() : decrocher(), { x, y } = essai; essai = null; mere.tenir(false); if (v) { prendre(v, m); Object.assign(tenues.at(-1), { m0: "pince", x0: x, y0: y }); etat(v.boite ? "Panneau décroché : pose-le où tu veux, à deux mains pour l'agrandir, d'un geste vif pour le jeter." : "Il est sorti : pose-le sur ta main ouverte, ou ferme les deux poings et écarte-les pour séparer ses pièces."); } }
      }
    }
    for (const v of new Set(tenues.map(z => z.v))) {
      const m = tient(v), a = v.ancre; for (const z of m) { if (z.m.sure === false) continue; z.trace.push({ x: z.m.px, y: z.m.py, t }); if (z.trace.length > 40) z.trace.shift(); }
      if (m.some(z => z.m.saut)) { ancrer(v); continue; } if (m.some(z => z.m.sure === false)) continue;
      if (m.length === 1) { v.vers.x = a.x + m[0].m.px - m[0].x0; v.vers.y = a.y + m[0].m.py - m[0].y0; continue; }
      const [p, q] = [m[0].m, m[1].m], d = Math.hypot(q.px - p.px, q.py - p.py), l = Math.max(large() * .08, Math.min(plusGrand() * 1.1, a.l * d / a.d)), k = l / a.l, tour = Math.atan2(Math.sin(Math.atan2(q.py - p.py, q.px - p.px) - a.a), Math.cos(Math.atan2(q.py - p.py, q.px - p.px) - a.a)), r = Math.sign(tour) * Math.max(0, Math.abs(tour) - .12);
      const ux = (a.x - a.mx) * k, uy = (a.y - a.my) * k; v.vers = { l, rz: a.rz + r, x: (p.px + q.px) / 2 + ux * Math.cos(r) - uy * Math.sin(r), y: (p.py + q.py) / 2 + ux * Math.sin(r) + uy * Math.cos(r) };
    }
    // le modèle sorti : un poing le tourne, deux poings séparent ses pièces, une main ouverte dessous le porte
    const o = V.objet; if (!o || o.fin) return;
    const poings = main.filter(m => m.forme === "poing"); surObjet(!tient(o).length && poings.length ? poings : []);
    if (tient(o).length || poings.length) { if (poings.length) o.sur = null; return; }
    const porteuse = main.find(m => m.cle === o.sur && m.forme === "libre") || (o.sur == null ? main.find(m => { const p = m.ouverte && mainOuverte(m); return p && Math.hypot(p.x - o.x, p.y - o.y) < Math.max(o.l, p.l) * .8; }) : null);
    o.sur = porteuse?.cle ?? null; const p = porteuse && mainOuverte(porteuse); if (p) o.vers = { x: p.x, y: p.y, l: p.l, rz: 0 };
  }

  // ---------------------------------------------------------------- le mouvement
  function placer(v, dt) {
    const a = 1 - Math.exp(-dt * (tient(v).length || v.sur ? 22 : 11)), x = v.x, y = v.y;
    if (v.fin?.jet) { v.x += v.vx * dt; v.y += v.vy * dt; v.rz += Math.sign(v.vx || 1) * dt * 1.6; }
    else { v.x = entre(v.x, v.vers.x, a); v.y = entre(v.y, v.vers.y, a); v.l = entre(v.l, v.vers.l, a); v.rz = entre(v.rz, v.vers.rz, a); }
    // rangés autour de toi : ceux des côtés te font face, et chacun se penche dans son élan
    const vx = dt ? (v.x - x) / dt / innerWidth : 0, vy = dt ? (v.y - y) / dt / innerWidth : 0, b = 1 - Math.exp(-dt * 7), plat = Math.max(0, 1 - v.l / plusGrand()), borne = q => Math.max(-.6, Math.min(.6, q));
    v.ry = entre(v.ry, borne(-(v.x / innerWidth - .5) * .95 * plat + vx * .35), b); v.rx = entre(v.rx, borne((v.y / innerHeight - .5) * .4 * plat - vy * .35), b);
    let c = pose(v); if (v.k < 1) { v.k = Math.min(1, v.k + dt / .35); const k = 1 - (1 - v.k) ** 3; c = c.map((p, i) => [0, 1].map(j => entre(v.de[i][j] + (j ? v.y - v.de0y : v.x - v.de0x), p[j], k))); }
    if (v.fin && !v.fin.jet) { const k = Math.min(1, v.fin.t / 320) ** 2, d = v.fin.vers || Array(4).fill(mi(v.fin.de)); c = v.fin.de.map((p, i) => [0, 1].map(j => entre(p[j], d[i][j], k))); if (!v.fin.vers && k > .92) c = v.coins; }
    v.coins = c; if (!v.boite) return;
    v.T.coins = c; const m = matriceCSS(c); if (m) v.boite.style.transform = m; v.boite.style.opacity = v.fin ? Math.max(0, 1 - v.fin.t / (v.fin.jet ? JET : 320)).toFixed(3) : "";
    v.T.incliner(Math.tan(-v.ry), Math.tan(-v.rx)); const [sx, cx, sy, cy] = [Math.sin(v.rx), Math.cos(v.rx), Math.sin(v.ry), Math.cos(v.ry)]; v.axes = { x: [cy, 0, -sy], y: [-sy * sx, cx, -cy * sx], z: [sy * cx, sx, cy * cx] };
  }
  V.animer = dt => {
    for (const v of [...V.liste]) {
      if (v.fin) { v.fin.t += dt * 1000; if (v.fin.t > (v.fin.jet ? JET : 330)) { retirer(v); continue; } }
      placer(v, Math.min(dt, .1));
    }
  };

  // ---------------------------------------------------------------- à la voix, à la souris
  V.decrocher = page => { const v = decrocher(page); v.vers = { x: innerWidth * (.24 + .52 * ((V.liste.length - 1) % 2)), y: innerHeight * (V.liste.length > 2 ? .72 : .36), l: Math.max(v.l, innerWidth * .3), rz: 0 }; return v; };
  V.agrandir = () => { let v = V.actif?.boite ? V.actif : V.liste.find(v => v.boite); if (!v) { if (!mere.coins) return false; v = decrocher(); } agrandir(v); return true; };
  V.sortir = () => { const v = sortir(); if (v) v.vers = { x: innerWidth / 2, y: innerHeight * .45, l: innerHeight * .5, rz: 0 }; return !!v; };
  /** Un souffle au point x, y (le gant qui tire) : le panneau touché est projeté. */
  V.souffler = (x, y) => { const v = V.liste.find(v => !v.fin && v.boite && dedans(v, x, y)); if (v) { const d = v.x - x || 1; jeter(v, d * 20, (v.y - y) * 20 - large() * .6); } return !!v; };
  V.ranger = () => { const n = V.liste.length; [...V.liste].forEach(ranger); return n; };
  V.vider = () => { [...V.liste].forEach(retirer); tenues = []; essai = null; souris = null; };
  /** Le panneau qui montre cette page, le plus récent d'abord. */
  V.porteur = page => V.liste.findLast(v => v.boite && !v.fin && v.T.page === page)?.T || null;
  V.dire = m => { for (const v of V.liste) v.T?.dire(m); };
  const pointeur = e => { souris.x = souris.px = e.clientX; souris.y = souris.py = e.clientY; lire(performance.now()); };
  addEventListener("pointerdown", e => { if (e.button || !e.target.closest?.("#tablette, .tb-vol") || e.target.closest("button")) return; const p = { x: e.clientX, y: e.clientY }; souris = { cle: "souris", forme: "pince", vue: "pince", sure: true, depuis: e.timeStamp, depart: p, ...p, px: p.x, py: p.y }; e.preventDefault(); lire(performance.now()); });
  addEventListener("pointermove", e => { if (souris) pointeur(e); });
  for (const n of ["pointerup", "pointercancel"]) addEventListener(n, e => { if (!souris) return; pointeur(e); souris = null; lire(performance.now()); });
  addEventListener("wheel", e => { const b = e.target.closest?.(".tb-vol"), v = b && V.liste.find(v => v.boite === b); if (!v || v.fin) return; e.preventDefault(); devant(v); v.vers.l = Math.max(large() * .15, Math.min(plusGrand(), v.vers.l * Math.exp(-e.deltaY * .0012))); borner(v); }, { passive: false });
  return V;
}
