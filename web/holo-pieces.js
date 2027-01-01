// H.A.P.P.Y. — Hologramme : un modèle quelconque devient démontable, comme une armure.
// holo-decoupe.js trouve les pièces ; ici on les fabrique, on les photographie numérotées pour que l'IA les nomme,
// et on cherche sur chacune le point exact où accrocher son étiquette.
import * as THREE from "./vendor/three.module.min.js";

const TRIANGLES_MAX = 900000;

function calculer(donnees, fichier = "holo-decoupe.js") {
  return new Promise((ok, non) => {
    const w = new Worker(fichier === "holo-corps.js" ? new URL("holo-corps.js", import.meta.url) : new URL("holo-decoupe.js", import.meta.url), { type: "module" }), fin = (f, x) => { w.terminate(); f(x); };
    w.onmessage = e => e.data.erreur ? fin(non, new Error(e.data.erreur)) : fin(ok, e.data); w.onerror = e => fin(non, new Error(e.message || "découpe"));
    w.postMessage(donnees, [donnees.positions.buffer, donnees.index.buffer]);
  });
}

/** La couleur d'une matière à un endroit de son image ; null si l'image ne se lit pas (texture compressée pour la carte graphique). */
const lues = new WeakMap();
function lecteur(mat) {
  if (lues.has(mat)) return lues.get(mat);
  const base = (mat.color || new THREE.Color(1, 1, 1)).clone().convertLinearToSRGB(), b = [base.r, base.g, base.b], im = mat.map?.image, C = 256; let px = null;
  try { if (im && !mat.map.isCompressedTexture) { const c = new OffscreenCanvas(C, C), g = c.getContext("2d", { willReadFrequently: true }); g.imageSmoothingQuality = "medium"; g.drawImage(im, 0, 0, C, C); px = g.getImageData(0, 0, C, C).data; } } catch (e) { px = null; }
  const f = (u, v) => { if (!px) return b.map(x => x * 255); const x = Math.floor((u - Math.floor(u)) * C) % C, y0 = mat.map.flipY ? 1 - v : v, y = Math.floor((y0 - Math.floor(y0)) * C) % C, i = (y * C + x) * 4; return [px[i] * b[0], px[i + 1] * b[1], px[i + 2] * b[2]]; };
  lues.set(mat, f); return f;
}
/** Les images des matières, pour y lire les couleurs loin de la page : le masque doré, les optiques, le réacteur. */
const peinturesDe = materiaux => materiaux.map(({ mat }) => {
  const c = (mat.color || new THREE.Color(1, 1, 1)).clone().convertLinearToSRGB(), im = mat.map?.image, C = 512, r = { px: null, C, base: [c.r, c.g, c.b], flipY: !!mat.map?.flipY };
  try { if (im && !mat.map.isCompressedTexture) { const g = new OffscreenCanvas(C, C).getContext("2d", { willReadFrequently: true }); g.imageSmoothingQuality = "medium"; g.drawImage(im, 0, 0, C, C); r.px = g.getImageData(0, 0, C, C).data; } } catch (e) { r.px = null; }
  if (!r.px && mat.emissive && mat.emissive.r + mat.emissive.g + mat.emissive.b > 1) { const e = mat.emissive.clone().convertLinearToSRGB(); r.base = [Math.max(c.r, e.r), Math.max(c.g, e.g), Math.max(c.b, e.b)]; }
  return r;
});
/** Est-ce un corps ? Alors ses sommets et ses triangles sont coupés aux articulations, et chaque pièce a déjà son nom. */
async function chercherCorps(d, armure) {
  if (d.index.length / 3 > 300000) return null;
  const r = await calculer({ positions: d.positions.slice(), index: d.index.slice(), matieres: d.matieres, uv: d.uv, peintures: peinturesDe(d.materiaux), squelette: d.squelette, armure }, "holo-corps.js").catch(e => { console.warn("Analyse du corps impossible :", e); return null; });
  if (!r?.pieces) return null; const n0 = d.positions.length / 3, plus = r.ajouts.length / 3;
  for (const [nom, k] of [["positions", 3], ["normales", 3], ["uv", 2], ["uv1", 2], ["couleurs", 3]]) {
    if (!d[nom]) continue; const x = new Float32Array((n0 + plus) * k); x.set(d[nom]);
    for (let i = 0; i < plus; i++) { const a = r.ajouts[3 * i] * k, b = r.ajouts[3 * i + 1] * k, t = r.ajouts[3 * i + 2]; for (let e = 0; e < k; e++) x[(n0 + i) * k + e] = x[a + e] + (x[b + e] - x[a + e]) * t; }
    d[nom] = x;
  }
  d.matieres = Uint16Array.from(r.origine, t => d.matieres[t]); d.index = r.index; return r;
}
function teintesDe(index, uv, matieres, materiaux) {
  const t = new Uint8Array(index.length); const l = materiaux.map(m => lecteur(m.mat || m));
  for (let i = 0; i < index.length; i += 3) {
    let u = 0, v = 0; if (uv) for (let d = 0; d < 3; d++) { u += uv[2 * index[i + d]] / 3; v += uv[2 * index[i + d] + 1] / 3; }
    const c = l[matieres[i / 3]](u, v); t[i] = c[0]; t[i + 1] = c[1]; t[i + 2] = c[2];
  }
  return t;
}

