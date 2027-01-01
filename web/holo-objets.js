// H.A.P.P.Y. — Les modèles dessinés en code (réacteur, moteur, satellite…), chacun avec sa vue éclatée, et leur habit d'hologramme.
// Partagés par l'hologramme du PC (hologramme.js) et la page 3D du téléphone (m/m-3d.js).
import * as THREE from "./vendor/three.module.min.js";
import { surfaceHolo } from "./holo-modele.js";
import { creerTurbine, NOMS_TURBINE } from "./holo-turbine.js";

export const additif = (c = 0x5ad8ff, o = 0.5) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
export const trait = (c = 0x5ad8ff, o = 0.6) => new THREE.MeshBasicMaterial({ color: c, wireframe: true, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false });
export function piece(g, geo, mat, pos = [0, 0, 0], ecart = [0, 0, 0], tourne = 0, axe = "z") {
  const m = geo.isObject3D ? geo : new THREE.Mesh(geo, mat); m.position.set(...pos);
  m.userData = { base: new THREE.Vector3(...pos), ecart: new THREE.Vector3(...ecart), tourne, axe }; g.add(m); return m;
}
function objetReacteur() {
  const g = new THREE.Group();
  piece(g, new THREE.IcosahedronGeometry(0.09, 2), trait(0xffffff, 0.9), [0, 0, 0], [0, 0, 0.55], 0.8, "y");        // cœur
  piece(g, new THREE.TorusGeometry(0.15, 0.018, 8, 60), trait(0xffc247, 0.8), [0, 0, 0], [0, 0, 0.3], -1.4);
  piece(g, new THREE.TorusGeometry(0.27, 0.012, 8, 90), trait(), [0, 0, -0.03], [0, 0, 0.05], 0.7);
  piece(g, new THREE.TorusGeometry(0.4, 0.035, 10, 100), trait(0x5ad8ff, 0.4), [0, 0, -0.06], [0, 0, -0.45]);        // carter
  for (let i = 0; i < 8; i++) {                                                                                      // bobines
    const a = i / 8 * Math.PI * 2, c = Math.cos(a), s = Math.sin(a);
    piece(g, new THREE.BoxGeometry(0.1, 0.07, 0.07, 3, 3, 3), trait(0x3fe0b0, 0.7), [c * 0.33, s * 0.33, 0], [c * 0.28, s * 0.28, -0.15]).rotation.z = a;
  }
  return g;
}
function objetDrone() {
  const g = new THREE.Group();
  piece(g, new THREE.BoxGeometry(0.24, 0.07, 0.24, 4, 2, 4), trait());                                               // châssis
  piece(g, new THREE.SphereGeometry(0.085, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), trait(0x5ad8ff, 0.5), [0, 0.04, 0], [0, 0.32, 0]);   // capot
  piece(g, new THREE.BoxGeometry(0.15, 0.04, 0.1, 3, 1, 2), trait(0xffc247, 0.8), [0, -0.06, 0], [0, -0.26, 0]);      // batterie
  piece(g, new THREE.SphereGeometry(0.045, 10, 8), trait(0xffffff, 0.8), [0, -0.03, 0.14], [0, -0.05, 0.3]);          // caméra
  for (const [x, z] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) {
    piece(g, new THREE.BoxGeometry(0.28, 0.022, 0.035, 8, 1, 1), trait(), [x * 0.17, 0, z * 0.17], [x * 0.1, 0, z * 0.1]).rotation.y = -Math.atan2(z, x);   // bras
    piece(g, new THREE.CylinderGeometry(0.036, 0.036, 0.07, 10), trait(0x3fe0b0, 0.8), [x * 0.27, 0.02, z * 0.27], [x * 0.24, 0, z * 0.24]);               // moteur
    piece(g, new THREE.BoxGeometry(0.24, 0.006, 0.026, 8, 1, 1), trait(0xffffff, 0.7), [x * 0.27, 0.07, z * 0.27], [x * 0.24, 0.26, z * 0.24], x * z * 14, "y"); // hélice
  }
  g.rotation.x = 0.45;
  return g;
}
const objetTurbine = () => creerTurbine(trait, piece);
function objetSatellite() {              // satellite d'observation (design générique)
  const g = new THREE.Group();
  piece(g, new THREE.BoxGeometry(0.24, 0.24, 0.34, 3, 3, 4), trait(0x5ad8ff, 0.7), [0, 0, 0], [0, 0, 0]);                              // corps
  piece(g, new THREE.IcosahedronGeometry(0.06, 1), trait(0xffffff, 0.85), [0, 0, 0], [0, 0, 0], 1.0, "y");                            // calculateur
  for (const s of [1, -1]) {
    piece(g, new THREE.BoxGeometry(0.2, 0.012, 0.012), trait(0xffffff, 0.7), [s * 0.22, 0, 0], [s * 0.12, 0, 0]);                        // mât
    piece(g, new THREE.BoxGeometry(0.46, 0.008, 0.26, 10, 1, 5), trait(0x5ad8ff, 0.75), [s * 0.55, 0, 0], [s * 0.4, 0, 0]).userData.matiere = "solaire";             // panneau solaire
  }
  piece(g, new THREE.SphereGeometry(0.13, 18, 8, 0, Math.PI * 2, 0, Math.PI / 2).rotateX(Math.PI / 2), trait(0xffc247, 0.8), [0, 0.1, 0.24], [0, 0.22, 0.3]);   // antenne
  piece(g, new THREE.CylinderGeometry(0.035, 0.05, 0.12, 12).rotateX(Math.PI / 2), trait(0x3fe0b0, 0.85), [0, -0.05, 0.25], [0, -0.2, 0.3]);                  // objectif
  piece(g, new THREE.TorusGeometry(0.1, 0.014, 8, 40), trait(0x3fe0b0, 0.7), [0, 0, -0.22], [0, 0, -0.4], 1.5, "z");                  // propulseur
  g.rotation.set(0.35, -0.5, 0); g.scale.setScalar(0.72);
  return g;
}
function objetBras() {                   // bras robotique industriel (design générique)
  const g = new THREE.Group(), seg = (w, h) => new THREE.BoxGeometry(w, h, w, 2, 4, 2);
  piece(g, new THREE.CylinderGeometry(0.2, 0.22, 0.06, 28), trait(0x5ad8ff, 0.5), [0, -0.5, 0], [0, -0.15, 0]);                       // socle
  piece(g, new THREE.CylinderGeometry(0.1, 0.12, 0.14, 20), trait(0xffc247, 0.8), [0, -0.4, 0], [0, -0.05, 0], 0.7, "y");             // tourelle
  piece(g, seg(0.09, 0.4), trait(), [0, -0.13, 0], [0, 0.0, 0]);                                                                       // bras
  piece(g, new THREE.SphereGeometry(0.07, 14, 10), trait(0xffffff, 0.8), [0, 0.09, 0], [0, 0.08, 0]);                                  // coude
  const av = new THREE.Mesh(seg(0.075, 0.36), trait()); av.rotation.z = -1.0;
  piece(g, av, null, [0.15, 0.2, 0], [0.18, 0.14, 0]);                                                                                 // avant-bras
  piece(g, new THREE.SphereGeometry(0.055, 12, 8), trait(0xffffff, 0.8), [0.31, 0.29, 0], [0.4, 0.22, 0]);                            // poignet
  for (const s of [1, -1]) { const d = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.02, 0.025, 3, 1, 1), trait(0x3fe0b0, 0.9));
    d.rotation.z = -1.0; piece(g, d, null, [0.37 + s * 0.012, 0.33 - s * 0.03, s * 0.03], [0.55, 0.3, s * 0.1]); }                       // pince
  g.scale.setScalar(0.95);
  return g;
}
function objetMoteur() {                 // moteur 4 cylindres en ligne (design générique), éclaté vers le haut
  const g = new THREE.Group(), X = [-0.27, -0.09, 0.09, 0.27];
  piece(g, new THREE.BoxGeometry(0.72, 0.22, 0.3, 8, 2, 3), trait(0x5ad8ff, 0.55), [0, -0.12, 0], [0, -0.2, 0]);                          // bloc
  piece(g, new THREE.CylinderGeometry(0.03, 0.03, 0.86, 10).rotateZ(Math.PI / 2), trait(0xffffff, 0.8), [0, -0.12, 0], [0, -0.38, 0], 2.5, "x");   // vilebrequin
  X.forEach(x => piece(g, new THREE.CylinderGeometry(0.07, 0.07, 0.12, 16), trait(0xffc247, 0.85), [x, 0.04, 0], [0, 0.28, 0]));            // pistons
  X.forEach(x => piece(g, new THREE.BoxGeometry(0.025, 0.17, 0.02), trait(0x3fe0b0, 0.8), [x, -0.04, 0], [0, 0.1, 0]));                     // bielles
  piece(g, new THREE.BoxGeometry(0.74, 0.1, 0.32, 8, 1, 3), trait(0x5ad8ff, 0.65), [0, 0.19, 0], [0, 0.55, 0]);                            // culasse
  X.forEach(x => piece(g, new THREE.CylinderGeometry(0.012, 0.012, 0.1, 8), trait(0xffffff, 0.9), [x, 0.3, 0], [0, 0.85, 0]));              // bougies
  piece(g, new THREE.CylinderGeometry(0.2, 0.2, 0.04, 36).rotateZ(Math.PI / 2), trait(0x5ad8ff, 0.6), [0.46, -0.12, 0], [0.4, -0.12, 0], 3, "x");   // volant moteur
  piece(g, new THREE.BoxGeometry(0.58, 0.07, 0.26, 6, 1, 3), trait(0x5ad8ff, 0.5), [0, -0.29, 0], [0, -0.45, 0]);                         // carter d'huile
  piece(g, new THREE.CylinderGeometry(0.028, 0.028, 0.74, 12).rotateZ(Math.PI / 2), trait(0xffc247, 0.8), [0, 0.2, 0.2], [0, 0.6, 0.18]);   // collecteur
  for (const x of X) piece(g, new THREE.CylinderGeometry(0.018, 0.018, 0.08, 10), trait(0xffc247, 0.8), [x, 0.2, 0.15], [0, 0.6, 0.12]);  // pipes d'admission
  for (let i = 0; i < 8; i++) piece(g, new THREE.CylinderGeometry(0.014, 0.014, 0.018, 8), trait(0xffffff, 0.9), [-0.31 + (i % 4) * 0.207, 0.255, i < 4 ? 0.13 : -0.13], [0, 0.7, i < 4 ? 0.1 : -0.1]);   // vis de culasse
  piece(g, new THREE.CylinderGeometry(0.06, 0.06, 0.03, 20).rotateX(Math.PI / 2), trait(0x3fe0b0, 0.8), [-0.44, -0.12, 0.17], [-0.38, -0.12, 0.2], -3, "z");   // poulie
  g.rotation.set(0.3, -0.5, 0); g.scale.setScalar(0.72);
  return g;
}
function objetChasseur() {               // avion de chasse (silhouette générique), nez vers +Z
  const g = new THREE.Group(), plat = (pts, haut = false) => { const f = new THREE.Shape(); pts.forEach(([a, b], i) => i ? f.lineTo(a, b) : f.moveTo(a, b));
    const geo = new THREE.ShapeGeometry(f); return haut ? geo.rotateY(-Math.PI / 2) : geo.rotateX(Math.PI / 2); };
  piece(g, new THREE.CylinderGeometry(0.065, 0.075, 0.7, 14, 4).rotateX(Math.PI / 2), trait(0x5ad8ff, 0.6), [0, 0, -0.05], [0, 0, 0]);       // fuselage
  piece(g, new THREE.ConeGeometry(0.065, 0.36, 14, 3).rotateX(Math.PI / 2), trait(0xffffff, 0.75), [0, 0, 0.48], [0, 0, 0.42]);             // nez
  piece(g, new THREE.SphereGeometry(0.058, 12, 8).scale(1, 0.8, 2.6), trait(0xffc247, 0.8), [0, 0.06, 0.12], [0, 0.3, 0.08]).userData.matiere = "verre";               // verrière
  for (const s of [1, -1]) {
    piece(g, plat([[0, 0.28], [s * 0.62, -0.2], [s * 0.62, -0.3], [0, -0.28]]), additif(0x5ad8ff, 0.32), [0, 0, -0.08], [s * 0.4, 0, -0.05]);    // ailes
    piece(g, plat([[-0.3, 0], [-0.46, 0.2], [-0.5, 0.2], [-0.42, 0]], true), additif(0x3fe0b0, 0.4), [s * 0.07, 0.06, 0], [s * 0.2, 0.35, -0.05]);   // dérives
    piece(g, plat([[0, -0.22], [s * 0.22, -0.36], [s * 0.22, -0.42], [0, -0.4]]), additif(0x5ad8ff, 0.32), [0, 0, -0.1], [s * 0.3, 0, -0.35]);     // stabilisateurs
    piece(g, new THREE.CylinderGeometry(0.055, 0.04, 0.2, 12, 1, true).rotateX(Math.PI / 2), trait(0xffc247, 0.85), [s * 0.05, 0, -0.46], [s * 0.1, 0, -0.62]);   // tuyères
  }
  g.rotation.set(0.35, 0.6, 0.1); g.scale.setScalar(0.95);
  return g;
}
function objetADN() {                    // double hélice : deux brins, barreaux, noyau qui tourne
  const g = new THREE.Group(), helice = new THREE.Group(), N = 26, H = 1.0;
  const brin = [[], []], barreaux = [];
  for (let i = 0; i <= N; i++) { const y = i / N * H - H / 2, a = i / N * Math.PI * 4;
    [0, 1].forEach(k => brin[k].push(new THREE.Vector3(Math.cos(a + k * Math.PI) * 0.17, y, Math.sin(a + k * Math.PI) * 0.17)));
    if (i % 1 === 0) { const p = brin[0][i], q = brin[1][i]; barreaux.push(p.x, p.y, p.z, q.x, q.y, q.z); } }
  [[0x5ad8ff, 0], [0xffc247, 1]].forEach(([c, k]) => { { const tb = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(brin[k]), 160, 0.011, 6), additif(c, 0.9)); tb.userData.matiere = "perle"; helice.add(tb); }
    brin[k].forEach(v => { const b = new THREE.Mesh(new THREE.IcosahedronGeometry(0.022, 1), additif(c, 0.95)); b.position.copy(v); b.userData.matiere = "perle"; helice.add(b); }); });
  helice.add(new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(barreaux, 3)), new THREE.LineBasicMaterial({ color: 0x9be8ff, transparent: true, opacity: 0.7 })));
  piece(g, helice, null, [0, 0, 0], [0, 0, 0], 0.9, "y");
  g.scale.setScalar(1.05);
  return g;
}
export const INTEGRES = { reacteur: objetReacteur, drone: objetDrone, turbine: objetTurbine, satellite: objetSatellite, bras: objetBras, moteur: objetMoteur, chasseur: objetChasseur, adn: objetADN };
export const NOMS_PIECES = {   // les étiquettes qui apparaissent à l'arrivée du modèle et dans la vue éclatée (une par pièce principale)
  reacteur: ["Cœur à fusion", "Anneau d'énergie", "Stabilisateur", "Carter", "Bobine magnétique"],
  drone: ["Châssis", "Capot", "Batterie", "Caméra", "Bras", "Moteur", "Hélice"],
  turbine: NOMS_TURBINE,
  satellite: ["Corps", "Calculateur", "Mât", "Panneau solaire", "", "", "Antenne", "Objectif", "Propulseur"],
  bras: ["Socle", "Tourelle", "Bras", "Coude", "Avant-bras", "Poignet", "Pince"],
  moteur: ["Bloc moteur", "Vilebrequin", "Piston", "", "", "", "Bielle", "", "", "", "Culasse", "Bougie", "", "", "", "Volant moteur"],
  chasseur: ["Fuselage", "Nez", "Verrière", "Aile", "Dérive", "Stabilisateur", "Tuyère"],
  adn: [] };
const TEINTES = { 0x5ad8ff: [0.2, 0.78, 1], 0xffc247: [1.15, 0.66, 0.16], 0x3fe0b0: [0.16, 0.95, 0.66], 0xffffff: [0.95, 1.35, 1.55] };
/** La pièce en hologramme plein, avec ses arêtes tracées ; les coques extérieures restent transparentes pour voir dedans. */
export function habillerHolo(m) {
  const h = m.userData.holo, couleur = h.color ? h.color.getHex() : 0x5ad8ff;
  m.material = m.userData.surface ||= surfaceHolo({ teinte: new THREE.Color(...(TEINTES[couleur] || TEINTES[0x5ad8ff])), cote: THREE.DoubleSide, opacite: h.wireframe && h.opacity <= 0.45 ? 0.12 : 1 });
  if (!m.userData.aretes && m.geometry.attributes.position.count < 4000) {
    const a = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 40), new THREE.LineBasicMaterial({ color: couleur, transparent: true, opacity: m.userData.traitAretes ?? 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
    a.userData.sansHabillage = true; m.add(a); m.userData.aretes = a;
  }
  if (m.userData.aretes) m.userData.aretes.visible = true;
}
