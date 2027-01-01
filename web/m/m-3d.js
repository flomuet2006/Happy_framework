// HAPPY — téléphone : la visionneuse 3D. Un doigt tourne, deux doigts zooment et déplacent, toucher une pièce dit son nom.
// Le téléphone dessine lui-même le modèle avec les modules de l'hologramme du PC (holo-modele, holo-pieces, holo-objets).
// Chargée seulement à l'ouverture d'un modèle (m-fonctions.js) ; le PC ne fait qu'envoyer le fichier.
import * as THREE from "/vendor/three.module.min.js";
import { dessinerVignette, HOLO, holographier, imageDuSocle, liberer, montrerTraits } from "/holo-modele.js";
import { habillerHolo, INTEGRES, NOMS_PIECES } from "/holo-objets.js";

const FICHIERS = { mark2: "/modeles/IronMan-MarkII-opt.glb", mark7: "/modeles/IronMan-Reshade-opt.glb", drone: "/modeles/drone-mavic-3.glb" };
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

/** Le modèle ramené à une taille de 1, centré. */
function normaliser(o) {
  o.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(o, true), t = b.getSize(V()), k = 1 / Math.max(t.x, t.y, t.z, 1e-6), g = new THREE.Group();
  o.position.sub(b.getCenter(V())).multiplyScalar(k); o.scale.multiplyScalar(k); g.add(o); return g;
}
/** Un petit studio pour les reflets du métal : un ciel sombre et quatre panneaux de lumière. */
function studio(rendu) {
  const s = new THREE.Scene(), pm = new THREE.PMREMGenerator(rendu);
  s.add(new THREE.Mesh(new THREE.BoxGeometry(20, 20, 20), new THREE.MeshBasicMaterial({ color: 0x4a5a66, side: THREE.BackSide })));
  for (const [l, h, x, y, z, c, k] of [[6, 3, -5, 5, 4, 0xfff1dd, 14], [4, 6, 6, 1, -3, 0x7fd6ff, 9], [8, 2, 0, 7, -2, 0xffffff, 8], [4, 3, 0, -1, 7, 0xffffff, 3]]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(l, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m);
  }
  const t = pm.fromScene(s, .03).texture; pm.dispose(); liberer(s); return t;
}