/** Beaucoup de fichiers .stl ont des normales à zéro : la surface n'aurait alors ni lumière ni hologramme. */
const normalesBonnes = g => { const n = g.attributes.normal; if (!n) return false; for (let i = 0; i < n.count; i += Math.max(1, n.count >> 6)) if (n.getX(i) || n.getY(i) || n.getZ(i)) return true; return false; };
/** Tout le modèle dans un seul repère : sommets, normales, triangles, et de quel maillage vient chacun. */
function aplatir(source, maxi = TRIANGLES_MAX) {
  source.updateMatrixWorld(true);
  const versLui = source.matrixWorld.clone().invert(), maillages = [], v = new THREE.Vector3(), m4 = new THREE.Matrix4(), m3 = new THREE.Matrix3();
  let ns = 0, ni = 0;
  source.traverse(m => {
    if (!m.isMesh || !m.visible || !m.geometry.attributes.position) return;
    const n = m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count; if (n < 3) return;
    maillages.push({ m, s0: ns, n: n - n % 3 }); ns += m.geometry.attributes.position.count; ni += n - n % 3;
  });
  if (!ni || ni / 3 > maxi) return null;
  const a = nom => maillages.some(({ m }) => m.geometry.attributes[nom]), positions = new Float32Array(ns * 3), normales = new Float32Array(ns * 3);
  const uv = a("uv") ? new Float32Array(ns * 2) : null, uv1 = a("uv1") ? new Float32Array(ns * 2) : null, couleurs = a("color") ? new Float32Array(ns * 3).fill(1) : null;
  const index = new Uint32Array(ni), matieres = new Uint16Array(ni / 3), materiaux = []; let k = 0;
  for (const { m, s0, n } of maillages) {
    const g = m.geometry, p = g.attributes.position, souple = m.isSkinnedMesh || (m.morphTargetInfluences || []).some(x => x), retourne = m.matrixWorld.determinant() < 0;
    if (!normalesBonnes(g)) g.computeVertexNormals();
    m4.multiplyMatrices(versLui, m.matrixWorld); m3.getNormalMatrix(m4);
    for (let i = 0; i < p.count; i++) {
      (souple ? m.getVertexPosition(i, v) : v.fromBufferAttribute(p, i)).applyMatrix4(m4); positions[3 * (s0 + i)] = v.x; positions[3 * (s0 + i) + 1] = v.y; positions[3 * (s0 + i) + 2] = v.z;
      v.fromBufferAttribute(g.attributes.normal, i).applyMatrix3(m3).normalize(); normales[3 * (s0 + i)] = v.x; normales[3 * (s0 + i) + 1] = v.y; normales[3 * (s0 + i) + 2] = v.z;
      for (const [t, nom] of [[uv, "uv"], [uv1, "uv1"]]) if (t && g.attributes[nom]) { t[2 * (s0 + i)] = g.attributes[nom].getX(i); t[2 * (s0 + i) + 1] = g.attributes[nom].getY(i); }
      if (couleurs && g.attributes.color) for (const [d, l] of ["getX", "getY", "getZ"].entries()) couleurs[3 * (s0 + i) + d] = g.attributes.color[l](i);
    }
    const groupes = Array.isArray(m.material) && g.groups.length ? g.groups : [{ start: 0, count: n, materialIndex: 0 }], liste = [m.material].flat();
    const rang = mat => { let r = materiaux.findIndex(x => x.mat === mat); if (r < 0) r = materiaux.push({ mat, noms: new Set() }) - 1; materiaux[r].noms.add(m.name || m.parent?.name || ""); return r; };
    for (const gr of groupes) {
      const r = rang(liste[gr.materialIndex] || liste[0]);
      for (let i = gr.start; i + 2 < Math.min(gr.start + gr.count, n); i += 3) {
        const s = [0, 1, 2].map(d => s0 + (g.index ? g.index.getX(i + d) : i + d)); if (retourne) [s[1], s[2]] = [s[2], s[1]];
        index[k] = s[0]; index[k + 1] = s[1]; index[k + 2] = s[2]; matieres[k / 3] = r; k += 3;
      }
    }
    if (souple) lisser(positions, normales, index, s0, p.count, k - n, k);
  }
  return { positions, normales, uv, uv1, couleurs, squelette: squeletteDe(maillages, versLui, ns), index: index.slice(0, k), matieres: matieres.slice(0, k / 3), materiaux, maillages: maillages.map(x => x.m) };
}
/** Les os d'un personnage articulé : leurs noms, leurs places, et lesquels tiennent chaque sommet. */
function squeletteDe(maillages, versLui, ns) {
  const os = [], quels = new Uint16Array(4 * ns), poids = new Float32Array(4 * ns); let tenus = 0;
  const rang = o => { let r = os.indexOf(o); if (r < 0) { if (o.parent?.isBone) rang(o.parent); r = os.push(o) - 1; } return r; };        // un os vient toujours après son parent
  for (const { m, s0 } of maillages) {
    const g = m.geometry.attributes; if (!m.isSkinnedMesh || !g.skinIndex || !g.skinWeight) continue; const r = m.skeleton.bones.map(rang);
    for (let i = 0; i < g.skinIndex.count; i++) { tenus++; for (let k = 0; k < 4; k++) { quels[4 * (s0 + i) + k] = r[g.skinIndex.getComponent(i, k)] || 0; poids[4 * (s0 + i) + k] = g.skinWeight.getComponent(i, k); } }
  }
  if (os.length < 12 || tenus < ns * .5) return null; const v = new THREE.Vector3();
  return { noms: os.map(o => o.name), parents: os.map(o => os.indexOf(o.parent)), places: os.map(o => v.setFromMatrixPosition(o.matrixWorld).applyMatrix4(versLui).toArray()), quels, poids };
}
/** Un personnage articulé est figé dans sa pose : ses normales sont recalculées sur la forme obtenue. */
function lisser(P, N, index, s0, n, de, a) {
  N.fill(0, 3 * s0, 3 * (s0 + n)); const u = new THREE.Vector3(), v = new THREE.Vector3(), w = new THREE.Vector3();
  for (let i = Math.max(0, de); i < a; i += 3) {
    const [x, y, z] = [index[i], index[i + 1], index[i + 2]]; u.fromArray(P, 3 * x); v.fromArray(P, 3 * y).sub(u); w.fromArray(P, 3 * z).sub(u); v.cross(w);
    for (const s of [x, y, z]) { N[3 * s] += v.x; N[3 * s + 1] += v.y; N[3 * s + 2] += v.z; }
  }
  for (let s = s0; s < s0 + n; s++) { u.fromArray(N, 3 * s).normalize().toArray(N, 3 * s); }
}

