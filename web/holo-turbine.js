// H.A.P.P.Y. — le réacteur d'avion de l'atelier (« Montre-moi la turbine »), dessiné en code : un réacteur double flux
// générique, sans marque. Une grande soufflante aux aubes vrillées, trois étages basse pression, sept étages haute pression,
// la chambre de combustion et ses injecteurs, cinq étages de turbine. Axe Z, l'entrée d'air devant ; il s'ouvre le long de son axe.
import * as THREE from "./vendor/three.module.min.js";
const CYAN = 0x5ad8ff, OR = 0xffc247, VERT = 0x3fe0b0, BLANC = 0xffffff, TOUR = Math.PI * 2;

/** Une pièce de révolution. `profil` : [rayon, z]… ; `de` et `part` (0 à 1) : le morceau de tour gardé. */
const tour = (profil, faces = 72, de = 0, part = 1) => new THREE.LatheGeometry(profil.map(([r, z]) => new THREE.Vector2(r, z)), faces, de * TOUR, part * TOUR).rotateX(Math.PI / 2);
/** Le profil d'un disque ou d'un anneau, fermé : du rayon a au rayon b, épais de e. */
const anneau = (a, b, e) => [[a, -e / 2], [b, -e / 2], [b, e / 2], [a, e / 2], [a, -e / 2]];

