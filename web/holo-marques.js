// H.A.P.P.Y. — Hologramme : trouver les marqueurs de la tablette dans l'image de la webcam (aucun dessin, aucune page : testable seul).
// La recherche vient de js-aruco2 (web/vendor/aruco). Elle place les coins au pixel près : la tablette tremblerait. Chaque bord est donc
// relu dans l'image, point par point, et les coins sont pris au croisement des bords : au dixième de pixel.
import { AR, CV } from "./vendor/aruco/aruco.mjs";
import { CODES } from "./holo-motifs.js";

AR.DICTIONARIES.HAPPY = { nBits: 36, tau: 5, codeList: CODES };
const DETECTEUR = new AR.Detector({ dictionaryName: "HAPPY", maxHammingDistance: 4 });      // 3 cases fausses sur 36 au plus

function lire(g, x, y) {                       // la lumière entre quatre pixels
  const l = g.width, d = g.data, X = Math.floor(x), Y = Math.floor(y), a = x - X, b = y - Y;
  if (X < 0 || Y < 0 || X >= l - 1 || Y >= g.height - 1) return NaN;
  const i = Y * l + X;
  return (d[i] * (1 - a) + d[i + 1] * a) * (1 - b) + (d[i + l] * (1 - a) + d[i + l + 1] * a) * b;
}

/** Le bord p→q, relu dans l'image : une droite { x, y, dx, dy }, ou null s'il est trop flou ou caché. */
function bord(g, p, q) {
  const lx = q.x - p.x, ly = q.y - p.y, long = Math.hypot(lx, ly), nx = -ly / long, ny = lx / long, n = Math.max(8, Math.min(24, Math.round(long / 3)));
  const portee = Math.max(2, Math.min(4, long * 0.09)), points = [];
  for (let k = 0; k < n; k++) {
    const u = 0.1 + 0.8 * k / (n - 1), x = p.x + lx * u, y = p.y + ly * u;
    let somme = 0, moment = 0, avant = lire(g, x - nx * (portee + 0.25), y - ny * (portee + 0.25));
    for (let s = -portee; s <= portee; s += 0.5) {               // le centre de la pente, du blanc au noir
      const v = lire(g, x + nx * (s + 0.25), y + ny * (s + 0.25)), pente = v - avant; avant = v;
      if (pente < 0) { somme -= pente; moment -= pente * s; }
    }
    if (somme > 18) points.push([x + nx * moment / somme, y + ny * moment / somme]);
  }
  if (points.length < 5) return null;
  let droite = null, gardes = points;
  for (let tour = 0; tour < 2; tour++) {                         // deux passes : la seconde sans les points à l'écart
    let mx = 0, my = 0, xx = 0, xy = 0, yy = 0;
    for (const [x, y] of gardes) { mx += x / gardes.length; my += y / gardes.length; }
    for (const [x, y] of gardes) { xx += (x - mx) ** 2; xy += (x - mx) * (y - my); yy += (y - my) ** 2; }
    const a = 0.5 * Math.atan2(2 * xy, xx - yy); droite = { x: mx, y: my, dx: Math.cos(a), dy: Math.sin(a) };
    const pres = points.filter(([x, y]) => Math.abs((x - droite.x) * droite.dy - (y - droite.y) * droite.dx) < 0.6);
    if (pres.length < 5 || pres.length === gardes.length) break;
    gardes = pres;
  }
  return droite;
}
function croiser(a, b) {
  const d = a.dx * b.dy - a.dy * b.dx; if (Math.abs(d) < 0.05) return null;
  const k = ((b.x - a.x) * b.dy - (b.y - a.y) * b.dx) / d; return { x: a.x + a.dx * k, y: a.y + a.dy * k };
}
function affiner(g, coins) {
  const bords = coins.map((p, i) => bord(g, p, coins[(i + 1) % 4]));
  return coins.map((p, i) => {
    const a = bords[(i + 3) % 4], b = bords[i], c = a && b && croiser(a, b);
    return c && Math.hypot(c.x - p.x, c.y - p.y) < 4 ? c : { x: p.x + 0.5, y: p.y + 0.5 };
  });
}