/**
 * Le même modèle, en pièces détachées. Renvoie un groupe dont chaque enfant est une pièce, ou null (rien à démonter, ou trop lourd).
 * `dejaPieces` : modèle créé par HAPPY, chaque maillage est déjà une pièce nommée.
 */
export async function demonter(source, { niveau = 0, dejaPieces = false, armure = false } = {}) {
  let d = aplatir(source), lourd = false; if (!d) { d = aplatir(source, 3000000); if (!d || d.maillages.length < 2 || d.maillages.length > 400) return null; lourd = dejaPieces = true; }        // trop lourd pour être analysé : ses propres maillages servent de pièces
  let piece, nombre; const corps = dejaPieces ? null : await chercherCorps(d, armure), infos = new Map();
  if (dejaPieces) {
    piece = new Uint16Array(d.index.length / 3); nombre = d.maillages.length; const debuts = []; let s = 0; for (const m of d.maillages) { debuts.push(s); s += m.geometry.attributes.position.count; }
    let r = 0; for (let t = 0; t < piece.length; t++) { while (r + 1 < debuts.length && d.index[3 * t] >= debuts[r + 1]) r++; piece[t] = r; }
  } else if (corps) {
    corps.pieces.forEach(p => infos.set(p.numero, p)); piece = Uint16Array.from(corps.piece, p => corps.pieces[p].numero); nombre = 10000 + corps.pieces.length;
    if (niveau > 0) {                                       // plus de pièces : chacune est recoupée selon ses creux et ses couleurs
      const f = await calculer({ positions: d.positions.slice(), index: d.index.slice(), matieres: d.matieres, teintes: teintesDe(d.index, d.uv, d.matieres, d.materiaux), niveau }), paires = new Map(), parPiece = new Map(); for (let t = 0; t < piece.length; t++) { const k = piece[t] * 1000 + f.piece[t]; paires.set(k, (paires.get(k) || 0) + 1); }
      for (const [k, n] of [...paires].sort((a, b) => b[1] - a[1])) { const p = Math.floor(k / 1000), l = parPiece.get(p) || new Map(); parPiece.set(p, l); l.set(k, l.size && n < 60 ? 0 : l.size); }
      const neuf = new Uint32Array(piece.length); for (let t = 0; t < piece.length; t++) { const l = parPiece.get(piece[t]); neuf[t] = l.size > 1 ? 1000 * (piece[t] + 1) + l.get(piece[t] * 1000 + f.piece[t]) : piece[t]; } piece = neuf; nombre += 1000 * niveau;
    }
  } else ({ piece, nombre } = await calculer({ positions: d.positions.slice(), index: d.index.slice(), matieres: d.matieres, teintes: teintesDe(d.index, d.uv, d.matieres, d.materiaux), niveau }));
  if (nombre < 2) return null;
  const groupe = new THREE.Group(), tri = new Map(); groupe.position.copy(source.position); groupe.quaternion.copy(source.quaternion); groupe.scale.copy(source.scale);
  for (let t = 0; t < piece.length; t++) { const p = piece[t]; let l = tri.get(p); if (!l) tri.set(p, l = new Map()); const m = d.matieres[t]; if (!l.has(m)) l.set(m, []); l.get(m).push(t); }
  const rangs = []; { let s = 0; for (const m of d.maillages) { rangs.push(s); s += m.geometry.attributes.position.count; } }
  const maillageDe = s => { let i = 0, j = rangs.length - 1; while (i < j) { const k = (i + j + 1) >> 1; if (rangs[k] <= s) i = k; else j = k - 1; } return i; };
  /** Le nom que l'auteur a donné au maillage d'où vient toute cette pièce ; vide si elle en réunit plusieurs. */
  const nomAuteur = l => { let r = -1; for (const t of l) { const k = maillageDe(d.index[3 * t]); if (r < 0) r = k; else if (r !== k) return ""; } const m = d.maillages[r]; return m?.name || m?.parent?.name || ""; };
  const total = { aire: 0 }, a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  for (const [numero, parMatiere] of [...tri].sort((x, y) => x[0] - y[0])) {
    const neuf = new Map(), ordre = [], idx = [], g = new THREE.BufferGeometry(), mats = []; let aire = 0;
    for (const [m, triangles] of parMatiere) {
      g.addGroup(idx.length, triangles.length * 3, mats.length); mats.push(d.materiaux[m].mat);
      for (const t of triangles) {
        for (let e = 0; e < 3; e++) { const s = d.index[3 * t + e]; let n = neuf.get(s); if (n === undefined) { neuf.set(s, n = ordre.length); ordre.push(s); } idx.push(n); }
        a.fromArray(d.positions, 3 * d.index[3 * t]); b.fromArray(d.positions, 3 * d.index[3 * t + 1]).sub(a); c.fromArray(d.positions, 3 * d.index[3 * t + 2]).sub(a); aire += b.cross(c).length() / 2;
      }
    }
    for (const [nom, table, n] of [["position", d.positions, 3], ["normal", d.normales, 3], ["uv", d.uv, 2], ["uv1", d.uv1, 2], ["color", d.couleurs, 3]]) {
      if (!table) continue; const x = new Float32Array(ordre.length * n); ordre.forEach((s, i) => { for (let k = 0; k < n; k++) x[n * i + k] = table[n * s + k]; }); g.setAttribute(nom, new THREE.BufferAttribute(x, n));
    }
    g.setIndex(idx); g.computeBoundingBox(); const centre = g.boundingBox.getCenter(new THREE.Vector3()); g.translate(-centre.x, -centre.y, -centre.z);
    const m = new THREE.Mesh(g, mats.length > 1 ? mats : mats[0]); m.position.copy(centre); m.name = `piece_${numero + 1}`;
    if (mats.length === 1) g.clearGroups();
    m.userData = { numero, aire, auteur: lourd ? nomAuteur(parMatiere.values().next().value) : dejaPieces || corps ? "" : nomAuteur([...parMatiere.values()].flat()), noms: dejaPieces ? [d.maillages[numero].name || d.maillages[numero].parent?.name || ""] : [...new Set([...parMatiere.keys()].flatMap(x => [...d.materiaux[x].noms, d.materiaux[x].mat.name]))].filter(Boolean).slice(0, 4) };
    if (corps) { m.userData.corps = infos.get(numero) || infos.get(Math.floor(numero / 1000) - 1); m.userData.noms = []; m.userData.auteur = ""; if (numero >= 1000) { m.userData.mere = Math.floor(numero / 1000) - 1; m.userData.nomBase = `piece_${m.userData.mere + 1}`; } }
    total.aire += aire; groupe.add(m);
  }
  for (const m of groupe.children) m.userData.part = m.userData.aire / (total.aire || 1);
  for (const m of d.maillages) m.geometry.dispose();
  groupe.userData.nombre = nombre; groupe.userData.corps = corps ? corps.avant : ""; return groupe;
}

