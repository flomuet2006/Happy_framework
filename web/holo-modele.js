// H.A.P.P.Y. — Un modèle 3D de la collection : le lire (.glb, .stl, .obj), l'habiller en hologramme, dessiner sa vignette.
// Partagé par l'hologramme, son présentoir et la page « Hologramme » de la fenêtre principale.
import * as THREE from "./vendor/three.module.min.js";

/** Lit un modèle de la collection. Renvoie { objet, animations, happy } ; happy : créé par HAPPY, ses pièces sont déjà séparées et nommées. */
export async function chargerFichier(fichier, jeton) {
  const url = "/api/holo/modele/" + encodeURIComponent(fichier) + "?t=" + encodeURIComponent(jeton), ext = fichier.split(".").pop().toLowerCase();
  let objet, animations = [], happy = false;
  if (ext === "glb") {
    const { GLTFLoader } = await import("./vendor/three-chargeurs/GLTFLoader.js"), g = await new GLTFLoader().loadAsync(url);
    objet = g.scene; animations = g.animations || []; happy = g.asset?.generator === "HAPPY";
  } else if (ext === "stl") {
    const { STLLoader } = await import("./vendor/three-chargeurs/STLLoader.js"), geo = await new STLLoader().loadAsync(url);
    objet = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x8fdcff, metalness: 0.4, roughness: 0.35 }));
  } else {
    const { OBJLoader } = await import("./vendor/three-chargeurs/OBJLoader.js"); objet = await new OBJLoader().loadAsync(url);
  }
  objet.traverse(m => { if (m.isMesh && !m.geometry.attributes.normal) m.geometry.computeVertexNormals(); });
  return { objet, animations, happy };
}