// Deux façons de séparer le noir du blanc : fine (bonne lumière, main posée), puis large, pour une image sombre, granuleuse ou bougée.
const FACONS = [{ rayon: 2, seuil: 7 }, { rayon: 6, seuil: 5, lisser: true }];
const LISSE = new CV.Image();
function detecter(image, { rayon, seuil, lisser }) {
  const d = DETECTEUR, points = image.width * image.height;
  for (const i of [d.grey, d.thres, LISSE]) { if (i.data.length !== points) i.data = new Uint8ClampedArray(points); i.width = image.width; i.height = image.height; }
  CV.grayscale(image, d.grey);
  if (lisser) CV.stackBoxBlur(d.grey, LISSE, 1);
  CV.adaptiveThreshold(lisser ? LISSE : d.grey, d.thres, rayon, seuil);
  d.contours = CV.findContours(d.thres, d.binary);
  d.candidates = d.notTooNear(d.clockwiseCorners(d.findCandidates(d.contours, image.width * 0.06, 0.05, 10)), 10);
  return d.findMarkers(d.grey, d.candidates, 49);
}
let facon = 0, recents = 0;
/** L'image deux fois plus petite : une traînée de 8 pixels n'en fait plus que 4, et le grain s'efface. Pour les images bougées. */
let DEMI = null;
function demi({ width: l, height: h, data: d }) {
  const L = l >> 1, H = h >> 1; if (!DEMI || DEMI.width !== L || DEMI.height !== H) DEMI = { width: L, height: H, data: new Uint8ClampedArray(L * H * 4) };
  const s = DEMI.data;
  for (let y = 0, o = 0; y < H; y++) for (let x = 0; x < L; x++, o += 4) {
    const i = (y * l + x) * 8, j = i + l * 4;
    for (let c = 0; c < 3; c++) s[o + c] = (d[i + c] + d[i + 4 + c] + d[j + c] + d[j + 4 + c]) >> 2;
  }
  return DEMI;
}

/**
 * Les marqueurs vus dans une image RGBA. Coins dans l'ordre de la feuille (haut gauche, haut droit, bas droit, bas gauche),
 * en unités de LARGEUR d'image (x de 0 à 1, y de 0 à hauteur / largeur) : la définition de l'image ne compte pas.
 * @returns {{ n: number, coins: number[][] }[]}
 */
export function chercherMarques(image) {
  const vus = new Map();
  let trouves = detecter(image, FACONS[facon]);
  if (trouves.length < 2) {                                      // l'autre façon : tout de suite si la feuille était là à l'instant, sinon à l'image suivante
    facon = 1 - facon;
    if (recents > 0) { recents--; const autres = detecter(image, FACONS[facon]); if (autres.length >= trouves.length) trouves = autres; else facon = 1 - facon;
      if (trouves.length < 2) {
        const petits = detecter(demi(image), FACONS[1]).filter(m => !trouves.some(v => v.id === m.id)); CV.grayscale(image, DETECTEUR.grey);
        for (const m of petits) trouves.push({ id: m.id, corners: m.corners.map(c => ({ x: c.x * 2 + 0.5, y: c.y * 2 + 0.5 })) });
      }
    }
  } else recents = 8;
  for (const m of trouves) {
    if (!vus.has(m.id) || CV.perimeter(m.corners) > CV.perimeter(vus.get(m.id).corners)) vus.set(m.id, m);
  }
  return [...vus.values()].sort((a, b) => a.id - b.id)
    .map(m => ({ n: m.id, coins: affiner(DETECTEUR.grey, m.corners).map(c => [(c.x + 0.5) / image.width, (c.y + 0.5) / image.width]) }));
}

// ------------------------------------------------------------ d'une image à l'autre
// Une image floue, un reflet, un doigt : un carré, ou les deux, manquent un instant. Le panneau disparaissait, ou sautait en se calant sur
// l'autre seul. Ici, celui qui manque est remis à sa place d'après celui qu'on voit ; et si aucun n'est lisible, leur zone est retrouvée dans l'image.
const OUBLI = 3000, PAS = 4;                                      // ms sans aucun carré lu ; la zone est cherchée sur une image quatre fois plus petite
const LISIBLE = 0.65;                                             // ressemblance à partir de laquelle la zone est reconnue (1 : identique)