/** Les pièces d'un groupe ; la surbrillance de la souris, posée à côté d'elles, n'en est pas une. */
export const piecesDe = groupe => groupe.children.filter(m => m.userData.numero != null);

/** Des morceaux que l'IA a reconnus comme n'en faisant qu'un sont soudés. `fusions` : listes de numéros ; la pièce garde le premier. */
export function souder(groupe, fusions) {
  for (const f of fusions || []) {
    const l = f.map(n => piecesDe(groupe).find(m => m.userData.numero === n)).filter(Boolean); if (l.length < 2) continue;
    const g = new THREE.BufferGeometry(), noms = Object.keys(l[0].geometry.attributes), idx = [], mats = []; let base = 0;
    for (const m of l) {
      const liste = [m.userData.original || m.material].flat(), ix = m.geometry.index.array, groupes = m.geometry.groups.length ? m.geometry.groups : [{ start: 0, count: ix.length, materialIndex: 0 }];
      for (const gr of groupes) { const mat = liste[gr.materialIndex] || liste[0]; let r = mats.indexOf(mat); if (r < 0) r = mats.push(mat) - 1; g.addGroup(idx.length, gr.count, r); for (let i = gr.start; i < gr.start + gr.count; i++) idx.push(base + ix[i]); }
      base += m.geometry.attributes.position.count;
    }
    for (const nom of noms) {
      const n = l[0].geometry.attributes[nom].itemSize, x = new Float32Array(base * n); let s = 0;
      for (const m of l) { const a = m.geometry.attributes[nom].array; x.set(a, s); if (nom === "position") for (let i = 0; i < a.length; i++) x[s + i] += (m.userData.eclatement?.base || m.position).getComponent(i % 3); s += a.length; }
      g.setAttribute(nom, new THREE.BufferAttribute(x, n));
    }
    g.setIndex(idx); g.computeBoundingBox(); const c = g.boundingBox.getCenter(new THREE.Vector3()); g.translate(-c.x, -c.y, -c.z); if (mats.length === 1) g.clearGroups();
    const m = new THREE.Mesh(g, mats.length > 1 ? mats : mats[0]); m.position.copy(c); m.name = l[0].name;
    m.userData = { numero: l[0].userData.numero, aire: l.reduce((s, x) => s + x.userData.aire, 0), part: l.reduce((s, x) => s + x.userData.part, 0), ...(l[0].userData.mere != null ? { mere: l[0].userData.mere, nomBase: l[0].userData.nomBase } : {}), auteur: "", noms: [...new Set(l.flatMap(x => x.userData.noms))].slice(0, 4) };
    for (const x of l) { groupe.remove(x); x.geometry.dispose(); } groupe.add(m);
  }
}

