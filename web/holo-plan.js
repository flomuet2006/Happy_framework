// H.A.P.P.Y. — Hologramme : la feuille tenue devant la webcam, et où poser l'écran dessus (calcul seul : testable sans la page).
// La feuille est un plan : les coins de ses marqueurs suffisent à savoir où tombe chacun de ses points, sans régler la caméra ni connaître
// la taille imprimée. La même image marche donc sur du papier A4, ou affichée sur un téléphone.
import { UnEuro } from "./holo-gestes.js";
import { SUPPORTS } from "./holo-motifs.js";

export const ECRAN = { l: 1000, h: 620 };                 // l'écran de la tablette, en pixels de page

/** La feuille vers l'image : 8 nombres, par moindres carrés sur 4 à 8 coins. null si les points ne disent rien. */
export function plan(paires) {
  const M = Array.from({ length: 8 }, () => new Float64Array(9));
  for (const [[x, y], [u, v]] of paires) for (const r of [[x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]])
    for (let i = 0; i < 8; i++) for (let j = 0; j < 9; j++) M[i][j] += r[i] * r[j];
  for (let i = 0; i < 8; i++) {
    let p = i; for (let k = i + 1; k < 8; k++) if (Math.abs(M[k][i]) > Math.abs(M[p][i])) p = k;
    if (Math.abs(M[p][i]) < 1e-13) return null;
    [M[i], M[p]] = [M[p], M[i]];
    for (let k = 0; k < 8; k++) if (k !== i) { const f = M[k][i] / M[i][i]; for (let j = i; j < 9; j++) M[k][j] -= f * M[i][j]; }
  }
  return M.map((r, i) => r[8] / r[i]);
}
export function projeter(h, x, y) { const w = h[6] * x + h[7] * y + 1; return [(h[0] * x + h[1] * y + h[2]) / w, (h[3] * x + h[4] * y + h[5]) / w]; }

const U = 1 / 100;                                        // la feuille en décimètres : des nombres proches de 1, un calcul plus sûr
const coinsDe = (x, y, l, h) => [[x, y], [x + l, y], [x + l, y + h], [x, y + h]].map(p => [p[0] * U, p[1] * U]);
/** Ce qui est tenu : la feuille ou le téléphone, celui dont on voit le plus de marqueurs. */
export const supportVu = marques => Object.values(SUPPORTS).map(s => [s, marques.filter(m => s.marques[m.n])]).sort((a, b) => b[1].length - a[1].length)[0];
/** Les coins de l'objet tenu lui-même (la feuille, ou la planche du téléphone), dans la même image : { support, feuille, ecran }, ou null. */
export function supportEntier(marques) {
  const ecran = ecranVu(marques); if (!ecran) return null;
  const [support] = supportVu(marques), e = support.ecran, h = plan(coinsDe(e.x, e.y, e.l, e.h).map((p, i) => [p, ecran[i]]));
  return h && { support, ecran, feuille: coinsDe(0, 0, support.l, support.h).map(p => projeter(h, ...p)) };
}
/** Les quatre coins de l'écran de la tablette dans l'image (haut gauche, haut droit, bas droit, bas gauche du support), ou null. */
export function ecranVu(marques) {
  const [support, siennes] = supportVu(marques);
  const paires = siennes.flatMap(m => { const [x, y] = support.marques[m.n]; return coinsDe(x, y, support.marque, support.marque).map((p, i) => [p, m.coins[i]]); });
  const h = paires.length >= 4 && plan(paires); if (!h) return null;
  const e = support.ecran, q = coinsDe(e.x, e.y, e.l, e.h);
  if (q.some(([x, y]) => h[6] * x + h[7] * y + 1 < 0.2)) return null;                       // un coin passerait derrière la caméra
  const c = q.map(p => projeter(h, ...p));
  return plausible(c) ? c : null;
}
/** Un vrai quadrilatère, vu de face : les coins tournent dans le bon sens et il n'est ni minuscule ni démesuré. */
function plausible(c) {
  let aire = 0;
  for (let i = 0; i < 4; i++) {
    const a = c[i], b = c[(i + 1) % 4], d = c[(i + 2) % 4];
    if ((b[0] - a[0]) * (d[1] - b[1]) - (b[1] - a[1]) * (d[0] - b[0]) <= 0) return false;
    aire += (a[0] * b[1] - b[0] * a[1]) / 2;
  }
  return aire > 0.004 && aire < 3;
}
/** La transformation CSS qui pose un bloc de l × h pixels sur quatre points de l'écran. */
export function matriceCSS(coins, l = ECRAN.l, h = ECRAN.h) {
  const [a, b, c, d] = coins, m = plan([[[0, 0], a], [[1, 0], b], [[1, 1], c], [[0, 1], d]]); if (!m) return "";
  return `matrix3d(${[m[0] / l, m[3] / l, 0, m[6] / l, m[1] / h, m[4] / h, 0, m[7] / h, 0, 0, 1, 0, m[2], m[5], 0, 1].map(x => +x.toPrecision(9)).join(",")})`;
}