// L'hologramme : surface teintée, contour lumineux, lignes qui montent. Une vraie surface, pas un
// maillage en fils de fer : deux fois plus de triangles à dessiner, et une silhouette blanche dès que la lueur s'ajoutait.
export const HOLO = { temps: { value: 0 }, montee: { value: 9 } };        // partagés par toutes les pièces ; montee : hauteur (monde) déjà matérialisée
const HOLO_V = `#include <common>
#include <logdepthbuf_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
varying vec3 vN; varying vec3 vVue; varying vec3 vMonde; varying vec2 vUv2;
void main() { vUv2 = uv;
  #include <beginnormal_vertex>
  #include <morphnormal_vertex>
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  #include <begin_vertex>
  #include <morphtarget_vertex>
  #include <skinning_vertex>
  vec4 m = modelMatrix * vec4(transformed, 1.0); vMonde = m.xyz; vN = normalMatrix * objectNormal;
  vec4 mvPosition = viewMatrix * m; vVue = -mvPosition.xyz; gl_Position = projectionMatrix * mvPosition;
  #include <logdepthbuf_vertex>
}`;
const HOLO_F = `#include <common>
#include <logdepthbuf_pars_fragment>
uniform sampler2D carte; uniform float aCarte; uniform float temps; uniform float montee; uniform vec3 teinte; uniform float opacite;
varying vec3 vN; varying vec3 vVue; varying vec3 vMonde; varying vec2 vUv2;
void main() {
  if (vMonde.y > montee) discard;
  #include <logdepthbuf_fragment>
  vec3 n = normalize(vN) * (gl_FrontFacing ? 1.0 : -1.0), v = normalize(vVue);
  float bord = pow(1.0 - abs(dot(n, v)), 2.2);
  float lum = 0.35;
  float trait = 0.0;
  if (aCarte > 0.5) { lum = dot(texture2D(carte, vUv2).rgb, vec3(0.299, 0.587, 0.114)); trait = clamp(fwidth(lum) * 5.0, 0.0, 1.0); }
  float relief = 0.5 + 0.5 * dot(n, normalize(vec3(0.35, 0.75, 0.55)));
  float lignes = 0.86 + 0.14 * sin(vMonde.y * 420.0 - temps * 5.0);
  float bande = exp(-pow((fract(vMonde.y * 0.55 - temps * 0.16) - 0.5) * 16.0, 2.0)) * 0.22;
  float front = montee < 5.0 ? exp(-(montee - vMonde.y) * 26.0) : 0.0;
  vec3 c = teinte * (0.1 + 0.72 * relief * relief * (0.35 + 1.5 * lum) + bande) * lignes + teinte * bord * 1.5 + vec3(0.55, 0.9, 1.0) * trait * 0.5 + vec3(0.8, 1.0, 1.0) * front;
  gl_FragColor = vec4(c, clamp(0.72 + bord * 0.28 + front, 0.0, 1.0) * mix(bord, 1.0, opacite));
}`;
const TEINTE_HOLO = new THREE.Color(0.2, 0.78, 1.0), TEINTE_LUMIERE = new THREE.Color(1.5, 1.9, 2.1);        // réacteur et yeux : ils éclairent
/** La surface holographique ; opacite 0 : une coque transparente dont on ne voit que le contour. */
export function surfaceHolo({ carte = null, teinte = TEINTE_HOLO, cote = THREE.FrontSide, opacite = 1 } = {}) {
  return new THREE.ShaderMaterial({ vertexShader: HOLO_V, fragmentShader: HOLO_F, transparent: true, side: cote, depthWrite: opacite > 0.5,
    uniforms: { carte: { value: carte }, aCarte: { value: carte ? 1 : 0 }, temps: HOLO.temps, montee: HOLO.montee, teinte: { value: teinte }, opacite: { value: opacite } } });
}
/** Habille un modèle en hologramme ; ses matériaux d'origine restent dans userData.original. */
export function holographier(o) {
  const deja = new Map();
  o.traverse(m => {
    if (!m.isMesh || m.userData.original || m.userData.sansArmure || m.userData.sansHabillage) return;
    const habit = premier => {
    const lumiere = /reacteur|optiques/.test(m.userData.zoneArmure || "") || premier.name === "lumiere", cle = premier.uuid + lumiere;       // « lumiere » : les pièces éclairées de happy_forge
    if (!deja.has(cle)) {
      deja.set(cle, surfaceHolo({ carte: premier.map && m.geometry.attributes.uv ? premier.map : null, teinte: lumiere ? TEINTE_LUMIERE : TEINTE_HOLO, cote: premier.side }));
    }
    return deja.get(cle); };
    m.userData.original = m.material; m.material = m.userData.surfaceHolo = Array.isArray(m.material) ? m.material.map(habit) : habit(m.material);
  });
}

/** Vide la mémoire de la carte graphique : géométries, matériaux et textures d'un modèle chargé par chargerFichier. */
export function liberer(o) {
  const vus = new Set();
  o.traverse(m => { if (m.geometry) vus.add(m.geometry);
    for (const a of [m.material, m.userData.original, m.userData.surfaceHolo].flat()) if (a && a.isMaterial) { vus.add(a); for (const v of Object.values(a)) if (v && v.isTexture) vus.add(v); } });
  vus.forEach(x => x.dispose());
}