/** Les valeurs d'un attribut en nombres simples : certains fichiers les rangent en entiers, entrelacés. */
function enClair(a) {
  if (!a.isInterleavedBufferAttribute && !a.normalized && a.array instanceof Float32Array) return a;
  const x = new Float32Array(a.count * a.itemSize); for (let i = 0; i < a.count; i++) for (let k = 0; k < a.itemSize; k++) x[i * a.itemSize + k] = a.getComponent(i, k); return new THREE.BufferAttribute(x, a.itemSize);
}
/**
 * Une pièce reprise en gros plan et coupée plus finement : une main devient une paume et cinq doigts. Renvoie ses morceaux, ou [] si elle est d'un seul tenant.
 * Leur numéro vient du sien : la même pièce donne toujours les mêmes numéros.
 */
export async function detailler(groupe, m) {
  const g = m.geometry, mats = [m.userData.original || m.material].flat(), index = Uint32Array.from(g.index.array), place = m.userData.eclatement?.base || m.position, nt = index.length / 3, matieres = new Uint16Array(nt), u = m.userData, A = Object.fromEntries(Object.entries(g.attributes).map(([nom, a]) => [nom, enClair(a)]));
  for (const gr of g.groups) matieres.fill(gr.materialIndex, gr.start / 3, (gr.start + gr.count) / 3);
  const { piece, nombre } = await calculer({ positions: A.position.array.slice(), index: index.slice(), matieres, teintes: teintesDe(index, A.uv?.array, matieres, mats), niveau: "detail" });
  if (nombre < 2 || m.parent !== groupe) return [];
  const neuves = [];
  for (let n = 0; n < nombre; n++) {
    const neuf = new Map(), ordre = [], idx = [], ng = new THREE.BufferGeometry(), siens = [];
    for (let k = 0; k < mats.length; k++) {
      const debut = idx.length; for (let t = 0; t < nt; t++) if (piece[t] === n && matieres[t] === k) for (let e = 0; e < 3; e++) { const s = index[3 * t + e]; let i = neuf.get(s); if (i === undefined) { neuf.set(s, i = ordre.length); ordre.push(s); } idx.push(i); }
      if (idx.length > debut) { ng.addGroup(debut, idx.length - debut, siens.length); siens.push(mats[k]); }
    }
    if (!idx.length) continue;
    for (const [nom, a] of Object.entries(A)) { const x = new Float32Array(ordre.length * a.itemSize); ordre.forEach((s, i) => { for (let k = 0; k < a.itemSize; k++) x[i * a.itemSize + k] = a.array[s * a.itemSize + k]; }); ng.setAttribute(nom, new THREE.BufferAttribute(x, a.itemSize)); }
    ng.setIndex(idx); ng.computeBoundingBox(); const c = ng.boundingBox.getCenter(new THREE.Vector3()); ng.translate(-c.x, -c.y, -c.z); if (siens.length === 1) ng.clearGroups();
    const p = new THREE.Mesh(ng, siens.length > 1 ? siens : siens[0]); p.quaternion.copy(m.quaternion); p.scale.copy(m.scale); p.position.copy(c.multiply(m.scale).applyQuaternion(m.quaternion)).add(place); p.name = `${m.name}_${n + 1}`;
    let aire = 0; const a = new THREE.Vector3(), b = new THREE.Vector3(), d = new THREE.Vector3(), P = ng.attributes.position; for (let i = 0; i < idx.length; i += 3) { a.fromBufferAttribute(P, idx[i]); b.fromBufferAttribute(P, idx[i + 1]).sub(a); d.fromBufferAttribute(P, idx[i + 2]).sub(a); aire += b.cross(d).length() / 2; }
    p.userData = { numero: 1000 * (u.numero + 1) + n, mere: u.numero, nomBase: m.name, aire, part: 0, auteur: "", noms: u.noms || [], ...(u.corps ? { corps: u.corps } : {}) }; neuves.push(p);
  }
  if (neuves.length < 2) return [];
  const somme = neuves.reduce((s, p) => s + p.userData.aire, 0) || 1; for (const p of neuves) p.userData.part = (u.part || 0) * p.userData.aire / somme;
  groupe.remove(m); g.dispose(); for (const p of neuves) groupe.add(p); return neuves;
}

