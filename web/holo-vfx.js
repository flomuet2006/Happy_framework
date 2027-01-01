// H.A.P.P.Y. — Hologramme : les trucages de la tablette, faits en direct sur chaque image de la webcam (commun au PC et au téléphone).
// 1) la feuille est effacée : ce qui l'entoure est prolongé à sa place, flou comme derrière un verre dépoli. Les carrés ne se voient plus ;
// 2) la main passe DEVANT le panneau : sur du papier blanc et noir, ce qui a une couleur est une main, elle est découpée dans la même image.
// Le calcul se fait sur une petite copie de l'image ; rien n'est gardé d'une image à l'autre, donc rien ne traîne.
import { SUPPORTS } from "./holo-motifs.js";

const TAILLE = 384;                                       // le plus grand côté de la petite copie, en pixels : assez fin pour découper une main
const doux = (a, b, x) => { const k = Math.max(0, Math.min(1, (x - a) / (b - a))); return k * k * (3 - 2 * k); };

/** La distance signée au bord d'un quadrilatère (positive dedans), pour des coins qui tournent dans le sens de l'écran. */
export function dansQuad(q) {
  const c = q.map((a, i) => { const b = q[(i + 1) % 4], n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, x = -(b[1] - a[1]) / n, y = (b[0] - a[0]) / n; return [x, y, -(x * a[0] + y * a[1])]; });
  return (x, y) => Math.min(c[0][0] * x + c[0][1] * y + c[0][2], c[1][0] * x + c[1][1] * y + c[1][2], c[2][0] * x + c[2][1] * y + c[2][2], c[3][0] * x + c[3][1] * y + c[3][2]);
}
const cadreDe = (quads, l, h, marge) => { const xs = quads.flat().map(p => p[0]), ys = quads.flat().map(p => p[1]);
  return { x0: Math.max(0, Math.floor(Math.min(...xs)) - marge), y0: Math.max(0, Math.floor(Math.min(...ys)) - marge), x1: Math.min(l, Math.ceil(Math.max(...xs)) + marge + 1), y1: Math.min(h, Math.ceil(Math.max(...ys)) + marge + 1) }; };

/** Un flou carré de rayon r, sur place, trois couleurs, l × h points. */
function flouter(c, l, h, r) {
  const ligne = new Float32Array(Math.max(l, h) * 3);
  const passe = (n, m, pas, saut) => {                    // n lignes de m points, `pas` entre deux points, `saut` entre deux lignes
    for (let j = 0; j < n; j++) { const o = j * saut;
      for (let k = 0; k < 3; k++) {
        let s = 0; for (let i = -r; i <= r; i++) s += c[o + Math.max(0, Math.min(m - 1, i)) * pas + k];
        for (let i = 0; i < m; i++) { ligne[i * 3 + k] = s / (2 * r + 1); s += c[o + Math.min(m - 1, i + r + 1) * pas + k] - c[o + Math.max(0, i - r) * pas + k]; }
      }
      for (let i = 0; i < m; i++) { c[o + i * pas] = ligne[i * 3]; c[o + i * pas + 1] = ligne[i * 3 + 1]; c[o + i * pas + 2] = ligne[i * 3 + 2]; }
    }
  };
  passe(h, l, 3, l * 3); passe(l, h, l * 3, 3);
}

