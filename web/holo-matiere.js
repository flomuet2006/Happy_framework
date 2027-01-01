// H.A.P.P.Y. — Hologramme : la matière et la lumière des panneaux.
//   la matière : un panneau se construit grain par grain, se désagrège quand il part, et le doigt qui le touche laisse des étincelles ;
//   la lumière : un panneau éclaire ce qui est près de lui, comme un vrai écran dans une pièce : les mains, le visage, le mur.
// Tout est dessiné par-dessus l'image déjà affichée ; rien n'est enregistré, et un PC à la peine en fait moins.
const PLEIN = 900, NAITRE = 340, PARTIR = 420;            // grains en l'air au plus ; pour un panneau qui arrive, qui part
const PERDU = 260, OUBLI = 1500;                          // ms : une feuille mal vue un instant ne se désagrège pas, et ne se reconstruit pas à chaque fois
const hasard = (a, b) => a + Math.random() * (b - a), entre = (a, b, k) => a + (b - a) * k;
/** Le point u, v (de 0 à 1) d'un quadrilatère. */
export const surQuad = (c, u, v) => [0, 1].map(k => entre(entre(c[0][k], c[1][k], u), entre(c[3][k], c[2][k], u), v));

function grainDe(coeur, halo) {
  const t = Object.assign(document.createElement("canvas"), { width: 32, height: 32 }), g = t.getContext("2d"), d = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  d.addColorStop(0, coeur); d.addColorStop(.22, coeur); d.addColorStop(.4, halo); d.addColorStop(1, "rgba(0, 0, 0, 0)"); g.fillStyle = d; g.fillRect(0, 0, 32, 32); return t;
}

/** Les grains, sur une toile qui couvre l'écran. */
export function creerMatiere(toile) {
  const M = { grains: [], ondes: [], calme: false }, g = toile.getContext("2d"), bleu = grainDe("rgba(225, 250, 255, 1)", "rgba(70, 195, 255, .5)"), or = grainDe("rgba(255, 246, 214, 1)", "rgba(255, 180, 60, .5)");
  const sobre = matchMedia("(prefers-reduced-motion: reduce)"), vus = new Map(), doigts = new Map();
  const nombre = n => sobre.matches ? 0 : Math.min(PLEIN - M.grains.length, Math.round(n * (M.calme ? .3 : 1)));
  /** Le panneau se construit : les grains arrivent de partout et se posent dessus. `coins` : où il est maintenant, il peut bouger pendant ce temps. */
  M.naitre = (coins, n = NAITRE, loin = 1) => { for (let i = nombre(n); i > 0; i--) {
    const bord = Math.random() < .5, u = bord && Math.random() < .5 ? Math.round(Math.random()) : Math.random(), v = bord && u > 0 && u < 1 ? Math.round(Math.random()) : Math.random(), a = Math.random() * 7, r = hasard(90, 420) * loin;
    M.grains.push({ coins, u, v, dx: Math.cos(a) * r, dy: Math.sin(a) * r, t: -u * .3 - Math.random() * .12, vie: hasard(.45, .8), l: hasard(3, 8) }); } };
  /** Il se désagrège : ses grains s'envolent, du même côté que lui. */
  M.partir = (c, vx = 0, vy = 0, n = PARTIR) => { const [cx, cy] = surQuad(c, .5, .5); for (let i = nombre(n); i > 0; i--) {
    const u = Math.random(), v = Math.random(), [x, y] = surQuad(c, u, v), k = hasard(.4, 1.6); M.grains.push({ x, y, vx: (x - cx) * k + vx * hasard(.15, .5) + hasard(-40, 40), vy: (y - cy) * k + vy * hasard(.15, .5) - hasard(10, 120), frein: 1.6, t: -u * .22, vie: hasard(.45, 1.15), l: hasard(3, 9) }); } };
  M.etinceler = (x, y, n = 3, elan = 130, dore = false) => { for (let i = nombre(n); i > 0; i--) { const a = Math.random() * 7, v = hasard(.2, 1) * elan; M.grains.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - elan * .3, poids: 420, frein: 1.2, t: 0, vie: hasard(.3, .85), l: hasard(2.5, 6), or: dore }); } };
  /** Un bouton pressé : un anneau et une gerbe d'étincelles. */
  M.presser = (x, y) => { if (sobre.matches) return; M.ondes.push({ x, y, t: 0 }); M.etinceler(x, y, 26, 330, true); };
  /** Les panneaux de cette image : ceux qui arrivent naissent, ceux qui ne sont plus là partent. `liste` : { cle, coins, vx, vy, discret } */
  M.suivre = (liste, t = performance.now()) => {
    for (const p of liste) { const a = vus.get(p.cle); if (!a || t - a.t > OUBLI) M.naitre(() => vus.get(p.cle)?.coins, ...(p.discret ? [110, .35] : [])); vus.set(p.cle, { ...p, t, parti: false }); }
    for (const [cle, a] of vus) { if (t - a.t > OUBLI) vus.delete(cle); else if (!a.parti && !liste.some(p => p.cle === cle) && t - a.t >= (a.discret ? 0 : PERDU)) { a.parti = true; M.partir(a.coins, a.vx, a.vy); } }
  };
  M.oublier = cle => vus.delete(cle);
  M.lancer = (cle, coins, vx, vy) => { vus.delete(cle); M.partir(coins, vx, vy); };
  /** Les bouts de doigts posés sur un panneau : une traînée d'étincelles, d'autant plus fournie que le doigt va vite. */
  M.doigts = liste => {
    for (const { cle, x, y } of liste) { const a = doigts.get(cle); if (a) { const d = Math.hypot(x - a.x, y - a.y); a.reste += Math.min(d, 220) / 11 + .6; const n = Math.floor(a.reste); a.reste -= n; for (let i = 0; i < Math.min(n, 9); i++) { const k = Math.random(); M.etinceler(entre(a.x, x, k), entre(a.y, y, k), 1, 60 + d * 1.5); } a.x = x; a.y = y; } else doigts.set(cle, { x, y, reste: 0 }); }
    for (const cle of doigts.keys()) if (!liste.some(m => m.cle === cle)) doigts.delete(cle);
  };
  M.vider = () => { M.grains = []; M.ondes = []; vus.clear(); doigts.clear(); };
  M.animer = dt => {
    if (!M.grains.length && !M.ondes.length) { if (!toile.hidden) toile.hidden = true; return; }
    toile.hidden = false; if (toile.width !== innerWidth || toile.height !== innerHeight) { toile.width = innerWidth; toile.height = innerHeight; }
    g.globalCompositeOperation = "source-over"; g.globalAlpha = 1; g.clearRect(0, 0, toile.width, toile.height); g.globalCompositeOperation = "lighter"; dt = Math.min(dt, .1);
    M.grains = M.grains.filter(p => {
      if ((p.t += dt) > p.vie) return false; if (p.t < 0 && !p.coins) { g.globalAlpha = .5; g.drawImage(bleu, p.x - p.l, p.y - p.l, p.l * 2, p.l * 2); return true; } if (p.t < 0) return true;
      let { x, y } = p, k = p.t / p.vie, force = Math.min(1, (1 - k) * 2.2);
      if (p.coins) { const c = p.coins(); if (!c) return false; const e = (1 - k) ** 3, a = e * 1.4, [X, Y] = surQuad(c, p.u, p.v); x = X + (p.dx * Math.cos(a) - p.dy * Math.sin(a)) * e; y = Y + (p.dx * Math.sin(a) + p.dy * Math.cos(a)) * e; force = Math.min(1, k * 4) * Math.min(1, (1 - k) * 5); }
      else { const f = Math.exp(-p.frein * dt); p.vx *= f; p.vy = p.vy * f + (p.poids || 0) * dt; x = p.x += p.vx * dt; y = p.y += p.vy * dt; }
      const l = p.l * (p.coins ? 1 : 1 - k * .5); g.globalAlpha = force; g.drawImage(p.or ? or : bleu, x - l, y - l, l * 2, l * 2); return true;
    });
    M.ondes = M.ondes.filter(o => { const k = (o.t += dt) / .45; if (k > 1) return false; g.globalAlpha = (1 - k) ** 1.5; g.lineWidth = 4 * (1 - k) + 1; g.strokeStyle = "#ffd27a"; g.beginPath(); g.arc(o.x, o.y, 12 + 90 * (1 - (1 - k) ** 3), 0, 7); g.stroke(); return true; });
    g.globalAlpha = 1;
  };
  return M;
}

