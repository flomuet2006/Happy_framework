// H.A.P.P.Y. — Hologramme : reconnaître un corps (armure, robot, personnage) par le calcul, sans rien demander à une IA.
// On cherche la tête, les mains et les pieds, puis les articulations entre eux. Le modèle est coupé net à ces endroits, triangle par triangle :
// chaque morceau sait donc ce qu'il est parce qu'on sait où il est. Le masque, les optiques et le réacteur se trouvent ensuite à leur couleur.
// Deux façons de trouver les articulations : le squelette d'animation du fichier s'il y en a un, sinon la forme elle-même, debout.
// Si le résultat ne ressemble pas à un corps, on renvoie null : le modèle est alors découpé comme n'importe quel objet (holo-decoupe.js).

const GRILLE = 110;                                             // le corps mesure environ 110 petits cubes de haut
const plusGrand = l => { let m = -Infinity; for (const x of l) if (x > m) m = x; return m; }, plusPetit = l => { let m = Infinity; for (const x of l) if (x < m) m = x; return m; };      // Math.max(...l) déborde de la pile sur une longue liste
const med = l => { const s = [...l].sort((a, b) => a - b); return s.length ? s[s.length >> 1] : 0; };
const moins = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], plus = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const pt = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], norme = a => Math.hypot(...a), unite = a => { const n = norme(a) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
const melange = (a, b, k) => [0, 1, 2].map(d => a[d] + (b[d] - a[d]) * k);

/** La surface, que l'on peut couper : chaque sommet ajouté se souvient des deux dont il vient, pour que sa texture suive. */
class Surface {
  constructor({ positions, index, matieres }) {
    this.P = Array.from(positions); this.I = Array.from(index); this.nt = index.length / 3; this.M = Array.from(matieres); this.O = Array.from({ length: this.nt }, (_, t) => t);
    this.E = new Array(this.nt).fill("tout"); this.ajouts = [];
  }
  point(i) { return [this.P[3 * i], this.P[3 * i + 1], this.P[3 * i + 2]]; }
  entre(i, j, k, cache) {
    const cle = i < j ? i * 4294967 + j : j * 4294967 + i; let n = cache.get(cle); if (n !== undefined) return n;
    if (i > j) { [i, j] = [j, i]; k = 1 - k; } n = this.P.length / 3; for (let d = 0; d < 3; d++) this.P.push(this.P[3 * i + d] + (this.P[3 * j + d] - this.P[3 * i + d]) * k);
    this.ajouts.push(i, j, k); cache.set(cle, n); return n;
  }
  ajouter(a, b, c, t, e) { if (a === b || b === c || a === c) return; this.I.push(a, b, c); this.M.push(this.M[t]); this.O.push(this.O[t]); this.E.push(e); this.nt++; }
  changer(t, a, b, c) { this.I[3 * t] = a; this.I[3 * t + 1] = b; this.I[3 * t + 2] = c; }
  /** Les triangles étiquetés `de` dont le champ est négatif deviennent `vers` ; ceux qui sont à cheval sont coupés en deux. */
  couper(de, vers, champ) {
    const cache = new Map(), vals = new Map(), f = i => { let v = vals.get(i); if (v === undefined) { v = champ(this.point(i), i); if (Math.abs(v) < 1e-7) v = 1e-7; vals.set(i, v); } return v; }, ok = typeof de === "function" ? de : e => e === de;
    for (let t = 0, fin = this.nt; t < fin; t++) {
      if (!ok(this.E[t])) continue; const s = [this.I[3 * t], this.I[3 * t + 1], this.I[3 * t + 2]], v = s.map(f), n = v.filter(x => x < 0).length, e = this.E[t]; if (!n) continue;
      if (n === 3) { this.E[t] = vers; continue; }
      let r = 0; while ((v[r] < 0) !== (n === 1) || (v[(r + 1) % 3] < 0) === (n === 1) || (v[(r + 2) % 3] < 0) === (n === 1)) r++;       // r : le sommet seul de son côté
      const [a, b, c] = [s[r], s[(r + 1) % 3], s[(r + 2) % 3]], [x, y, z] = [v[r], v[(r + 1) % 3], v[(r + 2) % 3]], ab = this.entre(a, b, x / (x - y), cache), ac = this.entre(a, c, x / (x - z), cache);
      this.changer(t, a, ab, ac); this.E[t] = n === 1 ? vers : e; this.ajouter(ab, b, c, t, n === 1 ? e : vers); this.ajouter(ab, c, ac, t, n === 1 ? e : vers);
    }
  }
  /** Des triangles plus petits que `cote` là où `ok`, pour suivre un contour de couleur sans dents de scie. */
  affiner(ok, cote, maximum = 60000) {
    for (let tour = 0; tour < 7; tour++) {
      const cache = new Map(), long = (i, j) => Math.hypot(this.P[3 * i] - this.P[3 * j], this.P[3 * i + 1] - this.P[3 * j + 1], this.P[3 * i + 2] - this.P[3 * j + 2]) > cote; let fait = 0;
      for (let t = 0, fin = this.nt; t < fin && this.ajouts.length / 3 < maximum; t++) {
        if (!ok(this.E[t], t)) continue; const s = [this.I[3 * t], this.I[3 * t + 1], this.I[3 * t + 2]], l = [0, 1, 2].map(k => long(s[k], s[(k + 1) % 3])), n = l.filter(Boolean).length, e = this.E[t]; if (!n) continue; fait++;
        const m = l.map((x, k) => x ? this.entre(s[k], s[(k + 1) % 3], .5, cache) : -1);
        if (n === 3) { this.changer(t, m[0], m[1], m[2]); this.ajouter(s[0], m[0], m[2], t, e); this.ajouter(m[0], s[1], m[1], t, e); this.ajouter(m[2], m[1], s[2], t, e); }
        else if (n === 1) { const k = l.indexOf(true), [a, b, c] = [s[k], s[(k + 1) % 3], s[(k + 2) % 3]]; this.changer(t, a, m[k], c); this.ajouter(m[k], b, c, t, e); }
        else { const k = l.indexOf(false), [a, b, c] = [s[k], s[(k + 1) % 3], s[(k + 2) % 3]], bc = m[(k + 1) % 3], ca = m[(k + 2) % 3]; this.changer(t, ca, bc, c); this.ajouter(a, b, bc, t, e); this.ajouter(a, bc, ca, t, e); }
      }
      if (!fait) break;
    }
  }
  tri(t) { const [a, b, c] = [0, 1, 2].map(d => this.point(this.I[3 * t + d])), u = moins(b, a), v = moins(c, a), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = norme(n); return { c: [0, 1, 2].map(d => (a[d] + b[d] + c[d]) / 3), n: l ? n.map(x => x / l) : [0, 0, 0], aire: l / 2 }; }
  /** Voisins par arête, sommets confondus compris, parmi les triangles choisis. */
  voisins(liste, pas) {
    const cle = i => Math.round(this.P[3 * i] / pas) + "," + Math.round(this.P[3 * i + 1] / pas) + "," + Math.round(this.P[3 * i + 2] / pas), nums = new Map(), num = i => { const k = cle(i); let n = nums.get(k); if (n === undefined) nums.set(k, n = nums.size); return n; }, ar = new Map(), V = new Map(liste.map(t => [t, []]));
    for (const t of liste) { const s = [0, 1, 2].map(d => num(this.I[3 * t + d])); for (let d = 0; d < 3; d++) { const a = s[d], b = s[(d + 1) % 3], k = a < b ? a * 1e7 + b : b * 1e7 + a; const l = ar.get(k); if (!l) ar.set(k, [t]); else { for (const x of l) { V.get(x).push(t); V.get(t).push(x); } l.push(t); } } }
    return V;
  }
}

/** Les groupes de triangles voisins. */
function amas(liste, V) {
  const dans = new Set(liste), r = []; for (const t0 of liste) { if (!dans.delete(t0)) continue; const l = [t0]; for (let i = 0; i < l.length; i++) for (const v of V.get(l[i])) if (dans.delete(v)) l.push(v); r.push(l); } return r;
}

/** Le volume en petits cubes : la surface, puis l'intérieur rempli (même si les plaques ne se touchent pas tout à fait). */
class Volume {
  constructor(S, h, ok = () => true, marge = 1) {
    let a = [Infinity, Infinity, Infinity], b = [-Infinity, -Infinity, -Infinity]; const T = []; for (let t = 0; t < S.nt; t++) if (ok(S.E[t], t)) T.push(t);
    for (const t of T) for (let d = 0; d < 3; d++) { const p = S.point(S.I[3 * t + d]); for (let k = 0; k < 3; k++) { a[k] = Math.min(a[k], p[k]); b[k] = Math.max(b[k], p[k]); } }
    this.h = h; const g = marge + 2; this.o = a.map(x => x - g * h); this.n = b.map((x, k) => Math.max(1, Math.ceil((x - a[k]) / h)) + 2 * g + 1); const [nx, ny, nz] = this.n, N = this.N = nx * ny * nz; if (!T.length || N > 9e6) { this.vide = true; return; }
    this.pas = [1, nx, nx * ny]; const surf = new Uint8Array(N);
    for (const t of T) { const [p, q, r] = [0, 1, 2].map(d => S.point(S.I[3 * t + d])), m = Math.max(1, Math.ceil(Math.max(norme(moins(q, p)), norme(moins(r, p)), norme(moins(r, q))) / h * 1.3)); for (let i = 0; i <= m; i++) for (let j = 0; j <= m - i; j++) { const u = i / m, v = j / m; surf[this.ou([0, 1, 2].map(k => p[k] + (q[k] - p[k]) * u + (r[k] - p[k]) * v))] = 1; } }
    const dehorsDe = gros => { const dehors = new Uint8Array(N), file = [0]; dehors[0] = 1;
      while (file.length) { const i = file.pop(), x = i % nx, y = Math.floor(i / nx) % ny, z = Math.floor(i / nx / ny); for (const [v, bon] of [[1, x < nx - 1], [-1, x > 0], [nx, y < ny - 1], [-nx, y > 0], [nx * ny, z < nz - 1], [-nx * ny, z > 0]]) if (bon && !gros[i + v] && !dehors[i + v]) { dehors[i + v] = 1; file.push(i + v); } } return dehors; };
    let gros = surf; const V6 = this.V6 = [1, -1, nx, -nx, nx * ny, -nx * ny];
    for (let k = 0; k < marge; k++) { const s = gros.slice(); for (let i = 0; i < N; i++) if (gros[i]) for (const v of V6) if (i + v >= 0 && i + v < N) s[i + v] = 1; gros = s; }
    const dehors = dehorsDe(gros), serre = marge ? dehorsDe(surf) : null;
    for (let k = 0; k < marge; k++) { const s = dehors.slice(); for (let i = 0; i < N; i++) if (dehors[i]) for (const v of V6) if (i + v >= 0 && i + v < N) s[i + v] = 1; dehors.set(s); }
    this.plein = new Uint8Array(N); for (let i = 0; i < N; i++) this.plein[i] = surf[i] || !dehors[i] ? 1 : 0;
    this.serre = serre ? serre.map((x, i) => surf[i] || !x ? 1 : 0) : this.plein;             // sans les vides rebouchés : un bras le long du corps reste à part
  }
  ou(p) { const c = p.map((x, k) => Math.max(0, Math.min(this.n[k] - 1, Math.floor((x - this.o[k]) / this.h)))); return c[0] + this.n[0] * (c[1] + this.n[1] * c[2]); }
  centre(i) { const [nx, ny] = this.n; return [i % nx, Math.floor(i / nx) % ny, Math.floor(i / nx / ny)].map((c, k) => this.o[k] + (c + .5) * this.h); }
  /** Distance à parcourir DANS le corps depuis des départs (Dijkstra par seaux, 26 voisins). */
  chemin(departs, permis = null) {
    const D = new Float32Array(this.N).fill(Infinity), [nx, ny] = this.n, V = []; for (let z = -1; z < 2; z++) for (let y = -1; y < 2; y++) for (let x = -1; x < 2; x++) if (x || y || z) V.push([x + nx * (y + ny * z), Math.hypot(x, y, z)]);
    let seaux = [[]]; for (const i of departs) { D[i] = 0; seaux[0].push(i); }
    for (let s = 0; s < seaux.length; s++) { const l = seaux[s]; if (!l) continue; for (let q = 0; q < l.length; q++) { const i = l[q], d = D[i]; if (Math.floor(d * 2) !== s) continue; for (const [v, w] of V) { const j = i + v; if (j < 0 || j >= this.N || !this.plein[j] || (permis && !permis(j)) || D[j] <= d + w + 1e-4) continue; D[j] = d + w; const k = Math.floor(D[j] * 2); (seaux[k] ||= []).push(j); } } seaux[s] = null; }
    for (let i = 0; i < this.N; i++) D[i] *= this.h; return D;
  }
  /** La valeur d'un champ à un endroit, lissée entre les cubes voisins qui en ont une. */
  lire(D, p) {
    const c = p.map((x, k) => (x - this.o[k]) / this.h - .5), b = c.map(Math.floor); let s = 0, w = 0; const [nx, ny, nz] = this.n;
    for (let e = 0; e < 8; e++) { const x = b[0] + (e & 1), y = b[1] + (e >> 1 & 1), z = b[2] + (e >> 2); if (x < 0 || y < 0 || z < 0 || x >= nx || y >= ny || z >= nz) continue; const v = D[x + nx * (y + ny * z)]; if (!(v < Infinity)) continue; const k = (e & 1 ? c[0] - b[0] : 1 - c[0] + b[0]) * (e >> 1 & 1 ? c[1] - b[1] : 1 - c[1] + b[1]) * (e >> 2 ? c[2] - b[2] : 1 - c[2] + b[2]) + 1e-6; s += v * k; w += k; }
    return w ? s / w : Infinity;
  }
}

// ============================================================ les articulations : par la forme
/** Un corps debout : { H, sol, lat, av, milieu, prof, cou, entrejambe, bras: {g, d}, jambe: {g, d} } ou null. */
function parLaForme(S) {
  let y0 = Infinity, y1 = -Infinity; for (let i = 1; i < S.P.length; i += 3) { y0 = Math.min(y0, S.P[i]); y1 = Math.max(y1, S.P[i]); }
  const V = new Volume(S, (y1 - y0) / GRILLE); if (V.vide) return null; const { h } = V, [nx, ny, nz] = V.n; let total = 0; const pleins = []; for (let i = 0; i < V.N; i++) if (V.plein[i]) { total++; pleins.push(i); }
  // de quel côté est sa gauche : le plan de symétrie
  const plans = [];
  for (const axe of [0, 2]) {
    let mieux = null; const n = V.n[axe], pas = V.pas[axe], hist = new Float64Array(n); for (const i of pleins) hist[Math.floor(i / pas) % n]++;
    let s = 0, moyen = 0; for (let k = 0; k < n; k++) { s += hist[k]; if (s >= total / 2) { moyen = k; break; } }
    for (let c2 = 2 * moyen - Math.round(n * .12); c2 <= 2 * moyen + Math.round(n * .12); c2++) { let bon = 0; for (let q = 0; q < pleins.length; q += 3) { const i = pleins[q], k = Math.floor(i / pas) % n, m = c2 - k; if (m >= 0 && m < n && V.plein[i + (m - k) * pas]) bon++; } const note = bon * 3 / total; if (!mieux || note > mieux.note) mieux = { note, axe, milieu: V.o[axe] + (c2 / 2 + .5) * h }; }
    if (mieux?.note > .5) plans.push(mieux);
  }
  for (const p of plans.sort((a, b) => b.note - a.note)) { const r = debout(V, pleins, p.axe, p.milieu, y0, y1); if (r) return r; }
  return null;
}
function debout(V, pleins, axe, milieu, y0, y1) {
  const { h } = V, prof = 2 - axe, C = pleins.map(i => V.centre(i));
  const u = p => p[axe] - milieu, tranches = Array.from({ length: V.n[1] }, () => []); pleins.forEach((i, k) => tranches[Math.floor(i / V.n[0]) % V.n[1]].push(k)); const rang = y => Math.max(0, Math.min(V.n[1] - 1, Math.floor((y - V.o[1]) / h)));
  // la tête d'abord : le haut de ce qui est au milieu (un canon ou des ailes peuvent dépasser à côté)
  let haut = y1; for (let k = V.n[1] - 1; k >= 0; k--) { const n = tranches[k].filter(q => Math.abs(u(C[q])) < 3.2 * h).length; if (n > 14) { haut = V.o[1] + (k + 1) * h; break; } }
  const H = haut - y0; if (H < .6 * (y1 - y0)) return null;
  // l'entrejambe : en montant, le premier endroit où le milieu se remplit pour de bon
  const milieuPlein = k => tranches[k].filter(q => V.serre[pleins[q]] && Math.abs(u(C[q])) < 1.1 * h).length; let kc = -1;
  for (let k = rang(y0 + .2 * H); k < rang(y0 + .68 * H); k++) if ([0, 1, 2, 3, 4].every(e => milieuPlein(k + e) >= 5)) { kc = k; break; }
  if (kc < 0) return null; const entrejambe = V.o[1] + kc * h; if (entrejambe < y0 + .24 * H) return null;
  const cote = s => { const D = V.chemin(pleins.filter((i, k) => C[k][1] < y0 + .05 * H && u(C[k]) * s > 0), j => V.serre[j] && V.centre(j)[1] < entrejambe && (V.centre(j)[axe] - milieu) * s > -h); return D; };
  const jambes = { p: cote(1), m: cote(-1) }; for (const D of Object.values(jambes)) if (pleins.filter(i => D[i] < Infinity).length < pleins.length * .03) return null;
  // l'avant : les pieds dépassent devant les chevilles
  const moyenne = (l, d) => l.reduce((s, q) => s + C[q][d], 0) / (l.length || 1), dansJambe = q => jambes.p[pleins[q]] < Infinity || jambes.m[pleins[q]] < Infinity;
  const pieds = pleins.map((_, k) => k).filter(k => C[k][1] < y0 + .035 * H && dansJambe(k)), tibias = pleins.map((_, k) => k).filter(k => C[k][1] > y0 + .09 * H && C[k][1] < y0 + .16 * H && dansJambe(k));
  let ecart = 0; for (const s of [1, -1]) { const f = pieds.filter(k => u(C[k]) * s > 0).map(k => C[k][prof]), t = tibias.filter(k => u(C[k]) * s > 0); if (!f.length || !t.length) return null; const m = moyenne(t, prof), tri = f.sort((a, b) => a - b); ecart += (tri[Math.floor(tri.length * .98)] - m) - (m - tri[Math.floor(tri.length * .02)]); }
  const av = [0, 0, 0]; av[prof] = ecart >= 0 ? 1 : -1; const lat = [0, 0, 0]; lat[axe] = axe === 0 ? av[2] : -av[0];             // lat : vers SA gauche
  const sg = lat[axe], gauche = p => u(p) * sg;
  // le cou : là où c'est le plus étroit sous la tête
  const largeur = k => { const l = tranches[k].filter(q => Math.abs(u(C[q])) < .11 * H).map(q => Math.abs(u(C[q]))); return l.length; }; let cou = y0 + .86 * H, min = Infinity;
  for (let k = rang(y0 + .82 * H); k <= rang(y0 + .88 * H); k++) { const y = V.o[1] + (k + .5) * h, l = (largeur(k - 1) + largeur(k) + largeur(k + 1)) * (1 + 1.2 * Math.abs((y - y0) / H - .865)); if (l < min) { min = l; cou = y; } }
  // le menton : en descendant devant le visage, l'endroit où la surface rentre d'un coup
  const devant = k => { let x = -Infinity; for (const q of tranches[k] || []) if (Math.abs(u(C[q])) < .02 * H) x = Math.max(x, C[q][prof] * av[prof]); return x; }; let chute = .014 * H;
  for (let k = rang(y0 + .82 * H); k <= rang(y0 + .9 * H); k++) { const x = Math.max(devant(k + 1), devant(k + 2)) - Math.min(devant(k), devant(k - 1)); if (x > chute * 1.05) { chute = x; cou = V.o[1] + (k + .8) * h; } }
  // l'axe du torse, et sa profondeur sans ce qui est accroché dans le dos
  const torse = pleins.map((_, k) => k).filter(k => Math.abs(u(C[k])) < .05 * H && C[k][1] > entrejambe + .05 * H && C[k][1] < cou - .03 * H), pc = med(torse.map(k => C[k][prof] * av[prof])) * av[prof];
  const coeur = [0, 0, 0]; coeur[axe] = milieu; coeur[1] = (entrejambe + cou) / 2; coeur[prof] = pc; let dep = -1, dm = Infinity; pleins.forEach((i, k) => { const d = norme(moins(C[k], coeur)); if (d < dm) { dm = d; dep = i; } });
  // le dos : ce qui dépasse nettement derrière lui (des ailes, un sac) n'est pas le corps. Demi-largeur de la tête, de même.
  let dosY = -Infinity; const derriere = (k, large) => { const m = new Map(); for (const q of tranches[k] || []) if (Math.abs(u(C[q])) < large) { const c = Math.round(u(C[q]) / h), x = -C[q][prof] * av[prof]; if (!(m.get(c) >= x)) m.set(c, x); } return m.size ? med([...m.values()]) : -Infinity; };
  for (let k = rang(entrejambe + .1 * H); k < rang(cou - .04 * H); k++) dosY = Math.max(dosY, derriere(k, .1 * H)); let tl = .06 * H, dosTete = -Infinity;
  for (let k = rang(cou + .03 * H); k < rang(haut - .02 * H); k++) { const l = new Set(tranches[k].map(q => Math.round(u(C[q]) / h))); let a = 0, b = 0; while (l.has(a + 1)) a++; while (l.has(b - 1)) b--; tl = Math.max(tl, (Math.min(a, -b) + 1.5) * h); dosTete = Math.max(dosTete, derriere(k, .05 * H)); }
  const D0 = V.chemin([dep]), bras = {}, mesures = [];
  for (const [nom, s] of [["g", 1], ["d", -1]]) {
    let bout = -1, note = -Infinity; pleins.forEach((i, k) => { const p = C[k]; if (!(D0[i] < Infinity) || gauche(p) * s < .09 * H || dansJambe(k) || p[1] < y0 + .22 * H) return; const n = D0[i] + .5 * Math.abs(u(p)) - 1.1 * Math.max(0, Math.abs(p[prof] - pc) - .05 * H); if (n > note) { note = n; bout = i; } });
    if (bout < 0) return null; const horsJambes = j => !(jambes.p[j] < Infinity || jambes.m[j] < Infinity); let D = V.chemin([bout], j => V.serre[j] && horsJambes(j)); if (!pleins.some((i, k) => D[i] < .75 * H && Math.abs(u(C[k])) < .04 * H && C[k][1] > entrejambe)) D = V.chemin([bout], horsJambes); const pas = 1.5 * h, couches = []; pleins.forEach((i, k) => { if (D[i] < .7 * H) (couches[Math.floor(D[i] / pas)] ||= []).push(k); });
    const n = couches.length, taille = k => couches[k]?.length || 0, centre = d => { const l = couches[Math.max(0, Math.min(n - 1, Math.round(d / pas)))] || []; return l.length ? [0, 1, 2].map(e => moyenne(l, e)) : null; };
    const typ = med(Array.from({ length: Math.round(.2 * H / pas) }, (_, k) => taille(k + Math.round(.12 * H / pas)))); let ds = .455 * H; for (let k = Math.round(.33 * H / pas); k < Math.round(.5 * H / pas); k++) if (taille(k) > 2.6 * typ && taille(k + 1) > 2.6 * typ) { ds = k * pas; break; }
    mesures.push({ nom, s, bout, D, pas, taille, centre, ds, typ });
  }
  // le poignet est l'endroit le plus fin : les deux bras le cherchent ensemble quand ils ont la même longueur
  const pareils = Math.abs(mesures[0].ds - mesures[1].ds) < .03 * H;
  for (const M of mesures) {
    const { nom, s, bout, D, pas, centre, ds } = M, finesse = (B, r) => B.taille(Math.round(r * B.ds / B.pas)) / (B.typ || 1);
    let dp = .26 * ds, m = Infinity; for (let k = Math.round(.2 * ds / pas); k <= Math.round(.34 * ds / pas); k++) { const r = k * pas / ds, x = (pareils ? finesse(mesures[0], r) + finesse(mesures[1], r) : finesse(M, r)) * (1 + 2 * Math.abs(r - .26)); if (x < m) { m = x; dp = k * pas; } }
    const S_ = centre(ds * .97), P_ = centre(dp), M_ = centre(dp * .4); if (!S_ || !P_ || !M_) return null;
    let dc = .575 * ds, pli = 0; for (let k = Math.round(.5 * ds / pas); k <= Math.round(.68 * ds / pas); k++) { const c = centre(k * pas), a = unite(moins(centre(ds * .88), c)), b = unite(moins(P_, c)), x = Math.acos(Math.max(-1, Math.min(1, -pt(a, b)))) - .8 * Math.abs(k * pas / ds - .575); if (x > pli) { pli = x; dc = k * pas; } } if (pli < .3) dc = .575 * ds;
    const centreCoude = centre(dc); bras[nom] = { epaule: S_, coude: centreCoude, poignet: P_, bout: V.centre(bout), dedans: p => {                      // et pas le flanc, si le bras est collé au torse
      const a = S_, ab = moins(centreCoude, a), k = Math.max(0, Math.min(1, pt(moins(p, a), ab) / (pt(ab, ab) || 1))), q = plus(a, ab, k), flanc = p[1] < a[1] && gauche(p) * s < gauche(q) * s ? norme(moins(p, q)) - .066 * H : -1; return Math.max(-4 * h, Math.min(4 * h, Math.max(V.lire(D, p) - ds, flanc))); }, longueur: ds };
  }
  if (Math.abs(bras.g.longueur - bras.d.longueur) > .12 * H) { const l = Math.min(bras.g.longueur, bras.d.longueur); if (l < .3 * H) return null; }
  const jambe = {}, hanche = Math.max(entrejambe + .035 * H, y0 + .5 * H);
  for (const [nom, D] of [["g", sg > 0 ? jambes.p : jambes.m], ["d", sg > 0 ? jambes.m : jambes.p]]) {
    const l = pleins.map((_, k) => k).filter(k => D[pleins[k]] < Infinity), at = y => { const s = l.filter(k => Math.abs(C[k][1] - y) < 1.6 * h); return s.length ? [0, 1, 2].map(d => d === 1 ? y : moyenne(s, d)) : null; }, etendue = y => { const s = l.filter(k => Math.abs(C[k][1] - y) < h).map(k => C[k][prof]); return s.length ? plusGrand(s) - plusPetit(s) : 0; };
    const pied = Math.max(...[.015, .025, .035].map(f => etendue(y0 + f * H))); let cheville = y0 + .06 * H; for (let y = y0 + .035 * H; y < y0 + .11 * H; y += h) if (etendue(y) < .68 * pied) { cheville = y; break; }
    const c = at(cheville + .01 * H), g = at(y0 + (hanche - y0) * .545), hx = at(entrejambe - 2 * h); if (!c || !g || !hx) return null; hx[1] = hanche; jambe[nom] = { hanche: hx, genou: g, cheville: c, dedans: p => p[1] - Math.min(hanche, entrejambe + .8 * Math.abs(u(p))) };
  }
  return { H, sol: y0, haut, lat, av, milieu: u, gauche, prof: p => pt(p, av) - pc * av[prof], pc: pc * av[prof], dosY: -dosY - pc * av[prof] - .03 * H, dosTete: -dosTete - pc * av[prof] - .03 * H, tl: tl * 1.12, cou, entrejambe, hanche, bras, jambe, tete: null, forme: true };
}

// ============================================================ les articulations : par le squelette d'animation
const cote = n => /(^|[^a-z])(l|left|gauche|izq\w*)([^a-z]|$)/i.test(n) || /left/i.test(n) || /^l[ _.-]?[A-Z]/.test(n) || /[a-z]L([^a-z]|$)/.test(n) ? "g" : /(^|[^a-z])(r|right|droite?|der\w*)([^a-z]|$)/i.test(n) || /right/i.test(n) || /^r[ _.-]?[A-Z]/.test(n) || /[a-z]R([^a-z]|$)/.test(n) ? "d" : "";
const OS = [["pouce", /thumb|pouce|pulgar/i], ["index", /index|(^|[^a-z])f?_?index/i], ["majeur", /middle|majeur|medio/i], ["annulaire", /ring(?!er)|annul/i], ["auriculaire", /pinky|little|pinkie|auricul/i], ["orteil", /toe|orteil|ball/i], ["pied", /foot|ankle|pied|heel|cheville/i], ["avantbras", /fore_?arm|lower_?arm|elbow|arm_?lower|avant.?bras/i], ["main", /hand|wrist|palm|main(?!_)|finger/i], ["epaule", /clavicle|shoulder|collar|clav|epaule/i],
  ["tibia", /calf|shin|knee|lower_?leg|leg_?lower|(^|[^p])leg_?\d*$|tibia/i], ["cuisse", /thigh|up_?leg|upper_?leg|leg_?upper|cuisse|hip_?[lr]\b/i], ["bras", /upper_?arm|arm_?upper|(^|[^a-z])arm|(left|right)_?arm|biceps|bras/i], ["tete", /head|skull|jaw|eye|tete|hair|brow|lip|tongue|teeth|face|mouth|ear|nose|horn/i], ["cou", /neck|cou$/i], ["torse", /spine|chest|torso|pelvis|hips|hip$|waist|body|rib|breast|abdomen|belly|stomach|bassin/i]];
/** @param sq {{ noms: string[], parents: number[], places: number[][], quels: Uint16Array, poids: Float32Array }} */
function parLeSquelette(S, sq) {
  const propre = n => String(n).replace(/^.*mixamorig\d*:?/i, "").replace(/^(bip\d*|bone|def|org|mch|valvebiped|cc_base)[_ .:]+/i, "").replace(/_0*\d+$/, ""), roles = [];
  sq.noms.forEach((brut, i) => {
    const n = propre(brut); let r = /prop|vfx|weapon|fx_|_ik|attach|socket|gun|sword|cape|cloak/i.test(n) ? "autre" : (OS.find(([, re]) => re.test(n)) || [""])[0], c = cote(n);
    if (/left.?leg$|right.?leg$|^[lr]_?leg$/i.test(n)) r = sq.noms.some((m, k) => sq.parents[k] === i && /knee|calf|shin|lower/i.test(propre(m))) ? "cuisse" : "tibia";
    const p = sq.parents[i]; if (!r) { r = p >= 0 && p < i ? roles[p].r : "torse"; c = c || (p >= 0 && p < i ? roles[p].c : ""); } if (!c && p >= 0 && p < i) c = roles[p].c; roles.push({ r, c });
  });
  const premier = (r, c, dernier = false) => { const l = roles.map((x, i) => i).filter(i => roles[i].r === r && (!c || roles[i].c === c)); return l.length ? sq.places[dernier ? l[l.length - 1] : l[0]] : null; };
  for (const c of ["g", "d"]) for (const r of ["bras", "avantbras", "main", "cuisse", "tibia", "pied"]) if (!premier(r, c)) return null; const tete = premier("tete"), bassin = roles.findIndex(x => x.r === "torse"); if (!tete || bassin < 0) return null;
  const lat = unite(moins(premier("cuisse", "g"), premier("cuisse", "d"))), hanches = melange(premier("cuisse", "g"), premier("cuisse", "d"), .5), epaules = melange(premier("bras", "g"), premier("bras", "d"), .5), axeTorse = unite(moins(epaules, hanches)), av = unite([lat[1] * axeTorse[2] - lat[2] * axeTorse[1], lat[2] * axeTorse[0] - lat[0] * axeTorse[2], lat[0] * axeTorse[1] - lat[1] * axeTorse[0]]);
  const long = c => norme(moins(premier("cuisse", c), premier("tibia", c))) + norme(moins(premier("tibia", c), premier("pied", c))), H = (long("g") + long("d")) / 2 / .49; if (!(H > 0)) return null;
  // le poids de chaque famille d'os sur chaque sommet ; un sommet ajouté par une coupe prend le mélange de ses deux parents
  const poids = familles => { const oui = roles.map(x => familles(x) ? 1 : 0), n0 = sq.quels.length / 4, cache = new Map(), f = i => { if (i < n0) { let s = 0, w = 0; for (let k = 0; k < 4; k++) { const p = sq.poids[4 * i + k]; w += p; if (oui[sq.quels[4 * i + k]]) s += p; } return w ? s / w : 0; } let v = cache.get(i); if (v === undefined) { const k = 3 * (i - n0); v = f(S.ajouts[k]) * (1 - S.ajouts[k + 2]) + f(S.ajouts[k + 1]) * S.ajouts[k + 2]; cache.set(i, v); } return v; }; return f; };
  const DOIGTS = ["pouce", "index", "majeur", "annulaire", "auriculaire"], BRAS = ["bras", "avantbras", "main", ...DOIGTS], bras = {}, jambe = {};
  for (const c of ["g", "d"]) {
    const w = poids(x => x.c === c && BRAS.includes(x.r)), a = premier("bras", c), m = premier("main", c), wm = poids(x => x.c === c && (x.r === "main" || DOIGTS.includes(x.r))), doigts = {}; for (const d of DOIGTS) if (premier(d, c)) { const wd = poids(x => x.c === c && x.r === d); doigts[d] = (p, i) => .5 - wd(i); }
    bras[c] = { epaule: a, coude: premier("avantbras", c), poignet: m, bout: premier("majeur", c, true) || plus(m, unite(moins(m, premier("avantbras", c))), .09 * H), dedans: (p, i) => .5 - w(i), main: (p, i) => .5 - wm(i), doigts, longueur: norme(moins(a, m)) };
    const wj = poids(x => x.c === c && ["cuisse", "tibia", "pied", "orteil"].includes(x.r)), wp = poids(x => x.c === c && ["pied", "orteil"].includes(x.r)); jambe[c] = { hanche: premier("cuisse", c), genou: premier("tibia", c), cheville: premier("pied", c), dedans: (p, i) => .5 - wj(i), pied: (p, i) => .5 - wp(i) };
  }
  const wt = poids(x => x.r === "tete"), wa = poids(x => x.r === "autre"), cou = premier("cou") || tete;
  return { H, lat, av, haut3: axeTorse, epaules, hanches, posCou: cou, posTete: tete, gauche: p => pt(moins(p, hanches), lat), bras, jambe, tete: (p, i) => .5 - wt(i), accessoire: (p, i) => .5 - wa(i), forme: false };
}

// ============================================================ les couleurs
const ecartCouleur = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
/** La couleur d'un triangle, même né d'une coupe. `matieres` : pour chacune { px, C, base, flipY }. */
function peintre(S, uv, matieres) {
  const n0 = uv ? uv.length / 2 : 0, cache = new Map(), uvDe = i => { if (i < n0) return [uv[2 * i], uv[2 * i + 1]]; let v = cache.get(i); if (!v) { const k = 3 * (i - n0), a = uvDe(S.ajouts[k]), b = uvDe(S.ajouts[k + 1]), x = S.ajouts[k + 2]; cache.set(i, v = [a[0] + (b[0] - a[0]) * x, a[1] + (b[1] - a[1]) * x]); } return v; };
  return t => {
    const m = matieres[S.M[t]]; if (!m.px || !uv) return m.base.map(x => x * 255); let u = 0, v = 0; for (let d = 0; d < 3; d++) { const q = uvDe(S.I[3 * t + d]); u += q[0] / 3; v += q[1] / 3; }
    const C = m.C, x = Math.floor((u - Math.floor(u)) * C) % C, w = m.flipY ? 1 - v : v, y = Math.floor((w - Math.floor(w)) * C) % C, i = (y * C + x) * 4; return [m.px[i] * m.base[0], m.px[i + 1] * m.base[1], m.px[i + 2] * m.base[2]];
  };
}
const teinteMediane = l => [0, 1, 2].map(k => med(l.map(c => c[k])));

// ============================================================ couper et nommer
/** Chaque pièce : son nom sur une armure, sur un personnage, sa zone, son bloc, à quoi elle sert. L'ordre donne les numéros : ne rien insérer au milieu. */
const NOMS = {
  masque: ["Masque", "Visage", "Tête", "Casque", "Se relève pour découvrir le visage."], optique: ["Optique", "Œil", "Tête", "Casque", "Voit et éclaire devant l'armure."], crane: ["Coque du casque", "Crâne", "Tête", "Casque", "Protège la tête et porte le masque."], cou: ["Cou", "Cou", "Tête", "Casque", "Suit les mouvements de la tête."],
  reacteur: ["Réacteur ARC", "Emblème", "Torse", "", "Alimente toute l'armure."], plastron: ["Plastron", "Poitrine", "Torse", "", "Protège la poitrine."], dos: ["Coque dorsale", "Dos", "Torse", "", "Protège le dos."], abdomen: ["Plaque abdominale", "Ventre", "Torse", "", "Protège le ventre et suit le buste."], lombaires: ["Plaque lombaire", "Bas du dos", "Torse", "", "Protège le bas du dos et le laisse plier."], bassin: ["Ceinture du bassin", "Bassin", "Torse", "", "Relie le torse aux jambes."],
  epaule: ["Épaulière", "Épaule", "Bras", "", "Protège l'épaule."], bras: ["Bras", "Bras", "Bras", "", "Relie l'épaule au coude."], coude: ["Coudière", "Coude", "Bras", "", "Protège le coude et le laisse plier."], avantbras: ["Avant-bras", "Avant-bras", "Bras", "", "Porte la main et son répulseur."],
  main: ["Main", "Main", "Bras", "Main", ""], paume: ["Paume", "Paume", "Bras", "Main", "Porte le répulseur."], dosmain: ["Dos de la main", "Dos de la main", "Bras", "Main", ""], repulseur: ["Répulseur", "", "Bras", "Main", "Pousse en vol et tire un faisceau."], pouce: ["Pouce", "Pouce", "Bras", "Main", ""], index: ["Index", "Index", "Bras", "Main", ""], majeur: ["Majeur", "Majeur", "Bras", "Main", ""], annulaire: ["Annulaire", "Annulaire", "Bras", "Main", ""], auriculaire: ["Auriculaire", "Auriculaire", "Bras", "Main", ""], doigt: ["Doigt", "Doigt", "Bras", "Main", ""],
  cuisse: ["Plaque avant de la cuisse", "Cuisse", "Jambes", "", "Protège l'avant de la cuisse."], cuissearriere: ["Plaque arrière de la cuisse", "Arrière de la cuisse", "Jambes", "", "Protège l'arrière de la cuisse."], genou: ["Genouillère", "Genou", "Jambes", "", "Protège le devant du genou."], creux: ["Creux du genou", "Creux du genou", "Jambes", "", "Se plie avec la jambe."], tibia: ["Jambière", "Tibia", "Jambes", "", "Protège le devant de la jambe."], mollet: ["Mollet", "Mollet", "Jambes", "", "Protège l'arrière de la jambe."], pied: ["Botte", "Pied", "Jambes", "", "Porte le poids et le propulseur."], semelle: ["Semelle", "Semelle", "Jambes", "", "Touche le sol."],
  dorsal: ["Équipement dorsal", "Équipement dorsal", "Équipement", "", ""], surepaule: ["Équipement d'épaule", "Équipement d'épaule", "Équipement", "", ""], accessoire: ["Accessoire", "Accessoire", "Équipement", "", ""]
};
const ORDRE = Object.keys(NOMS), PLUSIEURS = ["doigt", "dorsal", "surepaule", "accessoire"], numeroDe = (cle, c, n) => { const k = c === "g" ? 0 : c === "d" ? 1 : 2; return n ? 150 + (n - 1) * 12 + PLUSIEURS.indexOf(cle) * 3 + k : ORDRE.indexOf(cle) * 3 + k; };      // toujours sous 1000 : au-delà, ce sont les morceaux d'une pièce
const DOIGTS = ["pouce", "index", "majeur", "annulaire", "auriculaire"];

/**
 * @param {{ positions: Float32Array, index: Uint32Array, matieres: Uint16Array, uv?: Float32Array, peintures: object[], squelette?: object, armure?: boolean }} d
 * @returns null si ce n'est pas un corps, sinon { ajouts, index, origine, piece, pieces: [{ numero, cle, cote, nom, role, zone, bloc }], avant }
 */
export function reconnaitre(d) {
  const S = new Surface(d); let r = d.squelette ? parLeSquelette(S, d.squelette) : null; if (!r) r = parLaForme(S); if (!r) return null;
  const { H, bras, jambe, lat, av } = r, haut = r.forme ? [0, 1, 0] : r.haut3, y = p => pt(p, haut), teinte = peintre(S, d.uv, d.peintures), est = (...l) => e => l.includes(e);
  S.affiner(() => true, H / 24, 40000);                         // de très longs triangles se couperaient mal
  const n0 = S.nt, iles = amas(Array.from({ length: n0 }, (_, t) => t), S.voisins(Array.from({ length: n0 }, (_, t) => t), H * 1e-5)), ile = []; iles.forEach((l, k) => l.forEach(t => { ile[t] = k; }));
  const suivre = f => { const av0 = S.nt, o = S.ajouter; S.ajouter = function (a, b, c, t, e) { const n = this.nt; o.call(this, a, b, c, t, e); if (this.nt > n) ile[n] = ile[t]; }; f(); S.ajouter = o; return S.nt - av0; };
  const coutures = r.forme ? null : { epaules: r.epaules, hanches: r.hanches }, yHanche = r.forme ? r.hanche : y(r.hanches), yCou = r.forme ? r.cou : y(r.posCou) + .01 * H, yEpaule = r.forme ? Math.max(bras.g.epaule[1], bras.d.epaule[1]) + .03 * H : y(r.epaules);
  suivre(() => {
    if (r.accessoire) S.couper("tout", "accessoire", r.accessoire);
    for (const c of ["g", "d"]) S.couper("tout", "bras " + c, bras[c].dedans);
    if (r.forme) {
      for (const [c, s] of [["g", 1], ["d", -1]]) { const E = bras[c].epaule, l = Math.max(.1 * H, Math.min(.135 * H, r.gauche(E) * s)); S.couper("tout", "bras " + c, p => Math.max(l - r.gauche(p) * s, E[1] - .02 * H - p[1], p[1] - r.cou - .01 * H, Math.abs(r.prof(p)) - .12 * H)); }      // le dessus de l'épaule
      S.couper("tout", "jambes", jambe.g.dedans); S.couper("jambes", "jambe g", p => -r.gauche(p)); S.couper("jambes", "jambe d", () => -1); S.couper("tout", "tete", p => Math.max(r.cou - p[1], Math.abs(r.gauche(p)) - r.tl, r.dosTete - r.prof(p))); S.couper("tout", "accessoire", p => r.prof(p) - r.dosY); S.couper("tout", "cou", p => Math.max(r.cou - .035 * H - p[1], Math.abs(r.gauche(p)) - .06 * H)); }
    else { for (const c of ["g", "d"]) S.couper("tout", "jambe " + c, jambe[c].dedans); S.couper("tout", "tete", r.tete); S.couper("tout", "cou", p => Math.max(y(r.posCou) - .005 * H - y(p), Math.abs(pt(moins(p, r.epaules), lat)) - .06 * H)); }
  });
  // où passe le milieu du torse, d'avant en arrière ; ce qui en dépasse beaucoup est un équipement
  const T = []; for (let t = 0; t < S.nt; t++) T.push(S.tri(t)); const tri = t => T[t] || (T[t] = S.tri(t)), rafraichir = () => { T.length = 0; };
  const axe = r.forme ? [0, 0, 0] : r.hanches, u = p => r.forme ? r.gauche(p) : pt(moins(p, axe), lat), avant = p => pt(p, av);
  const milieuT = r.forme ? r.pc : (avant(r.epaules) + avant(r.hanches)) / 2, prof = p => avant(p) - milieuT;
  const seg = (p, a, b) => { const ab = moins(b, a), k = Math.max(0, Math.min(1, pt(moins(p, a), ab) / (pt(ab, ab) || 1))); return norme(moins(p, plus(a, ab, k))); };
  const loin = (p, e) => { const c = e.slice(-1); if (e.startsWith("bras")) return (!r.forme || seg(p, bras[c].epaule, [bras[c].epaule[0], Math.max(bras[c].epaule[1], r.sol + .82 * H), bras[c].epaule[2]]) > .1 * H) && seg(p, bras[c].epaule, bras[c].coude) > .095 * H && seg(p, bras[c].coude, bras[c].poignet) > .085 * H && seg(p, bras[c].poignet, bras[c].bout) > .085 * H; if (e.startsWith("jambe")) return seg(p, jambe[c].hanche, jambe[c].genou) > .11 * H && seg(p, jambe[c].genou, jambe[c].cheville) > .1 * H && seg(p, jambe[c].cheville, plus(jambe[c].cheville, av, .1 * H)) > .09 * H;
    if (e === "tete" || e === "cou") return Math.abs(u(p)) > (r.tl ?? .08 * H) || (!r.forme && norme(moins(p, r.posTete)) > .17 * H); return prof(p) < (r.dosY ?? -.125 * H) || prof(p) > .17 * H || (y(p) > Math.max(yCou, yEpaule + .06 * H) && Math.abs(u(p)) > .07 * H); };
  const parIle = iles.map(() => ({ aire: 0, dehors: 0, e: new Map(), lo: [Infinity, Infinity, Infinity], hi: [-Infinity, -Infinity, -Infinity] })), bilan = () => { for (const x of parIle) { x.aire = x.dehors = 0; x.e.clear(); x.lo = [Infinity, Infinity, Infinity]; x.hi = [-Infinity, -Infinity, -Infinity]; } for (let t = 0; t < S.nt; t++) { const q = tri(t), x = parIle[ile[t]]; x.aire += q.aire; if (S.E[t] === "accessoire" || loin(q.c, S.E[t])) x.dehors += q.aire; x.e.set(S.E[t], (x.e.get(S.E[t]) || 0) + q.aire); for (let k = 0; k < 3; k++) { x.lo[k] = Math.min(x.lo[k], q.c[k]); x.hi[k] = Math.max(x.hi[k], q.c[k]); } } };
  rafraichir(); bilan(); const surface = parIle.reduce((s, x) => s + x.aire, 0); for (let t = 0; t < S.nt; t++) { const x = parIle[ile[t]]; if (x.dehors > (x.aire < .08 * surface ? (x.dos ??= [...x.e].filter(([e]) => /^(tout|accessoire|cou)$/.test(e)).reduce((s, [, a]) => s + a, 0) > .7 * x.aire) ? .22 : .5 : .6) * x.aire) S.E[t] = "accessoire"; }
  // les membres, aux articulations
  suivre(() => {
    for (const c of ["g", "d"]) {
      const B = bras[c], J = jambe[c], n = unite(moins(B.coude, B.epaule)), m = unite(moins(B.poignet, B.epaule)), f = unite(moins(B.bout, B.coude)), g = unite(moins(J.cheville, J.hanche)), e = "bras " + c, j = "jambe " + c;
      S.couper(e, "main " + c, B.main || (p => -pt(moins(p, B.poignet), f)));
      S.couper(e, "epaule " + c, p => pt(moins(p, melange(B.epaule, B.coude, r.forme ? .3 : .42)), n)); S.couper(e, "bras! " + c, p => pt(moins(p, B.coude), m) + .024 * H); S.couper(e, "coude " + c, p => pt(moins(p, B.coude), m) - .024 * H); S.couper(e, "avantbras " + c, () => -1);
      const front = (a, b) => p => { const ab = moins(b, a), k = pt(moins(p, a), ab) / (pt(ab, ab) || 1), q = plus(a, ab, k); return pt(moins(p, q), av); };      // négatif : derrière l'os
      S.couper(j, "pied " + c, J.pied || (p => p[1] - J.cheville[1])); S.couper(j, "cuisse " + c, p => pt(moins(p, J.genou), g) + .034 * H); S.couper(j, "genou " + c, p => pt(moins(p, J.genou), g) - .034 * H); S.couper(j, "tibia " + c, () => -1);
      S.couper("cuisse " + c, "cuissearriere " + c, front(J.hanche, J.genou)); S.couper("genou " + c, "creux " + c, front(J.hanche, J.cheville)); S.couper("tibia " + c, "mollet " + c, front(J.genou, J.cheville));
      if (r.forme) S.couper("pied " + c, "semelle " + c, p => p[1] - r.sol - .011 * H);
    }
    const taille = yHanche + .4 * (yCou - yHanche);
    S.couper("tout", "bassin", p => y(p) - yHanche - .035 * H); S.couper("tout", "bas", p => y(p) - taille); S.couper("bas", "lombaires", prof); S.couper("bas", "abdomen", () => -1); S.couper("tout", "dos", prof); S.couper("tout", "plastron", () => -1);
  });
  // une vraie plaque du modèle ne se coupe pas pour un petit bout : elle va tout entière là où elle est surtout
  rafraichir(); bilan(); const grande = x => Math.max(...x.hi.map((h, k) => h - x.lo[k]));
  for (let t = 0; t < S.nt; t++) { const x = parIle[ile[t]]; if (x.chef === undefined) { const [e, a] = [...x.e].sort((p, q) => q[1] - p[1])[0]; x.chef = a > .8 * x.aire || grande(x) < .075 * H ? e : null; } if (x.chef) S.E[t] = x.chef; }
  nettoyer(S, tri, H);

  // la tête : le masque, les optiques
  const groupe = (...l) => { const r = []; for (let t = 0; t < S.nt; t++) if (l.includes(S.E[t])) r.push(t); return r; };
  suivre(() => S.affiner(est("tete"), H / 190)); rafraichir(); visage(S, tri, teinte, { u, prof: avant, y, H, av, lat }, groupe("tete"), suivre, rafraichir);
  // le réacteur : une tache vive au milieu de la poitrine
  const bas = yHanche + .45 * (yCou - yHanche), poitrine = (e, t) => { if (e !== "plastron" && e !== "abdomen") return false; const p = S.tri(t).c; return Math.abs(u(p)) < .06 * H && y(p) > bas - .04 * H && y(p) < yCou - .02 * H; };
  suivre(() => S.affiner(poitrine, H / 200)); rafraichir(); { const l = []; for (let t = 0; t < S.nt; t++) if (poitrine(S.E[t], t) && pt(tri(t).n, av) > .15) l.push(t); const tache = vive(S, tri, teinte, l, H, p => Math.abs(u(p)) < .014 * H, .0002, .004); for (const t of tache) S.E[t] = "reacteur"; }
  for (const c of ["g", "d"]) mains(S, tri, teinte, c, bras[c], H, suivre, rafraichir);
  // les équipements : ce qui se touche presque va ensemble
  rafraichir(); const acc = groupe("accessoire"); if (acc.length) equipements(S, tri, acc, H, p => ({ u: u(p), y: y(p), prof: prof(p) }), yEpaule);

  // les pièces : les plus petits riens rejoignent leur voisine, puis un numéro qui ne dépend que du nom
  rafraichir(); nettoyer(S, tri, H); const aires = new Map(); let total = 0; for (let t = 0; t < S.nt; t++) { const a = tri(t).aire; total += a; aires.set(S.E[t], (aires.get(S.E[t]) || 0) + a); }
  const pieces = [], rang = new Map(); for (const e of aires.keys()) { const [cle, c, n] = e.replace("!", "").split(" "), N = NOMS[cle]; if (!N) return null; const g = c === "g" || c === "d" ? c : ""; rang.set(e, pieces.length); pieces.push({ numero: numeroDe(cle, g, Number(n || 0)), cle, cote: g === "g" ? "côté gauche" : g === "d" ? "côté droit" : "", rang: Number(n || 0), part: aires.get(e) / total, e }); }
  if (pieces.length < 14 || (aires.get("accessoire") || 0) > .6 * total) return null;
  const compte = new Map(); for (const p of pieces) { const k = p.cle + p.cote; compte.set(k, (compte.get(k) || 0) + 1); }
  for (const p of pieces) { const N = NOMS[p.cle]; let nom = (d.armure ? N[0] : N[1]) || N[0]; p.nom = nom + (p.cote ? " · " + p.cote : "") + (compte.get(p.cle + p.cote) > 1 ? " " + (p.rang + 1) : ""); p.role = d.armure ? N[4] : ""; p.zone = N[2]; const b = N[3] === "Casque" && !d.armure ? "Tête" : N[3]; p.bloc = b ? b + (b === "Main" ? " · " + p.cote : "") : ""; p.accessoire = N[2] === "Équipement"; }
  const piece = new Uint16Array(S.nt); for (let t = 0; t < S.nt; t++) piece[t] = rang.get(S.E[t]);
  return { ajouts: Float32Array.from(S.ajouts), index: Uint32Array.from(S.I), origine: Uint32Array.from(S.O), piece, pieces, avant: Math.abs(av[0]) > Math.abs(av[2]) ? (av[0] > 0 ? "D" : "C") : av[2] > 0 ? "A" : "B" };
}

/** Un éclat relié à une autre pièce plus qu'à la sienne la rejoint. */
function nettoyer(S, tri, H, part = .06) {
  const tout = Array.from({ length: S.nt }, (_, t) => t), V = S.voisins(tout, H * 1e-5), par = new Map(); for (const t of tout) { const l = par.get(S.E[t]); if (l) l.push(t); else par.set(S.E[t], [t]); }
  for (const [e, l] of par) {
    const dans = new Map(l.map(t => [t, V.get(t).filter(v => S.E[v] === e)])), a = amas(l, dans).map(g => ({ g, aire: g.reduce((s, t) => s + tri(t).aire, 0) })), total = a.reduce((s, x) => s + x.aire, 0);
    for (const { g, aire } of a) { if (aire > part * total) continue; const bord = new Map(); for (const t of g) for (const v of V.get(t)) if (S.E[v] !== e) bord.set(S.E[v], (bord.get(S.E[v]) || 0) + 1); const m = [...bord].sort((x, y) => y[1] - x[1])[0]; if (m) for (const t of g) S.E[t] = m[0]; }
  }
}
/** Un contour plus doux : chaque triangle suit la majorité de ses voisins. */
function lisser(dedans, liste, V, tours = 4) { for (let k = 0; k < tours; k++) { const change = []; for (const t of liste) { const v = V.get(t); let n = 0; for (const x of v) if (dedans.has(x)) n++; if (v.length > 1 && (dedans.has(t) ? n * 2 < v.length : n * 2 > v.length)) change.push(t); } if (!change.length) break; for (const t of change) dedans.has(t) ? dedans.delete(t) : dedans.add(t); } }

/** Une tache nettement plus vive que ce qui l'entoure, assez compacte, dont le centre convient. */
function vive(S, tri, teinte, liste, H, bien, mini, maxi) {
  if (liste.length < 20) return []; const C = new Map(liste.map(t => [t, teinte(t)])), fond = teinteMediane([...C.values()]), eclat = c => Math.max(...c) + .6 * (c[2] - c[0]), V = S.voisins(liste, H * 1e-5);
  const l = liste.filter(t => ecartCouleur(C.get(t), fond) > 95 && eclat(C.get(t)) > eclat(fond) + 55 && Math.max(...C.get(t)) > 150), dans = new Set(l); let mieux = [], note = 0;
  for (const g of amas(l, new Map(l.map(t => [t, V.get(t).filter(v => dans.has(v))])))) { let a = 0, p = [0, 0, 0]; for (const t of g) { const q = tri(t); a += q.aire; p = plus(p, q.c, q.aire); } p = p.map(x => x / a); const etendue = plusGrand(g.map(t => norme(moins(tri(t).c, p)))), n = a / (Math.PI * etendue * etendue + 1e-12) * a; if (a > mini * H * H && a < maxi * H * H && bien(p) && n > note && a > .22 * Math.PI * etendue * etendue) { note = n; mieux = g; } }
  if (!mieux.length) return []; const s = new Set(mieux); lisser(s, liste, V, 3); return [...s];
}

function visage(S, tri, teinte, r, liste, suivre, rafraichir) {
  if (liste.length < 30) return; const { u, prof, y, H, av } = r, ys = liste.map(t => y(tri(t).c)).sort((a, b) => a - b), bas = ys[Math.floor(ys.length * .01)], haut = ys[Math.floor(ys.length * .995)], h = haut - bas, ps = liste.map(t => prof(tri(t).c)).sort((a, b) => a - b), arriere = ps[Math.floor(ps.length * .02)], devant = ps[Math.floor(ps.length * .98)], pr = devant - arriere;
  const C = new Map(liste.map(t => [t, teinte(t)])), pos = t => { const c = tri(t).c; return [(y(c) - bas) / h, (prof(c) - arriere) / pr, u(c) / h]; }, V = S.voisins(liste, H * 1e-5);
  const face = liste.filter(t => { const [a, b, c] = pos(t); return a > .2 && a < .72 && b > .7 && Math.abs(c) < .2 && pt(tri(t).n, av) > .35; }), derriere = liste.filter(t => { const [a, b] = pos(t); return b < .45 && a > .25; });
  let masque = new Set(); const dans = (t, f, o) => ecartCouleur(C.get(t), f) < ecartCouleur(C.get(t), o);
  if (face.length > 8 && derriere.length > 8) {
    const f = teinteMediane(face.map(t => C.get(t))), o = teinteMediane(derriere.map(t => C.get(t)));
    if (ecartCouleur(f, o) > 48) {
      const l = liste.filter(t => pos(t)[1] > .42 && dans(t, f, o)), d = new Set(l), g = amas(l, new Map(l.map(t => [t, V.get(t).filter(v => d.has(v))]))).map(g => [g, g.reduce((s, t) => s + tri(t).aire, 0)]).sort((a, b) => b[1] - a[1]); masque = new Set(g.filter(([l, a]) => (a > .12 * g[0][1] && (l.reduce((s, t) => s + pos(t)[0], 0) > .2 * l.length || l.reduce((s, t) => s + pos(t)[1], 0) > .62 * l.length)) || l.some(t => face.includes(t))).flatMap(x => x[0]));
      // les yeux, la bouche et les fentes : entourés par le masque, ils en font partie
      const reste = liste.filter(t => !masque.has(t)), rs = new Set(reste), am = amas(reste, new Map(reste.map(t => [t, V.get(t).filter(v => rs.has(v))]))), total = liste.reduce((s, t) => s + tri(t).aire, 0); for (const g of am) if (g.reduce((s, t) => s + tri(t).aire, 0) < .09 * total && g.reduce((s, t) => s + pos(t)[1], 0) / g.length > .55) g.forEach(t => masque.add(t));
      lisser(masque, liste, V, 6);
    }
  }
  const aire = l => { let s = 0; for (const t of l) s += tri(t).aire; return s; }, totalT = aire(liste);
  if (aire(masque) < .1 * totalT || aire(masque) > .7 * totalT) {               // une seule couleur : le devant de la tête, coupé net
    masque.clear(); const champ = p => Math.max(.04 - (y(p) - bas) / h, (y(p) - bas) / h - .8, .66 - (prof(p) - arriere) / pr + .55 * Math.max(0, (y(p) - bas) / h - .55)); suivre(() => S.couper("tete", "masque", champ)); rafraichir();
  } else for (const t of masque) S.E[t] = "masque";
  // les optiques : deux taches vives, à hauteur des yeux
  const M = []; for (let t = 0; t < S.nt; t++) if (S.E[t] === "masque") M.push(t); if (M.length > 20) {
    const CM = new Map(M.map(t => [t, teinte(t)])), fond = teinteMediane([...CM.values()]), VM = S.voisins(M, H * 1e-5), oeil = M.filter(t => { const [a, b, c] = pos(t); return a > .34 && a < .72 && Math.abs(c) > .025 && Math.abs(c) < .3 && b > .5 && ecartCouleur(CM.get(t), fond) > 70 && (Math.min(...CM.get(t)) > Math.min(...fond) + 45 || CM.get(t)[2] > fond[2] + 60); }), so = new Set(oeil);
    const g = amas(oeil, new Map(oeil.map(t => [t, VM.get(t).filter(v => so.has(v))]))).map(l => ({ l, a: aire(l), c: l.reduce((s, t) => s + pos(t)[2] * tri(t).aire, 0) / (aire(l) || 1) })), choix = s => g.filter(x => x.c * s > 0).sort((a, b) => b.a - a.a)[0], G = choix(1), D = choix(-1);
    if (G && D && Math.min(G.a, D.a) > .3 * Math.max(G.a, D.a) && G.a > .0012 * totalT && G.a + D.a < .12 * totalT && Math.abs(G.c + D.c) < .1) for (const [x, c] of [[G, "g"], [D, "d"]]) { const s = new Set(x.l); lisser(s, M, VM, 2); for (const t of s) S.E[t] = "optique " + c; }
  }
  for (let t = 0; t < S.nt; t++) if (S.E[t] === "tete") S.E[t] = "crane";
}

function mains(S, tri, teinte, c, B, H, suivre, rafraichir) {
  const e = "main " + c; let noms = B.doigts ? DOIGTS.filter(d => B.doigts[d]) : [];
  suivre(() => { S.affiner(x => x === e, H / 260); for (const d of noms) S.couper(e, `${d} ${c}`, B.doigts[d]); }); rafraichir();
  let pouce = null, bouts = []; const L = () => { const l = []; for (let t = 0; t < S.nt; t++) if (S.E[t] === e) l.push(t); return l; };
  if (noms.length < 3) {
    const l = L(); if (l.length < 40) return; const f = unite(moins(B.bout, B.poignet)), le = plusGrand(l.map(t => pt(moins(tri(t).c, B.poignet), f))), h = Math.max(le / 72, H / 1400), V = new Volume(S, h, x => x === e, 0); if (V.vide) return; const pleins = []; for (let i = 0; i < V.N; i++) if (V.plein[i]) pleins.push(i);
    const s = pleins.map(i => pt(moins(V.centre(i), B.poignet), f)), min = plusPetit(s), depart = pleins.filter((_, k) => s[k] < min + 2.5 * h); let D = V.chemin(depart);
    // des doigts posés contre la paume sans la toucher : on franchit le petit vide
    for (let k = 0; k < 8; k++) { const seuls = pleins.filter(i => !(D[i] < Infinity)); if (seuls.length < pleins.length * .01) break; let m = null; const pres = pleins.filter(i => D[i] < Infinity).map(i => [i, V.centre(i)]); for (let a = 0; a < seuls.length; a += 1 + (seuls.length >> 9)) { const p = V.centre(seuls[a]); for (let b = 0; b < pres.length; b += 1 + (pres.length >> 12)) { const q = pres[b][1], x = Math.abs(p[0] - q[0]) + Math.abs(p[1] - q[1]) + Math.abs(p[2] - q[2]); if (!m || x < m.x) m = { x, i: seuls[a], j: pres[b][0] }; } } if (!m || m.x > .12 * le) break; const e = V.chemin([m.i]); for (const i of seuls) if (e[i] < Infinity) D[i] = D[m.j] + e[i] + m.x; }
    const ordre = pleins.filter(i => D[i] < Infinity).sort((a, b) => D[b] - D[a]); if (!ordre.length) return;
    // du bout des doigts vers le poignet : chaque doigt grandit seul, jusqu'à toucher la paume ou son voisin
    const pere = new Map(), info = new Map(), racine = i => { while (pere.get(i) !== i) { pere.set(i, pere.get(pere.get(i))); i = pere.get(i); } return i; }, seuil = .11 * D[ordre[0]], doigts = [], nx = V.n[0], np = nx * V.n[1], proches = [1, -1, nx, -nx, np, -np];         // face contre face : deux doigts qui se frôlent restent deux doigts
    for (const i of ordre) { pere.set(i, i); info.set(i, { bout: i, haut: D[i], l: [i], paume: false }); for (const v of proches) { if (!pere.has(i + v)) continue; const a = racine(i), b = racine(i + v); if (a === b) continue; const A = info.get(a), Q = info.get(b), va = A.haut - D[i] > seuil, vb = Q.haut - D[i] > seuil; if (va && vb) { for (const x of [A, Q]) if (!x.paume) { doigts.push({ bout: x.bout, base: D[i], haut: x.haut, l: x.l.slice() }); x.paume = true; } } const [g, p] = A.l.length >= Q.l.length ? [a, b] : [b, a], G = info.get(g), K = info.get(p); for (const x of K.l) G.l.push(x); G.paume ||= K.paume; if (K.haut > G.haut) { G.haut = K.haut; G.bout = K.bout; } pere.set(p, g); info.delete(p); } }
    const vrais = doigts.sort((a, b) => (b.haut - b.base) - (a.haut - a.base)).slice(0, 5); if (vrais.length < 3) return; const de = new Map(); vrais.forEach((d, k) => { d.p = V.centre(d.bout); d.racine = [0, 1, 2].map(x => { const q = d.l.filter(i => D[i] < d.base + 3 * h); return q.reduce((s, i) => s + V.centre(i)[x], 0) / (q.length || 1); }); for (const i of d.l) de.set(i, k); });
    const p = vrais.reduce((a, b) => b.base + .5 * b.haut < a.base + .5 * a.haut ? b : a), autres = vrais.filter(x => x !== p);
    // deux doigts serrés se rejoignent trop haut : ils se séparent jusqu'à la même hauteur que les autres
    const axe = unite(autres.reduce((s, x) => plus(s, unite(moins(x.p, x.racine))), [0, 0, 0])), pied = Math.min(...autres.map(x => x.base)); for (const i of pleins) if (!de.has(i) && D[i] > pied + h && D[i] < Infinity) { const q = V.centre(i); let m = null, dm = Infinity; for (const x of autres) { const e = moins(q, x.racine), l = norme(plus(e, axe, -pt(e, axe))); if (l < dm) { dm = l; m = x; } } if (dm < .1 * le && norme(moins(q, p.p)) > dm) de.set(i, vrais.indexOf(m)); }
    const net = autres.every(x => x.base > p.base + .04 * D[ordre[0]]); autres.sort((a, b) => norme(moins(a.racine, p.racine)) + norme(moins(a.p, p.p)) * .5 - norme(moins(b.racine, p.racine)) - norme(moins(b.p, p.p)) * .5);
    const nommes = vrais.length === 5 ? [p, ...autres].map((x, k) => [x, `${DOIGTS[k]} ${c}`]) : net ? [[p, `pouce ${c}`], ...autres.map((x, k) => [x, `doigt ${c} ${k}`])] : vrais.map((x, k) => [x, `doigt ${c} ${k}`]), etiq = new Map(nommes.map(([x, n]) => [vrais.indexOf(x), n]));
    for (const t of l) { const k = de.get(V.ou(tri(t).c)); if (k !== undefined) S.E[t] = etiq.get(k); } pouce = p.p; bouts = autres.map(x => x.p); const V2 = S.voisins(l, H * 1e-5); for (const n of etiq.values()) { const d = new Set(l.filter(t => S.E[t] === n)); const av0 = new Set(d); lisser(d, l, V2, 4); for (const t of l) if (d.has(t) && !av0.has(t)) S.E[t] = n; else if (!d.has(t) && av0.has(t)) S.E[t] = e; }
  } else { const milieu = d => { const l = []; for (let t = 0; t < S.nt; t++) if (S.E[t] === `${d} ${c}`) l.push(tri(t).c); return l.length ? [0, 1, 2].map(k => l.reduce((s, x) => s + x[k], 0) / l.length) : null; }; pouce = noms.includes("pouce") ? milieu("pouce") : null; bouts = noms.filter(d => d !== "pouce").map(milieu).filter(Boolean); }
  if (!pouce || !bouts.length) return;
  // la paume d'un côté, le dos de la main de l'autre
  const bout = [0, 1, 2].map(k => bouts.reduce((s, x) => s + x[k], 0) / bouts.length), f = unite(moins(bout, B.poignet)), x = moins(pouce, B.poignet), k = unite(plus(x, f, -pt(x, f))), n = c === "g" ? [f[1] * k[2] - f[2] * k[1], f[2] * k[0] - f[0] * k[2], f[0] * k[1] - f[1] * k[0]] : [k[1] * f[2] - k[2] * f[1], k[2] * f[0] - k[0] * f[2], k[0] * f[1] - k[1] * f[0]], l = L(); if (l.length < 6) return;
  const m = med(l.map(t => pt(tri(t).c, n))); suivre(() => { S.couper(e, `dosmain ${c}`, p => pt(p, n) - m); S.couper(e, `paume ${c}`, () => -1); }); rafraichir();
  const P = []; for (let t = 0; t < S.nt; t++) if (S.E[t] === `paume ${c}`) P.push(t); const milieu = P.length ? [0, 1, 2].map(d => med(P.map(t => tri(t).c[d]))) : null; if (milieu) for (const t of vive(S, tri, teinte, P, H, p => norme(moins(p, milieu)) < .02 * H, .00004, .0011)) S.E[t] = `repulseur ${c}`;
}

/** Les équipements : regroupés s'ils se touchent presque, nommés d'après leur place. */
function equipements(S, tri, acc, H, place, yEpaule) {
  const l = amas(acc, S.voisins(acc, H * 1e-5)).map(g => { let a = 0, c = [0, 0, 0], lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity]; for (const t of g) { const q = tri(t); a += q.aire; c = plus(c, q.c, q.aire); for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], q.c[k]); hi[k] = Math.max(hi[k], q.c[k]); } } return { g, a, c: c.map(x => x / (a || 1)), lo, hi }; }).sort((x, y) => y.a - x.a), total = l.reduce((s, x) => s + x.a, 0), gros = [];
  for (const x of l) { const pres = gros.map(g => [g, norme([0, 1, 2].map(k => Math.max(0, g.lo[k] - x.hi[k], x.lo[k] - g.hi[k])))]).sort((a, b) => a[1] - b[1])[0]; if (gros.length && (x.a < .04 * total || gros.length >= 10 || (x.a < .7 * gros[0].a && pres[1] < .006 * H))) pres[0].g.push(...x.g); else gros.push(x); }
  const rangs = {}; for (const x of gros) { const p = place(x.c), cle = p.prof < -.06 * H ? "dorsal" : p.y > yEpaule ? "surepaule" : "accessoire", c = p.u > .015 * H ? "g" : p.u < -.015 * H ? "d" : "m", k = `${cle} ${c}`, n = rangs[k] = (rangs[k] ?? -1) + 1; for (const t of x.g) S.E[t] = `${k} ${n}`; }
}

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
  self.onmessage = ({ data }) => { try { const r = reconnaitre(data); self.postMessage(r || { aucun: true }, r ? [r.ajouts.buffer, r.index.buffer, r.origine.buffer, r.piece.buffer] : []); } catch (e) { self.postMessage({ erreur: String(e && e.message || e).slice(0, 120) }); } };
}
export { amas, Surface, parLaForme, parLeSquelette };
