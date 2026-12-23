// Une couleur du thème (#hex, rgb(), nom…) avec une transparence, pour les dessins en canvas : rgba("#5ad8ff", .3)
const toile = document.createElement("canvas").getContext("2d"), memo = new Map();
export function rgba(couleur, a) {
  const cle = couleur + "|" + a; let r = memo.get(cle); if (r) return r;
  toile.fillStyle = "#000"; toile.fillStyle = couleur; const v = toile.fillStyle;
  const [R, G, B] = v[0] === "#" ? [1, 3, 5].map(i => parseInt(v.slice(i, i + 2), 16)) : (v.match(/[\d.]+/g) || [0, 0, 0]).map(Number);
  if (memo.size > 500) memo.clear();
  memo.set(cle, r = `rgba(${R},${G},${B},${a})`); return r;
}