/** `n` aubes en une seule géométrie : profil d'aile, vrillées du pied à la tête, courbées en flèche. */
function aubes(n, { pied, tete, corde, corde2 = corde, angle, angle2 = angle, fleche = 0, epais = .1, pas = 5, bord = 4 }) {
  const pos = [], idx = [], coupe = [];
  for (let j = 0; j <= bord; j++) coupe.push([j / bord, 1]);
  for (let j = bord - 1; j > 0; j--) coupe.push([j / bord, -1]);
  const m = coupe.length;
  for (let k = 0; k < n; k++) {
    const t = k / n * TOUR, c = Math.cos(t), s = Math.sin(t), d = pos.length / 3;
    for (let i = 0; i <= pas; i++) {
      const h = i / pas, r = pied + (tete - pied) * h, l = corde + (corde2 - corde) * h, a = angle + (angle2 - angle) * h, f = fleche * h * h;
      for (const [u, cote] of coupe) {
        const x = (u - .5) * l, y = l * (.1 * Math.sin(Math.PI * u) + cote * epais * .5 * Math.sin(Math.PI * Math.pow(u, .6)));        // cambrée, plus épaisse devant
        const v = x * Math.sin(a) + y * Math.cos(a) + f, z = -x * Math.cos(a) + y * Math.sin(a);
        pos.push(r * c - v * s, r * s + v * c, z);
      }
      if (i) for (let j = 0; j < m; j++) { const p = d + (i - 1) * m + j, q = d + (i - 1) * m + (j + 1) % m; idx.push(p, q, p + m, q, q + m, p + m); }
    }
    const bout = d + pas * m; for (let j = 1; j < m - 1; j++) idx.push(bout, bout + j, bout + j + 1);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}

/** @param trait (couleur, opacité) → matière ; @param piece (groupe, géométrie, matière, place, écart, vitesse) → la pièce posée */
export function creerTurbine(trait, piece) {
  const g = new THREE.Group();
  const lot = (...l) => { const o = new THREE.Group(); for (const [geo, couleur, opacite = .8, aretes] of l) { const m = new THREE.Mesh(geo, trait(couleur, opacite)); m.userData.traitAretes = aretes; o.add(m); } return o; };
  const pose = (o, z, vers, vitesse = 0, y = 0) => piece(g, o, null, [0, 0, z], [0, y, vers], vitesse);
  const tuyau = (points, r, couleur) => [new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p))), 40, r, 7), couleur];

  // l'ogive et sa spirale blanche, celle qu'on voit tourner sur les avions
  const spirale = Array.from({ length: 26 }, (_, i) => { const h = i / 25, r = .086 * Math.sqrt(h), a = h * 7.5; return [Math.cos(a) * r, Math.sin(a) * r, .13 * (1 - h) + .004]; });
  const ogive = Array.from({ length: 13 }, (_, i) => [.088 * Math.sqrt(1 - i / 12), .13 * i / 12]);
  pose(lot([tour(ogive, 40), CYAN], tuyau(spirale, .0055, BLANC)), .4, 1.42, 2.2);
  pose(lot([aubes(22, { pied: .085, tete: .352, corde: .1, corde2: .15, angle: .5, angle2: 1.08, fleche: .05, epais: .085, pas: 8, bord: 5 }), CYAN], [tour(anneau(.03, .084, .08), 48), CYAN]), .36, 1.06, 2.2);
  pose(lot([tour([[.372, -.02], [.362, .06], [.378, .1], [.402, .11], [.424, .09], [.434, .03], [.436, -.02]]), OR, .8, .2]), .47, 1.0);                         // la lèvre d'entrée d'air
  // la nacelle : deux capots transparents, qui se soulèvent
  const capot = moitie => { const de = moitie ? .5 : 0, m = [];
    m.push([tour([[.372, .45], [.366, .3], [.37, .1], [.36, -.12], [.392, -.14], [.428, .08], [.442, .28], [.436, .45]], 60, de + .25, .5), CYAN, .3]);
    for (const [r, z] of [[.4365, .44], [.4425, .28], [.4295, .09], [.395, -.13]]) m.push([tour(anneau(r, r + .003, .004), 60, de + .25, .5), CYAN]);
    return lot(...m); };
  pose(capot(0), 0, .42, 0, .7); pose(capot(1), 0, .1, 0, -.1);
  // derrière la soufflante : les aubes fixes, qui redressent l'air
  pose(lot([aubes(38, { pied: .212, tete: .362, corde: .085, angle: .28, epais: .1 }), VERT], [tour(anneau(.2, .212, .1), 72), CYAN], [tour(anneau(.36, .37, .09), 72), CYAN]), .2, .78);
  // le compresseur : basse pression, puis haute pression, de plus en plus serré
  const etage = (n, moyeu, bout, corde, couleur, angle = .75) => lot([aubes(n, { pied: moyeu, tete: bout, corde, angle, angle2: angle + .25, epais: .13, pas: 2, bord: 3 }), couleur, .8, .1], [tour(anneau(.035, moyeu, corde * .62), 56), CYAN, .8, .25]);
  [[.198, .125, .145], [.188, .122, .09], [.178, .118, .035]].forEach(([bout, moyeu, z], i) => pose(etage(34 + i * 4, moyeu, bout, .045, CYAN), z, .62 - i * .13, 2.2));
  [.16, .153, .146, .14, .134, .129, .125].forEach((bout, i) => pose(etage(38 + i * 4, .098 + i * .001, bout, .03, i % 2 ? VERT : CYAN), -.02 - i * .03, .2 - i * .085, 3.4));
  // la chambre de combustion : un anneau d'or, ses injecteurs, et le feu dedans
  const flammes = Array.from({ length: 18 }, (_, i) => { const a = i / 18 * TOUR; return [new THREE.SphereGeometry(.0135, 10, 8).scale(1, 1, 2.1).translate(Math.cos(a) * .108, Math.sin(a) * .108, 0), OR]; });
  const buses = Array.from({ length: 18 }, (_, i) => { const a = i / 18 * TOUR, c = Math.cos(a), s = Math.sin(a); return tuyau([[c * .19, s * .19, .075], [c * .168, s * .168, .08], [c * .125, s * .125, .07], [c * .11, s * .11, .035]], .0042, CYAN); });
  pose(lot([tour([[.082, .06], [.074, .02], [.076, -.06], [.09, -.075]], 60), OR], [tour([[.132, .06], [.148, .03], [.148, -.03], [.128, -.075]], 60, .06, .72), OR], ...flammes), -.3, -.46);
  pose(lot([tour(anneau(.186, .194, .012), 60), CYAN], ...buses), -.3, -.3);
  // la turbine : un étage haute pression, quatre étages basse pression qui s'évasent
  pose(etage(46, .1, .143, .034, OR, -.7), -.4, -.64, 3.4);
  [.15, .163, .176, .188].forEach((bout, i) => pose(etage(44 + i * 4, .098, bout, .038, i % 2 ? VERT : OR, -.65), -.45 - i * .045, -.74 - i * .11, 2.2));
  // l'arrière : le carter, la tuyère dentelée et le cône
  const dents = (r1, r2, z1, z2, n, creux) => { const t = tour(Array.from({ length: 9 }, (_, i) => [r1 + (r2 - r1) * i / 8, z1 + (z2 - z1) * i / 8]), n * 8), p = t.attributes.position;
    for (let i = 0; i < p.count; i++) { const h = (p.getZ(i) - z1) / (z2 - z1); if (h > .7) p.setZ(i, p.getZ(i) + (h - .7) / .3 * creux * Math.abs((Math.atan2(p.getY(i), p.getX(i)) / TOUR * n % 1 + 1) % 1 - .5) * 2); } t.computeVertexNormals(); return t; };
  pose(lot([dents(.2, .158, 0, -.17, 14, .035), CYAN], [tour(anneau(.196, .206, .014)), OR]), -.63, -1.2);
  pose(lot([tour([[.1, .02], [.1, 0], [.088, -.09], [.055, -.19], [.012, -.26], [0, -.265]], 48), OR]), -.64, -1.5);
  // les deux arbres, et les conduites qui courent autour du corps
  pose(lot([tour(anneau(.018, .026, 1.06), 24), BLANC], [tour(anneau(.028, .034, .42), 24), VERT]), -.14, -.12);
  const conduites = Array.from({ length: 9 }, (_, i) => { const a = i / 9 * TOUR + .2, b = a + (i % 2 ? .5 : -.35), P = (r, w, z) => [Math.cos(w) * r, Math.sin(w) * r, z];
    return tuyau([P(.212, a, .1), P(.206, a, -.02), P(.19, (a + b) / 2, -.12), P(.186, b, -.26), P(.196, b, -.42), P(.208, b, -.56)], i % 3 ? .0045 : .007, i % 3 ? CYAN : OR); });
  pose(lot([tour([[.206, .11], [.2, 0], [.18, -.14], [.176, -.3], [.192, -.45], [.202, -.6]], 60, .1, .8), CYAN, .3], ...conduites), 0, -.1, 0, -.02);
  g.rotation.x = .14; g.scale.setScalar(.78);
  return g;
}
export const NOMS_TURBINE = ["", "Soufflante", "Entrée d'air", "Nacelle", "", "Aubes fixes", "Compresseur", "", "", "Compresseur haute pression", "", "", "", "", "", "", "Chambre de combustion", "Injecteurs", "Turbine", "", "", "Turbine basse pression", "", "Tuyère", "", "Arbre"];
