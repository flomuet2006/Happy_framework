// H.A.P.P.Y. — Hologramme : comprendre les mains. Aucun dessin ici : des positions entrent, UN geste sort (testable sans la page).
//   pincer (pouce contre index) : une main tourne, deux mains agrandissent
//   poing fermé                 : une main déplace, deux mains séparent les pièces
//   main ouverte                : ne fait rien, et lâche tout
// Trois règles évitent qu'un geste en déclenche un autre :
//   1. un geste ne commence qu'après un vrai mouvement (zone morte) ; d'ici là, on peut encore changer d'avis ;
//   2. une fois commencé, il reste le même jusqu'à ce que les mains lâchent ;
//   3. une image ratée par la webcam ne fait ni lâcher, ni sauter.

const PRISE = 70, PRISE_POING = 90, LACHER = 110, OUBLI = 260;      // millisecondes
const PAUME = [0, 5, 9, 13, 17];

/** Filtre « One Euro » (celui des casques de réalité virtuelle) : très stable quand la main bouge peu, sans retard quand elle bouge vite. */
export class UnEuro {
  constructor(coupure = 1.4, beta = 0.012, coupureD = 1.0) { Object.assign(this, { coupure, beta, coupureD, x: null, dx: 0, t: 0 }); }
  static alpha(fc, dt) { const tau = 1 / (2 * Math.PI * fc); return 1 / (1 + tau / dt); }
  filtrer(x, t) {
    if (this.x == null) { this.x = x; this.t = t; return x; }
    const dt = Math.max(t - this.t, 1 / 240); this.t = t;
    const dx = (x - this.x) / dt; this.dx += UnEuro.alpha(this.coupureD, dt) * (dx - this.dx);
    this.x += UnEuro.alpha(this.coupure + this.beta * Math.abs(this.dx), dt) * (x - this.x);
    return this.x;
  }
}

/** Ce que font les doigts, mesuré par rapport à la taille de la main : ni la distance à la caméra ni le format de l'image ne comptent.
 *  `monde` (positions en mètres) voit aussi la profondeur : une main tournée n'a plus l'air de pincer. */
export function mesurerMain(points, monde, aspect = 16 / 9) {
  const plat = points.map(q => [q[0] * aspect, q[1], 0]), p = monde || plat;
  const ecart = (p, a, b) => Math.hypot(p[a][0] - p[b][0], p[a][1] - p[b][1], (p[a][2] || 0) - (p[b][2] || 0)), d = (a, b) => ecart(p, a, b);
  const taillePlate = Math.max(ecart(plat, 0, 9), ecart(plat, 5, 17) * 1.15, 1e-4);
  const taille = Math.max(d(0, 9), d(5, 17) * 1.15, 1e-4);
  const plis = [[8, 5], [12, 9], [16, 13], [20, 17]].map(([bout, base]) => d(bout, 0) / Math.max(d(base, 0), 1e-4));     // ~1,9 doigt tendu, ~1 doigt replié
  const pince3 = d(4, 8) / taille, pince2 = ecart(plat, 4, 8) / taillePlate;              // la profondeur est la mesure la moins sûre : l'image la corrige un peu
  return { pince: Math.min(pince3, Math.max(pince2, pince3 * 0.75)), plis, replies: plis.filter(x => x < 1.28).length, tendus: plis.filter(x => x > 1.5).length };
}

/** La forme vue sur CETTE image : « poing », « pince » ou « libre ». Il faut la quitter plus franchement que la prendre (hystérésis). */
export function formeVue({ pince, plis, replies }, tenue) {
  // l'index tranche : replié dans la paume, c'est un poing ; allongé vers le pouce, une pince, même si les autres doigts sont fermés
  if (tenue === "poing" ? plis[0] < 1.35 && replies >= 2 : plis[0] < 1.08 && replies >= 3) return "poing";
  if (pince < (tenue === "pince" ? 0.55 : 0.34)) return "pince";
  return "libre";
}

