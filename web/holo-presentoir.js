// H.A.P.P.Y. — Le présentoir : toute la collection en ligne sur des socles lumineux, on passe d'un modèle à l'autre d'un geste.
// Un seul vrai modèle est chargé, celui du milieu ; les voisins sont des vignettes dressées sur leur socle. L'atelier reste fluide
// même avec cent modèles, et le modèle du milieu est déjà celui de l'atelier : l'ouvrir ne recharge rien.
import * as THREE from "./vendor/three.module.min.js";
import { imageDuSocle, toile, VIGNETTE } from "./holo-modele.js";

const RAYONS = [["armures", "Armures"], ["machines", "Machines"], ["creations", "Mes créations"], ["internet", "Trouvés sur Internet"], ["fichiers", "Mes fichiers"]];
export const rayonDe = m => m.type === "happy" ? (/^mark/.test(m.fichier) ? "armures" : "machines") : m.type === "creation" ? "creations" : m.type === "internet" ? "internet" : "fichiers";
const TAILLE = 1.02, SOCLES = 9;                       // taille du modèle du milieu (la même que dans l'atelier) ; socles dessinés à la fois
const doux = x => x * x * (3 - 2 * x), borne = (x, a, b) => Math.max(a, Math.min(b, x));

export function creerPresentoir({ scene, camera, objets, atelier, jeton, api, regler, montrer, objet, reposer, rangee, S, cliquerBouton }) {
  const $ = s => document.querySelector(s), monde = new THREE.Group(); monde.visible = false; scene.add(monde);
  const P = { ouvert: false, liste: [], pos: 0, cible: 0, vitesse: 0, charge: "", demande: "", fini: 0, glisse: null, main: null, entree: 0, sujet: "", fichiers: null };

  // ---------------------------------------------------------------- socles et vignettes : quelques plans, réutilisés
  const lumiere = (map, opacity = 1) => new THREE.MeshBasicMaterial({ map, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, toneMapped: false });
  const socleImage = imageDuSocle();
  const faisceauImage = toile(256, (g, n) => { const d = g.createLinearGradient(0, n, 0, 0); d.addColorStop(0, "rgba(90,216,255,.5)"); d.addColorStop(.35, "rgba(90,216,255,.12)"); d.addColorStop(1, "rgba(90,216,255,0)"); g.fillStyle = d; g.fillRect(0, 0, n, n); });
  const attenteImage = toile(256, (g, n) => {                                       // pas encore de vignette : un cube en pointillés
    g.strokeStyle = "rgba(130,228,255,.85)"; g.lineWidth = 3; g.setLineDash([9, 7]); const p = (x, y) => [n / 2 + (x - y) * 40, n * .72 + (x + y) * 22];
    const trace = l => { g.beginPath(); l.forEach(([x, y, z], i) => { const [a, b] = p(x, y); g[i ? "lineTo" : "moveTo"](a, b - z * 48); }); g.stroke(); };
    trace([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0], [-1, -1, 0]]); trace([[-1, -1, 1.7], [1, -1, 1.7], [1, 1, 1.7], [-1, 1, 1.7], [-1, -1, 1.7]]);
    for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) trace([[x, y, 0], [x, y, 1.7]]);
  });
  const plan = new THREE.PlaneGeometry(1, 1), plateau = new THREE.PlaneGeometry(1.5, 1.5).rotateX(-Math.PI / 2), cone = new THREE.CylinderGeometry(.5, .55, .95, 48, 1, true).translate(0, .475, 0);
  const rebord = new THREE.CylinderGeometry(.56, .6, .05, 64, 1, true).translate(0, -.03, 0);
  const socles = Array.from({ length: SOCLES }, () => {
    const g = new THREE.Group(), image = new THREE.Mesh(plan, new THREE.MeshBasicMaterial({ map: attenteImage, transparent: true, depthWrite: false, toneMapped: false }));
    const disque = new THREE.Mesh(plateau, lumiere(socleImage)), rayon = new THREE.Mesh(cone, lumiere(faisceauImage, .5)), bord = new THREE.Mesh(rebord, lumiere(null, .3)); bord.material.color.set(0x5ad8ff);
    image.scale.setScalar(VIGNETTE.cote * TAILLE); image.position.y = (VIGNETTE.cote / 2 - VIGNETTE.bas) * TAILLE + .03; image.renderOrder = 2;
    g.add(disque, rayon, bord, image); g.userData = { image, disque, rayon, bord, n: -1, vis: 1 }; monde.add(g); return g;
  });
  const sol = new THREE.GridHelper(16, 40, 0x1b6a8c, 0x0f3d54); sol.material.transparent = true; sol.material.opacity = .4; sol.material.depthWrite = false; sol.position.y = -.07; monde.add(sol);

  const images = new Map(), chargeur = new THREE.TextureLoader();
  const vignetteDe = m => m.type === "happy" ? `modeles/apercus/${m.fichier}.webp` : m.vignette ? `/api/holo/vignette?nom=${encodeURIComponent(m.fichier)}&v=${m.vignette}&t=${encodeURIComponent(jeton)}` : "";
  function textureDe(m) {
    const u = vignetteDe(m); if (!u) return attenteImage;
    let e = images.get(u);
    if (!e) { e = { t: null }; images.set(u, e); chargeur.load(u, t => { t.colorSpace = THREE.SRGBColorSpace; e.t = t; }, undefined, () => { });
      if (images.size > 60) { const [k, v] = images.entries().next().value; images.delete(k); if (v.t) v.t.dispose(); } }
    return e.t || attenteImage;
  }

  // ---------------------------------------------------------------- où se tient chaque modèle : le milieu devant, les autres en retrait
  function place(d) {
    const a = Math.abs(d), k = Math.min(1, a);
    return { x: Math.sign(d) * (k * 1.42 + Math.max(0, a - 1) * 1.02), z: -k * .75 - Math.max(0, a - 1) * .42, e: 1.12 - k * .3 - Math.max(0, a - 1) * .06, o: borne(4.2 - a, 0, 1) * (1 - k * .28) };
  }
  const milieu = () => borne(Math.round(P.pos), 0, Math.max(0, P.liste.length - 1)), courant = () => P.liste[milieu()];

  function ecrire() {
    const m = courant(); if (!m) return;
    const cle = m.fichier + P.liste.length + P.sujet; if (cle === P.ecrit) return; P.ecrit = cle;
    $("#pt-nom").textContent = m.nom;
    $("#pt-detail").textContent = m.type === "internet" ? [m.auteur, m.licence].filter(Boolean).join(" · ") : m.type === "creation" ? (m.pieces ? "Créé par HAPPY · " + m.pieces + " pièces" : "Créé par HAPPY") : m.type === "happy" ? "" : "Ton fichier";
    $("#pt-compte").textContent = (milieu() + 1) + " / " + P.liste.length;
    document.querySelectorAll("#pt-rayons button").forEach(b => b.classList.toggle("on", b.dataset.rayon === (P.sujet ? "sujet" : rayonDe(m))));
    $("#pt-stl").hidden = !/\.glb$/i.test(m.fichier); P.fini = performance.now();
  }
  const aller = n => { P.vitesse = 0; P.cible = borne(n, 0, P.liste.length - 1); };

  /** Toute la collection rangée par rayon, ou seulement les modèles d'un sujet, dans l'ordre où ils arrivent. */
  const ranger = modeles => P.sujet ? P.fichiers.map(f => modeles.find(m => m.fichier === f)).filter(Boolean) : RAYONS.flatMap(([k]) => modeles.filter(m => rayonDe(m) === k));
  function bouton(texte, rayon, action, nom = false) {
    const b = document.createElement("button"); b.type = "button"; b.textContent = texte; b.dataset.rayon = rayon; b.onclick = action; if (nom) b.translate = false; $("#pt-rayons").appendChild(b);
  }
  async function ajouter(c) {
    if (P.sujet !== c.sujet) return;
    P.fichiers = c.fichiers; const r = await api("holo/collection"); if (!P.ouvert || P.sujet !== c.sujet || !r || !r.modeles) return;
    P.liste = ranger(r.modeles); ecrire();                  // la rangée s'allonge, celui qu'on regarde ne bouge pas
  }
  async function ouvrir(depuis = "", sujet = "", fichiers = null) {
    P.sujet = sujet; P.fichiers = fichiers;                                          // dès maintenant : d'autres modèles peuvent arriver pendant la lecture
    const r = await api("holo/collection"); if (!r || !r.modeles) return;
    P.liste = ranger(r.modeles); P.ecrit = "";
    if (!P.liste.length) { P.sujet = ""; P.liste = ranger(r.modeles); }
    const rayons = $("#pt-rayons"); rayons.textContent = "";
    if (P.sujet) { bouton(P.sujet, "sujet", () => aller(0), true); bouton("Toute ma collection", "tout", () => ouvrir(courant()?.fichier)); }
    else for (const [k, nom] of RAYONS) { const n = P.liste.findIndex(m => rayonDe(m) === k); if (n < 0) continue; bouton(nom, k, () => aller(n)); }
    const la = P.liste.findIndex(m => m.fichier === (depuis || S.objetNom)); P.pos = P.cible = Math.max(0, la);
    P.charge = la >= 0 && objet() && S.objetNom === P.liste[la].fichier ? S.objetNom : ""; P.demande = "";
    if (P.charge) reposer();
    P.ouvert = true; P.entree = 0; atelier.visible = false; monde.visible = true; document.body.classList.add("presentoir"); $("#presentoir").hidden = false;
    ecrire(); dire();
  }
  function fermer() {
    if (!P.ouvert) return;
    P.ouvert = false; monde.visible = false; objets.visible = true; atelier.visible = S.mode === "atelier"; document.body.classList.remove("presentoir"); $("#presentoir").hidden = true;
    objets.position.set(0, .62, 0); objets.scale.setScalar(S.mode === "atelier" ? 1.35 : 1); rangee(); dire();
  }
  /** Le modèle du milieu passe à l'atelier : on peut le tourner, l'agrandir, le démonter. */
  function choisir() {
    const m = courant(); if (!m) return;
    const charge = P.charge === m.fichier; fermer(); if (!charge) montrer(m.fichier);
  }
  const dire = () => regler("affiche", { objet: S.objetNom || "", presentoir: P.ouvert });

  async function charger(m) {
    P.demande = m.fichier; await montrer(m.fichier);
    if (P.demande === m.fichier) { P.charge = objet() ? m.fichier : "échec"; P.arrive = 0; if (objet()) objet().rotation.y = VIGNETTE.angle; dire(); }
  }

  // ---------------------------------------------------------------- une image
  function animer(dt, t) {
    P.entree = Math.min(1, P.entree + dt * 1.6);
    if (P.glisse && P.but != null) P.pos += (P.but - P.pos) * (1 - Math.exp(-dt * 18));      // la webcam donne 10 à 30 positions par seconde : la rangée glisse entre deux
    if (!P.glisse) {                                                                  // lâché : il garde son élan, puis se cale sur un socle
      if (Math.abs(P.vitesse) > .4) { P.cible = borne(Math.round(P.pos + P.vitesse * .28), 0, P.liste.length - 1); P.vitesse = 0; }
      P.pos += (P.cible - P.pos) * (1 - Math.exp(-dt * 7)); if (Math.abs(P.cible - P.pos) < .002) P.pos = P.cible;
    }
    ecrire();
    const n = milieu(), m = P.liste[n], pose = !P.glisse && Math.abs(P.pos - n) < .02;
    if (m && pose && P.demande !== m.fichier && performance.now() - P.fini > 380) charger(m);      // on ne charge que celui sur lequel on s'arrête
    const vrai = !!(m && objet() && P.charge === m.fichier); P.arrive = vrai ? Math.min(1, (P.arrive || 0) + dt * 3) : 0;
    socles.forEach((g, i) => {
      const k = n + i - (SOCLES >> 1), e = P.liste[k]; g.visible = !!e; if (!e) return;
      const u = g.userData, l = place(k - P.pos), ent = doux(borne(P.entree * 1.8 - Math.abs(k - n) * .18, 0, 1));
      g.position.set(l.x, -.06 + (1 - ent) * -.25, l.z); g.scale.setScalar(l.e);
      const tex = textureDe(e); if (u.image.material.map !== tex) u.image.material.map = tex;
      const cache = k === n ? P.arrive : 0; u.image.material.opacity = l.o * ent * (1 - cache); u.image.visible = cache < 1; u.image.quaternion.copy(camera.quaternion);
      u.disque.material.opacity = l.o * ent * (.75 + (k === n ? .25 : 0)); u.rayon.material.opacity = l.o * ent * (k === n ? .55 : .3); u.bord.material.opacity = l.o * ent * .3; u.disque.rotation.y = t * .25;
    });
    const l = place(n - P.pos); objets.visible = vrai;
    if (vrai) {
      const o = objet().userData.mesure;
      const s = TAILLE * l.e / o.largeur; objets.scale.setScalar(s * (.96 + .04 * doux(P.arrive)));
      objets.position.set(l.x, -.03 + o.bas * s + Math.sin(t * 1.1) * .008, l.z); objets.quaternion.identity();
    }
    camera.position.set(Math.sin(t * .13) * .05, 1.02, 3.35 + (1 - doux(P.entree)) * .8); camera.up.set(0, 1, 0); camera.lookAt(0, .5, 0); camera.near = .02; camera.updateProjectionMatrix();
  }

  // ---------------------------------------------------------------- souris, clavier, mains : le même geste, faire glisser la rangée
  const pas = () => innerWidth * .24;                                                // un modèle de plus tous les quarts d'écran
  function saisir(x, y) { P.glisse = { x, y, x0: x, y0: y, t: performance.now(), t0: performance.now(), bouge: false }; P.vitesse = 0; P.but = null; }
  function tirer(x) {
    const g = P.glisse; if (!g) return; const maintenant = performance.now(), d = -(x - g.x) / pas(), dt = Math.max((maintenant - g.t) / 1000, .008);
    if (!g.bouge) { if (Math.abs(x - g.x0) < (g.main ? innerWidth * .02 : 9)) return; g.bouge = true; if (g.main) { g.x = x; g.t = maintenant; return; } }      // une main qui tremble ne fait rien glisser
    g.x = x; g.t = maintenant;
    if (g.bouge) { const bout = P.pos < 0 || P.pos > P.liste.length - 1 ? .3 : 1; const p = borne((P.but ?? P.pos) + d * bout, -.45, P.liste.length - .55); if (g.main) P.but = p; else P.pos = p; P.vitesse += (d / dt - P.vitesse) * .35; }
  }
  function lacher(clic = true) {
    const g = P.glisse; P.glisse = null; if (!g) return;
    if (!g.bouge) { P.vitesse = 0; if (clic && performance.now() - g.t0 < 700) cliquer(g.x0); return; }
    if (performance.now() - g.t > 120) P.vitesse = 0;
    P.cible = borne(Math.round(P.but ?? P.pos), 0, P.liste.length - 1); P.but = null;
  }
  /** Le modèle visé : celui du milieu s'ouvre, un voisin vient au milieu. */
  function cliquer(x) {
    const v = new THREE.Vector3(); let pris = null, ecart = innerWidth * .12;
    for (let k = Math.max(0, milieu() - 4); k <= Math.min(P.liste.length - 1, milieu() + 4); k++) { const l = place(k - P.pos); v.set(l.x, .5, l.z).project(camera); const e = Math.abs((v.x + 1) / 2 * innerWidth - x); if (e < ecart) { ecart = e; pris = k; } }
    if (pris === null) return; if (pris === milieu()) choisir(); else aller(pris);
  }
  /** Main ouverte, un balayage franc : un modèle. Le retour de la main, juste après, n'annule pas ce qu'elle vient de faire. */
  function balayage(o) {
    const t = performance.now(); if (o.ouverte) P.ouverteT = t;                       // un doigt mal vu en plein élan ne coupe pas le geste
    P.vol = (P.vol || []).filter(z => t - z.t < 520); if (o.t !== t && t - o.t > 60) return false;
    P.vol.push({ x: o.bx, y: o.by, t }); if (t - (P.ouverteT || -1e4) > 450) return false;
    const b = P.vol[P.vol.length - 1], a = P.vol.find(z => Math.abs(b.x - z.x) > innerWidth * .13 && Math.abs(b.x - z.x) > .7 * (b.t - z.t) && Math.abs(b.y - z.y) < .6 * Math.abs(b.x - z.x));
    if (!a) return false;
    const sens = b.x < a.x ? 1 : -1, avant = P.balaye; P.vol = [];
    if (avant && t - avant.t < (sens === avant.sens ? 350 : 1600)) { if (sens !== avant.sens) P.balaye = null; return false; }      // la fin du même geste, ou le retour
    P.balaye = { sens, t }; return true;
  }
  function mains(liste) {
    const tient = P.main && liste.includes(P.main) && P.main.pince ? P.main : liste.find(m => m.pince);
    if (tient) { if (P.main !== tient) { P.main = tient; saisir(tient.px, tient.py); P.glisse.main = true; P.glisse.bx = tient.x; P.glisse.by = tient.y; } else if (tient.sure && !tient.saut) tirer(tient.px); return "Faire défiler"; }
    if (P.main) { const g = P.glisse, bref = performance.now() - (P.lache || 0) > 500; P.main = null; P.lache = performance.now(); if (g && !g.bouge && cliquerBouton(g.bx, g.by)) P.glisse = null; else lacher(bref); }
    if (liste.length === 1 && performance.now() - (P.lache || -1e4) > 600) { if (balayage(liste[0])) aller(P.cible + P.balaye.sens); } else if (liste.length) P.vol = [];
    return "";
  }
  function oublierMains() { P.main = null; if (P.glisse?.main) lacher(false); }
  function touche(e) {
    const f = { ArrowRight: () => aller(P.cible + 1), ArrowLeft: () => aller(P.cible - 1), Home: () => aller(0), End: () => aller(P.liste.length - 1), Enter: choisir, Escape: fermer, p: fermer, P: fermer }[e.key];
    if (f) { e.preventDefault(); f(); } return !!f;
  }
  let molette = 0;
  function rouler(e) { molette += e.deltaY || e.deltaX; if (Math.abs(molette) < 50) return; aller(P.cible + Math.sign(molette)); molette = 0; }
  $("#pt-ouvrir").onclick = choisir; $("#pt-avant").onclick = () => aller(P.cible - 1); $("#pt-apres").onclick = () => aller(P.cible + 1); $("#pt-fermer").onclick = fermer;
  $("#pt-stl").onclick = async () => { const r = await regler("3d_stl", { nom: courant().fichier, mm: 100 }); if (r) $("#pt-detail").textContent = r.message; };

  function commande(c) {
    if (c.action === "ajouter") return ajouter(c);
    if (c.action === "montrer") return P.ouvert && !c.sujet && !P.sujet ? undefined : ouvrir("", c.sujet, c.fichiers);
    if (!P.ouvert) return;
    if (c.action === "aller") aller(P.cible + (c.sens || 1)); else if (c.action === "ouvrir") choisir(); else if (c.action === "fermer") fermer();
  }
  return { get ouvert() { return P.ouvert; }, etat: P, ouvrir, fermer, animer, commande, dire, saisir, tirer, lacher, rouler, touche, mains, oublierMains, aller, choisir };
}