/** L'image sans la feuille, dans le cadre `z` : { rgb, alpha }. `d` : les pixels de la petite copie, de l points de large. */
export function effacer(d, l, z, feuille, ecran) {
  const L = z.x1 - z.x0, H = z.y1 - z.y0, rgb = new Float32Array(L * H * 3), alpha = new Uint8ClampedArray(L * H), dedans = new Uint8Array(L * H), f = dansQuad(feuille), e = dansQuad(ecran);
  const g = new Int32Array(H).fill(-1), dr = new Int32Array(H).fill(-1), ha = new Int32Array(L).fill(-1), ba = new Int32Array(L).fill(-1);
  for (let y = 0; y < H; y++) for (let x = 0; x < L; x++) {
    const i = y * L + x, p = ((y + z.y0) * l + x + z.x0) * 4, a = f(x + z.x0, y + z.y0), b = e(x + z.x0, y + z.y0);
    rgb[i * 3] = d[p]; rgb[i * 3 + 1] = d[p + 1]; rgb[i * 3 + 2] = d[p + 2]; alpha[i] = 255 * Math.max(doux(-2.5, 0, a), doux(-1, 1, b));
    if (a > -1) { dedans[i] = 1; if (g[y] < 0) g[y] = x; dr[y] = x; if (ha[x] < 0) ha[x] = y; ba[x] = y; }
  }
  // chaque point caché par la feuille reçoit les couleurs des quatre bords, la plus proche compte le plus
  const bord = (x, y, dx, dy) => { let n = 0, r = 0, v = 0, b = 0; for (let k = 1; k <= 5; k++) { const X = x + dx * k, Y = y + dy * k; if (X < 0 || Y < 0 || X >= L || Y >= H || dedans[Y * L + X]) continue; const p = ((Y + z.y0) * l + X + z.x0) * 4; r += d[p]; v += d[p + 1]; b += d[p + 2]; n++; } return n ? [r / n, v / n, b / n] : null; };
  const lig = [...g].map((x, y) => x < 0 ? null : [bord(x, y, -1, 0), bord(dr[y], y, 1, 0)]), col = [...ha].map((y, x) => y < 0 ? null : [bord(x, y, 0, -1), bord(x, ba[x], 0, 1)]);
  for (let y = 0; y < H; y++) if (lig[y]) for (let x = g[y]; x <= dr[y]; x++) {
    const i = y * L + x; if (!dedans[i]) continue;
    let s = 0, r = 0, v = 0, b = 0;
    const c = [lig[y][0], lig[y][1], col[x][0], col[x][1]], q = [x - g[y], dr[y] - x, y - ha[x], ba[x] - y];
    for (let k = 0; k < 4; k++) if (c[k]) { const p = 1 / (q[k] + 2); s += p; r += p * c[k][0]; v += p * c[k][1]; b += p * c[k][2]; }
    if (s) { rgb[i * 3] = r / s; rgb[i * 3 + 1] = v / s; rgb[i * 3 + 2] = b / s; } else rgb[i * 3] = rgb[i * 3 + 1] = rgb[i * 3 + 2] = 110;      // elle remplit toute l'image
  }
  const r = Math.max(2, Math.round(l / 60)); flouter(rgb, L, H, r); flouter(rgb, L, H, r);
  return { rgb, alpha };
}

/** La main posée devant la feuille : l'opacité de chaque point du cadre `z`, ou null s'il n'y a rien devant. `feuille` : ses vrais bords. */
export function detacher(d, l, z, feuille) {
  const L = z.x1 - z.x0, H = z.y1 - z.y0, f = dansQuad(feuille), a = new Float32Array(L * H), sur = new Uint8Array(L * H), clairs = [];
  for (let y = 0; y < H; y++) for (let x = 0; x < L; x++) if (f(x + z.x0, y + z.y0) > 2) { sur[y * L + x] = 1; if (x % 3 === 0 && y % 3 === 0) { const p = ((y + z.y0) * l + x + z.x0) * 4, s = d[p] + d[p + 1] + d[p + 2]; if (s > 210) clairs.push([(d[p] - d[p + 1]) / s, (d[p + 2] - d[p + 1]) / s]); } }
  if (clairs.length < 40) return null;                    // trop sombre, ou trop loin : on ne devine pas
  const milieu = k => { const v = clairs.map(c => c[k]).sort((p, q) => p - q); return v[v.length >> 1]; }, kr = milieu(0), kb = milieu(1);      // la couleur de la lumière sur le papier
  let n = 0, total = 0;
  for (let i = 0; i < sur.length; i++) if (sur[i]) { const p = ((Math.floor(i / L) + z.y0) * l + i % L + z.x0) * 4, s = d[p] + d[p + 1] + d[p + 2]; total++; if ((a[i] = doux(15, 30, Math.abs(d[p] - d[p + 1] - kr * s) + Math.abs(d[p + 2] - d[p + 1] - kb * s))) > .5) n++; }
  if (n < 30 || n > total * .6) return null;              // rien, ou une lumière colorée qui trompe tout : le panneau reste entier
  const net = new Float32Array(L * H), file = [];         // un point isolé n'est pas une main
  for (let y = 2; y < H - 2; y++) for (let x = 2; x < L - 2; x++) { const i = y * L + x; if (!sur[i]) continue; let s = 0; for (let v = -2; v <= 2; v++) for (let u = -2; u <= 2; u++) s += sur[i + v * L + u] ? a[i + v * L + u] : a[i]; s /= 25; net[i] = Math.max(a[i], doux(.5, .8, s)) * doux(.3, .5, s); if (net[i] > .6) file.push(i); }
  // le bord du papier n'a pas pu être jugé : la main y est prolongée de proche en proche, tant que sa couleur continue
  let front = file.filter(i => !sur[i - 1] || !sur[i + 1] || !sur[i - L] || !sur[i + L]);
  for (let pas = 0; pas < 7 && front.length; pas++) { const suite = [];
    for (const i of front) for (const j of [i - 1, i + 1, i - L, i + L]) {
      const x = j % L, y = Math.floor(j / L); if (x < 1 || y < 1 || x >= L - 1 || y >= H - 1 || sur[j] || net[j]) continue;
      const p = ((Math.floor(i / L) + z.y0) * l + i % L + z.x0) * 4, q = ((y + z.y0) * l + x + z.x0) * 4;
      if (Math.abs(d[p] - d[q]) + Math.abs(d[p + 1] - d[q + 1]) + Math.abs(d[p + 2] - d[q + 2]) < 42) { net[j] = 1; suite.push(j); }
    } front = suite; }
  const lisse = new Float32Array(L * H);                  // le contour, adouci : agrandi à la taille de l'écran, il ferait des marches
  for (let y = 1; y < H - 1; y++) for (let x = 1; x < L - 1; x++) { const i = y * L + x; let s = 0; for (const v of [-L, 0, L]) s += net[i + v - 1] + 2 * net[i + v] + net[i + v + 1] + (v ? 0 : net[i - 1] + 2 * net[i] + net[i + 1]); lisse[i] = doux(.3, .9, s / 16); }
  return lisse;
}