/** Où accrocher l'étiquette : des points pris sur la pièce même ; on garde celui qui regarde le mieux la caméra, un peu à l'écart des bords. */
export function pointsDe(m) {
  if (m.userData.points) return m.userData.points;
  const p = m.geometry.attributes.position, n = m.geometry.attributes.normal, ix = m.geometry.index, nt = Math.floor((ix ? ix.count : p.count) / 3), points = [], a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), q = new THREE.Vector3();
  const aires = new Float32Array(nt); let s = 0;
  for (let t = 0; t < nt; t++) { const [i, j, k] = [0, 1, 2].map(d => ix ? ix.getX(3 * t + d) : 3 * t + d); a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, j).sub(a); c.fromBufferAttribute(p, k).sub(a); aires[t] = s += b.cross(c).length(); }
  for (let e = 0, t = 0; e < 48 && s > 0; e++) {                       // répartis selon la surface, pas selon le nombre de triangles
    const cible = (e + .5) / 48 * s; while (t < nt - 1 && aires[t] < cible) t++;
    const [i, j, k] = [0, 1, 2].map(d => ix ? ix.getX(3 * t + d) : 3 * t + d); a.fromBufferAttribute(p, i).add(b.fromBufferAttribute(p, j)).add(c.fromBufferAttribute(p, k)).divideScalar(3);
    if (n) q.fromBufferAttribute(n, i); else q.set(0, 0, 1); points.push({ p: a.clone(), n: q.clone(), d: 0 });
  }
  const milieu = points.reduce((x, y) => x.add(y.p), new THREE.Vector3()).divideScalar(points.length || 1), grand = Math.max(...points.map(x => x.p.distanceTo(milieu)), 1e-9);
  for (const x of points) x.d = x.p.distanceTo(milieu) / grand;
  return m.userData.points = points;
}
const _n = new THREE.Vector3(), _p = new THREE.Vector3(), _v = new THREE.Vector3(), _m3 = new THREE.Matrix3();
export function ancre(m, camera, cible) {
  const points = pointsDe(m); if (!points.length) return m.getWorldPosition(cible);
  _m3.getNormalMatrix(m.matrixWorld); let mieux = -Infinity;
  for (const x of points) {
    _p.copy(x.p).applyMatrix4(m.matrixWorld); _n.copy(x.n).applyMatrix3(_m3).normalize(); _v.copy(camera.position).sub(_p).normalize();
    const note = _n.dot(_v) - x.d * .7 + (x === m.userData.ancrePrise ? .25 : 0); if (note > mieux) { mieux = note; cible.copy(_p); m.userData.ancreNeuve = x; }        // le point ne saute pas d'un endroit à l'autre
  }
  m.userData.ancrePrise = m.userData.ancreNeuve; return cible;
}