/** @param toile le canvas ; @param dire (texte) → le nom de la pièce touchée ; @param lireOctets (fichier) → ArrayBuffer, avec le jeton du téléphone */
export function creerVue({ toile, dire, lireOctets }) {
  const rendu = new THREE.WebGLRenderer({ canvas: toile, antialias: true, alpha: true, powerPreference: "high-performance" });
  rendu.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); rendu.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(34, 1, .01, 60), pivot = new THREE.Group(); scene.add(pivot);
  const socle = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 1.7), new THREE.MeshBasicMaterial({ map: imageDuSocle(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })); socle.rotation.x = -Math.PI / 2; scene.add(socle);
  const lumieres = new THREE.Group(), cle = new THREE.DirectionalLight(0xfff1dd, 2.2), contre = new THREE.DirectionalLight(0x7fd6ff, 1.4); cle.position.set(2.5, 3.5, 3); contre.position.set(-3, 1.5, -2.5); lumieres.add(cle, contre, new THREE.AmbientLight(0xc4d2dc, 1.1)); scene.add(lumieres);
  const vue = { angle: -.5, pente: .16, dist: 2.6, x: 0, y: 0, va: 0, vp: 0, tourne: !calme };
  const forme = { h: .5, r: .5 };                          // demi-hauteur du modèle, et rayon qu'il balaie en tournant
  let objet = null, source = null, infos = null, holo = true, ecart = 0, cible = 0, choisie = null, vivante = true, sale = true, demande = 0, avant = 0;

  function taille() {
    const l = toile.clientWidth, h = toile.clientHeight; if (!l || !h) return;
    rendu.setSize(l, h, false); camera.aspect = l / h; camera.updateProjectionMatrix(); sale = true;
  }
  const guetteur = new ResizeObserver(taille); guetteur.observe(toile);
  const distance = () => { const t = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)); return Math.max((forme.h + .07) / t, (forme.r + .05) / (t * camera.aspect)) + forme.r * .6; };      // le modèle entier, en portrait comme en paysage

  // ---------- les doigts ----------
  const doigts = new Map(); let ecartDoigts = 0, milieu = null, parcours = 0, dernierToucher = 0;
  const mesure = () => { const [a, b] = [...doigts.values()]; return [Math.hypot(a.x - b.x, a.y - b.y), { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }]; };
  toile.addEventListener("pointerdown", e => {
    try { toile.setPointerCapture(e.pointerId); } catch {}
    doigts.set(e.pointerId, { x: e.clientX, y: e.clientY }); vue.tourne = false; vue.va = vue.vp = 0;
    if (doigts.size === 1) parcours = 0; if (doigts.size === 2) { [ecartDoigts, milieu] = mesure(); parcours = 99; }
  });
  toile.addEventListener("pointermove", e => {
    const d = doigts.get(e.pointerId); if (!d) return;
    const dx = e.clientX - d.x, dy = e.clientY - d.y; d.x = e.clientX; d.y = e.clientY; parcours += Math.abs(dx) + Math.abs(dy); sale = true;
    if (doigts.size === 1) { vue.va = dx * .009; vue.vp = dy * .006; vue.angle += vue.va; vue.pente = Math.max(-1.2, Math.min(1.35, vue.pente + vue.vp)); }
    else if (doigts.size === 2) {
      const [l, m] = mesure(), k = vue.dist / toile.clientHeight * .62;
      vue.dist = Math.max(.35, Math.min(6, vue.dist * ecartDoigts / Math.max(l, 1))); vue.x = Math.max(-.9, Math.min(.9, vue.x - (m.x - milieu.x) * k)); vue.y = Math.max(-.9, Math.min(.9, vue.y + (m.y - milieu.y) * k)); ecartDoigts = l; milieu = m;
    }
  });
  const lever = e => {
    if (!doigts.delete(e.pointerId)) return; if (doigts.size) { vue.va = vue.vp = 0; return; }
    if (e.type !== "pointerup" || parcours > 9) return;
    if (e.timeStamp - dernierToucher < 320) { dernierToucher = 0; recadrer(); } else { dernierToucher = e.timeStamp; toucher(e); }
  };
  toile.addEventListener("pointerup", lever); toile.addEventListener("pointercancel", lever);
  toile.addEventListener("wheel", e => { e.preventDefault(); vue.dist = Math.max(.35, Math.min(6, vue.dist * (e.deltaY < 0 ? .9 : 1.1))); sale = true; }, { passive: false });
  function recadrer() { Object.assign(vue, { dist: distance(), x: 0, y: 0, pente: .16, va: 0, vp: 0 }); sale = true; }

  // ---------- les pièces ----------
  const pieces = () => objet ? objet.userData.integre ? source.children : objet.userData.pieces || [] : [];
  function surligner(m) {
    if (choisie) choisie.traverse(x => { if (x.userData.avantChoix) { x.material = x.userData.avantChoix; delete x.userData.avantChoix; } });
    choisie = m; sale = true; if (!m) return;
    m.traverse(x => { if (x.isMesh) { x.userData.avantChoix = x.material; x.material = lueur; } });
  }
  const lueur = new THREE.MeshStandardMaterial({ color: 0xffb648, emissive: 0xff9a1e, emissiveIntensity: .55, roughness: .5, side: THREE.DoubleSide });
  const rayon = new THREE.Raycaster();
  function toucher(e) {
    if (!objet) return; const r = toile.getBoundingClientRect(), l = pieces();
    rayon.setFromCamera(new THREE.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
    let m = rayon.intersectObject(source, true).find(x => x.object.isMesh)?.object; while (m && !l.includes(m)) m = m.parent;
    if (!m || m === choisie) { surligner(null); return dire(""); }
    surligner(m); dire(m.userData.nomPiece || "");
  }
  /** Chaque pièce s'écarte du centre ; celles d'un même ensemble (une main, la tête) partent ensemble. */
  function preparerEclatement(liste) {
    source.updateMatrixWorld(true);
    const boite = new THREE.Box3().setFromObject(source), centre = boite.getCenter(V()), t = Math.max(...boite.getSize(V()).toArray()), blocs = new Map(), milieux = new Map();
    for (const m of liste) { const b = new THREE.Box3().setFromObject(m); milieux.set(m, b.getCenter(V())); const k = m.userData.ensemble; if (k) blocs.set(k, (blocs.get(k) || new THREE.Box3()).union(b)); }
    liste.forEach((m, i) => {
      const p = milieux.get(m), b = blocs.get(m.userData.ensemble)?.getCenter(V()), d = (b || p).clone().sub(centre);
      if (d.lengthSq() < 1e-6) d.set(Math.cos(i * 2.4), ((i % 5) - 2) * .22, Math.sin(i * 2.4)).multiplyScalar(t * .05);
      d.multiplyScalar(.65).addScaledVector(d.clone().normalize(), t * .05); if (b) d.addScaledVector(p.clone().sub(b), .7);
      const base = m.getWorldPosition(V()), vers = m.parent.worldToLocal(base.clone().add(d)); m.userData.depart = m.position.clone(); m.userData.vers = vers.sub(m.position);
    });
    objet.userData.pieces = liste;
  }
  async function demonter() {
    if (objet.userData.integre || objet.userData.pieces) return true;
    const la = demande;
    if (infos.armure) {
      const { pieceArmure } = await import("/holo-armure.js"), l = [];
      source.traverse(m => { const p = m.isMesh && pieceArmure(m.name); if (p) { m.userData.nomPiece = p.nom; m.userData.ensemble = p.bloc; l.push(m); } });
      if (la !== demande) return false; if (l.length > 1) { preparerEclatement(l); return true; }
    }
    const { demonter: decouper, piecesDe, souder } = await import("/holo-pieces.js");
    const parent = source.parent, brut = source; surligner(null); if (holo) habiller(false);
    let g = null, dit = infos.fiche || {};
    // un modèle animé se découpe dans la pose où on le voit
    try { g = await decouper(brut, { niveau: dit.niveau || 0, dejaPieces: infos.happy, armure: /iron.?man|war.?machine|armure|armou?r|robot|suit|mark/i.test(infos.fichier) }); } catch (e) { console.warn("Découpe impossible :", e); }
    if (la !== demande) { if (g) liberer(g); return false; }
    if (!g) { habiller(holo); return false; }
    if (dit.nombre === g.userData.nombre) souder(g, dit.fusions); else dit = {};
    parent.remove(brut); parent.add(g); source = g;
    const l = piecesDe(g);
    for (const m of l) { const u = m.userData, n = u.numero; u.nomPiece = dit.a_toi?.[n] || dit.pieces?.[n]?.nom || u.corps?.nom || (infos.happy && u.noms?.[0]) || ""; u.ensemble = u.corps?.bloc || ""; }
    habiller(holo); preparerEclatement(l); return l.length > 1;
  }

  // ---------- hologramme ou vraies matières ----------
  function habiller(oui) {
    surligner(null); sale = true; if (!source) return;
    if (objet.userData.integre) { source.traverse(m => { if (m.isMesh && !m.userData.sansHabillage) { m.userData.holo ||= m.material; habillerHolo(m); } }); return; }
    if (oui) holographier(source);
    source.traverse(m => { if (m.isMesh && m.userData.original) m.material = oui ? m.userData.surfaceHolo : m.userData.original; });
    montrerTraits(source, oui);
    if (!oui) source.traverse(m => { delete m.userData.original; delete m.userData.surfaceHolo; });
    if (!oui && !scene.environment) scene.environment = studio(rendu);
    if ("environmentIntensity" in scene) scene.environmentIntensity = 1.5;
  }

  async function lire(octets, ext) {
    if (ext === "glb") { const { GLTFLoader } = await import("/vendor/three-chargeurs/GLTFLoader.js"), g = await new GLTFLoader().parseAsync(octets, ""); infos.happy = g.asset?.generator === "HAPPY"; infos.films = g.animations || []; return g.scene; }
    if (ext === "stl") { const { STLLoader } = await import("/vendor/three-chargeurs/STLLoader.js"); return new THREE.Mesh(new STLLoader().parse(octets), new THREE.MeshStandardMaterial({ color: 0x8fdcff, metalness: .4, roughness: .35 })); }
    if (ext === "obj") { const { OBJLoader } = await import("/vendor/three-chargeurs/OBJLoader.js"); return new OBJLoader().parse(new TextDecoder().decode(octets)); }
    throw new Error("format");
  }
  function vider() { surligner(null); if (objet) { pivot.remove(objet); liberer(objet); } objet = source = null; ecart = cible = 0; }
  /** Affiche un modèle ; renvoie { reel, demontable } : ce que ses boutons peuvent faire. */
  async function montrer(m, fiche) {
    const la = ++demande; vider(); infos = { ...m, fiche, armure: /^mark[27]$/.test(m.fichier) }; sale = true;
    let o; const integre = m.type === "happy" && !FICHIERS[m.fichier] && INTEGRES[m.fichier];
    if (integre) { o = integre(); (NOMS_PIECES[m.fichier] || []).reduce((d, n, i) => { const nom = n || d; if (o.children[i]) o.children[i].userData.nomPiece = nom; return nom; }, ""); }
    else {
      const url = m.type === "happy" && FICHIERS[m.fichier];
      const octets = url ? await fetch(url).then(r => { if (!r.ok) throw new Error("absent"); return r.arrayBuffer(); }) : await lireOctets(m.fichier);
      if (la !== demande) return null; o = await lire(octets, url ? "glb" : m.fichier.split(".").pop().toLowerCase());
      o.traverse(x => { if (x.isMesh && !x.geometry.attributes.normal) x.geometry.computeVertexNormals(); });
    }
    if (la !== demande) { liberer(o); return null; }
    source = o; objet = normaliser(o); objet.userData.integre = !!integre; pivot.add(objet);
    if (integre) { const f = o.scale.x; for (const p of o.children) p.userData.k = f; ecart = calme ? 0 : 1; }
    holo = true; habiller(true); HOLO.montee.value = calme || integre ? 9 : -.6;
    const b = new THREE.Box3().setFromObject(objet, true); socle.position.y = (integre ? -.52 : b.min.y) - .012; forme.h = Math.max(b.max.y, -b.min.y); forme.r = Math.max(Math.hypot(b.max.x, b.max.z), Math.hypot(b.min.x, b.min.z), Math.hypot(b.max.x, b.min.z), Math.hypot(b.min.x, b.max.z)) * .92;
    socle.scale.setScalar(Math.max(.55, forme.r * 1.5)); Object.assign(vue, { angle: -.5, tourne: !calme }); recadrer();
    return { reel: !integre, demontable: true };
  }
  /** Sa vignette pour la collection, dessinée une fois. */
  const vignette = () => { const h = holo; if (!h) habiller(true); const d = dessinerVignette(rendu, source).toDataURL("image/webp", .86); if (!h) habiller(false); taille(); return d; };

  const AXES = { x: V(1, 0, 0), y: V(0, 1, 0), z: V(0, 0, 1) };
  function image(t) {
    if (!vivante) return; requestAnimationFrame(image);
    const attente = doigts.size || Math.abs(cible - ecart) > .002 || HOLO.montee.value < 1 ? 0 : 30;                 // au repos : 30 images par seconde, le téléphone ne chauffe pas
    if (document.hidden || t - avant < attente) return;
    const dt = Math.min(.05, (t - avant) / 1000); avant = t;
    if (!doigts.size) { vue.va *= .93; vue.vp *= .9; vue.angle += vue.va; vue.pente = Math.max(-1.2, Math.min(1.35, vue.pente + vue.vp)); if (vue.tourne) vue.angle += dt * .32; }
    const bouge = holo || vue.tourne || Math.abs(vue.va) + Math.abs(vue.vp) > 1e-4 || Math.abs(cible - ecart) > .0005;
    if (!bouge && !sale) return; sale = false;
    ecart += (cible - ecart) * Math.min(1, dt * 5); HOLO.temps.value = t / 1000; if (HOLO.montee.value < 5) { HOLO.montee.value += dt * .9; if (HOLO.montee.value > .8) HOLO.montee.value = 9; }
    if (objet?.userData.integre) for (const m of source.children) { const p = m.userData; if (!p.base) continue; m.position.copy(p.base).addScaledVector(p.ecart, ecart * .8); if (p.tourne && !calme) m.rotateOnAxis(AXES[p.axe] || AXES.z, p.tourne * dt); }
    else for (const m of objet?.userData.pieces || []) m.position.copy(m.userData.depart).addScaledVector(m.userData.vers, ecart);
    const c = Math.cos(vue.pente), loin = vue.dist * (1 + ecart * (forme.h > forme.r ? .55 : .22)); pivot.rotation.y = vue.angle; socle.rotation.z = vue.angle; socle.material.opacity = holo ? .75 : .3;
    camera.position.set(vue.x, vue.y + Math.sin(vue.pente) * loin, c * loin); camera.lookAt(vue.x, vue.y, 0);
    rendu.render(scene, camera);
  }
  taille(); requestAnimationFrame(image);
  return {
    montrer, vignette, recadrer,
    rendre: h => { if (objet?.userData.integre) return; holo = h; HOLO.montee.value = 9; habiller(h); },
    eclater: async v => { if (v > 0 && !(await demonter())) return false; cible = Math.max(0, Math.min(1, v)); sale = true; return true; },
    get etat() { return { ecart, dist: vue.dist, angle: vue.angle, pieces: pieces().length, choisie: choisie?.userData.nomPiece ?? null, appels: rendu.info.render.triangles }; },
    fermer() { vivante = false; demande++; guetteur.disconnect(); vider(); scene.environment?.dispose(); liberer(socle); lueur.dispose(); rendu.dispose(); rendu.forceContextLoss(); },
  };
}