const OS = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17], [0, 9], [0, 13]];
/** Devant un téléphone, le fond est quelconque : la main est prise là où elle a été vue (`points`, en pixels de la copie), et là où sa couleur est la bonne. */
export function detourer(d, l, h, z, points, toutes = false) {
  const loin = (a, b) => Math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1]), paume = Math.max(loin(0, 9), loin(5, 17)); if (paume < 8 || !toutes && loin(0, 8) < 1.25 * loin(0, 12)) return null;      // seulement une main qui montre du doigt : celle qui tient le téléphone reste derrière
  const lu = [0, 5, 6, 9, 13, 17].map(k => { const x = Math.round(points[k][0]), y = Math.round(points[k][1]); return x < 0 || y < 0 || x >= l || y >= h ? null : [...d.slice((y * l + x) * 4, (y * l + x) * 4 + 3)]; }).filter(Boolean); if (lu.length < 3) return null;
  const c = [0, 1, 2].map(k => lu.map(p => p[k]).sort((a, b) => a - b)[lu.length >> 1]), s = c[0] + c[1] + c[2] || 1, L = z.x1 - z.x0, H = z.y1 - z.y0, net = new Float32Array(L * H);
  for (const [i, j] of OS) {
    const R = paume * (j % 4 === 1 || !i ? .2 : .14);          // un doigt est plus fin que la paume
    const [ax, ay] = points[i], [bx, by] = points[j], n = (bx - ax) ** 2 + (by - ay) ** 2 || 1;
    for (let y = Math.max(z.y0, Math.floor(Math.min(ay, by) - R)); y < Math.min(z.y1, Math.max(ay, by) + R); y++) for (let x = Math.max(z.x0, Math.floor(Math.min(ax, bx) - R)); x < Math.min(z.x1, Math.max(ax, bx) + R); x++) {
      const t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / n)), o = 1 - doux(R * .75, R, Math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay))); if (!o) continue;
      const p = (y * l + x) * 4, S = d[p] + d[p + 1] + d[p + 2] || 1, e = Math.abs(d[p] / S - c[0] / s) + Math.abs(d[p + 1] / S - c[1] / s) + Math.abs(d[p + 2] / S - c[2] / s), k = (y - z.y0) * L + x - z.x0;
      net[k] = Math.max(net[k], o * (1 - doux(.09, .16, e)) * doux(.3, .5, S / s));
    }
  }
  return net;
}