function vignette({ width: l, height: h, data: d }) {
  const L = Math.floor(l / PAS), H = Math.floor(h / PAS), g = new Float32Array(L * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < L; x++) { let s = 0; for (let b = 0; b < PAS; b++) for (let a = 0; a < PAS; a++) s += d[((y * PAS + b) * l + x * PAS + a) * 4 + 1]; g[y * L + x] = s / (PAS * PAS); }
  return { l: L, h: H, g };
}
/** Le déplacement (en points de vignette) de la zone `z` entre deux vignettes, cherché autour de (dx, dy). null si elle n'est pas reconnue. */
function glissement(avant, apres, z, dx, dy, portee) {
  const n = z.l * z.h, ref = new Float32Array(n); let m = 0;
  for (let y = 0; y < z.h; y++) for (let x = 0; x < z.l; x++) m += ref[y * z.l + x] = avant.g[(z.y + y) * avant.l + z.x + x];
  m /= n; let vr = 0; for (let i = 0; i < n; i++) vr += (ref[i] -= m) ** 2;
  const note = (X, Y) => {
    if (X < 0 || Y < 0 || X + z.l > apres.l || Y + z.h > apres.h) return -1;
    let s = 0, c = 0, k = 0; for (let y = 0; y < z.h; y++) for (let x = 0; x < z.l; x++) { const v = apres.g[(Y + y) * apres.l + X + x]; s += v; c += v * v; k += v * ref[y * z.l + x]; }
    return k / Math.sqrt(Math.max(vr * (c - s * s / n), 1e-6));
  };
  let mieux = -1, X = 0, Y = 0;
  for (let b = -portee; b <= portee; b++) for (let a = -portee; a <= portee; a++) { const v = note(z.x + dx + a, z.y + dy + b); if (v > mieux) { mieux = v; X = dx + a; Y = dy + b; } }
  if (mieux < LISIBLE) return null;
  const fin = (a, b, c) => { const k = a - 2 * b + c; return a > -1 && c > -1 && k < 0 ? Math.max(-0.5, Math.min(0.5, (a - c) / (2 * k))) : 0; };      // entre deux points
  return { dx: X, dy: Y, x: X + fin(note(z.x + X - 1, z.y + Y), mieux, note(z.x + X + 1, z.y + Y)), y: Y + fin(note(z.x + X, z.y + Y - 1), mieux, note(z.x + X, z.y + Y + 1)) };
}
/** Le déplacement (glisser, tourner, grandir) qui mène quatre coins sur quatre autres. */
function similitude(de, vers) {
  const c = l => [0, 1].map(k => l.reduce((s, p) => s + p[k], 0) / l.length), a = c(de), b = c(vers); let x = 0, y = 0, n = 0;
  de.forEach((p, i) => { const [u, v] = [p[0] - a[0], p[1] - a[1]], [s, t] = [vers[i][0] - b[0], vers[i][1] - b[1]]; x += u * s + v * t; y += u * t - v * s; n += u * u + v * v; });
  x /= n; y /= n; return ([u, v]) => [b[0] + x * (u - a[0]) - y * (v - a[1]), b[1] + y * (u - a[0]) + x * (v - a[1])];
}

/** Les marqueurs d'une suite d'images. `lire(image, t)` rend ce que rend chercherMarques, plus ceux qu'il a retrouvés (`devine: true`). */
export class Pisteur {
  constructor() { this.oublier(); }
  oublier() { this.connus = new Map(); this.repere = null; this.vu = 0; this.dx = this.dy = 0; }
  lire(image, t = performance.now()) {
    const vus = chercherMarques(image);
    if (t - this.vu > OUBLI) this.oublier();
    if (vus.length) {
      this.vu = t; for (const [n, k] of this.connus) if (t - k.t > 2500) this.connus.delete(n);       // caché trop longtemps : sa place n'est plus sûre
      const sur = vus.find(m => this.connus.has(m.n)), place = sur && similitude(this.connus.get(sur.n).coins, sur.coins), t0 = new Map([...this.connus].map(([n, k]) => [n, k.t])), tous = [...vus];
      if (place) for (const [n, k] of this.connus) if (!vus.some(m => m.n === n)) tous.push({ n, coins: k.coins.map(place), devine: true });
      this.connus = new Map(tous.map(m => [m.n, { coins: m.coins, t: m.devine ? t0.get(m.n) : t }]));
      this.repere = { v: vignette(image), marques: tous }; this.dx = this.dy = 0;
      return tous.sort((a, b) => a.n - b.n);
    }
    if (!this.repere) return vus;
    const v = vignette(image), { v: avant, marques } = this.repere; if (v.l !== avant.l || v.h !== avant.h) { this.oublier(); return vus; }
    const k = image.width / PAS, xs = marques.flatMap(m => m.coins.map(c => c[0] * k)), ys = marques.flatMap(m => m.coins.map(c => c[1] * k));
    const x = Math.max(0, Math.floor(Math.min(...xs)) - 3), y = Math.max(0, Math.floor(Math.min(...ys)) - 3), z = { x, y, l: Math.min(v.l, Math.ceil(Math.max(...xs)) + 3) - x, h: Math.min(v.h, Math.ceil(Math.max(...ys)) + 3) - y };
    if (z.l * z.h > 6000) return vus;                              // tenu tout près : la recherche serait trop longue
    const g = z.l > 5 && z.h > 5 && glissement(avant, v, z, this.dx, this.dy, 9); if (!g) return vus;
    this.dx = g.dx; this.dy = g.dy; const deplaces = marques.map(m => ({ n: m.n, coins: m.coins.map(c => [c[0] + g.x / k, c[1] + g.y / k]), devine: true }));
    this.connus = new Map(deplaces.map(m => [m.n, { coins: m.coins, t: this.connus.get(m.n)?.t ?? t }]));
    return deplaces;
  }
}