/** Ce qu'on peut dire de chaque pièce sans la reconnaître : sa place, sa taille, les noms laissés par l'auteur. */
export function decrire(groupe, pieces = piecesDe(groupe)) {
  const b = new THREE.Box3(); groupe.updateMatrixWorld(true); for (const m of pieces) b.expandByObject(m);
  const versLui = groupe.matrixWorld.clone().invert(); b.applyMatrix4(versLui); const c = b.getCenter(new THREE.Vector3()), t = b.getSize(new THREE.Vector3());
  const total = pieces.reduce((s, m) => s + m.userData.part, 0) || 1;
  return pieces.map(m => {
    const p = m.userData.eclatement?.base || m.position, s = m.geometry.boundingBox || (m.geometry.computeBoundingBox(), m.geometry.boundingBox), r = x => Math.round(x * 100) / 100, k = Math.max(t.x, t.y, t.z) || 1;
    return { n: m.userData.mere != null ? m.userData.numero % 1000 : m.userData.numero, x: r((p.x - c.x) / (t.x || 1) * 2), y: r((p.y - c.y) / (t.y || 1) * 2), z: r((p.z - c.z) / (t.z || 1) * 2),
      taille: [r((s.max.x - s.min.x) / k), r((s.max.y - s.min.y) / k), r((s.max.z - s.min.z) / k)], part: Math.round(m.userData.part / total * 1000) / 10, noms: m.userData.noms, boite: [...s.min.clone().add(p).sub(c).divideScalar(k).toArray(), ...s.max.clone().add(p).sub(c).divideScalar(k).toArray()].map(r) };
  });
}