const DOIGTS = [[0, 5, 9, 13, 17, 0], [0, 1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]];
/** La lumière des panneaux sur l'image, en pixels d'écran. `lampes` : { x, y, r, force } ; `mains` : leurs 21 points à l'écran.
 *  « overlay » garde la matière de ce qui est éclairé : la peau et le tissu clair prennent la couleur, l'ombre reste une ombre. */
export function eclairer(g, lampes, mains, l, h, nuit = .16) {
  if (!lampes.length) return; g.save(); nuit *= Math.max(...lampes.map(p => p.force));
  g.globalCompositeOperation = "source-over"; g.fillStyle = `rgba(3, 12, 24, ${nuit})`; g.fillRect(0, 0, l, h);                                  // la pièce baisse un peu : la lumière des panneaux se voit
  g.globalCompositeOperation = "overlay";
  for (const p of lampes) { const R = p.r * 2.1, d = g.createRadialGradient(p.x, p.y, p.r * .25, p.x, p.y, R); d.addColorStop(0, `rgba(60, 190, 255, ${.42 * p.force})`); d.addColorStop(.45, `rgba(50, 175, 255, ${.2 * p.force})`); d.addColorStop(1, "rgba(40, 160, 255, 0)"); g.fillStyle = d; g.fillRect(p.x - R, p.y - R, R * 2, R * 2); }
  g.globalCompositeOperation = "soft-light"; g.lineCap = g.lineJoin = "round";
  for (const m of mains) {
    const paume = Math.hypot(m[0][0] - m[9][0], m[0][1] - m[9][1]), x = m[9][0], y = m[9][1]; let force = 0; for (const p of lampes) force = Math.max(force, p.force * Math.max(0, 1 - Math.max(0, Math.hypot(x - p.x, y - p.y) - p.r * .7) / (p.r * 1.8))); if (force < .05) continue;
    g.strokeStyle = g.fillStyle = `rgba(120, 225, 255, ${.17 * force})`;
    for (const large of [.42, .3, .18]) { g.lineWidth = paume * large; g.beginPath(); for (const os of DOIGTS) os.forEach((i, n) => n ? g.lineTo(m[i][0], m[i][1]) : g.moveTo(m[i][0], m[i][1])); g.stroke(); }
    g.beginPath(); DOIGTS[0].forEach((i, n) => n ? g.lineTo(m[i][0], m[i][1]) : g.moveTo(m[i][0], m[i][1])); g.fill();
  }
  g.restore();
}
