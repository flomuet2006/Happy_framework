// H.A.P.P.Y. — Les marqueurs de la tablette hologramme : leurs dessins et leur place. Commun à la recherche (PC), à la feuille imprimée et au téléphone.

// Des dessins AprilTag 36h11 (les numéros 0 à 3), très différents les uns des autres : 0 et 1 sur la feuille, 2 et 3 sur le téléphone (gauche, droite).
export const CODES = [0xd5d628584, 0xd97f18b49, 0xdd280910e, 0xe479e9c98];

/** Ce qu'on tient devant la webcam. `marques` : le coin haut gauche de chaque marqueur ; `ecran` : où l'écran de HAPPY s'affiche. */
export const SUPPORTS = {
  // en millimètres, une feuille A4 couchée ; le bas reste libre pour les mains, et l'écran déborde un peu : le papier ne dépasse pas aux coins
  feuille: { l: 297, h: 210, marque: 64, marques: { 0: [20, 60], 1: [213, 60] }, ecran: { x: -4, y: -4, l: 305, h: 188 }, calme: 1 },
  // un téléphone couché, deux fois plus large que haut : trop petit pour y lire, l'écran s'affiche donc en grand, tout autour de lui
  telephone: { l: 200, h: 100, marque: 78, marques: { 2: [7, 11], 3: [115, 11] }, ecran: { x: -60, y: -64, l: 320, h: 198.4 }, calme: 0.6 },
};

/** Le motif d'un marqueur : 8 × 8 cases, 1 = noir (le bord compris). */
export function motif(n) {
  const bits = CODES[n].toString(2).padStart(36, "0");
  return Array.from({ length: 8 }, (_, y) => Array.from({ length: 8 }, (_, x) => x % 7 && y % 7 ? +(bits[(y - 1) * 6 + x - 1] === "0") : 1));
}
/** Le même, en SVG : les cases blanches par-dessus un carré noir, aux unités du support. */
export function dessinMarque(n, x, y, cote, clair = "#fff") {
  const c = cote / 8, b = c / 200; let s = `<rect x="${x}" y="${y}" width="${cote}" height="${cote}" fill="#000"/>`;
  motif(n).forEach((r, j) => r.forEach((noir, i) => { if (!noir) s += `<rect x="${x + i * c - b}" y="${y + j * c - b}" width="${c + 2 * b}" height="${c + 2 * b}" fill="${clair}"/>`; }));
  return s;
}