// La vignette : le modèle en hologramme, vu de trois quarts, posé au même endroit de l'image quel que soit sa forme.
// Le présentoir la dresse sur le socle à la place du vrai modèle : on passe de l'une à l'autre sans que rien ne bouge.
export const VIGNETTE = { cote: 1.16, bas: 0.07, angle: -0.5 };           // côté de l'image et marge du bas, en unités du modèle (sa plus grande dimension = 1)
export function dessinerVignette(rendu, objet, pixels = 384) {
  const parent = objet.parent, avant = { p: objet.position.clone(), q: objet.quaternion.clone(), s: objet.scale.clone() }, montee = HOLO.montee.value;
  const scene = new THREE.Scene(), pivot = new THREE.Group(); scene.add(pivot); pivot.add(objet);
  objet.position.set(0, 0, 0); objet.quaternion.identity(); objet.scale.setScalar(1); objet.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(objet, true), t = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3()), k = 1 / Math.max(t.x, t.y, t.z, 1e-9);
  objet.position.set(-c.x, -b.min.y, -c.z); pivot.scale.setScalar(k); pivot.rotation.y = VIGNETTE.angle; HOLO.montee.value = 9;
  const h = VIGNETTE.cote / 2, camera = new THREE.OrthographicCamera(-h, h, 2 * h - VIGNETTE.bas, -VIGNETTE.bas, 0.1, 20);
  camera.position.set(0, 1.1, 9); camera.lookAt(0, 0, 0);
  const cible = new THREE.WebGLRenderTarget(pixels, pixels, { samples: 4 }), px = new Uint8Array(pixels * pixels * 4);
  const toile = rendu.getRenderTarget(), fond = rendu.getClearAlpha(), couleur = rendu.getClearColor(new THREE.Color());
  rendu.setRenderTarget(cible); rendu.setClearColor(0, 0); rendu.clear(); rendu.render(scene, camera);
  rendu.readRenderTargetPixels(cible, 0, 0, pixels, pixels, px);
  rendu.setRenderTarget(toile); rendu.setClearColor(couleur, fond); cible.dispose(); HOLO.montee.value = montee;
  pivot.remove(objet); objet.position.copy(avant.p); objet.quaternion.copy(avant.q); objet.scale.copy(avant.s); if (parent) parent.add(objet);
  const image = new ImageData(pixels, pixels);
  for (let y = 0; y < pixels; y++) for (let x = 0; x < pixels; x++) {                // l'image de la carte graphique est à l'envers, ses couleurs déjà multipliées par l'opacité
    const i = ((pixels - 1 - y) * pixels + x) * 4, j = (y * pixels + x) * 4, a = px[i + 3];
    for (let n = 0; n < 3; n++) image.data[j + n] = a ? Math.min(255, px[i + n] * 255 / a) : 0;
    image.data[j + 3] = a;
  }
  const dessin = document.createElement("canvas"); dessin.width = dessin.height = pixels; dessin.getContext("2d").putImageData(image, 0, 0);
  return dessin;
}
/** Dessine la vignette d'un modèle déjà chargé et la confie à HAPPY. */
export function garderVignette(rendu, objet, fichier, regler) {
  return regler("3d_vignette", { nom: fichier, image: dessinerVignette(rendu, objet).toDataURL("image/webp", 0.86) });
}

/** Une image dessinée au vol, prête à être posée sur un plan. */
export const toile = (n, f) => { const c = document.createElement("canvas"); c.width = c.height = n; f(c.getContext("2d"), n); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };
/** Le socle lumineux vu de dessus : halo, anneaux, graduations. */
export const imageDuSocle = () => toile(512, (g, n) => {
  const m = n / 2, halo = g.createRadialGradient(m, m, 0, m, m, m);
  halo.addColorStop(0, "rgba(90,216,255,.42)"); halo.addColorStop(.55, "rgba(60,170,230,.16)"); halo.addColorStop(1, "rgba(40,140,220,0)");
  g.fillStyle = halo; g.fillRect(0, 0, n, n);
  for (const [r, l, a] of [[.74, 7, .95], [.68, 2, .6], [.5, 2, .35], [.24, 2, .5]]) { g.beginPath(); g.arc(m, m, m * r, 0, 7); g.lineWidth = l; g.strokeStyle = `rgba(130,228,255,${a})`; g.stroke(); }
  g.lineWidth = 5; g.strokeStyle = "rgba(255,194,71,.9)"; for (const a of [.3, 2.4, 4.5]) { g.beginPath(); g.arc(m, m, m * .8, a, a + .5); g.stroke(); }
  g.lineWidth = 2; g.strokeStyle = "rgba(130,228,255,.5)"; for (let i = 0; i < 60; i++) { const a = i / 60 * Math.PI * 2, r = i % 5 ? .61 : .58; g.beginPath(); g.moveTo(m + Math.cos(a) * m * r, m + Math.sin(a) * m * r); g.lineTo(m + Math.cos(a) * m * .64, m + Math.sin(a) * m * .64); g.stroke(); }
});