/** Suit chaque main d'une image à l'autre par sa POSITION : MediaPipe confond parfois gauche et droite, et les gestes changeaient de main. */
export class SuiviMains {
  constructor() { this.mains = []; this.suivant = 1; }
  oublier() { this.mains = []; }
  lire(vues, t, l, h, recaler = p => p) {
    const aspect = l / h, restantes = [...this.mains], sortie = [];
    const lues = vues.map(v => {
      const q = recaler(v.points), c = [0, 0];
      for (const i of PAUME) { c[0] += (1 - q[i][0]) * l / 5; c[1] += q[i][1] * h / 5; }          // image miroir
      return { v, q, c };
    });
    const paires = lues.flatMap(a => restantes.map(m => ({ a, m, d: Math.hypot(a.c[0] - m.bx, a.c[1] - m.by) }))).sort((x, y) => x.d - y.d), prises = new Set();
    for (const { a, m, d } of paires) if (!a.m && !prises.has(m) && d < l * 0.3) { a.m = m; prises.add(m); }
    for (const { v, q, c, m: connue } of lues) {
      const m = connue || { cle: this.suivant++, forme: "libre", depuis: t, vue: "libre", vueDepuis: t, trace: [],
        fx: new UnEuro(), fy: new UnEuro(), gx: new UnEuro(1.1, 0.014), gy: new UnEuro(1.1, 0.014) };
      const k = mesurerMain(v.points, v.monde, v.aspect || aspect), vue = formeVue(k, m.forme), sec = t / 1000;
      if (vue !== m.vue) { m.vue = vue; m.vueDepuis = t; }
      const attente = vue === "libre" ? LACHER : vue === "poing" ? PRISE_POING : PRISE;
      if (vue !== m.forme && t - m.vueDepuis >= attente) { m.forme = vue; m.depuis = t; m.depart = null; }
      // main revenue, ou point parti d'un coup à l'autre bout de l'image : on repart de là, sans que le modèle saute
      m.saut = !!connue && (t - m.t > OUBLI || Math.hypot(c[0] - m.bx, c[1] - m.by) > l * 0.16); if (m.saut) { m.gx.x = m.gy.x = m.fx.x = m.fy.x = null; m.gx.dx = m.gy.dx = m.fx.dx = m.fy.dx = 0; }
      Object.assign(m, { bx: c[0], by: c[1], t, cote: v.cote || "", p: q, monde: v.monde || null, sure: vue === m.forme });
      m.px = m.gx.filtrer(c[0], sec); m.py = m.gy.filtrer(c[1], sec);                               // la paume : elle ne bouge pas quand les doigts s'ouvrent
      m.x = m.fx.filtrer((1 - (q[4][0] + q[8][0]) / 2) * l, sec); m.y = m.fy.filtrer((q[4][1] + q[8][1]) / 2 * h, sec);      // le bout des doigts : pour viser
      m.pince = m.forme === "pince"; m.poing = m.forme === "poing"; m.ouverte = m.forme === "libre" && k.tendus === 4;
      if (!m.depart) m.depart = { x: m.x, y: m.y };
      m.trace = [...m.trace.filter(z => t - z.t < 350), { x: m.x, y: m.y, t }];
      sortie.push(m);
    }
    // une main perdue un court instant reste tenue, immobile ; au-delà, elle est oubliée
    for (const m of restantes) if (!sortie.includes(m) && t - m.t < OUBLI) { m.sure = false; if (m.forme !== "libre") sortie.push(m); else sortie.garde = [...(sortie.garde || []), m]; }
    this.mains = [...sortie, ...(sortie.garde || [])];
    return [...sortie];
  }
}

const NOMS = { pince: ["tourner", "agrandir"], poing: ["deplacer", "separer"] };
/** Le geste en cours, un seul à la fois. `lire` rend { nom, engage, debut, dx, dy, ecart, mains } ou null.
 *  dx, dy : pixels depuis la dernière image ; ecart : distance entre les mains, comparée à celle du départ du geste. */
export class Geste {
  constructor() { this.g = null; this.attendre = false; }
  annuler() { this.g = null; this.attendre = false; }
  _ancrer(g) { g.pos = g.mains.map(m => [m.px, m.py]); g.d0 = this._distance(g); }
  _distance(g) { return g.mains.length === 2 ? Math.max(Math.hypot(g.mains[0].px - g.mains[1].px, g.mains[0].py - g.mains[1].py), 40) : 0; }
  lire(mains, t, l, h) {
    const tenues = mains.filter(m => m.forme !== "libre");
    if (!tenues.length) { this.g = null; this.attendre = false; return null; }
    if (this.attendre) return null;                                                                  // une main a lâché : on attend l'autre
    let g = this.g;
    const forme = g && g.engage ? g.forme : tenues.slice().sort((a, b) => a.depuis - b.depuis)[tenues.length - 1].forme;
    const memes = g && g.engage ? tenues.filter(m => g.mains.includes(m) || m.forme === forme) : tenues.filter(m => m.forme === forme);
    if (g && g.engage && g.mains.some(m => !tenues.includes(m))) { this.g = null; this.attendre = true; return null; }
    if (g && !g.engage && g.mains.length === 2 && tenues.length < 2) { this.g = null; this.attendre = true; return null; }
    const deux = memes.length === 2, nom = NOMS[forme][deux ? 1 : 0];
    if (!g || g.nom !== nom || g.mains.some(m => !memes.includes(m))) {
      g = this.g = { nom, forme, mains: memes.slice(0, 2), engage: false, debut: t, dx: 0, dy: 0, ecart: 1, glisse: 0 }; this._ancrer(g); return g;
    }
    g.dx = g.dy = 0;
    if (!g.mains.every(m => m.sure)) { g.perdu = true; return g; }                                    // les doigts s'ouvrent, ou l'image a raté : on ne bouge plus
    if (g.perdu || g.mains.some(m => m.saut)) { g.perdu = false; const e = g.ecart; g.pos = g.mains.map(m => [m.px, m.py]); if (deux) g.d0 = this._distance(g) / e; return g; }
    const mx = g.mains.reduce((a, m, i) => a + m.px - g.pos[i][0], 0) / g.mains.length, my = g.mains.reduce((a, m, i) => a + m.py - g.pos[i][1], 0) / g.mains.length;
    if (!g.engage) {
      const d = this._distance(g);
      if (deux ? Math.abs(d - g.d0) > Math.max(l * 0.02, g.d0 * 0.05) : Math.hypot(mx, my) > h * 0.018) { g.engage = true; this._ancrer(g); }
      return g;
    }
    g.dx = mx; g.dy = my; g.pos = g.mains.map(m => [m.px, m.py]);
    if (deux) g.ecart = this._distance(g) / g.d0;
    return g;
  }
}

/** Un mouvement presque droit reste droit : la petite dérive de la main ne penche pas le modèle. */
export function redresser(dx, dy) {
  const a = Math.abs(dx), b = Math.abs(dy), petit = Math.min(a, b) / Math.max(a, b, 1e-6), k = Math.max(0, Math.min(1, (petit - 0.3) / 0.4));
  return a >= b ? [dx, dy * k] : [dx * k, dy];
}