const VUES = [["A", [0, .12, 1]], ["B", [0, .12, -1]], ["C", [-1, .12, 0]], ["D", [1, .12, 0]], ["E", [.6, .9, .8]]];
/** La planche pour l'IA : cinq vues, en haut le modèle tel quel, en bas ses pièces en couleurs, numérotées à l'endroit où on les voit. */
export function planche(rendu, groupe, pieces = piecesDe(groupe), C = 440) {
  const L = pieces, autres = groupe.children.filter(m => !L.includes(m)).map(m => [m, m.visible]), parent = groupe.parent, avant = [groupe.position.clone(), groupe.quaternion.clone(), groupe.scale.clone()], mats = L.map(m => m.material), visibles = L.map(m => m.visible), places = L.map(m => m.position.clone());
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x3a4048); scene.add(groupe, new THREE.HemisphereLight(0xffffff, 0x777777, 2.6)); const soleil = new THREE.DirectionalLight(0xffffff, 2.2); scene.add(soleil);
  groupe.position.set(0, 0, 0); groupe.quaternion.identity(); groupe.scale.setScalar(1); for (const [m] of autres) m.visible = false;
  L.forEach(m => { m.visible = true; if (m.userData.eclatement) m.position.copy(m.userData.eclatement.base); for (const e of m.children) e.visible = false; }); groupe.updateMatrixWorld(true);
  const boite = new THREE.Box3(); for (const m of L) boite.expandByObject(m); const centre = boite.getCenter(new THREE.Vector3()), R = boite.getSize(new THREE.Vector3()).length() / 2 || 1, camera = new THREE.OrthographicCamera(-R, R, R, -R, R * .1, R * 10);
  const cible = new THREE.WebGLRenderTarget(C, C, { samples: 0 }), px = new Uint8Array(C * C * 4), ancienne = rendu.getRenderTarget(), ton = rendu.toneMapping, sortie = document.createElement("canvas");
  sortie.width = C * VUES.length; sortie.height = C * 2; const g = sortie.getContext("2d");
  const mates = new Map(), mat = x => { if (Array.isArray(x)) return x.map(mat); if (!mates.has(x)) mates.set(x, new THREE.MeshLambertMaterial({ map: x.map || null, color: x.color || 0xffffff, side: THREE.DoubleSide, vertexColors: !!x.vertexColors, transparent: x.transparent, opacity: Math.max(x.opacity ?? 1, .35), alphaTest: x.alphaTest || 0 })); return mates.get(x); };       // un métal sans décor à refléter serait noir
  const couleurs = L.map((m, i) => new THREE.Color().setHSL(i * .618034 % 1, .7, [.42, .58, .72][i % 3])), plats = L.map((m, i) => new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB((i + 1) / 255, 0, 0, THREE.LinearSRGBColorSpace), side: THREE.DoubleSide })), vus = new Set();
  const lire = srgb => { rendu.setRenderTarget(cible); rendu.render(scene, camera); rendu.readRenderTargetPixels(cible, 0, 0, C, C, px); if (!srgb) return; const im = new ImageData(C, C); for (let y = 0; y < C; y++) for (let x = 0; x < C; x++) { const i = ((C - 1 - y) * C + x) * 4, j = (y * C + x) * 4; for (let d = 0; d < 3; d++) im.data[j + d] = Math.round(255 * Math.pow(px[i + d] / 255, 1 / 2.2)); im.data[j + 3] = 255; } return im; };
  try {
    rendu.toneMapping = THREE.NoToneMapping;
    VUES.forEach(([nom, d], v) => {
      camera.position.copy(centre).addScaledVector(new THREE.Vector3(...d).normalize(), 4 * R); camera.lookAt(centre); camera.zoom = 1; camera.updateProjectionMatrix(); camera.updateMatrixWorld();
      let l = 0, h = 0; for (let i = 0; i < 8; i++) { const p = new THREE.Vector3(i & 1 ? boite.max.x : boite.min.x, i & 2 ? boite.max.y : boite.min.y, i & 4 ? boite.max.z : boite.min.z).project(camera); l = Math.max(l, Math.abs(p.x), Math.abs(p.y)); }
      camera.zoom = .94 / (l || 1); camera.updateProjectionMatrix(); soleil.position.copy(camera.position).add(new THREE.Vector3(R, 2 * R, 0)); soleil.target.position.copy(centre); soleil.target.updateMatrixWorld();
      L.forEach((m, i) => { m.material = mat(m.userData.original || mats[i]); }); g.putImageData(lire(true), v * C, 0);
      L.forEach((m, i) => { m.material = plats[i]; }); scene.background = null; lire(false); scene.background = new THREE.Color(0x3a4048);
      const im = new ImageData(C, C), vu = L.map(() => ({ n: 0, x: 0, y: 0 })), qui = new Uint8Array(C * C);
      for (let y = 0; y < C; y++) for (let x = 0; x < C; x++) { const i = ((C - 1 - y) * C + x) * 4, j = y * C + x, q = px[i + 3] ? px[i] : 0; qui[j] = q; if (q) { const u = vu[q - 1]; if (u) { u.n++; u.x += x; u.y += y; } } }
      for (let y = 0; y < C; y++) for (let x = 0; x < C; x++) { const j = y * C + x, q = qui[j], bord = q && ((x && qui[j - 1] !== q) || (y && qui[j - C] !== q)), c = q ? couleurs[q - 1] : null; im.data.set(c && !bord ? [c.r * 255, c.g * 255, c.b * 255, 255] : [22, 26, 32, 255], j * 4); }
      g.putImageData(im, v * C, C);
      g.font = "bold 17px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.lineWidth = 4; g.strokeStyle = "#000"; g.fillStyle = "#fff";
      vu.forEach((u, i) => {
        if (u.n < C * C * .0006) return; const mx = u.x / u.n, my = u.y / u.n; let bx = 0, by = 0, d = Infinity;
        for (let y = 0; y < C; y += 2) for (let x = 0; x < C; x += 2) if (qui[y * C + x] === i + 1) { const e = (x - mx) ** 2 + (y - my) ** 2; if (e < d) { d = e; bx = x; by = y; } }
        vus.add(i); const n = String((L[i].userData.mere != null ? L[i].userData.numero % 1000 : L[i].userData.numero) + 1), X = v * C + Math.max(12, Math.min(C - 12, bx)), Y = C + Math.max(12, Math.min(C - 12, by)); g.strokeText(n, X, Y); g.fillText(n, X, Y);
      });
      for (const y of [0, C]) { g.fillStyle = "#ffd34d"; g.font = "bold 24px sans-serif"; g.textAlign = "left"; g.strokeText(nom, v * C + 8, y + 20); g.fillText(nom, v * C + 8, y + 20); g.fillStyle = "#fff"; }
    });
  } finally {
    rendu.setRenderTarget(ancienne); rendu.toneMapping = ton; cible.dispose(); plats.forEach(m => m.dispose()); mates.forEach(m => m.dispose()); scene.remove(groupe); for (const [m, v] of autres) m.visible = v;
    L.forEach((m, i) => { m.material = mats[i]; m.visible = visibles[i]; m.position.copy(places[i]); for (const e of m.children) e.visible = true; });
    groupe.position.copy(avant[0]); groupe.quaternion.copy(avant[1]); groupe.scale.copy(avant[2]); if (parent) parent.add(groupe);
  }
  return { image: sortie.toDataURL("image/jpeg", .84), vues: vus.size };
}