const TENUE = 900;                                        // un marqueur caché ou flou un instant : la tablette reste où elle était
/** Suit l'écran d'une image à l'autre : immobile quand la feuille l'est, sans retard quand elle bouge. */
export class SuiviEcran {
  constructor() { this.oublier(); }
  oublier() { this.coins = null; this.t = this.vu = 0; this.vitesse = 0; this.marques = 0; }
  /** `marques` : ce que chercherMarques a rendu. Renvoie les coins à montrer, ou null quand la feuille n'est plus là. */
  lire(marques, t) {
    const vus = marques && marques.length ? ecranVu(marques) : null;
    if (!vus) { if (this.coins && t - this.vu > TENUE) this.oublier(); return this.coins; }
    if (!this.coins || t - this.vu > TENUE) { this.coins = vus; this.t = this.vu = t; this.vitesse = 0; this.marques = marques.length; return this.coins; }
    const dt = Math.max((t - this.t) / 1000, 1 / 240); this.t = this.vu = t; this.marques = marques.length;
    // la même force pour les huit nombres : l'écran ne se déforme jamais en se calmant
    const v = Math.max(...vus.map((c, i) => Math.hypot(c[0] - this.coins[i][0], c[1] - this.coins[i][1]))) / dt;
    this.vitesse += UnEuro.alpha(6, dt) * (v - this.vitesse);
    // l'écran du téléphone dépasse de loin ses marqueurs : leur tremblement y est agrandi, il est calmé davantage
    const [support, siennes] = supportVu(marques), c = support.calme;
    const a = UnEuro.alpha(siennes.length > 1 ? 1.6 * c + 90 * Math.max(0, this.vitesse - 0.02 / c) : 0.8 * c + 40 * Math.max(0, this.vitesse - 0.06 / c), dt);
    this.coins = this.coins.map((c, i) => [c[0] + (vus[i][0] - c[0]) * a, c[1] + (vus[i][1] - c[1]) * a]);
    return this.coins;
  }
}

/** Comment la feuille est tournée : axes x, y, z de l'écran affiché (repère de la caméra : x à droite, y en haut, z vers toi).
 *  `coins` en unités de largeur, dans l'ordre affiché ; `format` = hauteur / largeur de l'image ; une webcam courante voit environ 58° de large. */
export function orientation(coins, format, focale = 0.9) {
  const h = plan([[[0, 0], coins[0]], [[1, 0], coins[1]], [[1, 1], coins[2]], [[0, 1], coins[3]]]); if (!h) return null;
  const cx = 0.5, cy = format / 2, axe = (a, b, c) => [(a - cx * c) / focale, (b - cy * c) / focale, c];
  let x = axe(h[0], h[3], h[6]), y = axe(h[1], h[4], h[7]);
  const norme = v => Math.hypot(...v), unite = v => { const n = norme(v) || 1; return v.map(k => k / n); }, pt = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  x = unite(x); const k = pt(x, y); y = unite(y.map((v, i) => v - k * x[i]));
  const vers = v => [v[0], -v[1], -v[2]], X = vers(x), Y = vers(y).map(v => -v);
  return { x: X, y: Y, z: [X[1] * Y[2] - X[2] * Y[1], X[2] * Y[0] - X[0] * Y[2], X[0] * Y[1] - X[1] * Y[0]] };
}