const toileDe = () => Object.assign(document.createElement("canvas"), { width: 1, height: 1 });
/** Le montage d'une image : `fond` se dessine par-dessus l'image, `main` sert de pochoir. Les deux couvrent toute l'image, en petit. */
export function creerMontage(taille = TAILLE) {
  let lue = null; const toutes = toileDe(), copie = toileDe(), g = copie.getContext("2d", { willReadFrequently: true }), fond = toileDe(), main = toileDe(), M = { fond, main: null, cadre: null, repos: 0, ms: 0 };
  const poser = (toile, l, h, z, remplir) => { if (toile.width !== l || toile.height !== h) { toile.width = l; toile.height = h; } const c = toile.getContext("2d"), L = z.x1 - z.x0, im = c.createImageData(L, z.y1 - z.y0); remplir(im.data); c.clearRect(0, 0, l, h); c.putImageData(im, z.x0, z.y0); };
  /** `vue` : { feuille, ecran, support }, les coins en unités de largeur ; `mains` : leurs points, ou rien. */
  const lire = (image, largeur, hauteur) => { const k = taille / Math.max(largeur, hauteur), l = Math.round(largeur * k), h = Math.round(hauteur * k); if (copie.width !== l || copie.height !== h) { copie.width = l; copie.height = h; } g.drawImage(image, 0, 0, l, h); return lue = { l, h, d: g.getImageData(0, 0, l, h).data }; };
  /** Les mains entières, là où elles ont été vues : le pochoir de ce qui passe devant un panneau en vol. `mains` : leurs points, de 0 à 1. */
  M.mains = (image, largeur, hauteur, mains, relire) => {
    if (!mains.length) return null; const { l, h, d } = relire || !lue ? lire(image, largeur, hauteur) : lue, px = mains.map(q => q.map(p => [p[0] * l, p[1] * h])), z = cadreDe(px, l, h, 14); if (z.x1 - z.x0 < 8 || z.y1 - z.y0 < 8) return null;
    const vus = px.map(q => detourer(d, l, h, z, q, true)).filter(Boolean); if (!vus.length) return null;
    const L = z.x1 - z.x0, H = z.y1 - z.y0, net = vus.length > 1 ? vus[0].map((a, i) => Math.max(a, ...vus.map(n => n[i]))) : vus[0];        // le contour est adouci : agrandi à la taille de l'écran, il ferait des marches
    poser(toutes, l, h, z, o => { for (let y = 1; y < H - 1; y++) for (let x = 1; x < L - 1; x++) { const i = y * L + x; let s = 4 * net[i] + 2 * (net[i - 1] + net[i + 1] + net[i - L] + net[i + L]) + net[i - L - 1] + net[i - L + 1] + net[i + L - 1] + net[i + L + 1]; o[i * 4 + 3] = 255 * doux(.25, .8, s / 16); } }); return toutes;
  };
  M.image = (image, largeur, hauteur, vue, mains = []) => {
    const t = performance.now(), { l, h, d } = lire(image, largeur, hauteur), px = q => q.map(p => [p[0] * l, p[1] * l]), vraie = px(vue.feuille), m = [0, 1].map(i => vraie.reduce((s, p) => s + p[i], 0) / 4), tel = vue.support === SUPPORTS.telephone, plus = tel ? 1.16 : 1.03;
    const feuille = vraie.map(p => [m[0] + (p[0] - m[0]) * plus, m[1] + (p[1] - m[1]) * plus]), ecran = px(vue.ecran), z = cadreDe([feuille, ecran], l, h, 8), L = z.x1 - z.x0; M.main = null; M.cadre = { x: z.x0 / l, y: z.y0 / h, l: L / l, h: (z.y1 - z.y0) / h };
    if (L < 8 || z.y1 - z.y0 < 8) return false;
    const { rgb, alpha } = effacer(d, l, z, feuille, ecran); poser(fond, l, h, z, o => { for (let i = 0; i < alpha.length; i++) { o[i * 4] = rgb[i * 3]; o[i * 4 + 1] = rgb[i * 3 + 1]; o[i * 4 + 2] = rgb[i * 3 + 2]; o[i * 4 + 3] = alpha[i]; } });
    const nets = mains === null ? [] : tel ? mains.map(q => detourer(d, l, h, z, q.map(p => [p[0] * l, p[1] * h]))) : [detacher(d, l, z, vraie)], vus = nets.filter(Boolean);
    if (vus.length) { poser(main, l, h, z, o => { for (let i = 0; i < alpha.length; i++) o[i * 4 + 3] = 255 * Math.max(...vus.map(n => n[i])); }); M.main = main; }
    M.ms = M.ms ? M.ms * .9 + (performance.now() - t) * .1 : performance.now() - t; return true;
  };
  return M;
}
