// H.A.P.P.Y. — Hologramme : découper n'importe quel modèle en pièces, même s'il est d'un seul bloc.
// Les fichiers trouvés sur Internet sont rangés par matière, pas par pièce : « tout le métal », « tout le noir ». On repart donc de la forme.
// La surface est coupée en petites plaques, puis les plaques se rassemblent de proche en proche : celles qui se touchent largement d'abord.
// Ce qui ne tient que par un passage étroit ou un creux (un bras, une roue, une aile) reste à part, comme l'œil le verrait.
// Le calcul se fait dans un « worker » : ce fichier est à la fois ce worker et la fonction qu'il appelle (essayée par les tests).

/** Combien de pièces : au plus, au moins si la forme s'y prête, et à partir de quelle attache deux morceaux restent ensemble. Un cran de plus : des pièces plus fines. */
const NIVEAUX = { "-1": [24, 11, 0.26], 0: [48, 22, 0.4], 1: [80, 42, 0.55], 2: [120, 70, 0.75], detail: [18, 8, 0.6] };       // detail : une seule pièce reprise en gros plan, la main et ses doigts
const PLAQUES = 1600;                     // plaques de départ, environ
const SIMPLE = 6000;                      // en dessous, en triangles, le modèle est fait de formes simples
const CREUX = 3.2, MATIERE = 0.45, TEINTE = 5, VOISINS = 0.1;        // un creux, un changement de matière ou de couleur, deux morceaux posés l'un contre l'autre : attaches plus faibles

/** Les deux plus attachés d'abord (tas binaire). */
class Tas {
  constructor() { this.c = []; this.v = []; }
  get taille() { return this.c.length; }
  mettre(cle, val) {
    const { c, v } = this; let i = c.length; c.push(cle); v.push(val);
    while (i) { const p = (i - 1) >> 1; if (c[p] >= cle) break; c[i] = c[p]; v[i] = v[p]; i = p; }
    c[i] = cle; v[i] = val;
  }
  prendre() {
    const { c, v } = this, r = [c[0], v[0]], cle = c.pop(), val = v.pop(), n = c.length; if (!n) return r;
    let i = 0; for (;;) { let f = 2 * i + 1; if (f >= n) break; if (f + 1 < n && c[f + 1] > c[f]) f++; if (c[f] <= cle) break; c[i] = c[f]; v[i] = v[f]; i = f; }
    c[i] = cle; v[i] = val; return r;
  }
}

/**
 * @param {{ positions: Float32Array, index: Uint32Array, matieres?: Uint16Array, teintes?: Uint8Array, niveau?: number | string }} o  triangles dans un même repère, la matière et la couleur de chacun
 * @returns {{ piece: Uint16Array, nombre: number }}  la pièce de chaque triangle, de la plus grande à la plus petite
 */
export function decouper({ positions, index, matieres, teintes, niveau = 0 }) {
  const nt = index.length / 3, [maximum, minimum, seuil] = NIVEAUX[niveau] || NIVEAUX[0];
  if (!nt) return { piece: new Uint16Array(0), nombre: 0 };
  let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
  for (let i = 0; i < positions.length; i += 3) {
    const x = positions[i], y = positions[i + 1], z = positions[i + 2];
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if (z < z0) z0 = z; if (z > z1) z1 = z;
  }
  const diag = Math.hypot(x1 - x0, y1 - y0, z1 - z0) || 1;
  // sommets confondus (coutures de texture, limites de matière) : un seul
  const ns = positions.length / 3, sommet = new Uint32Array(ns), vus = new Map(), pas = 80000 / diag, G = 131072;
  for (let i = 0; i < ns; i++) {
    const cle = (Math.round((positions[3 * i] - x0) * pas) * G + Math.round((positions[3 * i + 1] - y0) * pas)) * G + Math.round((positions[3 * i + 2] - z0) * pas);
    const v = vus.get(cle); if (v === undefined) { vus.set(cle, i); sommet[i] = i; } else sommet[i] = v;
  }
  vus.clear();
  // chaque triangle : aire, normale, centre
  const aire = new Float32Array(nt), N = new Float32Array(nt * 3), C = new Float32Array(nt * 3); let total = 0;
  for (let t = 0; t < nt; t++) {
    const a = 3 * index[3 * t], b = 3 * index[3 * t + 1], c = 3 * index[3 * t + 2], P = positions;
    const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = Math.hypot(nx, ny, nz);
    aire[t] = l / 2; total += l / 2; const k = l > 0 ? 1 / l : 0; N[3 * t] = nx * k; N[3 * t + 1] = ny * k; N[3 * t + 2] = nz * k;
    for (let d = 0; d < 3; d++) C[3 * t + d] = (P[a + d] + P[b + d] + P[c + d]) / 3;
  }
  // les arêtes partagées : leur longueur, et combien la surface s'y plie
  const cotes = new Map(), A = [], B = [], L = [], F = [], creuse = [];            // creuse : cette arête empêche de voir le morceau comme un seul objet bombé
  for (let t = 0; t < nt; t++) for (let e = 0; e < 3; e++) {
    const i = sommet[index[3 * t + e]], j = sommet[index[3 * t + (e + 1) % 3]]; if (i === j) continue;
    const cle = i < j ? i * ns + j : j * ns + i, autre = cotes.get(cle);
    if (autre === undefined) { cotes.set(cle, t); continue; }
    if (autre === t) continue;
    const u = 3 * t, w = 3 * autre, cos = Math.max(-1, Math.min(1, N[u] * N[w] + N[u + 1] * N[w + 1] + N[u + 2] * N[w + 2]));
    const creux = N[u] * (C[w] - C[u]) + N[u + 1] * (C[w + 1] - C[u + 1]) + N[u + 2] * (C[w + 2] - C[u + 2]) > 0;
    const pli = Math.acos(cos), f = pli < 0.12 ? 1 : Math.exp(-(pli - 0.12) * (creux ? CREUX : 0.55));
    A.push(autre); B.push(t); L.push(Math.hypot(positions[3 * i] - positions[3 * j], positions[3 * i + 1] - positions[3 * j + 1], positions[3 * i + 2] - positions[3 * j + 2]));
    let g = matieres && matieres[t] !== matieres[autre] ? f * MATIERE : f;
    if (teintes) { const e = Math.hypot(teintes[u] - teintes[w], teintes[u + 1] - teintes[w + 1], teintes[u + 2] - teintes[w + 2]) / 441; if (e > 0.09) g *= Math.max(0.2, Math.exp(-(e - 0.09) * TEINTE)); }      // un masque doré sur un casque rouge
    F.push(g); creuse.push((creux && pli > 0.12) || g < f);
  }
  cotes.clear();
  // les plaques : des triangles voisins et presque dans le même plan, jusqu'à une taille donnée
  const parent = new Int32Array(nt).map((_, i) => i), grand = Float32Array.from(aire), limite = total / PLAQUES;
  const racine = i => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; };
  const paniers = [[], [], [], []]; F.forEach((f, e) => { if (f > 0.35) paniers[f > 0.95 ? 0 : f > 0.8 ? 1 : f > 0.6 ? 2 : 3].push(e); });
  // un modèle très simple : un morceau séparé et tout en bosses (une brique, un dé, une planche) est une seule pièce, ses faces ne se démontent pas
  if (nt < SIMPLE && niveau !== "detail") {
    const bloc = new Int32Array(nt).map((_, i) => i), rBloc = i => { while (bloc[i] !== i) i = bloc[i] = bloc[bloc[i]]; return i; };
    A.forEach((a, e) => { bloc[rBloc(a)] = rBloc(B[e]); });
    const troue = new Set(), tous = new Set(); creuse.forEach((c, e) => { if (c) troue.add(rBloc(A[e])); }); for (let t = 0; t < nt; t++) tous.add(rBloc(t));
    if (tous.size > 1) for (let t = 0; t < nt; t++) { const r = rBloc(t); if (troue.has(r)) continue; const a = racine(r), b = racine(t); if (a !== b) { parent[b] = a; grand[a] += grand[b]; } }
  }
  for (const panier of paniers) for (const e of panier) { const a = racine(A[e]), b = racine(B[e]); if (a !== b && (grand[a] + grand[b] < limite || Math.min(grand[a], grand[b]) < limite * 0.02)) { parent[b] = a; grand[a] += grand[b]; } }
  const num = new Int32Array(nt).fill(-1), S = []; let n = 0;                 // S : l'aire de chaque plaque
  const de = new Int32Array(nt); for (let t = 0; t < nt; t++) { const r = racine(t); if (num[r] < 0) { num[r] = n++; S.push(0); } de[t] = num[r]; S[num[r]] += aire[t]; }
  const liens = Array.from({ length: n }, () => new Map()), lier = (a, b, s) => { if (a === b || !(s > 0)) return; liens[a].set(b, (liens[a].get(b) || 0) + s); liens[b].set(a, (liens[b].get(a) || 0) + s); };
  for (let e = 0; e < A.length; e++) lier(de[A[e]], de[B[e]], L[e] * F[e]);
  // les morceaux séparés (une roue, un boulon) ne partagent aucune arête : on regarde lesquels se touchent
  const ile = new Int32Array(n).map((_, i) => i), rIle = i => { while (ile[i] !== i) i = ile[i] = ile[ile[i]]; return i; };
  for (let a = 0; a < n; a++) for (const b of liens[a].keys()) ile[rIle(a)] = rIle(b);
  const maille = Math.max(diag / 90, Math.sqrt(total) / 160), cases = new Map(), par = 1 / maille;
  for (let t = 0; t < nt; t++) {
    const m = Math.min(24, Math.ceil(Math.sqrt(aire[t]) * par * 1.2)) || 1, a = 3 * index[3 * t], b = 3 * index[3 * t + 1], c = 3 * index[3 * t + 2], P = positions, p = de[t];
    for (let i = 0; i < m; i++) for (let j = 0; j < m - i; j++) {
      const u = (i + 1 / 3) / m, v = (j + 1 / 3) / m, w = 1 - u - v;
      const cle = (Math.floor((P[a] * w + P[b] * u + P[c] * v - x0) * par) * 4096 + Math.floor((P[a + 1] * w + P[b + 1] * u + P[c + 1] * v - y0) * par)) * 4096 + Math.floor((P[a + 2] * w + P[b + 2] * u + P[c + 2] * v - z0) * par);
      const l = cases.get(cle); if (!l) cases.set(cle, [p]); else if (l.length < 10 && !l.includes(p)) l.push(p);
    }
  }
  for (const [cle, l] of cases) {                                    // dans la même case, ou de part et d'autre d'une de ses faces
    for (let i = 0; i < l.length; i++) for (let j = 0; j < i; j++) if (rIle(l[i]) !== rIle(l[j])) lier(l[i], l[j], maille * VOISINS);
    for (const d of [1, 4096, 4096 * 4096]) { const l2 = cases.get(cle + d); if (l2) for (const a of l) for (const b of l2) if (rIle(a) !== rIle(b)) lier(a, b, maille * VOISINS * 0.3); }
  }
  cases.clear();
  // rassembler : l'attache compte par rapport à la taille du plus petit des deux, et un gros morceau n'avale pas ses voisins
  const chef = new Int32Array(n).map((_, i) => i), rChef = i => { while (chef[i] !== i) i = chef[i] = chef[chef[i]]; return i; }, version = new Int32Array(n), tas = new Tas(), miette = total * 0.0012, part = total / minimum;
  const note = (a, b, s) => s / Math.sqrt(Math.max(Math.min(S[a], S[b]), total * 1e-9)) / (1 + (S[a] + S[b]) / part) + (Math.min(S[a], S[b]) < miette ? 100 : 0);
  const proposer = (a, b) => tas.mettre(note(a, b, liens[a].get(b)), [a, b, version[a], version[b]]);
  for (let a = 0; a < n; a++) for (const b of liens[a].keys()) if (b < a) proposer(a, b);
  let reste = n;
  while (tas.taille) {
    const [s, [a0, b0, va, vb]] = tas.prendre(); if (version[a0] !== va || version[b0] !== vb || chef[a0] !== a0 || chef[b0] !== b0) continue;
    if (reste <= maximum && s < (reste > minimum ? seuil : seuil * 14)) break;
    const [a, b] = liens[a0].size >= liens[b0].size ? [a0, b0] : [b0, a0];
    chef[b] = a; S[a] += S[b]; reste--; version[a]++; version[b]++; liens[a].delete(b);
    for (const [c, f] of liens[b]) { if (c === a) continue; liens[c].delete(b); const somme = (liens[a].get(c) || 0) + f; liens[a].set(c, somme); liens[c].set(a, somme); }
    liens[b] = new Map(); for (const c of liens[a].keys()) proposer(a, c);
  }
  // ce qui flotte à part et reste minuscule, ou en trop : avec la pièce la plus proche
  const centres = new Map();
  for (let t = 0; t < nt; t++) { const r = rChef(de[t]); let c = centres.get(r); if (!c) centres.set(r, c = [0, 0, 0, 0]); for (let d = 0; d < 3; d++) c[d] += C[3 * t + d] * aire[t]; c[3] += aire[t]; }
  const ordre = [...centres].sort((a, b) => b[1][3] - a[1][3]); let garde = ordre.filter(([, c], i) => i < maximum && c[3] >= miette); if (!garde.length) garde = ordre.slice(0, 1);
  const rang = new Map(garde.map(([r], i) => [r, i])), milieu = c => [c[0] / (c[3] || 1), c[1] / (c[3] || 1), c[2] / (c[3] || 1)];
  for (const [r, c] of ordre) if (!rang.has(r)) {
    const m = milieu(c); let pres = 0, d = Infinity; garde.forEach(([, g], i) => { const q = milieu(g), e = Math.hypot(m[0] - q[0], m[1] - q[1], m[2] - q[2]); if (e < d) { d = e; pres = i; } }); rang.set(r, pres);
  }
  const piece = new Uint16Array(nt); for (let t = 0; t < nt; t++) piece[t] = rang.get(rChef(de[t]));
  return { piece, nombre: garde.length };
}

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
  self.onmessage = ({ data }) => {
    try { const r = decouper(data); self.postMessage(r, [r.piece.buffer]); } catch (e) { self.postMessage({ erreur: String(e && e.message || e).slice(0, 120) }); }
  };
}
