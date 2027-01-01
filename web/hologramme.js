// H.A.P.P.Y. — Hologramme : atelier (table holographique + modèles 3D), globe satellite, fenêtres flottantes, caméras.
// Contrôle : mains (suivi MediaPipe fait dans la page, sinon par le PC et reçu par /events), voix (événements holo_cmd), souris.
import * as THREE from "./vendor/three.module.min.js";
import { recevoirCamera } from "./camera.js";
import { demarrerSuivi } from "./holo-suivi.js";
import { Geste, SuiviMains, redresser } from "./holo-gestes.js";
import { creerScene } from "./holo-scene.js";
import { creerPresentation } from "./holo-presentation.js";
import { planifier } from "./economie.js";
import { HOLO, chargerFichier, garderVignette, holographier, imageDuSocle, montrerTraits, surfaceHolo } from "./holo-modele.js";
import { additif, habillerHolo, INTEGRES, NOMS_PIECES, piece, trait } from "./holo-objets.js";
import { creerPresentoir } from "./holo-presentoir.js";
import { creerTablette } from "./holo-tablette.js";
import { creerVols } from "./holo-vols.js";
import { creerMontage, dansQuad } from "./holo-vfx.js";
import { creerMatiere, eclairer } from "./holo-matiere.js";
import { creerGant } from "./holo-gant.js";
import { creerCasque } from "./holo-casque.js";
import { creerRegard } from "./holo-regard.js";
import { creerAnalyse } from "./holo-analyse.js";
import { recevoirFilme } from "./filme.js";
import { ancre, decrire, demonter, detailler, piecesDe, planche, souder } from "./holo-pieces.js";
import { pieceArmure } from "./holo-armure.js";

const $ = s => document.querySelector(s);
const JETON = document.querySelector('meta[name="jarvis-jeton"]').content;
const api = (chemin, corps, texte = corps ? JSON.stringify(corps) : undefined) => fetch("/api/" + chemin, {
  method: corps ? "POST" : "GET", headers: { "X-Jarvis-Token": JETON, "Content-Type": "application/json" },
  body: texte, keepalive: !!texte && texte.length < 60000 })          /* au-delà de 64 Ko, le navigateur refuse « keepalive » */
  .then(r => r.json()).catch(() => null);
const regler = (cle, valeur) => api("hologramme", { action: "regler", cle, valeur });
const S = { mains: false, ar: false, arMain: (() => { try { return !!localStorage.getItem("holo_ar_main"); } catch (e) { return false; } })(), rendu: "holo",
  mode: (() => { try { return localStorage.getItem("holo_mode") === "terre" ? "terre" : "atelier"; } catch (e) { return "atelier"; } })(),   // « atelier » (par défaut) ou « terre » (le globe) rotationAuto: true, dernierGeste: performance.now(), stats: null,
  source: (() => { try { return localStorage.getItem("holo_source") === "nasa" ? "nasa" : "esri"; } catch (e) { return "esri"; } })() };

// ============================================================ scène
const canvas = $("#scene");
const rendu = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, logarithmicDepthBuffer: true });
rendu.outputColorSpace = THREE.SRGBColorSpace;
rendu.toneMapping = THREE.ACESFilmicToneMapping;
rendu.toneMappingExposure = 1.15;
// Qualité adaptative : si la carte graphique n'arrive plus à suivre (moins de 45 images/s), la définition
// baisse d'un cran ; elle remonte quand tout redevient fluide. Le mouvement reste fluide dans tous les cas.
const PERF = { max: Math.min(devicePixelRatio, 2), ratio: Math.min(devicePixelRatio, 2), images: 0, t0: performance.now(), lent: 0, rapide: 0, fps: 0 };
rendu.setPixelRatio(PERF.ratio);
function ajusterQualite(maintenant) {
  PERF.images++; const d = maintenant - PERF.t0; if (d < 1000) return;
  PERF.fps = PERF.images * 1000 / d; PERF.images = 0; PERF.t0 = maintenant;
  const part = cadence > 30 ? .5 : 1;             // à 30 images/s (Économie, ou rien ne bouge) : 23 est lent, 28 est fluide
  if (cadence !== PERF.cadence) { PERF.cadence = cadence; PERF.lent = PERF.rapide = 0; return; }       // seconde à cheval sur deux cadences
  if (part === 1 || economie) noterMesure(PERF.fps);
  if (PERF.fps < 45 * part) { PERF.lent++; PERF.rapide = 0; } else if (PERF.fps > 56 * part) { PERF.rapide++; PERF.lent = 0; } else { PERF.lent = 0; PERF.rapide = 0; }
  $("#perf").textContent = `${Math.round(PERF.fps)} IMG/S · ${PERF.ratio.toFixed(2).replace(/0$/, "")}×${FX.composer && FX.actif ? " · LUEUR" : ""}`;
  if (S.qualiteFixe) return;
  if (PERF.lent >= 2 && FX.composer && FX.actif) { FX.actif = false; FX.coupeParPerf = true; PERF.lent = 0; return; }
  if (PERF.rapide >= 8 && PERF.ratio >= PERF.max && FX.coupeParPerf && !FX.actif && FX.relances < 2) { FX.actif = true; FX.relances++; PERF.rapide = 0; return; }
  let r = PERF.ratio;
  if (PERF.lent >= 2 && r > (PERF.fps < 30 ? 0.5 : 0.75)) r = Math.max(0.5, r - 0.25);      // sous 30 images/s, la fluidité passe avant la netteté
  else if (PERF.rapide >= 6 && r < PERF.max && (part === 1 || economie)) r = Math.min(PERF.max, r + 0.25);
  if (r !== PERF.ratio) { PERF.ratio = r; PERF.lent = PERF.rapide = 0; rendu.setPixelRatio(r); redimensionner(); }
  $("#perf").textContent = `${Math.round(PERF.fps)} IMG/S · ${PERF.ratio.toFixed(2).replace(/0$/, "")}×`;
}
// Fluidité réelle, envoyée à HAPPY toutes les 10 s : la moyenne et le plus bas s'affichent dans Réglages › Système.
let mesuresVue = "", mesuresIps = [];
function noterMesure(ips) {
  if (S.mode !== mesuresVue) { mesuresVue = S.mode; mesuresIps = []; return; }                          // changement de vue : on repart de zéro
  mesuresIps.push(ips);
  if (mesuresIps.length < 10) return;
  regler("mesure", { vue: S.mode, ips: Math.round(mesuresIps.reduce((a, b) => a + b) / mesuresIps.length) }); mesuresIps = [];
}
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(45, 1, 0.00002, 100);
function redimensionner() { rendu.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  dessinMains.width = innerWidth * devicePixelRatio; dessinMains.height = innerHeight * devicePixelRatio;
  if (FX.composer) { FX.composer.setPixelRatio(PERF.ratio); FX.composer.setSize(innerWidth, innerHeight); } }
// ---- lueur (« bloom ») : ce qui est lumineux rayonne, comme un vrai hologramme. Coupée d'abord si la carte graphique peine.
const FX = { composer: null, bloom: null, actif: true, coupeParPerf: false, relances: 0 };
const fxPret = Promise.all(["EffectComposer", "RenderPass", "UnrealBloomPass", "ShaderPass", "CopyShader"].map(n => import(`./vendor/three-effets/${n}.js`)))
  .then(([{ EffectComposer }, { RenderPass }, { UnrealBloomPass }, { ShaderPass }, { CopyShader }]) => {
    // cible codée comme l'écran : l'image reste identique, la lueur s'ajoute par-dessus
    const cibleRendu = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });   // anticrénelage (celui du navigateur ne s'applique plus ici)
    cibleRendu.texture.colorSpace = THREE.SRGBColorSpace;
    const c = new EffectComposer(rendu, cibleRendu);
    c.addPass(new RenderPass(scene, camera));
    const b = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.42, 0.38, 0.68);   // dosée : le contour et les lignes rayonnent, sans blanchir le globe
    const tailleLueur = b.setSize.bind(b); b.setSize = (w, h) => tailleLueur(Math.max(1, Math.round(w / 2)), Math.max(1, Math.round(h / 2)));   // à mi-définition : 2 fois moins coûteuse, rendu identique
    c.addPass(b);
    // devant la webcam, la lueur remplissait l'image d'un noir opaque : la transparence se déduit alors de la lumière, le bleu reste plein et le halo se fond
    const sortie = new ShaderPass({ uniforms: { tDiffuse: { value: null }, devant: { value: 0 } }, vertexShader: CopyShader.vertexShader,
      fragmentShader: `uniform sampler2D tDiffuse; uniform float devant; varying vec2 vUv; void main() { vec4 c = texture2D(tDiffuse, vUv); float l = max(c.r, max(c.g, c.b)); gl_FragColor = mix(c, vec4(min(c.rgb * 1.65, 1.0), 1.0 - exp(-l * 5.0)), devant); }` });
    sortie.material.blending = THREE.NoBlending; c.addPass(sortie); FX.sortie = sortie;
    FX.composer = c; FX.bloom = b; redimensionner();
  }).catch(e => console.warn("Lueur indisponible :", e));
const dessinMains = $("#mains");
addEventListener("resize", redimensionner);

// ---- matériau « holographique » : texture teintée cyan, lignes de balayage, halo sur les bords ----
const NUANCEUR_V = `varying vec2 vUv; varying vec3 vN; varying vec3 vVue; varying vec3 vP; varying vec3 vNo; varying vec3 vPos;
  void main() { vUv = uv; vP = normalize(position); vPos = position; vNo = normal; vN = normalize(normalMatrix * normal); vec4 p = modelViewMatrix * vec4(position, 1.0); vVue = normalize(-p.xyz); gl_Position = projectionMatrix * p; }`;
// Près du sol (globe « réaliste ») : relief ombré par un soleil haut venu du sud-ouest (il éclaire les versants qu'on voit
// quand la vue se penche vers le nord, comme le vrai soleil de midi en Europe), et voile
// bleuté des lointains (perspective aérienne) quand la vue est inclinée vers l'horizon.
const NUANCEUR_F = `uniform sampler2D carte; uniform float holo; uniform float temps; uniform float opacite; uniform float aCarte; uniform float grille;
  uniform float aRelief; uniform float voile; uniform float sol; uniform vec3 camPos;
  uniform sampler2D avant; uniform vec3 decoupe; uniform float aAvant; uniform float fondu;
  varying vec2 vUv; varying vec3 vN; varying vec3 vVue; varying vec3 vP; varying vec3 vNo; varying vec3 vPos;
  void main() {
    vec3 c = aCarte > 0.5 ? texture2D(carte, vUv).rgb : vec3(0.02, 0.06, 0.1);
    if (aAvant > 0.5) c = mix(texture2D(avant, vUv * decoupe.z + decoupe.xy).rgb, c, aCarte > 0.5 ? fondu : 0.0);   // le bout d'image moins précis, en attendant
    // les photos sont lues en lumière « linéaire » : sans ce retour, elles sont bien trop sombres une fois près du sol
    if (sol > 0.001) c = mix(c, pow(c, vec3(1.0 / 2.2)), sol);
    if (aRelief > 0.5) {
      vec3 up = normalize(vPos), est = normalize(cross(vec3(0.0, 1.0, 0.0), up)), nord = cross(up, est);
      vec3 l = normalize(up * 0.85 - nord * 0.5 - est * 0.3);
      c *= clamp(1.0 + 1.7 * (dot(normalize(vNo), l) - dot(up, l)), 0.55, 1.35);
    }
    if (voile > 0.001) {
      float km = length(vPos - camPos) * 6371.0;
      c = mix(c, vec3(0.64, 0.76, 0.89), (1.0 - exp(-km / 160.0)) * 0.6 * voile);
    }
    float bord = pow(1.0 - max(dot(vN, vVue), 0.0), 2.5);
    float lum = dot(c, vec3(0.299, 0.587, 0.114));
    vec3 cyan = vec3(0.35, 0.85, 1.0) * (0.25 + 1.6 * lum);
    float lignes = 0.88 + 0.12 * sin(gl_FragCoord.y * 1.4 + temps * 3.0);
    vec3 h = cyan * lignes + vec3(0.35, 0.85, 1.0) * bord * 1.2;
    if (grille > 0.001) {
      // méridiens et parallèles tous les 15°, d'épaisseur constante à l'écran, + bande de balayage qui remonte le globe
      float lat = degrees(asin(clamp(vP.y, -1.0, 1.0))), lon = degrees(atan(vP.z, -vP.x));
      float dLat = abs(fract(lat / 15.0 + 0.5) - 0.5) * 15.0, dLon = abs(fract(lon / 15.0 + 0.5) - 0.5) * 15.0 * cos(radians(lat));
      float w = fwidth(lat) * 0.8;
      float ligne = max(1.0 - smoothstep(0.0, w, dLat), 1.0 - smoothstep(0.0, w, dLon));
      float bande = exp(-pow((lat - (mod(temps * 14.0, 230.0) - 115.0)) / 4.0, 2.0));
      h += vec3(0.35, 0.85, 1.0) * grille * (ligne * 0.16 + bande * 0.3);
    }
    vec3 r = c * (0.85 + 0.15 * max(dot(vN, normalize(vec3(0.4, 0.5, 1.0))), 0.0)) + vec3(0.3, 0.7, 1.0) * bord * 0.5 * (1.0 - sol);
    gl_FragColor = vec4(mix(r, h, holo), opacite);
  }`;
function materiau(texture) {
  return new THREE.ShaderMaterial({ vertexShader: NUANCEUR_V, fragmentShader: NUANCEUR_F, transparent: true,
    uniforms: { carte: { value: texture || null }, aCarte: { value: texture ? 1 : 0 }, holo: { value: 1 }, temps: { value: 0 }, opacite: { value: 1 }, grille: { value: 0 },
                avant: { value: null }, decoupe: { value: new THREE.Vector3(0, 0, 1) }, aAvant: { value: 0 }, fondu: { value: 1 },
                aRelief: { value: 0 }, voile: { value: 0 }, sol: { value: 0 }, camPos: { value: CAM_GLOBE } } });
}
const materiaux = new Set();
const CAM_GLOBE = new THREE.Vector3();      // position de la caméra dans le repère du globe (voile des lointains)
const suivre = m => (materiaux.add(m), m);

// ============================================================ globe
const globe = new THREE.Group(); scene.add(globe);
const toileBase = document.createElement("canvas"); toileBase.width = 2048; toileBase.height = 1024;
const ctxBase = toileBase.getContext("2d");
ctxBase.fillStyle = "#03111c"; ctxBase.fillRect(0, 0, 2048, 1024);
ctxBase.strokeStyle = "rgba(90,216,255,.35)"; ctxBase.lineWidth = 1;
for (let i = 0; i <= 36; i++) { ctxBase.beginPath(); ctxBase.moveTo(i * 2048 / 36, 0); ctxBase.lineTo(i * 2048 / 36, 1024); ctxBase.stroke(); }
for (let i = 0; i <= 18; i++) { ctxBase.beginPath(); ctxBase.moveTo(0, i * 1024 / 18); ctxBase.lineTo(2048, i * 1024 / 18); ctxBase.stroke(); }
const textureBase = new THREE.CanvasTexture(toileBase); textureBase.colorSpace = THREE.SRGBColorSpace; textureBase.anisotropy = 8;
const sphere = new THREE.Mesh(new THREE.SphereGeometry(1, 128, 64), suivre(materiau(textureBase)));
globe.add(sphere);
// halo d'atmosphère
const halo = new THREE.Mesh(new THREE.SphereGeometry(1.06, 64, 32), new THREE.ShaderMaterial({
  transparent: true, side: THREE.BackSide, blending: THREE.AdditiveBlending, depthWrite: false,
  vertexShader: `varying vec3 vN; void main() { vN = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `varying vec3 vN; void main() { float i = pow(0.75 - dot(vN, vec3(0, 0, 1.0)), 3.0); gl_FragColor = vec4(0.3, 0.8, 1.0, 1.0) * i; }` }));
globe.add(halo);
// ciel bleu près du sol (dôme centré sur la caméra) : clair à l'horizon, plus profond au zénith, effacé dans l'espace
const ciel = new THREE.Mesh(new THREE.SphereGeometry(30, 32, 16), new THREE.ShaderMaterial({
  transparent: true, side: THREE.BackSide, depthWrite: false, depthTest: false,
  uniforms: { haut: { value: new THREE.Vector3(0, 1, 0) }, opacite: { value: 0 } },
  vertexShader: `varying vec3 vD; void main() { vD = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `uniform vec3 haut; uniform float opacite; varying vec3 vD;
    void main() { float e = dot(normalize(vD), haut);
      vec3 c = mix(vec3(0.72, 0.83, 0.95), vec3(0.16, 0.38, 0.75), pow(smoothstep(-0.03, 0.55, e), 0.7));
      gl_FragColor = vec4(c, opacite); }` }));
ciel.renderOrder = -10; ciel.frustumCulled = false; ciel.visible = false; scene.add(ciel);
// champ d'étoiles (très léger : 1 800 points, une seule passe)
const etoiles = (() => {
  const n = 1800, pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1, a = Math.random() * Math.PI * 2, r = 40 + Math.random() * 20, q = Math.sqrt(1 - u * u);
    pos.set([r * q * Math.cos(a), r * u, r * q * Math.sin(a)], i * 3);
    const k = 0.35 + Math.random() * 0.65; col.set([0.55 * k, 0.85 * k, k], i * 3);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  const p = new THREE.Points(g, new THREE.PointsMaterial({ size: 1.6, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.8, depthWrite: false }));
  scene.add(p); return p;
})();
// anneaux orbitaux
for (const [r, inc] of [[1.35, 0.35], [1.55, -0.6]]) {
  const a = new THREE.Mesh(new THREE.TorusGeometry(r, 0.0018, 6, 200), new THREE.MeshBasicMaterial({ color: 0x5ad8ff, transparent: true, opacity: 0.35 }));
  a.rotation.x = Math.PI / 2 + inc; a.userData.vitesse = inc * 0.2; globe.add(a);
}

// lat/lon (degrés) -> point sur la sphère (rayon r), dans la même convention que les UV de SphereGeometry
// (u = 0 à la longitude -180 : x = -cos(u·2π)·sinθ, z = sin(u·2π)·sinθ).
function versXYZ(lat, lon, r = 1) {
  const phi = THREE.MathUtils.degToRad(90 - lat), th = THREE.MathUtils.degToRad(lon + 180);
  return new THREE.Vector3(-r * Math.sin(phi) * Math.cos(th), r * Math.cos(phi), r * Math.sin(phi) * Math.sin(th));
}
const mercVersLat = y => THREE.MathUtils.radToDeg(Math.atan(Math.sinh(Math.PI * (1 - 2 * y))));   // y : 0..1
const latVersMerc = lat => { const r = THREE.MathUtils.degToRad(Math.max(-85.0511, Math.min(85.0511, lat))); return (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2; };
const urlTuile = (z, y, x) => `/api/holo/tuile/${z}/${y}/${x}?t=${encodeURIComponent(JETON)}&s=${S.source}`;

// ---- texture de base : tuiles zoom 3 (8 × 8) reprojetées de Mercator vers lat/lon ----
function chargerBase() {
  S.erreurTuiles = false;
  const z = 3, n = 8, larg = 2048 / n;
  let charges = 0;
  for (let ty = 0; ty < n; ty++) for (let tx = 0; tx < n; tx++) {
    const img = new Image();
    img.onload = () => {
      for (let py = 0; py < 1024; py++) {
        const lat = 90 - (py + 0.5) / 1024 * 180;
        if (Math.abs(lat) > 85.05) continue;
        const ym = latVersMerc(lat) * n;
        if (Math.floor(ym) !== ty) continue;
        ctxBase.drawImage(img, 0, (ym - ty) * 256, 256, 1, tx * larg, py, larg, 1);
      }
      S.baseSale = true;                      // envoyée à la carte graphique au plus 3 fois par seconde (et non 64 fois d'affilée)
      if (++charges === n * n) etat("Globe prêt.");
    };
    img.onerror = () => { if (!S.erreurTuiles) { S.erreurTuiles = true; etat("Images satellite indisponibles (Internet ?) : globe en mode grille."); } };
    img.src = urlTuile(z, ty, tx);
  }
}

// ---- relief : altitudes « Terrarium » (données libres, via HAPPY), décodées une fois et gardées en mémoire ----
// Chaque tuile d'images à partir du niveau 7 prend le relief de la tuile d'altitudes qui la couvre (niveau 14 au plus :
// ≈ 10 m par pixel) ; les montagnes sont un peu accentuées (× EXAGERATION), comme le fait Google Earth par défaut.
const Z_RELIEF_MIN = 7, Z_RELIEF = 14, EXAGERATION = 1.5, RAYON_M = 6371000;
const RELIEF = new Map(), RELIEF_PRET = new Map();
let versionRelief = 0;                    // change à chaque tuile d'altitudes reçue : les volumes des tuiles sont remesurés
const _toileRelief = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(256, 256) : Object.assign(document.createElement("canvas"), { width: 256, height: 256 });
const _ctxRelief = _toileRelief.getContext("2d", { willReadFrequently: true });
function chargerRelief(z, y, x) {
  const k = z + "/" + y + "/" + x; if (RELIEF.has(k)) return RELIEF.get(k);
  const p = fetch(`/api/holo/relief/${z}/${y}/${x}?t=${encodeURIComponent(JETON)}`)
    .then(r => { if (!r.ok) throw new Error("relief"); return r.blob(); })
    .then(b => createImageBitmap(b))
    .then(img => {
      _ctxRelief.clearRect(0, 0, 256, 256); _ctxRelief.drawImage(img, 0, 0, 256, 256); img.close && img.close();
      const d = _ctxRelief.getImageData(0, 0, 256, 256).data, h = new Float32Array(65536);
      for (let i = 0; i < 65536; i++) h[i] = Math.max(0, d[i * 4] * 256 + d[i * 4 + 1] + d[i * 4 + 2] / 256 - 32768);   // la mer reste plate
      RELIEF_PRET.set(k, h); versionRelief++; S.arbreSale = true; return h;
    })
    .catch(() => null);
  RELIEF.set(k, p);
  if (RELIEF.size > 260) { const vieux = RELIEF.keys().next().value; RELIEF.delete(vieux); RELIEF_PRET.delete(vieux); }
  return p;
}
// altitude (m) dans une tuile d'altitudes, u et v de 0 à 1 (v vers le sud), interpolée
function altitudeDans(h, u, v) {
  const fx = Math.max(0, Math.min(255, u * 256 - 0.5)), fy = Math.max(0, Math.min(255, v * 256 - 0.5));
  const x0 = Math.floor(fx), y0 = Math.floor(fy), x1 = Math.min(255, x0 + 1), y1 = Math.min(255, y0 + 1), ax = fx - x0, ay = fy - y0;
  const a = h[y0 * 256 + x0], b = h[y0 * 256 + x1], c = h[y1 * 256 + x0], d = h[y1 * 256 + x1];
  return (a * (1 - ax) + b * ax) * (1 - ay) + (c * (1 - ax) + d * ax) * ay;
}
const enRayon = m => m * EXAGERATION / RAYON_M;
// altitude d'un lieu (en rayons terrestres, déjà accentuée) d'après la tuile d'altitudes la plus précise déjà reçue
function hauteurA(lat, lon) {
  const ym = latVersMerc(lat), xm = (((lon + 180) / 360) % 1 + 1) % 1;
  for (let z = Z_RELIEF; z >= Z_RELIEF_MIN; z--) {
    const n = 2 ** z, x = Math.floor(xm * n), y = Math.floor(ym * n), h = RELIEF_PRET.get(z + "/" + y + "/" + x);
    if (h) return enRayon(altitudeDans(h, xm * n - x, ym * n - y));
  }
  return 0;
}
// le relief sous la caméra, même hors du champ (la caméra est derrière ce qu'elle regarde quand la vue est inclinée)
function demanderReliefSous(lat, lon) {
  const n = 2 ** 11, x = Math.floor((((lon + 180) / 360) % 1 + 1) % 1 * n), y = Math.floor(latVersMerc(lat) * n);
  if (!RELIEF.has("11/" + y + "/" + x)) chargerRelief(11, y, x);
}

// ---- détails : arbre de tuiles, comme Google Earth ----
// Chaque tuile visible est coupée en 4 tant qu'elle occupe trop de place à l'écran (jusqu'au niveau 19) : tout
// l'écran est net, quelle que soit l'altitude. Pendant qu'une image précise arrive, la tuile montre le bout qui lui
// correspond dans l'image de sa « parente », puis passe de l'une à l'autre en fondu. Deux tuiles ne se recouvrent donc
// jamais : avant la 10.2, la parente entière restait dessous et la traversait par endroits (taches floues). Les tuiles déjà vues restent en mémoire.
const Z_MAX = 19, MAX_TUILES = 600, MAX_REQUETES = 10;  // 600 tuiles ≈ 210 Mo de mémoire graphique
const TUILES = new Map();          // "z/y/x" -> { z, y, x, mesh, etat: "attente" | "charge" | "pret" | "echec", vu, prio }
const ANISO = rendu.capabilities.getMaxAnisotropy();
const _frustum = new THREE.Frustum(), _mat = new THREE.Matrix4(), _sph = new THREE.Sphere();
const _geo = new Map();            // géométrie de contrôle des tuiles (centre, rayon, taille) : calculée une fois
function geoTuile(z, y, x) {
  const k = z + "/" + y + "/" + x; let g = _geo.get(k); if (g) return g;
  const n = 2 ** z, lon0 = x / n * 360 - 180, lon1 = (x + 1) / n * 360 - 180, lat0 = mercVersLat(y / n), lat1 = mercVersLat((y + 1) / n);
  const c = versXYZ((lat0 + lat1) / 2, (lon0 + lon1) / 2);
  const coins = [versXYZ(lat0, lon0), versXYZ(lat0, lon1), versXYZ(lat1, lon0), versXYZ(lat1, lon1)];
  const r = Math.max(...coins.map(p => p.distanceTo(c)));
  g = { c, r, c0: c.clone(), r0: r, v: -1, L: Math.max(coins[0].distanceTo(coins[1]), coins[2].distanceTo(coins[3]), coins[0].distanceTo(coins[2])) };
  if (_geo.size > 6000) _geo.clear();
  _geo.set(k, g); return g;
}
// Le volume réel d'une tuile, relief compris : sans lui, une tuile de montagne au premier plan passe pour « hors du champ » (trou).
function volume(z, y, x) {
  const g = geoTuile(z, y, x);
  if (g.v === versionRelief || z < Z_RELIEF_MIN) return g;
  g.v = versionRelief;
  const [h, zr] = reliefPret(z, y, x);
  if (!h) return g;
  const f = 2 ** (z - zr), ox = (x - (x >> (z - zr)) * f) / f, oy = (y - (y >> (z - zr)) * f) / f;
  let bas = 1e9, haut = -1e9;
  for (let j = 0; j <= 4; j++) for (let i = 0; i <= 4; i++) { const a = altitudeDans(h, ox + i / 4 / f, oy + j / 4 / f); if (a < bas) bas = a; if (a > haut) haut = a; }
  g.c.copy(g.c0).setLength(1 + enRayon((bas + haut) / 2)); g.r = g.r0 + enRayon((haut - bas) / 2 + 60);
  return g;
}
// les altitudes les plus précises DÉJÀ reçues pour une tuile : [altitudes, niveau] ou [null, 0]
function reliefPret(z, y, x) {
  for (let zr = Math.min(z, Z_RELIEF); zr >= Z_RELIEF_MIN; zr--) {
    const d = z - zr, h = RELIEF_PRET.get(zr + "/" + (y >> d) + "/" + (x >> d));
    if (h) return [h, zr];
  }
  return [null, 0];
}
// Maillage d'une tuile : grille posée sur la sphère, soulevée par le relief s'il est connu (h : altitudes de la tuile
// ancêtre de niveau zr), normales calculées sur la grille prolongée d'un cran (pas de couture d'éclairage entre tuiles),
// et une « jupe » qui descend sous les bords (pas de fente entre deux tuiles de précision différente).
function grille(z, y, x, h, zr) {
  const n = 2 ** z, seg = h ? (z <= Z_RELIEF ? 32 : 16) : (z < 8 ? 16 : 8), pos = [], nor = [], uvs = [], idx = [];
  const lon0 = x / n * 360 - 180, lon1 = (x + 1) / n * 360 - 180, R = 1.000003;
  const f = 2 ** (z - zr), ox = h ? (x - (x >> (z - zr)) * f) / f : 0, oy = h ? (y - (y >> (z - zr)) * f) / f : 0;
  const point = (i, j) => {
    const lat = mercVersLat(Math.max(0, Math.min(1, (y + j / seg) / n))), lon = lon0 + (lon1 - lon0) * i / seg;
    return versXYZ(lat, lon, R + (h ? enRayon(altitudeDans(h, ox + i / seg / f, oy + j / seg / f)) : 0));
  };
  const P = [];
  for (let j = -1; j <= seg + 1; j++) { const ligne = []; for (let i = -1; i <= seg + 1; i++) ligne.push(point(i, j)); P.push(ligne); }
  const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _n = new THREE.Vector3();
  for (let j = 0; j <= seg; j++) for (let i = 0; i <= seg; i++) {
    const p = P[j + 1][i + 1];
    _a.subVectors(P[j + 1][i + 2], P[j + 1][i]); _b.subVectors(P[j][i + 1], P[j + 2][i + 1]);
    _n.crossVectors(_a, _b).normalize(); if (_n.dot(p) < 0) _n.negate();
    pos.push(p.x, p.y, p.z); nor.push(_n.x, _n.y, _n.z); uvs.push(i / seg, 1 - j / seg);
  }
  for (let j = 0; j < seg; j++) for (let i = 0; i < seg; i++) { const a = j * (seg + 1) + i, b = a + 1, c = a + seg + 1, d = c + 1; idx.push(a, c, b, b, c, d); }
  // jupe : le tour de la tuile, recopié plus bas vers le centre de la Terre
  const tour = [];
  for (let i = 0; i < seg; i++) tour.push([i, 0]);
  for (let j = 0; j < seg; j++) tour.push([seg, j]);
  for (let i = seg; i > 0; i--) tour.push([i, seg]);
  for (let j = seg; j > 0; j--) tour.push([0, j]);
  const prof = 1 - Math.max(geoTuile(z, y, x).L * 0.04, 2e-6), base = (seg + 1) * (seg + 1);
  tour.forEach(([i, j], k) => {
    const v = j * (seg + 1) + i; pos.push(pos[v * 3] * prof, pos[v * 3 + 1] * prof, pos[v * 3 + 2] * prof);
    nor.push(nor[v * 3], nor[v * 3 + 1], nor[v * 3 + 2]); uvs.push(uvs[v * 2], uvs[v * 2 + 1]);
    const w = tour[(k + 1) % tour.length], v2 = w[1] * (seg + 1) + w[0], s1 = base + k, s2 = base + (k + 1) % tour.length;
    idx.push(v, s1, v2, v2, s1, s2);
  });
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2)); g.setIndex(idx);
  return g;
}
function maillage(z, y, x, h = null, zr = 0) {
  const m = new THREE.Mesh(grille(z, y, x, h, zr), suivre(materiau(null)));
  m.material.side = THREE.DoubleSide; m.material.forceSinglePass = true; m.material.uniforms.opacite.value = 1; m.material.uniforms.fondu.value = 0;
  m.material.uniforms.aRelief.value = h ? 1 : 0; m.material.uniforms.holo.value = S.holoGlobe ?? 1;   // pas de flash holo en arrivant
  m.renderOrder = z; m.visible = false; globe.add(m);
  return m;
}
// relief à utiliser pour une tuile : celui de son ancêtre de niveau ≤ 14 (rien au-dessus du niveau 7 : invisible de si haut)
function reliefPour(z, y, x) {
  if (z < Z_RELIEF_MIN) return Promise.resolve([null, 0]);
  const zr = Math.min(z, Z_RELIEF), d = z - zr;
  return chargerRelief(zr, y >> d, x >> d).then(h => [h, zr]);
}
function tuileDe(z, y, x) {
  const k = z + "/" + y + "/" + x; let t = TUILES.get(k);
  if (!t) { t = { k, z, y, x, mesh: null, etat: "attente", vu: 0, prio: 1e9 }; TUILES.set(k, t); }
  return t;
}
// Téléchargement + décodage hors du fil principal (pas d'à-coup), au plus 8 à la fois, les plus utiles d'abord.
let requetes = 0;
function charger(t) {
  t.etat = "charge"; requetes++;
  const relief = reliefPour(t.z, t.y, t.x);           // altitudes et image arrivent en parallèle
  fetch(urlTuile(t.z, t.y, t.x)).then(r => { if (!r.ok) throw new Error(r.status === 404 ? "absente" : "reseau"); return r.blob(); })
    .then(b => createImageBitmap(b, { imageOrientation: "flipY" }))
    .then(img => relief.then(([h, zr]) => [img, h, zr]))
    .then(([img, h, zr]) => {
      if (!TUILES.has(t.k)) { img.close && img.close(); return; }
      const tex = new THREE.Texture(img); tex.flipY = false; tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = ANISO; tex.needsUpdate = true;
      if (!t.mesh) t.mesh = maillage(t.z, t.y, t.x, h, zr);
      else if (h && zr > (t.zr || 0)) refaire(t, h, zr);
      t.zr = Math.max(t.zr || 0, zr);
      t.mesh.material.uniforms.carte.value = tex; t.mesh.material.uniforms.aCarte.value = 1; t.etat = "pret";
    })
    .catch(e => {
      if (e && e.message === "absente") t.etat = "echec";          // pas d'image plus précise ici : on n'insistera plus
      else { t.etat = "attente"; t.pause = performance.now() + 5000; }   // coupure réseau : on réessaiera
    })
    .finally(() => { requetes--; S.arbreSale = true; pomper(); });
}
function pomper() {
  if (requetes >= MAX_REQUETES) return;
  const maintenant = performance.now();
  const attente = [...TUILES.values()].filter(t => t.etat === "attente" && t.prio < 1e9 && !(t.pause > maintenant)).sort((a, b) => a.prio - b.prio);
  for (const t of attente) { if (requetes >= MAX_REQUETES) break; charger(t); }
}
// En attendant l'image d'une tuile : le bout qui lui correspond dans l'image d'une parente déjà reçue.
function emprunter(t, p) {
  if (!t.mesh) { const [h, zr] = reliefPret(t.z, t.y, t.x); t.mesh = maillage(t.z, t.y, t.x, h, zr); t.zr = zr; }
  if (t.parente === p) return;
  const u = t.mesh.material.uniforms, f = 2 ** (t.z - p.z);
  u.avant.value = p.mesh.material.uniforms.carte.value; u.aAvant.value = 1; t.parente = p;
  u.decoupe.value.set((t.x - p.x * f) / f, 1 - (t.y - p.y * f + 1) / f, 1 / f);
}
function refaire(t, h, zr) { t.mesh.geometry.dispose(); t.mesh.geometry = grille(t.z, t.y, t.x, h, zr); t.mesh.material.uniforms.aRelief.value = 1; t.zr = zr; }
function rendreImage(t) { if (!t.parente) return; const u = t.mesh.material.uniforms; u.avant.value = null; u.aAvant.value = 0; t.parente = null; }
function liberer(t) {
  for (const e of TUILES.values()) if (e.parente === t) rendreImage(e);      // plus personne ne lit cette image
  if (t.mesh) { globe.remove(t.mesh); t.mesh.geometry.dispose(); const tx = t.mesh.material.uniforms.carte.value; if (tx) { if (tx.image && tx.image.close) tx.image.close(); tx.dispose(); }
    t.mesh.material.dispose(); materiaux.delete(t.mesh.material); }
  TUILES.delete(t.k);
}
const AFFICHEES = new Set();
function majDetails(maintenant) {
  const cam = camera.position, dCam = cam.length();
  if (!S.arbreSale && maintenant - (S.arbreT || 0) < 120 && S.arbreCam && S.arbreCam.distanceToSquared(cam) < 1e-14) return;
  S.arbreSale = false; S.arbreT = maintenant; S.arbreCam = cam.clone();
  camera.updateMatrixWorld(); _mat.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse); _frustum.setFromProjectionMatrix(_mat);
  const horizon = Math.acos(Math.min(1, 1 / dCam)), echelle = innerHeight / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2));
  // une tuile fait 256 pixels : on la coupe dès qu'elle couvrirait plus de 256 pixels RÉELS de l'écran (écrans haute
  // densité compris) ; si la carte graphique peine, la définition baisse (PERF.ratio) et le seuil suit
  const seuil = 256 / Math.max(PERF.ratio, 1), zMaxVol = vol ? 9 : Z_MAX;     // en plein vol : tuiles grossières seulement
  // Raffinement par ordre d'importance : on coupe toujours d'abord la tuile la plus grande à l'écran. En vue inclinée,
  // le budget va donc au premier plan (net) avant les lointains (qui restent un peu flous, comme dans Google Earth).
  const BUDGET = 340, ouvertes = [];
  const mesurer = (z, y, x) => {
    const g = volume(z, y, x);
    if (g.c.angleTo(cam) - g.r * 1.05 > horizon) return;                       // derrière l'horizon
    if (!_frustum.intersectsSphere(_sph.set(g.c, g.r))) return;                // hors du champ
    ouvertes.push([z, y, x, g.L / Math.max(g.c.distanceTo(cam) - g.r, 1e-7) * echelle]);   // sa taille à l'écran
  };
  for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) mesurer(3, y, x);     // le niveau 3 est déjà la texture du globe
  const feuilles = [];
  while (ouvertes.length) {
    let im = 0; for (let i = 1; i < ouvertes.length; i++) if (ouvertes[i][3] > ouvertes[im][3]) im = i;
    const [z, y, x, px] = ouvertes[im]; ouvertes[im] = ouvertes[ouvertes.length - 1]; ouvertes.pop();
    const connue = TUILES.get(z + "/" + y + "/" + x);
    const couper = z < zMaxVol && px > seuil && !(connue && connue.etat === "echec")   // pas d'image plus précise ici : inutile de descendre
      && feuilles.length + ouvertes.length + 4 <= BUDGET;
    if (couper) { for (let dy = 0; dy < 2; dy++) for (let dx = 0; dx < 2; dx++) mesurer(z + 1, y * 2 + dy, x * 2 + dx); }
    else if (z >= 4) feuilles.push([z, y, x, px]);
  }
  // ce qu'on affiche : chaque feuille prête, sinon sa parente prête la plus proche (du flou au net, sans trou)
  for (const t of TUILES.values()) t.prio = 1e9;
  const voulues = new Set(), preteuses = new Set();
  let refaites = 0;
  for (const [z, y, x] of feuilles) {
    const t = tuileDe(z, y, x); t.vu = maintenant;
    if (z >= Z_RELIEF_MIN && (t.zr || 0) < Math.min(z, 11)) {                         // d'abord un relief grossier partout : pas de morceaux à plat à côté de morceaux en relief
      const zr = Math.min(z, 11), d = z - zr; chargerRelief(zr, y >> d, x >> d);
      if (t.mesh && refaites < 40) { const [h, zp] = reliefPret(z, y, x); if (h && zp > (t.zr || 0)) { refaire(t, h, zp); refaites++; } }
    }
    const d = geoTuile(z, y, x).c.distanceTo(cam);
    if (t.etat === "attente") t.prio = Math.min(t.prio, z * 10 + d / dCam);          // les grossières d'abord, puis le centre
    voulues.add(t.k);
    if (t.etat !== "pret" || t.mesh.material.uniforms.fondu.value < 1) {            // en attendant : le bout d'image d'une parente
      let pz = z - 1, py = y >> 1, px = x >> 1, trouvee = false;
      while (pz >= 4) {
        const p = TUILES.get(pz + "/" + py + "/" + px);
        if (p && p.etat === "pret") { emprunter(t, p); preteuses.add(p.k); p.vu = maintenant; trouvee = true; break; }
        pz--; py >>= 1; px >>= 1;
      }
      if (!trouvee && z > 6) {                                                     // aucune : on demande vite une parente grossière
        const q = tuileDe(z - 4, y >> 4, x >> 4); q.vu = maintenant;
        if (q.etat === "attente") q.prio = Math.min(q.prio, (z - 4) * 10 - 5);
      }
    }
  }
  AFFICHEES.clear();
  for (const t of TUILES.values()) {
    const oui = voulues.has(t.k);
    if (t.mesh) t.mesh.visible = oui && (t.etat === "pret" || !!t.parente);
    if (oui) AFFICHEES.add(t.k);
  }
  // mémoire : on oublie les tuiles les moins récemment vues (jamais celles affichées ou en cours)
  if (TUILES.size > MAX_TUILES) {
    const vieilles = [...TUILES.values()].filter(t => !voulues.has(t.k) && !preteuses.has(t.k) && t.etat !== "charge").sort((a, b) => a.vu - b.vu);
    for (const t of vieilles.slice(0, TUILES.size - MAX_TUILES)) liberer(t);
  }
  pomper();
}
function animerDetails(maintenant, dt) {               // fondu d'entrée des tuiles qui viennent d'arriver
  for (const k of AFFICHEES) {
    const t = TUILES.get(k); if (!t || !t.mesh) continue;
    const u = t.mesh.material.uniforms.fondu;
    if (t.etat !== "pret" || u.value >= 1) continue;
    u.value = t.parente ? Math.min(1, u.value + dt * 3.5) : 1;
    if (u.value >= 1) rendreImage(t);
  }
}

// ============================================================ vue (caméra en orbite autour de la Terre)
const vue = { lat: 46.5, lon: 2.5, dist: 3.1 }, cible = { ...vue };
let vol = null;
// Inclinaison de la vue (0 = à la verticale) : comme Google Earth, la vue se penche vers l'horizon en descendant
// près du sol (montagnes et villes vues de biais) ; Maj + glisser (ou clic droit) la règle, V la remet droite.
const INCL_MAX = 1.3;
function inclinaisonAuto(altKm) {
  const f = Math.max(0, Math.min(1, (Math.log10(90) - Math.log10(Math.max(altKm, 0.01))) / (Math.log10(90) - Math.log10(3))));
  return Math.pow(f, 1.3) * 1.0;
}
function inclinaison() { return Math.max(0, Math.min(INCL_MAX, inclinaisonAuto((vue.dist - 1) * 6371) + (S.inclUser || 0))); }
const _haut = new THREE.Vector3(), _nord = new THREE.Vector3(), _visee = new THREE.Vector3();
function placerCamera() {
  const sol = hauteurA(vue.lat, vue.lon), visee = versXYZ(vue.lat, vue.lon, 1 + sol);
  _haut.copy(visee).normalize(); _nord.set(0, 1, 0).addScaledVector(_haut, -_haut.y).normalize();
  const a = inclinaison(), portee = vue.dist - 1;
  camera.position.copy(visee).addScaledVector(_haut, Math.cos(a) * portee).addScaledVector(_nord, -Math.sin(a) * portee);
  // jamais sous le sol : la caméra reste au moins à ≈ 40 m au-dessus du relief qu'elle survole
  const cp = camera.position, latCam = 90 - THREE.MathUtils.radToDeg(Math.acos(cp.y / cp.length())), lonCam = THREE.MathUtils.radToDeg(Math.atan2(cp.z, -cp.x)) - 180;
  if (portee < 0.01) { demanderReliefSous(latCam, lonCam); demanderReliefSous(vue.lat, vue.lon); }
  const hCam = hauteurA(latCam, lonCam);
  if (cp.length() < 1 + hCam + 6e-6) cp.setLength(1 + hCam + 6e-6);
  camera.up.copy(_nord).multiplyScalar(Math.cos(a)).addScaledVector(_haut, Math.sin(a)); camera.lookAt(visee);
  if (S.roulis) camera.rotateZ(S.roulis);                    // la caméra s'incline dans les virages, comme un avion
  const altSol = Math.max(cp.length() - 1 - hCam, 2e-6);
  camera.near = Math.max(altSol * 0.04, 1e-6); camera.updateProjectionMatrix();
  CAM_GLOBE.copy(cp).divideScalar(globe.scale.x || 1);
  S.altKm = altSol * 6371;
}
// Le globe tenu (souris ou main) suit SANS amorti, comme une vraie prise ; lâché, il garde son élan (Google Earth).
const ELAN = { lon: 0, lat: 0, t: 0 };
function tourner(dx, dy) {        // en pixels : plus on est près, plus c'est fin
  if (S.mode === "atelier") { ATC.az -= dx * 0.004; ATC.el = Math.max(0.03, Math.min(1.2, ATC.el + dy * 0.003)); S.dernierGeste = performance.now(); return; }
  const k = 0.15 * Math.min(Math.max(vue.dist - 1, 0.0005), 1);       // traverser l'écran ≈ un demi-tour de la Terre
  const dlon = -dx * k, avant = cible.lat;
  cible.lon += dlon; cible.lat = Math.max(-85, Math.min(85, cible.lat + dy * k));
  vue.lon = cible.lon; vue.lat = cible.lat;                            // direct : aucun retard
  const maintenant = performance.now(), dt = Math.max((maintenant - (ELAN.t || maintenant)) / 1000, 1 / 120);
  if (dt < 0.2) { ELAN.lon = ELAN.lon * 0.6 + 0.4 * dlon / dt; ELAN.lat = ELAN.lat * 0.6 + 0.4 * (cible.lat - avant) / dt; }
  else { ELAN.lon = 0; ELAN.lat = 0; }
  ELAN.t = maintenant;
  S.dernierGeste = maintenant; vol = null;
}
function zoomer(facteur, direct = false) {        // facteur > 1 : on s'approche ; direct : à deux mains, sans amorti
  if (S.mode === "atelier") { ATC.d = Math.max(1.4, Math.min(5, ATC.d / Math.pow(facteur, 0.5))); return; }
  const h = Math.max(cible.dist - 1, 0.00003) / facteur; cible.dist = 1 + Math.max(0.00003, Math.min(4, h));   // jusqu'à ≈ 200 m d'altitude
  if (direct) vue.dist = cible.dist;
  S.dernierGeste = performance.now(); vol = null;
}
function tenu() { return !!(tir && tir.cible === "globe") || !!(saisieMain && saisieMain.cible === "globe"); }
function appliquerElan(dt) {
  if (tenu()) { if (performance.now() - ELAN.t > 80) { ELAN.lon *= Math.exp(-dt * 12); ELAN.lat *= Math.exp(-dt * 12); } return; }   // immobile avant de lâcher : pas d'élan
  if (Math.abs(ELAN.lon) + Math.abs(ELAN.lat) < 1e-3 * Math.max(vue.dist - 1, 0.001)) { ELAN.lon = ELAN.lat = 0; return; }
  const vmax = 160 * Math.min(Math.max(vue.dist - 1, 0.0005), 1);     // élan plafonné (en degrés/s, plus fin de près)
  const n = Math.hypot(ELAN.lon, ELAN.lat); if (n > vmax) { ELAN.lon *= vmax / n; ELAN.lat *= vmax / n; }
  cible.lon += ELAN.lon * dt; cible.lat = Math.max(-85, Math.min(85, cible.lat + ELAN.lat * dt));
  vue.lon = cible.lon; vue.lat = cible.lat;
  const f = Math.exp(-dt * 3.4); ELAN.lon *= f; ELAN.lat *= f; S.dernierGeste = performance.now();
}
function allerA(lat, lon, h = 0.02, lieu = null) {
  const de = { ...vue }, dlon = ((lon - de.lon + 540) % 360) - 180;
  const ang = THREE.MathUtils.radToDeg(versXYZ(de.lat, de.lon).angleTo(versXYZ(lat, lon)));     // distance à parcourir (degrés)
  vol = { de, vers: { lat, lon: de.lon + dlon, dist: 1 + h }, debut: performance.now(), duree: 2000 + Math.min(1800, ang * 14),
          haut: Math.min(3.8, Math.max(de.dist, 1 + 0.5 + ang / 45)), sens: Math.sign(dlon) || 1, lieu };   // on prend de la hauteur : on voit les deux villes et l'arc
  S.inclUser = 0;                                       // à l'arrivée, l'inclinaison automatique (comme Google Earth)
  S.verrou = null; $("#viseur").classList.remove("actif");
  ELAN.lon = ELAN.lat = 0;
  S.dernierGeste = performance.now();
}

// ---- marqueur de lieu ----
let marqueur = null, etiquette = null;
function marquer(l) {
  if (marqueur) globe.remove(marqueur);
  marqueur = new THREE.Group();
  const p = versXYZ(l.lat, l.lon, 1);
  const pic = new THREE.Mesh(new THREE.CylinderGeometry(0.0004, 0.0004, 0.06, 6), new THREE.MeshBasicMaterial({ color: 0xffc247 }));
  pic.position.copy(versXYZ(l.lat, l.lon, 1.03)); pic.lookAt(0, 0, 0); pic.rotateX(Math.PI / 2); pic.userData.pic = true;
  const anneau = new THREE.Mesh(new THREE.RingGeometry(0.004, 0.006, 32), new THREE.MeshBasicMaterial({ color: 0xffc247, transparent: true, opacity: .9, side: THREE.DoubleSide }));
  anneau.position.copy(versXYZ(l.lat, l.lon, 1.0003)); anneau.lookAt(p.clone().multiplyScalar(2)); anneau.userData.pulse = true;
  marqueur.add(pic, anneau); marqueur.userData = l; globe.add(marqueur);
  if (!etiquette) { etiquette = document.createElement("div"); etiquette.className = "etiquette"; $("#etiquettes").appendChild(etiquette); }
  const heure = l.fuseau ? new Date().toLocaleTimeString(HappyLangue.locale(), { timeZone: l.fuseau, hour: "2-digit", minute: "2-digit" }) : "";
  etiquette.innerHTML = ""; etiquette.className = "etiquette"; etiquette.style.visibility = "";
  const b = document.createElement("b"); b.textContent = l.nom.toUpperCase(); etiquette.append(b,
    document.createTextNode(` ${l.pays || ""}${heure ? " · " + heure + " heure locale" : ""} · ${l.lat.toFixed(3)}°, ${l.lon.toFixed(3)}°`));
}
async function chercher(texte) {
  if (!texte.trim()) return;
  etat("Recherche de « " + texte + " »…");
  const lire = chemin => fetch(chemin + encodeURIComponent(texte), { headers: { "X-Jarvis-Token": JETON } }).then(r => r.json()).catch(() => null);
  // « les salles Neoness », « pharmacies autour de moi » : plusieurs lieux ; « Lyon » : un lieu (et sinon on tente les lieux)
  const plusieurs = /^(?:les?|des|toutes?|tous)\s|\b(?:autour|pr[eè]s|proches?|coin)\b/i.test(texte.trim());
  if (!plusieurs) { const l = await lire("/api/holo/lieu?q="); if (l && !l.erreur) return aller(l); }
  const r = await lire("/api/holo/lieux?q=");
  if (r && r.lieux) return afficherLieux(r);
  etat(r && r.erreur ? r.erreur : "Lieu introuvable.");
}
function aller(l) {
  if (S.mode !== "terre") mode("terre");                // « montre-moi Lyon » : on quitte l'atelier pour la Terre
  const de = S.dernierLieu || { lat: vue.lat, lon: vue.lon };
  allerA(l.lat, l.lon, 0.015, l); marquer(l); tracerArc(de, l, vol ? vol.duree : 2000);
  S.dernierLieu = { lat: l.lat, lon: l.lon };
  etat(`${l.nom}${l.pays ? ", " + l.pays : ""}`);
}

// ---- résultats d'une recherche de lieux (« les salles Neoness autour de moi ») : repères numérotés sur le globe + liste
const LIEUX = { groupe: null, badges: [], r: null };
function effacerLieux() {
  if (LIEUX.groupe) { globe.remove(LIEUX.groupe); LIEUX.groupe.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); }
  LIEUX.badges.forEach(b => b.el.remove());
  LIEUX.groupe = null; LIEUX.badges = []; LIEUX.r = null;
  const p = $("#lieux"); if (p) p.hidden = true;
}
// centre et étendue d'un ensemble de points (pur, testable) : moyenne des directions, plus grand écart en radians
function cadrerLieux(points) {
  const s = new THREE.Vector3();
  points.forEach(p => s.add(versXYZ(p.lat, p.lon)));
  if (s.lengthSq() < 1e-9) return { lat: points[0].lat, lon: points[0].lon, ecart: Math.PI / 2 };
  s.normalize();
  const lat = THREE.MathUtils.radToDeg(Math.asin(Math.max(-1, Math.min(1, s.y))));
  // versXYZ : x = -sin(phi)cos(th), z = sin(phi)sin(th), th = lon + 180°
  const lon = ((THREE.MathUtils.radToDeg(Math.atan2(s.z, -s.x)) - 180) + 540) % 360 - 180;
  const ecart = Math.max(...points.map(p => versXYZ(p.lat, p.lon).angleTo(s)));
  return { lat, lon, ecart };
}
function afficherLieux(r) {
  if (!r || !Array.isArray(r.lieux) || !r.lieux.length) return;
  if (S.mode !== "terre") mode("terre");
  effacerLieux(); LIEUX.r = r;
  const g = new THREE.Group(), depuis = r.depuis || r.centre;
  const repere = (l, couleur, i) => {
    const pic = new THREE.Mesh(new THREE.CylinderGeometry(0.0004, 0.0004, 0.04, 6), new THREE.MeshBasicMaterial({ color: couleur }));
    const anneau = new THREE.Mesh(new THREE.RingGeometry(0.003, 0.0045, 28), new THREE.MeshBasicMaterial({ color: couleur, transparent: true, opacity: .9, side: THREE.DoubleSide }));
    const p = versXYZ(l.lat, l.lon, 1.0003); anneau.position.copy(p); anneau.lookAt(p.clone().multiplyScalar(2));
    pic.position.copy(versXYZ(l.lat, l.lon, 1.02)); pic.lookAt(0, 0, 0); pic.rotateX(Math.PI / 2);
    pic.userData = { lat: l.lat, lon: l.lon, pic: true }; anneau.userData = { pulse: true, phase: i * 0.7, lat: l.lat, lon: l.lon };
    g.add(pic, anneau);
    const el = document.createElement("div"); el.className = "badge-lieu" + (i < 0 ? " vous" : "");
    const n = document.createElement("b"); n.textContent = i < 0 ? "◎" : String(i + 1); el.appendChild(n);
    if (i < 0 || r.lieux.length <= 6) { const s = document.createElement("span"); s.textContent = i < 0 ? "VOUS" : l.nom; el.appendChild(s); }
    $("#etiquettes").appendChild(el); LIEUX.badges.push({ el, lat: l.lat, lon: l.lon });
  };
  if (depuis && r.zone !== "pays") repere(depuis, 0x5ad8ff, -1);
  r.lieux.forEach((l, i) => repere(l, 0xffc247, i));
  globe.add(g); LIEUX.groupe = g;
  // la liste à gauche : un clic vole jusqu'au lieu et affiche sa fiche
  const p = $("#lieux"); p.hidden = false;
  $("#lieux-titre").textContent = String(r.requete || "Lieux").toUpperCase();
  const ou = r.zone === "pays" ? `${r.centre.nom}` : `${r.rayon_km} km autour de ${r.centre.nom}`;
  $("#lieux-sous").textContent = `${r.lieux.length} résultat${r.lieux.length > 1 ? "s" : ""} · ${ou} · ${r.source || "OpenStreetMap"}`;
  const liste = $("#lieux-liste"); liste.textContent = "";
  r.lieux.forEach((l, i) => {
    const b = document.createElement("button"); b.type = "button";
    const t = document.createElement("div"); t.className = "l1";
    const num = document.createElement("b"); num.textContent = String(i + 1);
    const nom = document.createElement("span"); nom.textContent = l.nom;
    const d = document.createElement("em"); d.textContent = `${String(l.distance_km).replace(".", ",")} km`;
    t.append(num, nom, d); b.appendChild(t);
    const info = [l.adresse, l.horaires].filter(Boolean).join(" · ");
    if (info) { const s = document.createElement("div"); s.className = "l2"; s.textContent = info; b.appendChild(s); }
    b.addEventListener("click", () => {
      liste.querySelectorAll("button.on").forEach(x => x.classList.remove("on")); b.classList.add("on");
      // on descend à l'échelle d'une rue (≈ 8 km d'altitude), la fiche dit le nom et la distance
      const cible = { nom: l.nom, pays: `${String(l.distance_km).replace(".", ",")} km`, lat: l.lat, lon: l.lon };
      if (S.mode !== "terre") mode("terre");
      allerA(l.lat, l.lon, 0.0013, cible); marquer(cible); etiquette.style.visibility = "";
      S.dernierLieu = { lat: l.lat, lon: l.lon };
      etat(`${l.nom}${l.adresse ? " · " + l.adresse : ""}`);
    });
    liste.appendChild(b);
  });
  // cadrage : tous les résultats proches (et toi) dans l'écran
  const vus = r.lieux.slice(0, 10).concat(depuis && r.zone !== "pays" ? [depuis] : []);
  const c = cadrerLieux(vus);
  const h = Math.max(0.003, Math.min(2.2, c.ecart * 3.4));
  const de = S.dernierLieu || { lat: vue.lat, lon: vue.lon };
  allerA(c.lat, c.lon, h, null); tracerArc(de, c, vol ? vol.duree : 2000);
  S.dernierLieu = { lat: c.lat, lon: c.lon };
  if (marqueur) { globe.remove(marqueur); marqueur = null; } if (etiquette) etiquette.style.visibility = "hidden";
  etat(`${r.lieux.length} résultat${r.lieux.length > 1 ? "s" : ""} : ${r.requete}`);
}
function animerLieux(t, terre) {
  if (!LIEUX.groupe) return;
  const k = Math.max(0.0015, Math.min(1, (vue.dist - 1) / 0.25));     // taille constante à l'écran, comme le repère d'un lieu
  LIEUX.groupe.children.forEach(o => {
    if (o.userData.pulse) { o.scale.setScalar(k * (1 + 0.35 * Math.sin(t * 4 + o.userData.phase))); if (o.userData.lat != null) o.position.copy(versXYZ(o.userData.lat, o.userData.lon, 1.0003 + hauteurA(o.userData.lat, o.userData.lon))); }
    else { o.scale.setScalar(k); o.position.copy(versXYZ(o.userData.lat, o.userData.lon, 1 + hauteurA(o.userData.lat, o.userData.lon) + 0.02 * k)); }
  });
  for (const b of LIEUX.badges) {
    const sol = versXYZ(b.lat, b.lon, 1), dos = sol.clone().sub(camera.position).dot(sol) > 0;
    if (!terre || dos) { b.el.style.display = "none"; continue; }
    const p = versXYZ(b.lat, b.lon, 1 + Math.min(0.02, (vue.dist - 1) * 0.12)).project(camera);
    b.el.style.display = "block"; b.el.style.left = ((p.x + 1) / 2 * innerWidth) + "px"; b.el.style.top = ((1 - p.y) / 2 * innerHeight) + "px";
  }
}

// ---- arc lumineux entre le lieu précédent et le nouveau (dessiné pendant le vol, puis parcouru d'impulsions)
const arcs = [];
function tracerArc(de, vers, duree) {
  const a = versXYZ(de.lat, de.lon), b = versXYZ(vers.lat, vers.lon), ang = a.angleTo(b);
  if (ang < 0.035 || ang > 3.1) return;
  const axe = new THREE.Vector3().crossVectors(a, b).normalize(), pts = [];
  for (let i = 0; i <= 96; i++) { const u = i / 96; pts.push(a.clone().applyAxisAngle(axe, ang * u).multiplyScalar(1.002 + Math.sin(Math.PI * u) * (0.03 + ang * 0.11))); }
  const m = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 180, 0.0016, 6, false), new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { trace: { value: 0 }, temps: { value: 0 }, vie: { value: 1 } },
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `uniform float trace; uniform float temps; uniform float vie; varying vec2 vUv;
      void main() {
        if (vUv.x > trace) discard;
        float tete = exp(-pow((vUv.x - trace) * 22.0, 2.0)) * (1.0 - step(0.999, trace));
        float impulsion = exp(-pow((fract(vUv.x - temps * 0.4) - 0.5) * 10.0, 2.0)) * step(0.999, trace);
        float k = max(tete, impulsion);
        gl_FragColor = vec4(mix(vec3(0.35, 0.85, 1.0), vec3(1.0, 0.78, 0.3), k) * (0.6 + 1.8 * k), (0.45 + 0.55 * k) * vie);
      }` }));
  m.userData = { debut: performance.now(), duree: duree * 0.85 };
  globe.add(m); arcs.push(m);
  while (arcs.length > 4) { const o = arcs.shift(); globe.remove(o); o.geometry.dispose(); o.material.dispose(); }
}
function animerArcs(maintenant, t) {
  const loin = Math.max(0, Math.min(1, (vue.dist - 1.12) / 0.35));     // de près, le tube serait énorme à l'écran : il s'efface
  arcs.forEach((m, i) => {
    m.visible = loin > 0.01;
    const u = m.material.uniforms, a = Math.min(1, (maintenant - m.userData.debut) / m.userData.duree);
    u.trace.value = a >= 1 ? 1 : 1 - Math.pow(1 - a, 2); u.temps.value = t;
    m.userData.vie = (m.userData.vie ?? 1) + ((i === arcs.length - 1 ? 1 : 0.4) - (m.userData.vie ?? 1)) * 0.05;
    u.vie.value = m.userData.vie * loin;
  });
}

// ---- verrouillage de la cible à l'arrivée : viseur qui se resserre + fiche tapée lettre par lettre
function verrouiller(l) {
  S.verrou = l;
  const v = $("#viseur"); v.classList.remove("actif"); void v.offsetWidth; v.classList.add("actif");
  if (!etiquette) return;
  const heure = l.fuseau ? new Date().toLocaleTimeString(HappyLangue.locale(), { timeZone: l.fuseau, hour: "2-digit", minute: "2-digit" }) : "";
  const lignes = [["l1", "◆ CIBLE VERROUILLÉE"], ["l2", l.nom.toUpperCase() + (l.pays ? " · " + l.pays.toUpperCase() : "")],
    ["l3", `${Math.abs(l.lat).toFixed(3)}° ${l.lat >= 0 ? "N" : "S"} · ${Math.abs(l.lon).toFixed(3)}° ${l.lon >= 0 ? "E" : "O"}`]];
  if (heure) lignes.push(["l3", "HEURE LOCALE " + heure]);
  if (l.population) lignes.push(["l3", "POPULATION " + Number(l.population).toLocaleString(HappyLangue.locale())]);
  etiquette.className = "etiquette fiche"; etiquette.textContent = "";
  const els = lignes.map(([c]) => { const d = document.createElement("div"); d.className = c; etiquette.appendChild(d); return d; });
  let i = 0, j = 0; clearInterval(S.frappe);
  S.frappe = setInterval(() => {                        // effet machine à écrire
    if (S.verrou !== l || i >= lignes.length) { clearInterval(S.frappe); return; }
    j += 2; els[i].textContent = lignes[i][1].slice(0, j);
    if (j >= lignes[i][1].length) { i++; j = 0; }
  }, 16);
}

// ---- satellites en orbite (avec leur traînée)
const satellites = [];
for (let i = 0; i < 5; i++) {
  const pivot = new THREE.Group(); pivot.rotation.set((i * 37 % 100 - 50) * Math.PI / 180, i * 1.27, 0); scene.add(pivot);
  const sat = new THREE.Mesh(new THREE.OctahedronGeometry(0.007), new THREE.MeshBasicMaterial({ color: 0xcdf3ff }));
  const n = 48, pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
  for (let k = 0; k < n; k++) { const f = 1 - k / n; col.set([0.35 * f, 0.85 * f, f], k * 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  const trainee = new THREE.Line(g, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false }));
  pivot.add(sat, trainee);
  satellites.push({ pivot, sat, trainee, r: 1.2 + i * 0.075, v: 0.32 - i * 0.035, phase: i * 2.1, n });
}
function animerSatellites(t) {
  const visibles = vue.dist > 1.5;
  for (const s of satellites) {
    s.pivot.visible = visibles; if (!visibles) continue;
    const a0 = s.phase + t * s.v, p = s.trainee.geometry.attributes.position;
    s.sat.position.set(s.r * Math.cos(a0), 0, s.r * Math.sin(a0)); s.sat.rotation.y = t * 2;
    for (let k = 0; k < s.n; k++) { const a = a0 - k * 0.018; p.setXYZ(k, s.r * Math.cos(a), 0, s.r * Math.sin(a)); }
    p.needsUpdate = true;
  }
}

// ---- mode cinéma : barre de boutons, aide et compteurs masqués (pour filmer)
function cinema(oui) { S.cinema = !!oui; document.body.classList.toggle("cinema", S.cinema); }

// ============================================================ objets 3D
const objets = new THREE.Group(); scene.add(objets);       // placé à droite de la vue à chaque image ; l'objet garde SA rotation
let objet = null, generationObjet = 0;
// l'objet flotte à droite de la vue, à distance fixe de la caméra (même taille à l'écran quel que soit le zoom)
const posObjet = () => { const d = camera.position.clone().normalize(), droite = new THREE.Vector3().crossVectors(camera.up, d).normalize();
  return camera.position.clone().addScaledVector(d, -2.2).addScaledVector(droite, S.objetCentre ? 0 : 0.95).addScaledVector(camera.up, -0.05); };
function libererObjet(o) {
  if (!o) return; o.userData.aFiger?.prevue?.traverse(m => m.geometry?.dispose());
  const importe = !o.userData.integre && !o.userData.systeme, autonome = importe;
  const geometries = new Set(), materiaux = new Set(), textures = new Set();
  const ajouterMateriau = m => { for (const a of Array.isArray(m) ? m : [m]) if (a && a.isMaterial) {
    materiaux.add(a); for (const v of Object.values(a)) if (v && v.isTexture) textures.add(v);
  } };
  o.traverse(m => {
    if (m.geometry && !m.userData.sansHabillage) geometries.add(m.geometry);
    if (m.userData.traits) geometries.add(m.userData.traits.geometry);
    if (m.userData.surfaceHolo) ajouterMateriau(m.userData.surfaceHolo);
    if (autonome) { ajouterMateriau(m.material); ajouterMateriau(m.userData.original);
    }
  });
  geometries.forEach(g => g.dispose());
  materiaux.forEach(m => m.dispose()); textures.forEach(t => { if (t !== textureMicroMetal) t.dispose(); });
}
function rangerObjet(invalider = true) {
  if (invalider) generationObjet++;
  refermerPiece(false);
  if (!objet) return;
  if (objet.userData.pieceIso || objet.userData.pieceMasquee || objet.userData.piecesMasquees?.size) restaurerPieces();
  const ancien = objet; objet = null; objets.remove(ancien); libererObjet(ancien); majArmureMk();
}
function normaliser(o, taille = 0.75, precis = false) {
  o.updateMatrixWorld(true);                               // les os d'abord : sans eux, un personnage articulé serait mesuré de travers
  const b = new THREE.Box3().setFromObject(o, precis), s = b.getSize(new THREE.Vector3()), c = b.getCenter(new THREE.Vector3());
  const k = taille / Math.max(s.x, s.y, s.z, 1e-6); o.scale.setScalar(k); o.position.sub(c.multiplyScalar(k));
  const g = new THREE.Group(); g.add(o); return g;
}
// Entre deux textures, la main est rendue à l'affichage : l'atelier reste fluide pendant qu'une armure se prépare.
const souffler = () => new Promise(r => setTimeout(r, 0));
/** Les armures : chaque maille du fichier est une plaque, nommée dans holo-armure.js. */
function preparerPiecesArmure(source) {
  const etiquettes = new Map(), pieces = [];
  source.traverse(m => { const p = m.isMesh && pieceArmure(m.name); if (p) pieces.push([m, p]); });
  for (const [m, p] of pieces) {
    // La tête éclate d'un seul bloc, puis s'ouvre pièce par pièce autour de son centre : la visière ne reste pas seule en l'air.
    Object.assign(m.userData, { zoneArmure: p.zone, groupeEclatement: p.bloc, nomBase: p.bloc, detailPiece: true, nomPiece: p.nom, role: p.role, bloc: p.ensemble, rang: p.rang });
    // Le masque est une grande surface plate en métal quasi miroir, tournée vers la caméra : il reflétait le fond sombre du studio
    // et paraissait noir. Il a sa propre matière, moins miroir, qui garde sa couleur.
    if (p.zone === "masque" && m.material.isMeshStandardMaterial) {
      const mat = m.material.clone(); mat.metalnessMap = null; mat.roughnessMap = null; mat.metalness = 0.72; mat.roughness = 0.4; mat.envMapIntensity = 1.8; m.material = mat;
    }
    const vu = etiquettes.get(p.zone); if (!vu || m.geometry.attributes.position.count > vu[0].geometry.attributes.position.count) etiquettes.set(p.zone, [m, p.court]);
  }
  for (const [m, court] of etiquettes.values()) m.userData.nom = court;           // une étiquette par zone, sur sa plus grande pièce : lisible même avec toutes les pièces
}

function preparerVueEclatee(o, parCentre = false) {       // parCentre : fichier quelconque, l'origine de ses pièces ne veut rien dire
  o.updateMatrixWorld(true);
  const boite = new THREE.Box3().setFromObject(o), centre = boite.getCenter(new THREE.Vector3());
  const taille = Math.max(...boite.getSize(new THREE.Vector3()).toArray(), 1e-4), pieces = [], groupes = new Map();
  o.traverse(m => { if (m.isMesh && !m.userData.sansHabillage && !m.userData.sansArmure) pieces.push(m); });
  for (const m of pieces) {
    const groupe = m.userData.groupeEclatement; if (!groupe) continue;
    const b = new THREE.Box3().setFromObject(m); if (b.isEmpty()) continue;
    const p = b.getCenter(new THREE.Vector3()), g = groupes.get(groupe) || { somme: new THREE.Vector3(), nombre: 0 };
    g.somme.add(p); g.nombre++; groupes.set(groupe, g);
  }
  for (const g of groupes.values()) g.centre = g.somme.multiplyScalar(1 / g.nombre);
  const familles = new Map();   // centre de chaque coque découpée, pour que ses éléments s'écartent aussi entre eux
  for (const m of pieces) if (m.userData.nomBase) (familles.get(m.userData.nomBase) || familles.set(m.userData.nomBase, new THREE.Box3()).get(m.userData.nomBase)).expandByObject(m);
  const AVANT = { A: [0, 1], B: [0, -1], C: [-1, 0], D: [1, 0] }[o.userData.decoupe?.corps], blocs = new Map(); if (AVANT) for (const m of pieces) { const k = m.userData.corps?.bloc; if (k) (blocs.get(k) || blocs.set(k, new THREE.Box3()).get(k)).expandByObject(m); }
  pieces.forEach((m, i) => {
    const monde = parCentre ? new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3()) : m.getWorldPosition(new THREE.Vector3()), groupe = groupes.get(m.userData.groupeEclatement);
    const direction = (groupe ? groupe.centre : monde).clone().sub(centre);
    if (direction.lengthSq() < 1e-8) {
      const graine = String(m.userData.groupeEclatement || i).split("").reduce((n, c) => n + c.charCodeAt(0), 0);
      const a = graine * 2.399963; direction.set(Math.cos(a), ((graine % 5) - 2) * 0.22, Math.sin(a));
    }
    if (AVANT && m.userData.corps) {                              // un corps s'ouvre en largeur, ses plaques avant et arrière s'écartent ; une main s'ouvre autour de sa paume, le masque part devant
      const c = m.userData.corps, b = blocs.get(c.bloc)?.getCenter(new THREE.Vector3()), p = (b || monde).clone().sub(centre), av = new THREE.Vector3(AVANT[0], 0, AVANT[1]).applyQuaternion((o.userData.decoupe.groupe || o).getWorldQuaternion(new THREE.Quaternion())), devant = p.dot(av);
      direction.copy(p).addScaledVector(av, -devant).multiply(new THREE.Vector3(1, .28, 1)); direction.addScaledVector(av, devant * 1.1 + Math.sign(devant || 1) * taille * .035);
      if (b) direction.addScaledVector(monde.clone().sub(b), c.cle === "masque" ? 0 : c.bloc.startsWith("Main") ? 1.1 : .8);
      const avance = { masque: .17, optique: .2, reacteur: .11, crane: -.02, plastron: .05, abdomen: .04, dos: -.05, lombaires: -.04, dorsal: -.1, genou: .04, tibia: .03, mollet: -.03, creux: -.03 }[c.cle]; if (avance) direction.addScaledVector(av, avance * taille);
    } else if (parCentre) direction.multiplyScalar(0.8).addScaledVector(direction.clone().normalize(), taille * 0.06);        // plus une pièce est loin du centre, plus elle s'écarte
    else if (m.userData.groupeEclatement === "tete") direction.normalize().multiplyScalar(taille * 0.12);
    else if (m.userData.detailPiece) direction.multiply(new THREE.Vector3(1.1, 0.16, 0.9)).addScaledVector(direction.clone().normalize(), taille * 0.03);        // armure : elle s'ouvre surtout en largeur, pour rester entière à l'écran
    else direction.normalize().multiplyScalar(taille * (groupe ? 0.26 : 0.18 + (i % 4) * 0.035));
    const famille = familles.get(m.userData.nomBase), petit = /^(?:main|pied)/.test(m.userData.groupeEclatement || "") ? 1.3 : 0.6;
    if (famille && m.userData.groupeEclatement !== "tete") direction.addScaledVector(new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3()).sub(famille.getCenter(new THREE.Vector3())), petit);
    if (m.userData.groupeEclatement === "tete" && groupe) {   // le casque s'ouvre pièce par pièce autour du centre de la tête
      direction.addScaledVector(new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3()).sub(groupe.centre), 0.9);
      if (/masque|optiques/.test(m.userData.zoneArmure)) direction.z += taille * 0.12;   // visière et yeux avancent ensemble
    }
    const cibleLocale = m.parent.worldToLocal(m.getWorldPosition(new THREE.Vector3()).add(direction));
    m.userData.eclatement = { base: m.position.clone(), ecart: cibleLocale.sub(m.position) };
    const ordre = { bottes: 0, jambieres: 0.1, genoux: 0.2, cuisses: 0.3, bassin: 0.4, abdomen: 0.48, plastron: 0.58, bras: 0.66, epaules: 0.72, coudes: 0.76, avantBras: 0.8, gantelets: 0.84, reacteur: 0.88, propulseurs: 0.9, optiques: 0.94, masque: 0.96, casque: 1 };
    m.userData.assemblageDelai = (ordre[m.userData.zoneArmure] ?? 0.5) + (i % 3) * 0.025;
  });
  if (parCentre || pieces.some(m => m.userData.detailPiece)) {                    // les pièces du bas ne s'enfoncent pas dans la table : tout monte d'autant
    const v = new THREE.Vector3(), m3 = m => m.parent.getWorldScale(new THREE.Vector3()).y || 1; let creux = 0;
    for (const m of pieces) creux = Math.max(creux, boite.min.y - (v.setFromMatrixPosition(m.matrixWorld).y + m.userData.eclatement.ecart.y * m3(m) * 0.75 + (m.geometry.boundingBox || (m.geometry.computeBoundingBox(), m.geometry.boundingBox)).min.y * m3(m)));
    let haut = 0; const hautModele = boite.max.y - boite.min.y;
    for (const m of pieces) { m.userData.eclatement.ecart.y += creux / 0.75 / m3(m); haut = Math.max(haut, v.setFromMatrixPosition(m.matrixWorld).y + (m.userData.eclatement.ecart.y * 0.75 + (m.geometry.boundingBox || (m.geometry.computeBoundingBox(), m.geometry.boundingBox)).max.y) * m3(m) - boite.max.y); }
    const place = Math.max(0.24 * hautModele, 1.24 * taille - hautModele);                 // ni au-dessus de l'écran : un personnage s'ouvre surtout en largeur
    if (haut > place) for (const m of pieces) m.userData.eclatement.ecart.y *= place / haut;
  }
  o.userData.piecesEclatees = pieces;
  o.userData.eclatable = pieces.length > 1;
  o.userData.eclate = 0; o.userData.cible = 0;
  return pieces.length;
}
const peutEclater = o => !!(o && (o.userData.integre || o.userData.eclatable || o.userData.aFiger));
function materiauxOriginaux(o, holo) {
  o.traverse(m => { if (!m.isMesh || !m.userData.original) return;
    m.material = holo ? m.userData.surfaceHolo : m.userData.original;
  });
  montrerTraits(o, holo);
}
function objetSysteme() {                // le PC en direct : anneaux CPU, mémoire, disque
  const g = new THREE.Group(); g.userData.systeme = true; g.scale.setScalar(0.7);
  const coeur = new THREE.Mesh(new THREE.IcosahedronGeometry(0.12, 1), new THREE.MeshBasicMaterial({ color: 0x5ad8ff, wireframe: true }));
  g.add(coeur); g.userData.coeur = coeur;
  [["CPU", 0.28, 0x5ad8ff], ["RAM", 0.38, 0xffc247], ["Disque", 0.48, 0x3fe0b0]].forEach(([nom, r, c], i) => {
    const fond = new THREE.Mesh(new THREE.TorusGeometry(r, 0.006, 6, 120), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0.18 }));
    const arc = new THREE.Mesh(new THREE.TorusGeometry(r, 0.016, 8, 120, 0.01), new THREE.MeshBasicMaterial({ color: c }));
    arc.userData = { nom, r, c }; g.add(fond, arc); g.userData["arc" + i] = arc;
  });
  return g;
}
function majSysteme() {
  if (!objet || !objet.userData.systeme || !S.stats) return;
  [S.stats.cpu, S.stats.ram, S.stats.disque].forEach((v, i) => {
    const arc = objet.userData["arc" + i], a = Math.max(0.01, (v || 0) / 100 * Math.PI * 2);
    if (Math.abs((arc.userData.a || 0) - a) > 0.02) { arc.geometry.dispose(); arc.geometry = new THREE.TorusGeometry(arc.userData.r, 0.016, 8, 120, a); arc.userData.a = a; }
  });
}
// ---- rendu réaliste : matériaux métalliques, éclairage de studio et reflets (l'hologramme garde ses fils lumineux)
const MATIERES = {
  acier: { color: 0x8e99a6, metalness: 0.88, roughness: 0.36 }, armure: { color: 0x87929b, metalness: 0.94, roughness: 0.27 }, laiton: { color: 0xcaa24a, metalness: 1, roughness: 0.26 },
  anodise: { color: 0x1f7566, metalness: 0.65, roughness: 0.33 }, chrome: { color: 0xe9edf2, metalness: 1, roughness: 0.1 },
  plaque: { color: 0x56626f, metalness: 0.55, roughness: 0.5 }, sombre: { color: 0x202830, metalness: 0.78, roughness: 0.38 },
  solaire: { color: 0x0f2650, metalness: 0.6, roughness: 0.16 }, verre: { color: 0x9fd8ff, metalness: 0.1, roughness: 0.04, transparent: true, opacity: 0.38 },
};
const textureMicroMetal = (() => {
  const toile = document.createElement("canvas"); toile.width = 256; toile.height = 256;
  const c = toile.getContext("2d"); c.fillStyle = "#e8e8e8"; c.fillRect(0, 0, 256, 256);
  let graine = 18473; const alea = () => ((graine = (graine * 16807) % 2147483647) - 1) / 2147483646;
  for (let i = 0; i < 9000; i++) { const v = 215 + Math.floor(alea() * 40); c.fillStyle = `rgba(${v},${v},${v},${alea() * 0.16})`; c.fillRect(Math.floor(alea() * 256), Math.floor(alea() * 256), 1, 1); }
  for (let i = 0; i < 220; i++) { const x = alea() * 256, y = alea() * 256, l = 3 + alea() * 34;
    c.beginPath(); c.moveTo(x, y); c.lineTo(x + l, y + (alea() - 0.5) * 2); c.strokeStyle = `rgba(${alea() < 0.5 ? 105 : 255},${alea() < 0.5 ? 115 : 255},${alea() < 0.5 ? 125 : 255},${0.025 + alea() * 0.055})`; c.lineWidth = 0.35 + alea() * 0.45; c.stroke(); }
  const t = new THREE.CanvasTexture(toile); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(2, 2); t.colorSpace = THREE.NoColorSpace; t.anisotropy = 4; return t;
})();
const PAR_COULEUR = { 0x5ad8ff: "acier", 0xffc247: "laiton", 0x3fe0b0: "anodise", 0xffffff: "chrome" };
function reelDe(m) {
  const h = m.userData.holo, k = m.userData.matiere || (h.isMeshBasicMaterial && !h.wireframe ? "plaque" : null);   // surfaces pleines (ailes, dérives) : tôle mate
  if (k === "perle" || k === "lumiere") return new THREE.MeshStandardMaterial({ color: h.color, emissive: h.color, emissiveIntensity: k === "lumiere" ? 1.4 : 0.55, metalness: 0.15, roughness: 0.18 });
  const p = { ...MATIERES[k] || MATIERES[PAR_COULEUR[h.color && h.color.getHex()]] || MATIERES.acier, side: THREE.DoubleSide };
  if (k === "armure") { p.roughnessMap = textureMicroMetal; p.bumpMap = textureMicroMetal; p.bumpScale = 0.00022; }
  return new THREE.MeshStandardMaterial(p);
}
function habiller(o) {                    // applique le rendu courant à tout un modèle intégré
  const reel = S.rendu === "realiste";
  o.traverse(m => {
    if (!m.isMesh || m.userData.sansHabillage) return;
    if (!m.userData.holo) m.userData.holo = m.material;
    if (reel) {
      m.material = m.userData.reel || (m.userData.reel = reelDe(m));
      if (!m.userData.contour && m.geometry.attributes.position.count < 4000) { // les arêtes aident les pièces techniques mais durcissent trop l'armure
        const c = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 35), new THREE.LineBasicMaterial({ color: 0x06090d, transparent: true, opacity: 0.55 }));
        c.userData.sansHabillage = true; m.add(c); m.userData.contour = c;
      }
      if (m.userData.contour) m.userData.contour.visible = true;
      if (m.userData.aretes) m.userData.aretes.visible = false;
    } else { habillerHolo(m); if (m.userData.contour) m.userData.contour.visible = false; }
  });
}
const lumieres = new THREE.Group(); scene.add(lumieres); lumieres.visible = false;
{ const cle = new THREE.DirectionalLight(0xfff1dd, 2.4); cle.position.set(2.5, 3.5, 3); const contre = new THREE.DirectionalLight(0x7fd6ff, 1.6); contre.position.set(-3, 1.5, -2.5);
  const bas = new THREE.PointLight(0xffc247, 2.5, 4); bas.position.set(0, -0.1, 1.2); lumieres.add(cle, contre, bas, new THREE.AmbientLight(0x2a4156, 1.2)); }
let envMap = null;
function creerEnv() {                      // un « studio » : dégradé sombre + trois boîtes à lumière, flou pour les reflets
  const pm = new THREE.PMREMGenerator(rendu), e = new THREE.Scene();
  e.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide,
    vertexShader: `varying vec3 p; void main() { p = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `varying vec3 p; void main() { float h = p.y * 0.5 + 0.5; gl_FragColor = vec4(mix(vec3(0.015, 0.04, 0.075), vec3(0.12, 0.22, 0.32), h), 1.0); }` })));
  const boite = (w, h, x, y, z, c, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); e.add(m); };
  boite(6, 3, -5, 5, 4, 0xfff1dd, 14); boite(4, 6, 6, 1, -3, 0x7fd6ff, 9); boite(8, 2, 0, 7, -2, 0xffffff, 8); boite(3, 3, 0, -3, 6, 0xffc247, 3);
  envMap = pm.fromScene(e, 0.03).texture; pm.dispose();
}
function appliquerRendu() {               // rendu holo ↔ réaliste : modèle, éclairage, reflets, décor de l'atelier
  const reel = S.rendu === "realiste";
  if (reel && !envMap) { try { creerEnv(); } catch (e) { console.warn("Reflets indisponibles :", e); } }
  scene.environment = reel ? envMap : null; lumieres.visible = reel;
  if (objet && objet.userData.integre) habiller(objet);
  else if (objet && !objet.userData.systeme) materiauxOriginaux(objet, !reel);
}
// ---- modèles intégrés (dessinés en code, designs originaux), tous avec une vue éclatée
// Modèles externes réalistes livrés avec HAPPY. Ils remplacent les maquettes
// primitives correspondantes, sans modifier les autres modèles intégrés.
const MODELES_HAPPY = { drone: "drone-mavic-3.glb", bras: "bras-industriel.glb", mark2: "IronMan-MarkII-opt.glb", mark7: "IronMan-Reshade-opt.glb" };
const NOMS = { reacteur: "RÉACTEUR", drone: "DRONE", turbine: "TURBINE", satellite: "SATELLITE", bras: "BRAS ROBOTIQUE", mark2: "IRON MAN MARK II", mark7: "IRON MAN MARK VII", moteur: "MOTEUR", chasseur: "CHASSEUR", adn: "ADN", systeme: "SYSTÈME PC" };
function eclater(v) {
  if (!peutEclater(objet)) return;
  if (objet.userData.aFiger) return figer().then(() => eclater(v));
  const avant = objet.userData.cible > .5; objet.userData.assemblageInitial = false; objet.userData.cible = Math.max(0, Math.min(1, v));
  if (MERE && avant !== v > .5) objet.userData.echelle = (objet.userData.echelle || 1) * (avant ? 1 / .76 : .76);        // séparée, la pièce ouverte recule un peu et garde sa place sous le titre
  if (v <= 0.05) for (const m of objet.userData.piecesEclatees || []) m.userData.deplacementManuel?.set(0, 0, 0);
}
function positionnerPieceEclatee(m, ecart) {
  const p = m.userData.eclatement, facteur = m.userData.forceBase ? 0 : ecart;
  const cible = p.base.clone().addScaledVector(p.ecart, facteur);
  if (m.userData.forceBase) {
    m.position.lerp(cible, 0.19);
    if (m.position.distanceToSquared(cible) < 1e-7) { m.position.copy(cible); m.userData.forceBase = false; }
  } else m.position.copy(cible);
  if (m.userData.deplacementManuel && !m.userData.forceBase) m.position.add(m.userData.deplacementManuel);
}
function animerPieces(dt) {
  const u = objet.userData; if (!u.integre && !u.eclatable) return;
  if (u.assemblageInitial && u.eclatable && !u.integre) {
    u.assemblageTemps = (u.assemblageTemps || 0) + dt;
    const ecart = S.mode === "atelier" ? 0.75 : 1;
    for (const m of u.piecesEclatees) {
      const p = m.userData.eclatement, brut = Math.max(0, Math.min(1, (u.assemblageTemps - m.userData.assemblageDelai) / 0.46));
      const lisse = brut * brut * (3 - 2 * brut);
      positionnerPieceEclatee(m, (1 - lisse) * ecart);
    }
    if (u.assemblageTemps > (u.cinemaAssemblage ? 3.2 : 1.65)) { u.assemblageInitial = false; u.eclate = 0; u.cinemaAssemblage = false; etat(objet.userData.decoupe ? "Assemblage terminé." : "Assemblage terminé · visière verrouillée."); }
  } else {
    u.eclate += (u.cible - u.eclate) * Math.min(1, dt * 5);
    if (u.eclatable && !u.integre) {
      const ecart = u.eclate * (S.mode === "atelier" ? 0.75 : 1);
      for (const m of u.piecesEclatees) positionnerPieceEclatee(m, ecart);
    } else for (const m of objet.children) {
      const p = m.userData; m.position.copy(p.base).addScaledVector(p.ecart, u.eclate * (S.mode === "atelier" ? 0.55 : 1));
      if (p.tourne) m.rotateOnAxis(p.axe === "y" ? new THREE.Vector3(0, 1, 0) : p.axe === "x" ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1), p.tourne * dt);
    }
  }
  const idle = Math.max(0, 1 - u.eclate * 3);
  for (const p of u.pivotsMobiles || []) {
    const phase = horloge.elapsedTime + p.phase;
    p.pivot.rotation.set(p.base.x + Math.sin(phase * 0.55) * p.amplitude * idle, p.base.y + Math.sin(phase * 0.42) * p.amplitude * idle, p.base.z + Math.cos(phase * 0.5) * p.amplitude * idle);
    if (p.type === "reacteur") p.pivot.scale.setScalar(1 + (0.008 + 0.012 * (0.5 + 0.5 * Math.sin(phase * 2.2))) * idle);
  }
}
function preparerPivotsMobiles(racine) {
  const groupes = [
    { type: "casque", bloc: /^tete/, amplitude: 0.018, phase: 0 },
    { type: "main-g", bloc: /^(?:avantbras|main)L$/, amplitude: 0.012, phase: 1.4 },
    { type: "main-d", bloc: /^(?:avantbras|main)R$/, amplitude: 0.012, phase: 2.1 },
    { type: "reacteur", bloc: /^reacteur$/, amplitude: 0, phase: 0 }
  ];
  const pivots = [];
  for (const g of groupes) {
    const meshes = []; racine.traverse(m => { if (m.isMesh && g.bloc.test(m.userData.groupeEclatement || "")) meshes.push(m); });
    if (!meshes.length) continue;
    racine.updateMatrixWorld(true); const boite = new THREE.Box3(); meshes.forEach(m => boite.expandByObject(m));
    const pivot = new THREE.Group(); pivot.name = `animation_${g.type}`; racine.add(pivot); pivot.position.copy(racine.worldToLocal(boite.getCenter(new THREE.Vector3()))); racine.updateMatrixWorld(true);
    for (const m of meshes) pivot.attach(m);
    pivots.push({ pivot, type: g.type, amplitude: g.amplitude, phase: g.phase, base: pivot.rotation.clone() });
  }
  racine.userData.pivotsMobiles = pivots;
}
// ---- une armure prête d'avance : lue, découpée et ses textures envoyées à la carte graphique avant qu'on la demande
const PRETES = new Map();
async function chargerArmure(cle) {
  const url = "/modeles/" + encodeURIComponent(MODELES_HAPPY[cle]), reponse = await fetch(url, { cache: "no-store" });
  if (!reponse.ok) throw new Error(`Fichier inaccessible (HTTP ${reponse.status}) : ${url}`);
  const { GLTFLoader } = await import("./vendor/three-chargeurs/GLTFLoader.js");
  const source = (await new GLTFLoader().parseAsync(await reponse.arrayBuffer(), new URL("./modeles/", location.href).href)).scene;
  preparerPiecesArmure(source);
  const cartes = new Set(); source.traverse(m => { if (m.isMesh && m.material.map) cartes.add(m.material.map); });
  for (const c of cartes) { await souffler(); rendu.initTexture(c); }
  return source;
}
function preparerArmure(cle) {
  if (!PRETES.has(cle)) { const p = chargerArmure(cle); p.catch(() => PRETES.delete(cle)); PRETES.set(cle, p); }
  return PRETES.get(cle);
}
function prendreArmure(cle) { const p = preparerArmure(cle); PRETES.delete(cle); return p; }      // une armure préparée ne sert qu'une fois : ranger l'objet la libère
/** Ses dimensions une fois assemblé : le présentoir le pose sur son socle à la bonne taille. */
function mesurer(o) {
  const pieces = (o.userData.piecesEclatees || (o.userData.integre ? o.children : [])).map(m => [m, m.position.clone(), m.userData.eclatement?.base || m.userData.base]).filter(p => p[2]);
  pieces.forEach(([m, , base]) => m.position.copy(base)); o.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(o, !!o.userData.fichier); pieces.forEach(([m, avant]) => m.position.copy(avant));
  return { bas: -b.min.y, largeur: Math.max(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z, 1e-4) };
}
// ============================================================ n'importe quel modèle, démontable et annoté comme une armure
/** Le modèle découpé en pièces, ou tel quel s'il n'y a rien à séparer ; null si on a demandé autre chose entre-temps. */
const ARMURE = /iron.?man|war.?machine|iron.?patriot|iron.?heart|rescue|hulk.?buster|stark|ultron|\barmou?rs?\b|armure|suit\b|\bmar?k[ ._-]?(?:\d+|[ivxl]+)\b|robot|\bmech|cyborg|android|knight|chevalier|samoura?i|trooper|mandalor|gundam|transformer|terminator|vader|halo\b|master.?chief/i;       // ses pièces portent alors des noms d'armure : « Plastron », et non « Poitrine »
async function enPieces(source, cle, actuel, happy = false, tourner = true) {
  let groupe = null, fiche = {};
  try {
    fiche = (await regler("3d_pieces", { nom: cle }))?.fiche || {};
    groupe = await demonter(source, { niveau: fiche.niveau || 0, dejaPieces: happy, armure: ARMURE.test(cle) });
  } catch (e) { console.warn("Découpe impossible :", e); }
  if (!actuel()) { libererObjet(groupe || source); return null; }
  if (!groupe) return source;
  const face = { B: Math.PI, C: Math.PI / 2, D: -Math.PI / 2 }[groupe.userData.corps]; if (face && tourner && !source.parent) { const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), face); groupe.quaternion.premultiply(q); groupe.position.applyQuaternion(q); }       // un personnage arrive de face
  const nombre = groupe.userData.nombre, connue = fiche.nombre === nombre;
  groupe.userData.decoupe = { cle, groupe, nombre, niveau: fiche.niveau || 0, happy, corps: groupe.userData.corps, fiche, demande: groupe.userData.corps || connue && Object.keys(fiche.pieces || {}).length > 0 };
  if (connue) await appliquer(groupe, fiche);
  if (!actuel()) { libererObjet(groupe); return null; }
  return groupe;
}
/** Ce que la fiche dit du découpage : les morceaux qui n'en font qu'un, puis les pièces reprises en gros plan (la tête, les mains). */
async function appliquer(groupe, fiche) {
  souder(groupe, fiche.fusions);
  for (const [numero, fusions] of Object.entries(fiche.details || {})) {
    const m = piecesDe(groupe).find(x => x.userData.numero === +numero); if (!m) continue;
    try { await detailler(groupe, m); souder(groupe, fusions); } catch (e) { console.warn("Gros plan impossible :", e); }
  }
}
/** Un modèle animé se fige dans sa pose, puis se démonte comme les autres. */
async function figer() {
  const o = objet, f = o?.userData.aFiger; if (!f) return; delete o.userData.aFiger; etat("Je repère les pièces…");
  f.source.traverse(m => { if (m.userData.original) { m.material = m.userData.original; delete m.userData.original; delete m.userData.surfaceHolo; } });
  const g = f.prevue || await enPieces(f.source, f.cle, () => objet === o, f.happy); if (!g || g === f.source) return;
  if (f.prevue) for (const k of ["position", "quaternion", "scale"]) g[k].copy(f.source[k]);
  delete o.userData.film; f.source.parent.add(g); f.source.removeFromParent(); o.userData.decoupe = g.userData.decoupe;
  preparerVueEclatee(o, true); nommerPieces(); if (S.rendu === "holo") holographier(o);
  majEtagere(); majArmureMk(); annoncerPieces(); demanderNoms();
}
const NOM_VIDE = /^(?:object|mesh|node|default ?material|material|poly ?surface|p?cube|p?cylinder|p?sphere|p?torus|circle|plane|lambert|blinn|phong|ai ?standard|group|root|scene|geometry|model|untitled|sketchfab|obj|cleaner|materialmerger|gles|fbx|none|null|initialshadinggroup|sg|m|mat)*[\W_\d]*$/i;
const NOM_LOGICIEL = /#|\b(?:p?(?:cube|cylinder|sphere|torus|cone|plane|pipe)|poly ?surface|object|mesh|material|lambert|phong|blinn)\d*\b/i;       // « Cylinder005 Grey », « polySurface8 first » : personne ne les dira à voix haute
/** Le nom, le rôle, la zone et l'étiquette de chaque pièce : ceux de la fiche, sinon ce qu'on sait déjà. */
const decoupeDe = o => o?.userData.decoupe || o?.userData.aFiger?.prevue?.userData.decoupe;       // un modèle qui bouge connaît déjà ses pièces : on les appelle sans l'arrêter d'avance
function nommerPieces() {
  const d = decoupeDe(objet); if (!d) return; const f = d.fiche || {}, L = piecesDe(d.groupe), connue = f.nombre === d.nombre;
  const hauteur = m => (m.userData.eclatement?.base || m.position).y, ys = L.map(hauteur), bas = Math.min(...ys), haut = Math.max(...ys), vus = new Map();
  const zones = d.corps ? ["Tête", "Torse", "Bras", "Jambes", "Équipement"] : connue && f.zones?.length ? f.zones : ["Haut", "Milieu", "Bas"], duCorps = new Map(L.filter(m => m.userData.corps).map(m => [m.userData.corps.numero, m.userData.corps.nom])), places = new Set(), nomDe = n => (connue && (f.a_toi?.[n] || f.pieces?.[n]?.nom)) || duCorps.get(n) || `Pièce ${n + 1}`;
  const deLAuteur = m => { const a = (m.userData.auteur || "").replace(/[_.]+/g, " ").replace(/(?: \d+)+$/, "").trim(); return a.length < 3 || a.length > 30 || NOM_VIDE.test(a.replace(/ /g, "")) || NOM_LOGICIEL.test(a) ? "" : a; }, combien = {}; for (const m of L) { const a = deLAuteur(m); combien[a] = (combien[a] || 0) + 1; }
  for (const m of L) {
    const u = m.userData, p = connue && (f.pieces?.[u.numero] || (u.mere != null && f.pieces?.[u.mere] && { zone: f.pieces[u.mere].zone })) || (u.corps && { zone: u.corps.zone, ...(u.mere == null ? { nom: u.corps.nom, role: u.corps.role, base: u.corps.nom.split(" · ")[0] } : {}) }), y = (hauteur(m) - bas) / (haut - bas || 1);
    const auteur = deLAuteur(m);
    u.aToi = connue && f.a_toi?.[u.numero]; u.nomPiece = u.aToi || p?.nom || (u.mere != null && `${nomDe(u.mere)} · morceau ${u.numero % 1000 + 1}`) || (d.happy && u.noms?.[0]) || (auteur ? auteur + (combien[auteur] > 1 ? " · " + (u.numero + 1) : "") : `Pièce ${u.numero + 1}`);
    u.role = p?.role || ""; if (u.corps && p) p.zone = u.corps.zone; u.bloc = u.corps?.bloc || (u.mere != null ? nomDe(u.mere) : ""); u.zoneArmure = "zone " + (p && zones.includes(p.zone) ? zones.indexOf(p.zone) : !d.corps && f.zones?.length && connue ? zones.length - 1 : y > .66 ? 0 : y > .33 ? 1 : 2); places.add(u.zoneArmure);
    delete u.nom; const base = u.aToi || p?.base; if (base && (!vus.has(base) || vus.get(base).userData.part < u.part)) vus.set(base, m);
  }
  for (const [base, m] of [...vus].sort((a, b) => b[1].userData.part - a[1].userData.part).slice(0, 18)) m.userData.nom = base;        // une étiquette par sorte de pièce, les plus visibles d'abord
  objet.userData.zones = zones.map((z, i) => ["zone " + i, z, ["zone " + i]]).filter(([c]) => places.has(c)); NOTES.obj = null;
}
/** HAPPY regarde le modèle et nomme ses pièces, une seule fois par modèle. Jamais pendant qu'on fait défiler le présentoir. */
function demanderNoms() {
  const d = decoupeDe(objet); if (!d || PRESENTOIR.ouvert || S.ar || S.mode !== "atelier" || PRESENTATION.enCours) return;
  if (d.demande) { if (d.corps && !d.dit) { d.dit = true; etat(`Analyse terminée : ${piecesDe(d.groupe).length} pièces reconnues · « isole le masque », « retire le plastron »…`); } if (objet.userData.decoupe) grosPlansPrevus(); return; }
  d.demande = true; let image = "";
  try { image = planche(rendu, d.groupe).image; } catch (e) { console.warn("Planche impossible :", e); }
  etat(`${piecesDe(d.groupe).length} pièces trouvées · je cherche leur nom…`);
  regler("3d_nommer", { nom: d.cle, titre: d.cle.replace(/\.[^.]+$/, ""), niveau: d.niveau, nombre: d.nombre, infos: decrire(d.groupe), image })
    .then(r => { if (decoupeDe(objet) === d && !r?.ok) etat("Pièces séparées. Pour que je les nomme, branche une IA dans Mes IA."); });
}
/** Un gros plan de ces pièces, pour que l'IA en nomme chaque morceau : une main devient une paume et cinq doigts. Le modèle affiché n'est pas touché. */
async function grosPlans(pieces, voulu = false) {
  const d = objet?.userData.decoupe, plans = []; if (!d || d.enDetail) return; d.enDetail = true; d.voulues = voulu ? pieces.map(m => m.userData.numero) : null; let poids = 0;
  etat("Je regarde de plus près…");
  for (const m of pieces) {
    const essai = new THREE.Group(), copie = new THREE.Mesh(m.geometry.clone(), m.userData.original || m.material); copie.position.copy(m.userData.eclatement?.base || m.position); copie.userData = { ...m.userData, original: undefined, eclatement: undefined }; essai.add(copie);
    try {
      const l = await detailler(essai, copie); if (l.length < 2) continue;
      let image = planche(rendu, essai, l).image; if ((poids += image.length) > 1650000) image = "";
      plans.push({ mere: m.userData.numero, infos: decrire(essai, l), image });
    } catch (e) { console.warn("Gros plan impossible :", e); } finally { for (const x of essai.children) x.geometry.dispose(); }
  }
  if (objet?.userData.decoupe !== d) return;
  if (voulu && !plans.length) { d.enDetail = false; etat("Cette pièce est d'un seul tenant : il n'y a rien à séparer."); return; }
  const r = await regler("3d_detailler", { nom: d.cle, titre: pieces[0]?.userData.nomPiece || "", niveau: d.niveau, nombre: d.nombre, gros_plans: plans, voulu });
  if (!r?.ok) { d.enDetail = false; if (voulu) etat("Je n'ai pas réussi à détailler cette pièce."); }
}
async function noms(c) {
  if (MERE) { MERE.noms = c; return; }                              // une pièce est ouverte : le modèle entier prendra ses noms quand il reviendra
  const d = decoupeDe(objet); if (!d || d.cle !== c.fichier) return;
  if (!c.reussi) { d.enDetail = false; etat("Je n'ai pas réussi à nommer les pièces. Dis « annote le modèle » pour réessayer."); return; }
  const fiche = (await regler("3d_pieces", { nom: d.cle }))?.fiche; if (!fiche || fiche.nombre !== d.nombre || decoupeDe(objet) !== d) return;
  if (objet.userData.aFiger) { d.fiche = fiche; await appliquer(d.groupe, fiche); if (decoupeDe(objet) === d) { nommerPieces(); annoncerPieces(); etat(`${piecesDe(d.groupe).length} pièces nommées · « isole le… », « retire le… », « à quoi sert le… »`); } return; }
  const voulues = d.voulues; d.voulues = null; d.enDetail = false;
  restaurerPieces(); effacerSurvol(); lacherMains(false); tir = null; const u = objet.userData, eclate = u.eclate, but = u.cible;
  for (const m of piecesDe(d.groupe)) { m.position.copy(m.userData.eclatement.base); delete m.userData.deplacementManuel; }
  objet.updateMatrixWorld(true); d.fiche = fiche; await appliquer(d.groupe, fiche); if (objet?.userData.decoupe !== d) return;
  for (const m of piecesDe(d.groupe)) if (m.userData.eclatement) m.position.copy(m.userData.eclatement.base);        // la vue éclatée a pu bouger pendant le calcul
  const place = [objet.position.clone(), objet.quaternion.clone(), objet.scale.clone()], parent = objet.parent; parent?.remove(objet); objet.position.set(0, 0, 0); objet.quaternion.identity(); objet.scale.setScalar(1);
  preparerVueEclatee(objet, true); objet.position.copy(place[0]); objet.quaternion.copy(place[1]); objet.scale.copy(place[2]); parent?.add(objet);
  u.eclate = eclate; u.cible = but; nommerPieces(); if (S.rendu === "holo") holographier(objet);
  majArmureMk(); majEtagere(); annoncerPieces(); etat(`${piecesDe(d.groupe).length} pièces nommées · « isole le… », « retire le… », « à quoi sert le… »`);
  if (voulues) { u.zoneOuverte = "voix"; for (const m of u.piecesEclatees) m.visible = voulues.includes(m.userData.mere); eclater(1); majArmureMk(); majNotes(); }
  else grosPlansPrevus();
}
/** La tête, les mains : ce que l'IA a jugé bon de regarder de plus près. */
function grosPlansPrevus() {
  const d = objet?.userData.decoupe, l = d?.fiche?.a_detailler; if (!l?.length || d.prevus) return; d.prevus = true;
  grosPlans(l.map(n => piecesDe(d.groupe).find(m => m.userData.numero === n)).filter(Boolean));
}
/** HAPPY sait ce qui est à l'écran : on peut appeler une pièce par son nom. */
let ecranVide = true;
function annoncerPieces() {
  if (MERE) return; const l = piecesAppelables(); if (!l.length && ecranVide) return; ecranVide = !l.length;
  const zones = zonesPieces();
  regler("3d_ecran", { nom: clefModele(), pieces: l.map((m, i) => ({ i, nom: m.userData.nomPiece || m.userData.nom || "", role: m.userData.role || "", bloc: m.userData.bloc || "", zone: zones.find(([, , z]) => z.includes(m.userData.zoneArmure))?.[1] || "" })) });
}
async function commandePiece(c) {
  if (!MERE && objet?.userData.aFiger?.prevue && c.action !== "tout" && c.action !== "nommer") {        // il bouge : il s'arrête là, et la pièce demandée est la même maille
    const o = objet, l = (c.pieces || []).map(i => piecesAppelables()[i]); await figer(); if (objet !== o) return;
    c = { ...c, pieces: l.map(m => o.userData.piecesEclatees.indexOf(m)).filter(i => i >= 0) };
  }
  if (c.action === "tout" && MERE) { refermerPiece(); restaurerPieces(); eclater(0); return; }
  if (c.action === "ouvrir" || (MERE || objet)?.objet?.userData.integre || objet?.userData.integre) { appelerPieces(c); return; }
  if (MERE) refermerPiece();
  if (c.action === "nommer") { const d = decoupeDe(objet); if (d) regler("3d_niveau", { nom: d.cle, niveau: d.niveau }).then(() => montrerObjet(d.cle)); return; }
  if (!demontable()) return; if (c.action === "tout") { restaurerPieces(); eclater(0); return; }
  const l = (c.pieces || []).map(i => objet.userData.piecesEclatees[i]).filter(Boolean); if (!l.length) return;
  if (c.action === "detailler") { grosPlans(l, true); return; }
  if (c.action === "isoler") { restaurerPieces(); if (l.length === 1) isolerPiece(l[0]); else { objet.userData.zoneOuverte = "voix"; for (const m of objet.userData.piecesEclatees) m.visible = l.includes(m); majArmureMk(); majNotes(); } }
  else if (c.action === "retirer") { if (objet.userData.pieceIso) restaurerPieces(); for (const m of l) { (objet.userData.piecesMasquees ||= new Set()).add(m); m.visible = false; } majArmureMk(); }
  else if (c.action === "remettre") for (const m of l) { objet.userData.piecesMasquees?.delete(m); m.userData.cacheeManuel = false; m.visible = true; m.userData.deplacementManuel?.set(0, 0, 0); if (objet.userData.pieceMasquee === m) { objet.userData.pieceMasquee = null; $("#piece-focus").hidden = true; } }
  else { restaurerPieces(); for (const m of l) allumerPiece(m); }
}
/** « Où est la batterie ? » : la pièce brille quelques secondes, à travers les autres. */
function allumerPiece(m) {
  const e = new THREE.Mesh(m.geometry, new THREE.MeshBasicMaterial({ color: 0xffb84d, transparent: true, opacity: .75, blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false }));
  e.userData.sansHabillage = true; e.renderOrder = 21; m.add(e); const t0 = performance.now();
  const f = () => { const t = (performance.now() - t0) / 1000; if (t > 5 || !m.parent) { e.removeFromParent(); e.material.dispose(); return; } e.material.opacity = Math.min(1, 5 - t) * (.45 + .3 * Math.sin(t * 6)); setTimeout(f, 33); }; f();
  etat(m.userData.nomPiece + (m.userData.role ? " · " + m.userData.role : ""));
}
const clefModele = () => objet?.userData.assetKey || objet?.userData.fichier || "";
/** Ce qui se démonte pièce par pièce : les armures, et tout modèle découpé. */
const demontable = () => !!(objet && !objet.userData.integre && objet.userData.eclatable && (objet.userData.piece || GROUPE_MK.includes(objet.userData.assetKey) || objet.userData.decoupe));
// ============================================================ une pièce appelée devient un modèle à part entière
// « Zoome sur la pince » : la pièce (ou l'ensemble : une main, un train avant) est copiée, posée seule au centre, à la taille d'un modèle entier,
// avec son titre et ses propres éléments. Elle devient `objet` : la souris, les mains, la vue éclatée et le mode Réalité marchent donc sans rien savoir d'elle.
// Le modèle d'où elle vient attend dans MERE. Il n'est ni rechargé ni recalculé : on passe d'une pièce à l'autre tout de suite.
let MERE = null;                                     // { objet, noms }
/** Les pièces qu'on peut appeler par leur nom : celles du modèle entier, même quand l'une d'elles est ouverte. */
function piecesAppelables() {
  const o = MERE ? MERE.objet : objet; if (!o) return [];
  if (o.userData.integre) return o.children.filter(m => m.userData.nom || m.userData.nomPiece);
  if (o.userData.aFiger?.prevue) return piecesDe(o.userData.aFiger.prevue);
  return MERE || demontable() ? o.userData.piecesEclatees || [] : [];
}
function appelerPieces(c) {
  if (c.action === "tout") { for (const m of piecesAppelables()) m.visible = true; eclater(0); return; }
  const l = (c.pieces || []).map(i => piecesAppelables()[i]).filter(Boolean); if (!l.length) return;
  if (c.action === "retirer" || c.action === "remettre") { refermerPiece(); for (const m of l) m.visible = c.action === "remettre"; return; }
  ouvrirPiece(l, c.titre);
}
/** Les copies des mailles d'une pièce, là où elles sont dans le modèle assemblé. */
function copierPieces(racine, l) {
  const g = new THREE.Group(), inverse = new THREE.Matrix4(), M = new THREE.Matrix4(), places = l.map(m => m.position.clone());
  l.forEach(m => m.position.copy(m.userData.eclatement?.base || m.userData.base || m.position)); racine.updateMatrixWorld(true); inverse.copy(racine.matrixWorld).invert();
  for (const m of l) m.traverse(x => {
    if (!x.isMesh || x.userData.sansHabillage) return; const u = x.userData, chef = m.userData;
    const matiere = u.original || (racine.userData.integre ? u.reel || (u.reel = reelDe(x)) : x.material), y = new THREE.Mesh(x.geometry.clone(), matiere);
    y.name = x.name; const geo = y.geometry, N = new THREE.Matrix3().getNormalMatrix(M.multiplyMatrices(inverse, x.matrixWorld)), v = new THREE.Vector3();
    for (const [nom, bouge] of [["position", w => w.applyMatrix4(M)], ["normal", w => w.applyMatrix3(N).normalize()]]) {        // place, taille et rotation passent dans la forme : une pièce coupée puis ressoudée garde ses proportions
      const a = geo.attributes[nom]; if (!a) continue; const t = new Float32Array(a.count * 3); for (let k = 0; k < a.count; k++) bouge(v.fromBufferAttribute(a, k)).toArray(t, 3 * k); geo.setAttribute(nom, new THREE.BufferAttribute(t, 3));
    }
    if (M.determinant() < 0 && geo.index) { const ix = geo.index; for (let k = 0; k < ix.count; k += 3) { const a = ix.getX(k); ix.setX(k, ix.getX(k + 1)); ix.setX(k + 1, a); } }
    geo.deleteAttribute("tangent"); geo.boundingSphere = null; geo.computeBoundingBox(); const c = geo.boundingBox.getCenter(new THREE.Vector3()); geo.translate(-c.x, -c.y, -c.z); y.position.copy(c);
    y.userData = { nomPiece: chef.nomPiece || chef.nom || "", role: chef.role || "", zoneArmure: u.zoneArmure || "piece", numero: chef.numero ?? 0, part: chef.part || 1, noms: chef.noms || [], mat: racine.userData.integre ? u.holo : null }; g.add(y);
  });
  l.forEach((m, i) => m.position.copy(places[i])); racine.updateMatrixWorld(true); return g;
}
const baseDe = n => String(n || "").split(/ · | — /)[0];
/** Étiquettes et liste d'une pièce ouverte. */
function nommerElements(o) {
  const L = o.userData.piecesEclatees, vus = new Map();
  for (const m of L) { const n = m.userData.nomPiece || o.userData.piece.titre; vus.set(n, [...(vus.get(n) || []), m]); }
  for (const [n, l] of vus) l.forEach((m, i) => { m.userData.nomPiece = l.length > 1 ? `${baseDe(n)} · élément ${i + 1}` : n; m.userData.nom = l.length > 1 && l.length > 8 ? "" : l.length > 1 ? `${baseDe(n)} ${i + 1}` : baseDe(n); });
  o.userData.piece.elements = vus.size > 1 ? [...new Set([...vus.keys()].map(baseDe))] : null;        // « Paume / Pouce / Index » : dits sous le titre
  for (const m of L) m.userData.eclatement.ecart.multiplyScalar(.65);                                  // ouverte, elle reste sous son titre
  o.userData.zones = [["tout", o.userData.piece.titre, [...new Set(L.map(m => m.userData.zoneArmure))]]];
}
async function ouvrirPiece(l, titre = "") {
  if (MERE) refermerPiece(false); if (!objet || S.mode !== "atelier") return;
  const racine = objet, u = racine.userData; if (!u.integre) { restaurerPieces(); if (u.assemblageInitial) u.assemblageInitial = false; u.eclate = u.cible = 0; for (const m of u.piecesEclatees || []) positionnerPieceEclatee(m, 0); }
  effacerSurvol(); lacherMains(false); tir = null;
  const g = copierPieces(racine, l); if (!g.children.length) return;
  titre = titre || baseDe(l[0].userData.nomPiece || l[0].userData.nom); const role = l.length === 1 ? l[0].userData.role || "" : "";
  const o = normaliser(g, 0.66, true); Object.assign(o.userData, { piece: { titre, role }, corps: null, decaleCible: new THREE.Vector3() });
  const face = { B: Math.PI, C: Math.PI / 2, D: -Math.PI / 2 }[u.decoupe?.corps]; o.rotation.y = face ? 0 : racine.rotation.y % (2 * Math.PI) * 0.15 - 0.35;
  preparerVueEclatee(o, true); nommerElements(o); if (S.rendu === "holo") holographier(o);
  MERE = { objet: racine, noms: null }; objets.remove(racine); objet = o; objet.userData.echelle = 1; objet.userData.mesure = mesurer(o); objet.scale.setScalar(0.3); objets.add(o);        // elle grandit depuis le modèle : c'est le zoom
  Object.assign(MANIP, { resteX: 0, resteY: 0, vx: 0, vy: 0 }); S.scanDebut = horloge.elapsedTime; regler("3d_vue", { ouverte: true, i: piecesAppelables().indexOf(l[0]) }); majPieceOuverte(); majArmureMk(); majEtagere(); NOTES.obj = null; etat("Dis « sépare », le nom d'une autre pièce, ou « vue globale ».");
  if (g.children.length === 1 && !u.integre) await decomposer(o, g);
}
/** Peu d'éléments, mais lisibles : les plus grands restent, chaque éclat rejoint celui qu'il touche. */
function reunir(g, l) {
  const tri = [...l].sort((a, b) => b.userData.part - a.userData.part), total = tri.reduce((s, m) => s + m.userData.part, 0) || 1, grands = tri.filter((m, i) => i < 2 || i < 7 && m.userData.part > total * 0.03);
  g.updateMatrixWorld(true); const boites = new Map(l.map(m => [m, new THREE.Box3().setFromObject(m)])), lots = new Map(grands.map(m => [m, [m.userData.numero]])), ecart = (a, b) => a.distanceToPoint(b.getCenter(_pointA)) + b.distanceToPoint(a.getCenter(_pointB));
  for (const m of tri) if (!lots.has(m)) lots.get(grands.reduce((x, y) => ecart(boites.get(y), boites.get(m)) < ecart(boites.get(x), boites.get(m)) ? y : x)).push(m.userData.numero);
  souder(g, [...lots.values()].filter(x => x.length > 1));
}
/** Une pièce d'un seul bloc est coupée à son tour, sans attendre l'IA : elle s'ouvre comme un modèle. */
async function decomposer(o, g) {
  const m = g.children[0], n = m.geometry.index?.count / 3; if (!n || n < 24 || n > 160000) return;
  try {
    const role = m.userData.role, nom = m.userData.nomPiece, zone = m.userData.zoneArmure, etroit = m.userData.traits, l = await detailler(g, m); if (objet !== o || l.length < 2) return;
    etroit?.geometry.dispose(); reunir(g, l);
    for (const x of piecesDe(g)) Object.assign(x.userData, { nomPiece: nom, role, zoneArmure: zone, nomBase: undefined });
    const place = [o.position.clone(), o.quaternion.clone(), o.scale.clone()], eclate = o.userData.cible; objets.remove(o); o.position.set(0, 0, 0); o.quaternion.identity(); o.scale.setScalar(1);
    preparerVueEclatee(o, true); o.position.copy(place[0]); o.quaternion.copy(place[1]); o.scale.copy(place[2]); objets.add(o); o.userData.cible = eclate;
    nommerElements(o); if (S.rendu === "holo") holographier(o); majPieceOuverte(); majArmureMk(); NOTES.obj = null;
  } catch (e) { console.warn("Pièce d'un seul tenant :", e); }
}
/** Retour au modèle entier, tel qu'on l'avait laissé. */
function refermerPiece(revenir = true) {
  if (!MERE) return; const { objet: racine, noms: attente } = MERE, o = objet; MERE = null;
  effacerSurvol(); lacherMains(false); tir = null; objets.remove(o); objet = racine; objets.add(racine);
  o.traverse(m => { if (!m.isMesh) return; m.geometry.dispose(); m.userData.traits?.geometry.dispose(); for (const x of [m.userData.surfaceHolo].flat()) x?.dispose(); });        // ses matières et ses images sont celles du modèle entier
  majPieceOuverte(); $("#piece-focus").hidden = true; etat("Modèle entier."); NOTES.obj = null; Object.assign(MANIP, { resteX: 0, resteY: 0, vx: 0, vy: 0 }); appliquerRendu();
  if (!revenir) return; const e = racine.userData.echelle || 1; racine.scale.setScalar(e * 1.6); regler("3d_vue", { ouverte: false }); majArmureMk(); majEtagere(); if (attente) noms(attente);
}
function majPieceOuverte() {
  const z = $("#piece-titre"), o = MERE && objet; z.hidden = !o; document.body.classList.toggle("piece-ouverte", !!o); if (!o) return; const n = o.userData.piecesEclatees.length;
  $("#piece-titre-nom").textContent = o.userData.piece.titre; $("#piece-titre-role").textContent = o.userData.piece.role; $("#piece-titre-nombre").textContent = o.userData.piece.elements?.length < 7 ? o.userData.piece.elements.join(" / ") : n > 1 ? `${n} éléments` : "D'un seul tenant";
  $("#piece-titre-separer").hidden = n < 2; $("#piece-titre-separer").textContent = o.userData.cible > .5 ? "Assembler" : "Séparer";
}
$("#piece-titre-separer").onclick = () => { if (MERE) { eclater(objet.userData.cible > .5 ? 0 : 1); } };
$("#piece-titre-retour").onclick = () => refermerPiece();
$("#piece-focus-ouvrir").onclick = () => { const m = objet?.userData.pieceIso; if (m && !MERE) ouvrirPiece([m]); };
const zonesPieces = () => objet?.userData.zones || ZONES_MK;
async function montrerObjet(nom) {
  const demande = ++generationObjet;
  rangerObjet(false);
  const n = String(nom || "").toLowerCase().replace(/^avion$/, "chasseur");
  const normaliserNom = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim();
  const cleSource = normaliserNom(n).replace(/\bironman\b/g, "iron man"), alias = { "iron man mark ii": "mark2", "iron man mark 2": "mark2", "mark ii": "mark2", "mark 2": "mark2", markii: "mark2", "armure mark ii": "mark2", "armure mark 2": "mark2", "iron man": "mark7", "iron man mark vii": "mark7", "iron man mark 7": "mark7", "mark vii": "mark7", "mark 7": "mark7", markvii: "mark7", "armure iron man": "mark7", "armure d'iron man": "mark7", "armure mark vii": "mark7", "armure mark 7": "mark7" };
  const cle = alias[cleSource] || cleSource;
  const modeleHAPPY = cle === "bras robotique" ? "bras" : cle;
  const integre = Object.keys(INTEGRES).find(k => cle === k);
  if (MODELES_HAPPY[modeleHAPPY]) {
    const fichier = MODELES_HAPPY[modeleHAPPY];
    etat("Chargement du modèle réaliste " + (NOMS[modeleHAPPY] || modeleHAPPY) + "…");
    try {
      const urlModele = "/modeles/" + encodeURIComponent(fichier);
      const baseModele = new URL("./modeles/", location.href).href;
      let source;
      if (modeleHAPPY === "mark7" || modeleHAPPY === "mark2") {
        source = await prendreArmure(modeleHAPPY);
      } else {
        const { GLTFLoader } = await import("./vendor/three-chargeurs/GLTFLoader.js");
        // Le fetch séparé donne un message explicite si le GLB manque au paquet installé.
        const reponseModele = await fetch(urlModele, { cache: "no-store" });
        if (!reponseModele.ok) throw new Error(`Fichier inaccessible (HTTP ${reponseModele.status}) : ${urlModele}`);
        const binaireModele = await reponseModele.arrayBuffer();
        const chargeurGLTF = new GLTFLoader(); let chargeurKTX2 = null;
        if (modeleHAPPY === "bras") {
          const [{ KTX2Loader }, { MeshoptDecoder }] = await Promise.all([
            import("./vendor/three-chargeurs/KTX2Loader.js"), import("./vendor/three-chargeurs/meshopt_decoder.module.js")
          ]);
          chargeurKTX2 = new KTX2Loader().setTranscoderPath(new URL("./vendor/basis/", location.href).href).detectSupport(rendu);
          chargeurGLTF.setKTX2Loader(chargeurKTX2).setMeshoptDecoder(MeshoptDecoder);
        }
        try { source = (await chargeurGLTF.parseAsync(binaireModele, baseModele)).scene; }
        finally { if (chargeurKTX2) chargeurKTX2.dispose(); }
      }
      if (demande !== generationObjet) { libererObjet(source); return; }
      if (modeleHAPPY === "bras") {
        // Le fichier contient aussi une cellule d'usine. Garder la chaîne des
        // axes articulés seule pour que le bras reste grand et lisible dans l'atelier.
        source.updateMatrixWorld(true);
        const axeBase = source.getObjectByName("axis_1");
        if (!axeBase) throw new Error("Axe de base introuvable dans le modèle du bras.");
        const brasSeul = new THREE.Group(); brasSeul.attach(axeBase); source = brasSeul;
      }
      if (!GROUPE_MK.includes(modeleHAPPY)) { source = await enPieces(source, modeleHAPPY, () => demande === generationObjet); if (!source) return; }
      objet = normaliser(source, GROUPE_MK.includes(modeleHAPPY) ? 0.86 : 0.75);
      if (source.userData.decoupe) objet.userData.decoupe = source.userData.decoupe;
      objet.userData.assetKey = modeleHAPPY;
      if (modeleHAPPY === "mark2" || modeleHAPPY === "mark7") preparerPivotsMobiles(objet);
      const nombrePieces = preparerVueEclatee(objet, !!objet.userData.decoupe); nommerPieces();
      if ((modeleHAPPY === "mark2" || modeleHAPPY === "mark7") && nombrePieces > 1) {
        objet.userData.eclate = 1; objet.userData.cible = 0; objet.userData.assemblageInitial = true; objet.userData.assemblageTemps = 0;
        for (const m of objet.userData.piecesEclatees) { const p = m.userData.eclatement; m.position.copy(p.base).addScaledVector(p.ecart, S.mode === "atelier" ? 0.75 : 1); }
      }
      if (S.rendu === "holo") holographier(objet);
      majArmureMk();
      etat("Modèle réaliste chargé : " + (NOMS[modeleHAPPY] || modeleHAPPY) + (nombrePieces > 1 ? " · clique une pièce pour l’isoler · E pour éclater" : ""));
    } catch (e) {
      console.warn("Modèle 3D HAPPY indisponible :", e);
      if (demande === generationObjet) etat("Chargement impossible : " + (e?.message || fichier));
      return;
    }
  } else if (integre) {
    objet = INTEGRES[integre](); (NOMS_PIECES[integre] || []).forEach((n, i) => { if (n && objet.children[i]) objet.children[i].userData.nom = n; });
    objet.userData = { integre, eclate: 1, cible: 0 };       // les pièces arrivent et s'assemblent
    etat("Deux mains pincées sur l'objet : écarte pour la vue éclatée.");
  } else if (!n || /syst|pc|ordi/.test(n)) { objet = objetSysteme(); }
  else {
    const liste = (await api("hologramme"))?.modeles || [];
    if (demande !== generationObjet) return;
    const sansAccents = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(), na = sansAccents(n);   // « fusee » trouve « fusée.glb »
    const fichier = liste.find(f => f === nom) || liste.find(f => sansAccents(f).startsWith(na)) || liste.find(f => sansAccents(f).includes(na));
    S.modelesEtagere = liste;
    const liste3d = f => PRESENTOIR.etat.liste.find(m => m.fichier === f);
    if (!fichier) { etat(`Aucun modèle « ${nom} » dans Documents › HAPPY › Hologrammes (.glb, .stl, .obj).`); return; }
    etat("Chargement de " + fichier + "…");
    try {
      const { objet: brut, animations, happy } = await chargerFichier(fichier, JETON);
      if (demande !== generationObjet) { libererObjet(brut); return; }
      const o = animations.length ? brut : await enPieces(brut, fichier, () => demande === generationObjet, happy); if (!o) return;
      const film = animations.length ? new THREE.AnimationMixer(o) : null; if (film) { film.clipAction(animations[0]).play(); film.update(0); }       // mesuré dans la pose où on le verra
      let prevue = film && await enPieces(o, fichier, () => demande === generationObjet, happy, false); if (film && !prevue) return; if (prevue === o) prevue = null;
      objet = normaliser(o, 0.75, true); objet.userData.fichier = fichier;
      if (film) { objet.userData.film = film; objet.userData.aFiger = { source: o, cle: fichier, happy, prevue }; if (prevue) nommerPieces(); }       // il bouge comme son auteur l'a voulu ; il se fige quand on le démonte
      else if (o.userData.decoupe) { objet.userData.decoupe = o.userData.decoupe; preparerVueEclatee(objet, true); nommerPieces(); }
      if (S.rendu === "holo") holographier(objet);
      etat(fichier.replace(/\.[^.]+$/, "") + (peutEclater(objet) ? " · clique une pièce pour l’isoler · E pour éclater" : ""));
      if (S.rendu === "holo" && !(liste3d(fichier)?.vignette)) garderVignette(rendu, o, fichier, regler);
    } catch (e) { etat("Modèle illisible : " + fichier); return; }
  }
  if (demande !== generationObjet || !objet) return;
  Object.assign(MANIP, { resteX: 0, resteY: 0, vx: 0, vy: 0 });
  objet.userData.echelle = objet.scale.x; objet.userData.mesure = mesurer(objet); objets.add(objet);
  if (objet.userData.integre) habiller(objet);
  S.objetNom = objet.userData.integre || objet.userData.assetKey || (objet.userData.systeme ? "systeme" : String(nom || "")); S.scanDebut = horloge.elapsedTime; majEtagere(); PRESENTOIR.dire(); majArmureMk(); annoncerPieces(); demanderNoms();   // l'objet est « scanné » à son arrivée
}
async function menuObjets() {
  const m = $("#menu-objets"); if (m.style.display === "flex") { m.style.display = "none"; return; }
  const r = await api("hologramme"); m.textContent = "";
  const ajouter = (lib, f) => { const b = document.createElement("button"); b.textContent = lib; b.onclick = () => { m.style.display = "none"; f(); }; m.appendChild(b); };
  ajouter("◎ Système (PC en direct)", () => montrerObjet("systeme"));
  ajouter("◎ Réacteur", () => montrerObjet("reacteur"));
  ajouter("◎ Drone", () => montrerObjet("drone"));
  if (peutEclater(objet)) ajouter("⇔ Vue éclatée / assembler", () => eclater(objet.userData.cible > 0.5 ? 0 : 1));
  ajouter("▤ Ma collection (présentoir)", () => ouvrirPresentoir());
  (r?.modeles || []).slice(0, 12).forEach(f => ajouter("◇ " + f.replace(/\.[^.]+$/, ""), () => montrerObjet(f)));
  if (objet) ajouter("✕ Ranger l'objet", rangerObjet);
  ajouter("📁 Ouvrir le dossier des modèles", () => regler("ouvrir_dossier"));
  const b = $("#b-objets").getBoundingClientRect(); m.style.left = b.left + "px"; m.style.display = "flex";
}

// ============================================================ atelier : la table holographique (vue par défaut)
// Une table-projecteur au sol, un faisceau, une grille et un mur de projection ; le modèle flotte au centre, les fenêtres l'entourent.
const ATC = { az: 0, el: 0.3, d: 3.0 };          // caméra de l'atelier : orbite autour de la table (azimut, hauteur, distance)
const CYAN = new THREE.Color(0x5ad8ff);
const atelier = new THREE.Group(); scene.add(atelier);
{
  const plat = new THREE.Mesh(new THREE.CircleGeometry(1.0, 80).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x03121e, transparent: true, opacity: 0.9, depthWrite: false }));
  plat.position.y = -0.005; atelier.add(plat);
  for (const [r0, r1, o] of [[0.97, 1.0, 0.9], [0.62, 0.628, 0.5], [0.3, 0.306, 0.5], [0.08, 0.1, 0.9]])
    atelier.add(new THREE.Mesh(new THREE.RingGeometry(r0, r1, 120).rotateX(-Math.PI / 2), additif(0x5ad8ff, o)));
  const graduation = [];                                                  // les 72 traits du bord de la table
  for (let i = 0; i < 72; i++) { const a = i / 72 * Math.PI * 2, c = Math.cos(a), sn = Math.sin(a), l = i % 6 === 0 ? 0.07 : 0.035;
    graduation.push(c * 1.03, 0, sn * 1.03, c * (1.03 + l), 0, sn * (1.03 + l)); }
  atelier.add(new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(graduation, 3)), new THREE.LineBasicMaterial({ color: 0x5ad8ff, transparent: true, opacity: 0.55 })));
  atelier.userData.arcs = [];                                             // arcs lumineux qui tournent à des vitesses différentes
  [[0.8, 1.1, 0.6, 0.7, 0xffc247], [0.45, 0.5, 1.4, -1.1, 0x5ad8ff], [0.2, 0.23, 2.2, 1.6, 0x5ad8ff]].forEach(([r0, r1, len, v, c]) => {
    const a = new THREE.Mesh(new THREE.RingGeometry(Math.min(r0, 0.84), Math.min(r0, 0.84) + 0.012, 64, 1, 0, len).rotateX(-Math.PI / 2), additif(c, 0.85));
    a.position.y = 0.002; a.userData.v = v; atelier.add(a); atelier.userData.arcs.push(a); });
}
// faisceau : cône de lumière strié, plus dense près du plateau
const faisceau = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.95, 1.5, 72, 1, true), new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { temps: { value: 0 } },
  vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `uniform float temps; varying vec2 vUv;
    void main() { float h = vUv.y; float colonnes = 0.55 + 0.45 * pow(abs(sin(vUv.x * 120.0)), 18.0);
      float defil = 0.85 + 0.15 * sin(h * 60.0 - temps * 2.0);
      gl_FragColor = vec4(vec3(0.3, 0.8, 1.0), pow(1.0 - h, 2.2) * 0.2 * colonnes * defil); }` }));
faisceau.position.y = 0.75; atelier.add(faisceau);
// anneau de balayage : il monte le long du modèle à son arrivée, puis toutes les 9 s
const scan = new THREE.Mesh(new THREE.TorusGeometry(0.66, 0.004, 6, 140).rotateX(Math.PI / 2), additif(0x9be8ff, 0.9)); atelier.add(scan);
// grille polaire au sol qui s'efface avec la distance + mur de projection derrière la table
{
  const pos = [], col = [], ajouter = (x1, z1, x2, z2, a1, a2) => { pos.push(x1, -0.01, z1, x2, -0.01, z2); col.push(0.35 * a1, 0.85 * a1, a1, 0.35 * a2, 0.85 * a2, a2); };
  for (const r of [1.4, 1.9, 2.5, 3.2, 4.0]) for (let i = 0; i < 96; i++) { const a = i / 96 * Math.PI * 2, b = (i + 1) / 96 * Math.PI * 2, f = Math.max(0, 1 - (r - 1) / 3.4) * 0.5;
    ajouter(Math.cos(a) * r, Math.sin(a) * r, Math.cos(b) * r, Math.sin(b) * r, f, f); }
  for (let i = 0; i < 48; i++) { const a = i / 48 * Math.PI * 2; ajouter(Math.cos(a) * 1.1, Math.sin(a) * 1.1, Math.cos(a) * 4, Math.sin(a) * 4, 0.3, 0); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  atelier.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false })));
  const mur = [], R = 3.6, a0 = Math.PI - 1.15, a1 = Math.PI + 1.15, H = 2.6;
  const m = (x, y, z) => mur.push(x, y, z);
  for (let j = 0; j <= 10; j++) { const y = j / 10 * H - 0.1; for (let i = 0; i < 40; i++) { const a = a0 + (a1 - a0) * i / 40, b = a0 + (a1 - a0) * (i + 1) / 40;
    m(Math.sin(a) * R, y, Math.cos(a) * R); m(Math.sin(b) * R, y, Math.cos(b) * R); } }
  for (let i = 0; i <= 40; i++) { const a = a0 + (a1 - a0) * i / 40; m(Math.sin(a) * R, -0.1, Math.cos(a) * R); m(Math.sin(a) * R, H - 0.1, Math.cos(a) * R); }
  const gm = new THREE.BufferGeometry(); gm.setAttribute("position", new THREE.Float32BufferAttribute(mur, 3));
  atelier.add(new THREE.LineSegments(gm, new THREE.LineBasicMaterial({ color: 0x5ad8ff, transparent: true, opacity: 0.09, blending: THREE.AdditiveBlending, depthWrite: false })));
}
// particules : des points de lumière qui montent dans le faisceau
const poussiere = (() => {
  const n = 220, pos = new Float32Array(n * 3), v = new Float32Array(n);
  for (let i = 0; i < n; i++) { const a = Math.random() * 6.283, r = Math.sqrt(Math.random()) * 0.8; pos.set([Math.cos(a) * r, Math.random() * 1.4, Math.sin(a) * r], i * 3); v[i] = 0.04 + Math.random() * 0.1; }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const p = new THREE.Points(g, new THREE.PointsMaterial({ color: 0x9be8ff, size: 2, sizeAttenuation: false, transparent: true, opacity: 0.65, blending: THREE.AdditiveBlending, depthWrite: false }));
  p.userData.v = v; atelier.add(p); return p;
})();
// anneaux de gyroscope autour du modèle (lents, décalés), comme les cercles de calibrage des films
const gyro = [[1.05, 0.0035, 0.2, 0.25, 0x5ad8ff], [1.18, 0.0025, 1.1, -0.18, 0x5ad8ff], [0.92, 0.003, -0.7, 0.32, 0xffc247]].map(([r, e, inc, v, c]) => {
  const m = new THREE.Mesh(new THREE.TorusGeometry(r, e, 6, 200), additif(c, 0.3)); m.position.y = 0.62; m.rotation.x = Math.PI / 2 + inc; m.userData.v = v; atelier.add(m); return m; });
// annotations : une bulle reliée par un trait à chaque pièce nommée (visibles à l'arrivée du modèle et en vue éclatée)
const NOTES = { obj: null, piece: null, liste: [], v: new THREE.Vector3(), centre: new THREE.Vector3(), direction: new THREE.Vector3(), boite: new THREE.Box3(), largeur: 180 };
function ancreAnatomique(m, cible) {
  if (m.isMesh) return ancre(m, camera, cible);
  // Les meshes du GLB Mark VII ont leurs sommets déjà placés dans l'espace du
  // modèle, tandis que leurs pivots restent presque tous à l'origine. Ancrer
  // aux pivots envoyait donc les traits vers le centre ou les jambes.
  const b = NOTES.boite.setFromObject(m);
  if (b.isEmpty()) return m.getWorldPosition(cible);
  b.getCenter(NOTES.centre);
  // Pose le point sur la face de la pièce tournée vers la caméra, pour que le
  // trait touche l'armure au lieu de finir à l'intérieur de son volume.
  NOTES.direction.copy(camera.position).sub(NOTES.centre);
  const ax = Math.abs(NOTES.direction.x), ay = Math.abs(NOTES.direction.y), az = Math.abs(NOTES.direction.z);
  cible.copy(NOTES.centre);
  if (ax >= ay && ax >= az) cible.x = NOTES.direction.x >= 0 ? b.max.x : b.min.x;
  else if (ay >= az) cible.y = NOTES.direction.y >= 0 ? b.max.y : b.min.y;
  else cible.z = NOTES.direction.z >= 0 ? b.max.z : b.min.z;
  return cible;
}
function majNotes() {
  const svg = $("#fils"), cont = $("#notes");
  const pieceIso = objet?.userData.pieceIso || null;
  const pieceFocus = pieceIso || objet?.userData.pieceMasquee || null;
  const zone = !pieceFocus && demontable() && objet.userData.zoneOuverte;             // une main, un casque : chacune de ses pièces est nommée, même armure assemblée
  const actif = (etiquettesLa() || (zone && S.notesPieces !== false)) && S.mode === "atelier" && objet && (objet.userData.integre || demontable()) && (!!pieceFocus || !!zone || objet.userData.eclate > 0.2);
  if (!actif) { if (NOTES.obj || NOTES.piece) { cont.textContent = ""; svg.textContent = ""; NOTES.obj = NOTES.piece = null; NOTES.liste = []; } return; }
  const vues = (objet.userData.piecesEclatees || objet.children).reduce((n, m) => n + m.visible, 0) + (zone || "");
  if (NOTES.obj !== objet || NOTES.piece !== pieceFocus || NOTES.vues !== vues) {
    cont.textContent = ""; svg.textContent = ""; NOTES.obj = objet; NOTES.piece = pieceFocus; NOTES.vues = vues;
    // Les modèles GLB sont enveloppés dans un groupe de centrage : leurs pièces
    // nommées sont dans piecesEclatees, pas dans les enfants directs de l'objet.
    const grande = m => (m.geometry.boundingSphere || (m.geometry.computeBoundingSphere(), m.geometry.boundingSphere)).radius, visibles = pieceFocus ? [pieceFocus] : (objet.userData.piecesEclatees || objet.children).filter(m => m.visible);
    const unCote = new Set(visibles.map(m => / · côté (gauche|droit)/.exec(m.userData.nomPiece || "")?.[1]).filter(Boolean)).size < 2, texte = m => pieceFocus ? m.userData.nomPiece || m.userData.nom : !zone ? m.userData.nom : unCote ? (m.userData.nomPiece || "").replace(/ · côté (?:gauche|droit)/, "") : m.userData.nomPiece;
    const morceaux = zone ? visibles.sort((a, b) => grande(b) - grande(a)).slice(0, 22) : visibles;
    NOTES.liste = morceaux.filter(texte).map(m => { const d = document.createElement("div"); d.className = "note"; d.textContent = texte(m); cont.appendChild(d);
      const l = document.createElementNS("http://www.w3.org/2000/svg", "polyline"); svg.appendChild(l); return { m, d, l }; });
    NOTES.largeur = Math.max(140, ...NOTES.liste.map(({ d }) => d.offsetWidth));
  }
  cont.style.opacity = svg.style.opacity = pieceFocus || zone ? 1 : Math.min(1, (objet.userData.eclate - 0.2) * 2.5);
  const colonnes = [[], []];
  for (const note of NOTES.liste) { ancreAnatomique(note.m, NOTES.v).project(camera); note.x = (NOTES.v.x + 1) / 2 * innerWidth; note.y = (1 - NOTES.v.y) / 2 * innerHeight; }
  const milieu = zone ? [...NOTES.liste].sort((a, b) => a.x - b.x)[NOTES.liste.length >> 1]?.x : innerWidth / 2;        // de près, moitié à gauche, moitié à droite : les fils ne se croisent pas
  NOTES.liste.forEach(note => {
    let cote = note.x < milieu ? 0 : 1;
    if (!zone && Math.abs(note.x - innerWidth / 2) < innerWidth * 0.09) cote = colonnes[0].length <= colonnes[1].length ? 0 : 1;
    note.cote = cote; colonnes[cote].push(note);
  });
  const gaucheObjet = NOTES.liste.reduce((x, n) => Math.min(x, n.x), innerWidth / 2);
  const droiteObjet = NOTES.liste.reduce((x, n) => Math.max(x, n.x), innerWidth / 2);
  const gaucheEtiquettes = Math.max(16, Math.min(innerWidth / 2 - NOTES.largeur - 18, gaucheObjet - NOTES.largeur - 18));
  const droiteEtiquettes = Math.min(innerWidth - 16, Math.max(innerWidth / 2 + NOTES.largeur + 18, droiteObjet + NOTES.largeur + 18));
  const haut = Math.min(76, innerHeight * 0.12), bas = Math.max(haut + 1, innerHeight - Math.min(84, innerHeight * 0.13));
  colonnes.forEach((liste, cote) => {
    liste.sort((a, b) => a.y - b.y);
    const ecart = liste.length > 1 ? Math.min(42, (bas - haut) / (liste.length - 1)) : 42;
    const hauteur = ecart * Math.max(0, liste.length - 1);
    const moyenne = liste.reduce((s, n) => s + n.y, 0) / Math.max(1, liste.length);
    const depart = Math.max(haut, Math.min(bas - hauteur, moyenne - hauteur / 2));
    const lx = cote ? droiteEtiquettes : gaucheEtiquettes;
    liste.forEach(({ d, l, x, y }, i) => {
      const ly = depart + i * ecart, coude = Math.max(8, Math.min(innerWidth - 8, x + (cote ? 24 : -24)));
      const bordEtiquette = cote ? lx - d.offsetWidth : lx + d.offsetWidth;
      d.style.left = lx + "px"; d.style.top = ly + "px"; d.style.transform = cote ? "translate(-100%,-50%)" : "translate(0,-50%)";
      l.setAttribute("points", `${x},${y} ${coude},${ly} ${bordEtiquette},${ly}`);
    });
  });
}
const solReel = new THREE.Mesh(new THREE.CircleGeometry(0.96, 80).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x0b1620, metalness: 0.9, roughness: 0.22 }));
solReel.position.y = -0.002; atelier.add(solReel);
const ombre = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.5).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, opacity: 0.8,
  map: (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), g = x.createRadialGradient(64, 64, 4, 64, 64, 64);
    g.addColorStop(0, "rgba(0,0,0,.75)"); g.addColorStop(1, "rgba(0,0,0,0)"); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })() }));
ombre.position.y = 0.004; atelier.add(ombre);
const SCENE = creerScene({ atelier, geres: [faisceau, poussiere, scan, solReel, ombre, ...gyro], ATC, HOLO, S, objet: () => objet,
  montrerObjet: n => montrerObjet(n), assembler: () => assemblerMkCinema(), preparer: cle => preparerArmure(cle) });
function allumerAtelier(c = {}) {
  if (S.ar) basculerAR(false);
  if (S.mode !== "atelier") { S.depart = true; mode("atelier"); S.depart = false; }
  atelier.visible = true; rangerObjet(); S.objetNom = ""; majEtagere(); rendu.compile(scene, camera); SCENE.allumer(c.son !== false);
}
function ouvrirProjet(c) {
  if (S.ar) basculerAR(false); if (S.mode !== "atelier") mode("atelier");
  if (S.rendu !== "holo") changerRendu("holo");
  if (c.mains && !S.mains) basculerMains(true);
  return SCENE.ouvrirProjet(c);
}
/** Attend que la boucle ait dessiné `n` images de plus (jamais plus de `delai` ms : fenêtre cachée, carte graphique perdue). */
const imagesDessinees = (n, delai = 15000) => new Promise(ok => {
  const but = (S.images || 0) + n, limite = performance.now() + delai;
  const voir = () => { if (S.images >= but || performance.now() > limite) ok(); else setTimeout(voir, 30); }; voir();
});
const auPlus = (promesse, ms) => Promise.race([promesse, new Promise(ok => setTimeout(ok, ms))]);
/** Ce que la carte graphique a vraiment dessiné au milieu de l'écran, à la prochaine image : 0 (noir) à 255. -1 : aucune image. */
const sonder = () => auPlus(new Promise(ok => { S.sonde = ok; }), 6000).then(l => l ?? -1);
function luminosite() {
  const gl = rendu.getContext(), L = gl.drawingBufferWidth, H = gl.drawingBufferHeight, l = Math.max(1, L * .3 | 0), h = Math.max(1, H * .4 | 0), px = new Uint8Array(l * h * 4);
  rendu.setRenderTarget(null); gl.readPixels(L * .35 | 0, H * .3 | 0, l, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let m = 0; for (let i = 0; i < px.length; i += 4) m = Math.max(m, px[i], px[i + 1], px[i + 2]); return m;
}
/** Vérifie que l'armure est bien dessinée. Si l'image est noire, la lueur est coupée : certaines cartes graphiques ne la supportent pas. */
async function verifierAtelier() {
  const t0 = performance.now(); let lum = await sonder(), sansLueur = false;
  if (lum >= 0 && lum < SOMBRE && FX.actif && FX.composer) { FX.actif = false; FX.coupeParPerf = false; sansLueur = true; lum = await sonder(); }
  const gl = rendu.getContext(), info = gl.getExtension("WEBGL_debug_renderer_info");
  return { lum, sansLueur, ms: Math.round(performance.now() - t0), images: S.images || 0, ips: Math.round(PERF.fps), definition: PERF.ratio, objet: objet?.userData.assetKey || "", mode: S.mode, visible: atelier.visible,
    cachee: document.hidden, perdue: gl.isContextLost(), carte: String(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "").slice(0, 90), erreur: S.erreur || "" };
}
const SOMBRE = 40;
addEventListener("error", e => { S.erreur = String(e.message).slice(0, 160); });
addEventListener("unhandledrejection", e => { S.erreur = String(e.reason?.message || e.reason).slice(0, 160); });
/** Pendant la présentation, l'atelier est recopié dans une toile à elle, au même étage que le noyau : sur certains PC, la grande toile de fond
    reste noire à l'écran tant que la présentation est posée dessus, alors qu'elle est bien dessinée. */
function copierAtelier(oui) {
  S.copie = oui ? $("#pz-atelier").getContext("2d") : null; document.body.classList.toggle("atelier-copie", oui);
}
function recopier() {
  const c = S.copie.canvas; if (c.width !== canvas.width || c.height !== canvas.height) { c.width = canvas.width; c.height = canvas.height; }
  S.copie.globalCompositeOperation = "copy"; S.copie.drawImage(canvas, 0, 0);
}
const cadrerArmure = () => {
  if (S.ar) basculerAR(false);
  if (S.mode !== "atelier") { S.depart = true; mode("atelier"); S.depart = false; }
  atelier.visible = true; if (S.rendu !== "holo") changerRendu("holo"); Object.assign(ATC, { d: 2.75, el: 0.24, az: 0 });
};
/** L'objet du grand moment : l'armure, ou un objet de l'étagère pour la vidéo à publier (happy_film.py). */
const vedetteLa = cle => !!objet && (objet.userData.assetKey || objet.userData.integre) === cle;
/** Avant la première phrase : l'armure est posée, tous ses effets sont compilés et quelques images sont dessinées, derrière le noir.
    Sous Windows, la carte graphique peut y passer plusieurs secondes : au moment de la montrer, il ne reste rien à attendre. */
async function chaufferAtelier(cle) {
  await fxPret; if (!PRESENTATION.enCours) return;
  cadrerArmure(); if (!vedetteLa(cle)) await montrerObjet(cle);
  for (const cible of [FX.composer?.renderTarget1, null]) {                         // avec et sans la lueur : HAPPY la coupe si le PC peine
    if (cible === undefined || !PRESENTATION.enCours) continue;
    rendu.setRenderTarget(cible); const prets = rendu.compileAsync(scene, camera); rendu.setRenderTarget(null); await auPlus(prets, 12000);
  }
  if (!PRESENTATION.enCours) return;
  S.pause = false; await imagesDessinees(4); const mesures = await verifierAtelier(); if (PRESENTATION.enCours) S.pause = true;
  return mesures;
}
const PRESENTATION = creerPresentation({ jeton: JETON, film: () => !!S.qualiteFixe, pause: oui => { S.pause = oui; if (oui || !PRESENTATION.enCours) copierAtelier(false); }, dire: (quoi, mesures) => regler("presentation_" + quoi, mesures),
  armure: async (acte, cle = "mark2") => {                // le grand moment : l'armure s'assemble, s'ouvre, se referme
    clearTimeout(S.eclatPresentation);
    if (acte === "range") { SCENE.arreter(); return; }
    if (acte === "prepare") return chaufferAtelier(cle);
    cadrerArmure(); if (!vedetteLa(cle)) await montrerObjet(cle);
    if (!PRESENTATION.enCours || !objet) return;
    objet.rotation.y = 0; copierAtelier(true); if (cle === "mark2") assemblerMkCinema(); else { objet.userData.eclate = 1; objet.userData.cible = 0; } await imagesDessinees(2); const mesures = await verifierAtelier();
    if (!PRESENTATION.enCours) return;
    S.eclatPresentation = setTimeout(() => { eclater(1); S.eclatPresentation = setTimeout(() => eclater(0), 2600); }, 3300);
    return mesures;
  } });
function presentation(c) {
  if (c.acte === "prepare" || (c.acte === "debut" && !PRESENTATION.enCours)) { SCENE.arreter(); SCENE.fermerFiche(); if (!c.objet && !vedetteLa("mark2")) preparerArmure("mark2").catch(() => { }); }
  PRESENTATION.recevoir(c);
  if (c.acte === "fin" && !objet && S.mode === "atelier") montrerObjet("reacteur");
}
const PRESENTOIR = creerPresentoir({ scene, camera, objets, atelier, jeton: JETON, api, regler, S, montrer: montrerObjet, objet: () => objet, cliquerBouton,
  rangee() { S.etagere = GROUPE_MK.includes(S.objetNom) ? "mk" : "normal"; bati(S.modelesEtagere || []); },
  reposer() { const u = objet.userData; u.echelle = 1; objet.scale.setScalar(1); objet.rotation.set(0, objet.rotation.y, 0); u.decaleCible = u.decale = null; u.rotationManuelle = false; eclater(0); restaurerPieces(); Object.assign(MANIP, { resteX: 0, resteY: 0, vx: 0, vy: 0 }); } });
function ouvrirPresentoir(sujet = "", fichiers = null) {
  if (S.ar) basculerAR(false);
  if (S.mode !== "atelier") { S.depart = true; mode("atelier"); S.depart = false; }
  for (const n of [...fenetres.keys()]) fermerFenetre(n);
  $("#menu-objets").style.display = "none"; return PRESENTOIR.ouvrir("", sujet, fichiers);
}
/** Une pièce ou une zone isolée : la vue s'en approche, jusqu'à remplir l'écran avec un doigt, puis recule quand tout revient. */
const APPROCHE = { part: 0, centre: new THREE.Vector3(), d: 1, spheres: [] };
function approcher(dt) {
  const u = objet?.userData, A = APPROCHE, seules = u && (u.pieceIso || u.zoneOuverte) && !u.assemblageInitial ? (u.piecesEclatees || []).filter(m => m.visible) : [];
  if (seules.length) {
    objet.updateMatrixWorld(); const boite = _boiteA.makeEmpty();
    for (const m of seules) { if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere(); boite.union(_sphereA.copy(m.geometry.boundingSphere).applyMatrix4(m.matrixWorld).getBoundingBox(_boiteB)); }
    const c = boite.getCenter(_pointA), r = seules.length === 1 ? _sphereA.radius : boite.getSize(_pointB).length() / 2;
    const d = Math.max(0.1, 1.7 * r / (u.echelle || 1) / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)));         // divisé par l'échelle : la molette et les mains gardent leur effet
    if (A.part < 0.02) { A.centre.copy(c); A.d = d; } else { const k = 1 - Math.exp(-dt * 7); A.centre.lerp(c, k); A.d += (d - A.d) * k; }
  }
  A.part += ((seules.length && A.d < ATC.d ? 1 : 0) - A.part) * (1 - Math.exp(-dt * 5)); if (A.part < 0.002) A.part = 0;
}
const _boiteA = new THREE.Box3(), _boiteB = new THREE.Box3(), _sphereA = new THREE.Sphere(), _pointA = new THREE.Vector3(), _pointB = new THREE.Vector3(), _viseeA = new THREE.Vector3();
function animerAtelier(dt, t) {
  const holo = S.rendu === "holo";
  faisceau.visible = poussiere.visible = holo; solReel.visible = ombre.visible = !holo; gyro.forEach(r => { r.visible = holo; });
  ombre.scale.setScalar(0.75 + 0.35 * (peutEclater(objet) ? objet.userData.eclate : 0));
  gyro.forEach(r => { r.rotation.z += r.userData.v * dt; });
  faisceau.material.uniforms.temps.value = HOLO.temps.value = t;
  if (PRESENTOIR.ouvert) return PRESENTOIR.animer(dt, t);
  atelier.userData.arcs.forEach(a => a.rotation.y += a.userData.v * dt);
  const ph = ((t - (S.scanDebut ?? -99)) % 9) / 2.4;                                   // 0 → 1 : le balayage monte, puis se repose
  scan.visible = holo && !!objet && ph >= 0 && ph < 1; scan.position.y = 0.05 + ph * 1.15; scan.material.opacity = Math.sin(Math.PI * Math.min(1, Math.max(0, ph))) * 0.9;
  const p = poussiere.geometry.attributes.position, v = poussiere.userData.v;
  for (let i = 0; i < v.length; i++) { let y = p.getY(i) + v[i] * dt; if (y > 1.4) y = 0; p.setY(i, y); }
  p.needsUpdate = true;
  approcher(dt); const k = ATC.el, d = ATC.d + (APPROCHE.d - ATC.d) * APPROCHE.part, visee = _viseeA.set(0, 0.55, 0).lerp(APPROCHE.centre, APPROCHE.part);
  camera.position.set(Math.sin(ATC.az) * Math.cos(k) * d, Math.sin(k) * d, Math.cos(ATC.az) * Math.cos(k) * d).add(visee);
  camera.up.set(0, 1, 0); camera.lookAt(visee); camera.near = Math.min(0.02, d / 12); camera.updateProjectionMatrix();
  objets.position.set(0, 0.62 + Math.sin(t * 1.1) * 0.015, 0); objets.quaternion.identity();
  if (objet && objet.userData.decale) objets.position.add(objet.userData.decale);
}
function mode(m) {
  PRESENTOIR.fermer();
  S.mode = m === "terre" ? "terre" : "atelier";
  try { localStorage.setItem("holo_mode", S.mode); } catch (e) { }
  const at = S.mode === "atelier";
  document.body.classList.toggle("atelier", at);
  $("#b-mode").textContent = "Vue : " + (at ? "Atelier" : "Terre");
  if (!at && S.ar) basculerAR(false);                     // la Terre n'a pas de mode Réalité
  atelier.visible = at && !S.ar && !S.depart; globe.visible = !at; halo.visible = !at; etoiles.visible = !at;
  satellites.forEach(s => { s.pivot.visible = !at; });
  vol = null; S.verrou = null;
  if (etiquette) etiquette.style.display = "none"; $("#viseur").style.display = "none";
  if (at) { objets.scale.setScalar(1.35); if (!objet && !S.depart) montrerObjet("reacteur"); etat("Atelier : glisse pour tourner le modèle, molette pour agrandir, E pour la vue éclatée."); }
  else { objets.scale.setScalar(1); if (!S.baseChargee) { S.baseChargee = true; chargerBase(); etat("Chargement des images satellite…"); } else etat("Terre."); S.dateCle = ""; }
  for (const f of fenetres.values()) f.style.zIndex = ++zHaut;
}
// étagère : les modèles à portée de main, en bas de l'écran
const ETAGERE = [["reacteur", "Réacteur"], ["moteur", "Moteur"], ["chasseur", "Chasseur"], ["turbine", "Turbine"], ["satellite", "Satellite"], ["drone", "Drone"], ["bras", "Bras robotique"], ["mark2", "Iron Man Mark II"], ["mark7", "Iron Man Mark VII"], ["adn", "ADN"], ["systeme", "PC"]];
const GROUPE_MK = ["mark2", "mark7"];
S.notesPieces = null;                     // pas encore choisi : étiquettes montrées sur les modèles que HAPPY a annotés, pas sur les armures
const etiquettesLa = () => S.notesPieces ?? !!(objet?.userData.decoupe || objet?.userData.piece?.elements);
function majEtagere() {
  if (!S.rebati && S.boutonsPieces !== (demontable() || !!objet?.userData.integre)) { S.rebati = true; bati(S.modelesEtagere || []); S.rebati = false; return; }
  if (GROUPE_MK.includes(S.objetNom) !== (S.etagere === "mk") && GROUPE_MK.includes(S.objetNom) && !S.rebati) { S.rebati = true; bati(S.modelesEtagere || []); S.rebati = false; return; }
  document.querySelectorAll("#etagere [data-groupe]").forEach(b => b.classList.toggle("on", b.dataset.groupe === (S.etagere || "normal"))); document.querySelectorAll("#etagere [data-obj]").forEach(b => b.classList.toggle("on", b.dataset.obj === S.objetNom));
  const etiq = $("#etagere [data-role=notes]"); if (etiq) { etiq.classList.toggle("on", etiquettesLa()); etiq.textContent = etiquettesLa() ? "Étiquettes : ON" : "Étiquettes : OFF"; } }
function bati(modeles = []) {
  S.modelesEtagere = modeles;
  const e = $("#etagere"); e.textContent = ""; S.boutonsPieces = demontable() || !!objet?.userData.integre;
  const bouton = (lib, obj, f) => { const b = document.createElement("button"); b.textContent = lib; if (obj) b.dataset.obj = obj; b.onclick = f; e.appendChild(b); return b; };
  // deux rayons : « Normal » (objets) et « MK » (armures Iron Man) ; un modèle demandé à la voix ouvre le bon rayon
  if (GROUPE_MK.includes(S.objetNom)) S.etagere = "mk";
  const mk = S.etagere === "mk";
  bouton("▣ Normal", null, () => { S.etagere = "normal"; bati(modeles); }).dataset.groupe = "normal";
  bouton("◈ MK", null, () => { S.etagere = "mk"; bati(modeles); }).dataset.groupe = "mk";
  ETAGERE.filter(([k]) => GROUPE_MK.includes(k) === mk).forEach(([k, lib]) => bouton(lib, k, () => montrerObjet(k)));
  if (!mk) modeles.slice(0, 6).forEach(f => bouton("◇ " + f.replace(/\.[^.]+$/, ""), f, () => montrerObjet(f)));
  if (demontable() || objet?.userData.integre) { const etiquettes = bouton(etiquettesLa() ? "Étiquettes : ON" : "Étiquettes : OFF", null, () => { S.notesPieces = !etiquettesLa(); majEtagere(); majNotes(); }); etiquettes.dataset.role = "notes"; etiquettes.className = "toggle"; }
  if (S.objetNom === "mark7") bouton("Visière", null, () => {
    const m = (objet?.userData.piecesEclatees || []).find(p => p.name === "IronMan_Visiere");
    if (m) isolerPiece(m); else etat("La pièce de visière n’est pas présente dans ce modèle.");
  }).className = "special";
  if (demontable()) bouton("▶ Assemblage cinéma", null, assemblerMkCinema).className = "special";
  bouton("⇔ Éclater", null, () => { if (peutEclater(objet)) eclater(objet.userData.cible > 0.5 ? 0 : 1); else etat("La vue éclatée n'est pas disponible pour ce modèle."); }).className = "special";
  majEtagere();
}

// ============================================================ fenêtres flottantes
const fenetres = new Map();
let zHaut = 10;
function fenetre(nom) {
  if (fenetres.has(nom)) { const f = fenetres.get(nom); f.style.zIndex = ++zHaut; return f; }
  const f = document.createElement("div"); f.className = "fenetre"; f.dataset.nom = nom;
  // rangées en colonne à gauche (la caméra à droite), sans se chevaucher ; nouvelle colonne si l'écran est plein
  let gauche = nom === "camera" ? innerWidth - 440 : 30, haut = 80;
  if (nom !== "camera") {
    const autres = [...fenetres.values()].filter(x => x.dataset.nom !== "camera");
    for (let essai = 0; essai < 4; essai++) {
      const meme = autres.filter(x => Math.abs(x.offsetLeft - gauche) < 40);
      haut = meme.length ? Math.max(...meme.map(x => x.offsetTop + x.offsetHeight)) + 14 : 80;
      if (haut < innerHeight - 200) break;
      gauche += 300; haut = 80;
    }
  }
  f.style.left = gauche + "px"; f.style.top = haut + "px";
  f.style.setProperty("--ry", (parseInt(f.style.left) > innerWidth / 2 ? -8 : 8) + "deg"); f.style.zIndex = ++zHaut;
  const t = document.createElement("div"); t.className = "titre";
  const lib = document.createElement("span"); lib.textContent = { camera: "CAMÉRA", meteo: "MÉTÉO", agenda: "AGENDA", systeme: "SYSTÈME", minuteurs: "MINUTEURS" }[nom] || nom.toUpperCase();
  const x = document.createElement("button"); x.textContent = "✕"; x.onclick = () => fermerFenetre(nom);
  t.append(lib, x); const c = document.createElement("div"); c.className = "corps";
  f.append(t, c); document.body.appendChild(f); fenetres.set(nom, f);
  t.addEventListener("pointerdown", e => { if (e.target === x) return; glisser(f, e.clientX, e.clientY); });
  majFenetre(nom);
  if (nom === "camera") vivant();
  return f;
}
function fermerFenetre(nom, sens = 1) {
  const f = fenetres.get(nom); if (!f) return;
  f.style.setProperty("--sortie", (sens * 700) + "px"); f.classList.add("partie"); fenetres.delete(nom);
  setTimeout(() => f.remove(), 450);
  if (nom === "camera") { if (!S.mains && !S.ar) arreterSuiviPage(); vivant(); }
}
async function majFenetre(nom) {
  const f = fenetres.get(nom); if (!f) return; const c = f.querySelector(".corps");
  if (nom === "camera") {
    if (!c.querySelector("img")) {
      const r = await api("hologramme"); const choix = [{ n: 0, nom: "Webcam" }, ...(r?.cameras || [])];
      c.textContent = "";
      if (choix.length > 1) { const sel = document.createElement("select"); choix.forEach(o => sel.add(new Option(o.nom, o.n))); sel.onchange = () => { img.src = srcCam(sel.value); img.classList.toggle("miroir", sel.value === "0"); img.hidden = false; vid.hidden = true; if (sel.value === "0" && S.page) { img.removeAttribute("src"); img.hidden = true; vid.hidden = false; } }; c.appendChild(sel); }
      const cadre = document.createElement("div"); cadre.className = "ecran-cam";
      const img = document.createElement("img"); img.className = "flux miroir"; img.alt = "flux de la caméra";
      // webcam lue par la page : la même image que le suivi des mains (le PC ne la lit plus)
      const vid = document.createElement("video"); vid.className = "flux miroir"; vid.muted = true; vid.autoplay = true; vid.playsInline = true; vid.hidden = true;
      if (S.page) { vid.srcObject = S.page.flux; vid.hidden = false; img.hidden = true; } else img.src = srcCam(0);
      const info = document.createElement("span"); info.className = "info-cam"; info.id = "info-cam";
      cadre.append(img, vid, info); c.appendChild(cadre);
    }
    return;
  }
  if (nom === "systeme" || nom === "minuteurs") {
    const s = S.stats || {}; c.textContent = "";
    if (nom === "systeme") for (const [lib, v] of [["Processeur", s.cpu], ["Mémoire", s.ram], ["Disque", s.disque]]) {
      const l = document.createElement("div"); l.textContent = `${lib} : ${v == null ? "—" : v + " %"}`;
      const j = document.createElement("div"); j.className = "jauge"; const b = document.createElement("i"); b.style.width = (v || 0) + "%"; j.appendChild(b); c.append(l, j);
    } else {
      const m = s.minuteurs || []; if (!m.length) c.textContent = "Aucun minuteur.";
      m.forEach(x => { const l = document.createElement("div"); l.textContent = `${x.libelle} — ${Math.floor(x.reste_s / 60)}:${String(x.reste_s % 60).padStart(2, "0")}`; c.appendChild(l); });
    }
    return;
  }
  const d = await api("hud") || {};
  c.textContent = "";
  if (nom === "meteo") { const g = document.createElement("div"); g.className = "grand"; g.textContent = d.meteo || "—"; c.appendChild(g); }
  if (nom === "agenda") c.textContent = d.prochain ? "Prochain : " + d.prochain : "Rien de prévu aujourd'hui.";
}
const srcCam = n => `/api/holo/camera?n=${n}&t=${encodeURIComponent(JETON)}&r=${Date.now()}`;
setInterval(() => { for (const n of fenetres.keys()) if (n !== "camera") majFenetre(n); }, 5000);

// glisser une fenêtre (souris ou main)
let saisieFenetre = null;
function glisser(f, x, y) { saisieFenetre = { f, dx: x - f.offsetLeft, dy: y - f.offsetTop }; f.classList.add("saisie"); f.style.zIndex = ++zHaut; }
function deplacerFenetre(x, y) { if (!saisieFenetre) return; const { f, dx, dy } = saisieFenetre;
  f.style.left = Math.max(-200, Math.min(innerWidth - 80, x - dx)) + "px"; f.style.top = Math.max(40, Math.min(innerHeight - 40, y - dy)) + "px";
  f.style.setProperty("--ry", (x > innerWidth / 2 ? -8 : 8) + "deg"); }
function lacherFenetre() { if (saisieFenetre) saisieFenetre.f.classList.remove("saisie"); saisieFenetre = null; }

// ============================================================ souris
let tir = null;
const cibleDe = (x, y) => (S.mode === "atelier" ? !!objet : surObjet(x, y)) ? "objet" : "globe";      // à l'atelier, tout glisser fait tourner le modèle
canvas.addEventListener("pointerdown", e => {
  if (PRESENTOIR.ouvert) { PRESENTOIR.saisir(e.clientX, e.clientY); canvas.setPointerCapture(e.pointerId); return; }
  const cible = cibleDe(e.clientX, e.clientY), piece = cible === "objet" ? debuterGlisserPiece(e.clientX, e.clientY, e.shiftKey) : null;
  tir = { x: e.clientX, y: e.clientY, departX: e.clientX, departY: e.clientY, bouge: false, cible, piece,
          incliner: S.mode === "terre" && cible === "globe" && (e.shiftKey || e.button === 2) };
  if (tir.cible === "objet" && objet && !piece) objet.userData.rotationManuelle = true;
  canvas.setPointerCapture(e.pointerId); });
addEventListener("pointermove", e => {
  if (saisieFenetre) return deplacerFenetre(e.clientX, e.clientY);
  if (PRESENTOIR.ouvert) return PRESENTOIR.tirer(e.clientX);
  if (!tir) { SURVOL.x = e.clientX; SURVOL.y = e.clientY; SURVOL.aFaire = true; return; }
  const dx = e.clientX - tir.x, dy = e.clientY - tir.y; if (Math.hypot(e.clientX - tir.departX, e.clientY - tir.departY) > 5) tir.bouge = true; tir.x = e.clientX; tir.y = e.clientY;
  if (tir.piece) { if (tir.bouge) deplacerPieceGlissee(tir.piece, e.clientX, e.clientY); return; }
  if (tir.incliner) { S.inclUser = Math.max(-INCL_MAX, Math.min(INCL_MAX, (S.inclUser || 0) + dy * 0.004)); S.dernierGeste = performance.now(); return; }
  if (tir.cible === "objet" && objet) tournerObjetManuellement(dx, dy); else tourner(dx, dy);
});
addEventListener("pointerup", e => {
  if (PRESENTOIR.ouvert && !PRESENTOIR.etat.main) return PRESENTOIR.lacher();
  if (tir?.piece && tir.bouge) etat("Pièce déplacée : " + (tir.piece.mesh.userData.nomPiece || tir.piece.mesh.name));
  else if (tir && !tir.bouge && tir.cible === "objet" && S.mode === "atelier") isolerPieceAt(e.clientX, e.clientY);
  tir = null; lacherFenetre();
});
canvas.addEventListener("wheel", e => { e.preventDefault(); if (PRESENTOIR.ouvert) return PRESENTOIR.rouler(e); if (objet && (S.mode === "atelier" || surObjet(e.clientX, e.clientY))) { echelleObjet(e.deltaY < 0 ? 1.1 : 0.9); } else zoomer(e.deltaY < 0 ? 1.25 : 0.8); }, { passive: false });
canvas.addEventListener("contextmenu", e => e.preventDefault());       // clic droit : incliner la vue
canvas.addEventListener("dblclick", e => { const p = pointGlobe(e.clientX, e.clientY); if (p) allerA(p.lat, p.lon, Math.max((vue.dist - 1) / 4, 0.0004)); });
const rayon = new THREE.Raycaster();
let pieceSurvolee = null, surbrillancePiece = null;
function ndc(x, y) { return new THREE.Vector2(x / innerWidth * 2 - 1, -(y / innerHeight) * 2 + 1); }
function effacerSurvol() {
  if (surbrillancePiece) { surbrillancePiece.parent?.remove(surbrillancePiece); surbrillancePiece.geometry.dispose(); surbrillancePiece.material.dispose(); surbrillancePiece = null; }
  pieceSurvolee = null; $("#piece-survol").style.display = "none";
}
const SURVOL = { x: 0, y: 0, aFaire: false, t: 0 };        // chercher la pièce sous la souris coûte cher : au plus 15 fois par seconde
function animerSurvol(maintenant) {
  if (!SURVOL.aFaire || maintenant - SURVOL.t < 66) return;
  SURVOL.aFaire = false; SURVOL.t = maintenant; survolerPiece(SURVOL.x, SURVOL.y);
}
function survolerPiece(x, y) {
  if (S.mode !== "atelier" || !demontable()) { effacerSurvol(); return; }
  rayon.setFromCamera(ndc(x, y), camera);
  const m = rayon.intersectObject(objet, true).find(h => h.object.isMesh && h.object.visible && !h.object.userData.sansHabillage)?.object || null;
  if (m !== pieceSurvolee) {
    effacerSurvol(); pieceSurvolee = m;
    if (m) {
      surbrillancePiece = new THREE.Mesh(m.geometry, new THREE.MeshBasicMaterial({ color: 0xffb84d, transparent: true, opacity: 0.38, blending: THREE.AdditiveBlending, depthTest: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
      surbrillancePiece.position.copy(m.position); surbrillancePiece.quaternion.copy(m.quaternion); surbrillancePiece.scale.copy(m.scale); surbrillancePiece.renderOrder = 20;
      surbrillancePiece.userData.sansHabillage = true; m.parent.add(surbrillancePiece);
    }
  }
  const tip = $("#piece-survol");
  if (m) { tip.textContent = m.userData.nomPiece || m.name || "Pièce de l’armure"; tip.style.left = `${Math.min(x + 14, innerWidth - 250)}px`; tip.style.top = `${Math.min(y + 14, innerHeight - 38)}px`; tip.style.display = "block"; }
  else tip.style.display = "none";
}
function debuterGlisserPiece(x, y, tout = false) {
  if (!objet?.userData.eclatable || objet.userData.assemblageInitial || (objet.userData.eclate < 0.18 && !objet.userData.pieceIso)) return null;
  rayon.setFromCamera(ndc(x, y), camera);
  const hit = rayon.intersectObject(objet, true).find(h => h.object.isMesh && h.object.visible && !h.object.userData.sansHabillage && h.object.userData.eclatement);
  if (!hit) return null;
  const normale = camera.getWorldDirection(new THREE.Vector3()).normalize();
  const plan = new THREE.Plane().setFromNormalAndCoplanarPoint(normale, hit.point);
  hit.object.parent.updateWorldMatrix(true, false);
  // Chaque pièce se détache seule. La visière emporte les yeux ; Maj + glisser déplace toute la tête.
  const u = hit.object.userData, visage = x => /masque|optiques/.test(x.userData.zoneArmure);
  const memeBloc = u.groupeEclatement === "tete" && (tout ? x => x.userData.groupeEclatement === "tete" : visage(hit.object) && visage);
  const bloc = memeBloc ? objet.userData.piecesEclatees.filter(memeBloc) : [hit.object];
  return { mesh: hit.object, plan, pointDepart: hit.object.parent.worldToLocal(hit.point.clone()),
    bloc: bloc.map(m => ({ m, depart: m.userData.deplacementManuel?.clone() || new THREE.Vector3() })) };
}
function deplacerPieceGlissee(glissement, x, y) {
  rayon.setFromCamera(ndc(x, y), camera);
  const point = rayon.ray.intersectPlane(glissement.plan, new THREE.Vector3()); if (!point) return;
  const parent = glissement.mesh.parent; parent.updateWorldMatrix(true, false);
  const delta = parent.worldToLocal(point).sub(glissement.pointDepart);
  const ecart = objet.userData.eclate * (S.mode === "atelier" ? 0.75 : 1);
  for (const { m, depart } of glissement.bloc) {
    (m.userData.deplacementManuel ||= new THREE.Vector3()).copy(depart).add(delta);
    positionnerPieceEclatee(m, ecart);
  }
}
function surObjet(x, y) { if (!objet) return false; rayon.setFromCamera(ndc(x, y), camera); return rayon.intersectObject(objet, true).length > 0; }
function restaurerPieces() {
  if (!objet) { $("#piece-focus").hidden = true; return; }
  for (const m of objet.userData.piecesEclatees || []) { m.visible = !m.userData.cacheeManuel; delete m.userData.visibleAvantIsolation; }
  objet.userData.piecesMasquees?.clear();
  objet.userData.pieceIso = objet.userData.pieceMasquee = null; objet.userData.zoneOuverte = null; $("#piece-focus").hidden = true; majNotes(); majArmureMk();
}
function afficherPieceFocus(m, retiree = false) {
  $("#piece-focus-etat").textContent = retiree ? "PIÈCE RETIRÉE" : "PIÈCE ISOLÉE";
  $("#piece-focus-nom").textContent = m.userData.nomPiece || m.userData.nom || m.name || "Pièce de l’armure";
  $("#piece-focus-role").textContent = m.userData.role || ""; $("#piece-focus-renommer").hidden = !objet?.userData.decoupe; $("#piece-focus-detailler").hidden = !objet?.userData.decoupe || m.userData.mere != null; $("#piece-focus-saisie").hidden = true; $("#piece-focus-nom").hidden = false;
  if (!MERE) regler("3d_vue", { i: (objet?.userData.piecesEclatees || []).indexOf(m) });
  $("#piece-focus-ouvrir").hidden = !!MERE || retiree;
  $("#piece-focus-retirer").textContent = retiree ? "RÉINSÉRER CETTE PIÈCE" : "RETIRER CETTE PIÈCE";
  $("#piece-focus").hidden = false;
}
function retirerPieceIso() {
  if (!objet?.userData.pieceIso) return;
  const m = objet.userData.pieceIso, masquees = objet.userData.piecesMasquees ||= new Set(); masquees.add(m);
  for (const x of objet.userData.piecesEclatees || []) {
    x.visible = x === m ? false : x.userData.visibleAvantIsolation !== false && !masquees.has(x);
    delete x.userData.visibleAvantIsolation;
  }
  objet.userData.pieceIso = null; objet.userData.pieceMasquee = m;
  afficherPieceFocus(m, true); majNotes(); majArmureMk();
}
function remettrePieceMasquee() {
  const m = objet?.userData.pieceMasquee; if (!m) return;
  objet.userData.piecesMasquees?.delete(m); m.visible = !m.userData.cacheeManuel; objet.userData.pieceMasquee = null;
  $("#piece-focus").hidden = true; majNotes(); majArmureMk();
}
function isolerPiece(m) {
  if (!objet || !m || !objet.userData.eclatable) return false;
  if (objet.userData.pieceIso === m) {
    const masquees = objet.userData.piecesMasquees || new Set();
    for (const x of objet.userData.piecesEclatees || []) { x.visible = x.userData.visibleAvantIsolation !== false && !masquees.has(x); delete x.userData.visibleAvantIsolation; }
    objet.userData.pieceIso = null; $("#piece-focus").hidden = true; majNotes(); majArmureMk(); return true;
  }
  for (const x of objet.userData.piecesEclatees || []) { x.userData.visibleAvantIsolation = x.visible; x.visible = x === m; }
  objet.userData.pieceMasquee = null; objet.userData.pieceIso = m;
  afficherPieceFocus(m); majNotes(); majArmureMk(); return true;
}
function isolerPieceAt(x, y) {
  if (!objet || S.mode !== "atelier") return false;
  rayon.setFromCamera(ndc(x, y), camera);
  const hit = rayon.intersectObject(objet, true).find(h => h.object.isMesh && h.object.visible && !h.object.userData.sansHabillage);
  return hit ? isolerPiece(hit.object) : false;
}
const ZONES_MK = [
  ["casque", "Casque", ["casque", "masque", "optiques"]],
  ["torse", "Torse", ["reacteur", "propulseurs", "plastron", "abdomen", "bassin"]],
  ["bras", "Bras", ["epaules", "bras", "coudes", "avantBras", "gantelets"]],
  ["jambes", "Jambes", ["cuisses", "genoux", "jambieres", "bottes"]]
];
const MK_FAVORIS = (() => { try { const x = JSON.parse(localStorage.getItem("happy_mk_favoris_v1") || "{}"); return x && typeof x === "object" && !Array.isArray(x) ? x : {}; } catch { return {}; } })();
const MK_VUES = (() => { try { const x = JSON.parse(localStorage.getItem("happy_mk_vues_v1") || "{}"); return x && typeof x === "object" && !Array.isArray(x) ? x : {}; } catch { return {}; } })();
function clePieceMk(m) { return String(m.name || m.uuid); }
function favorisModeleMk() { const k = clefModele(); if (!Array.isArray(MK_FAVORIS[k])) MK_FAVORIS[k] = []; return MK_FAVORIS[k]; }
function majFavorisMk() { try { localStorage.setItem("happy_mk_favoris_v1", JSON.stringify(MK_FAVORIS)); } catch {} }
function zoneMkDe(m) { return ZONES_MK.find(([, , zones]) => zones.includes(m.userData.zoneArmure))?.[0] || "torse"; }
function enregistrerVueMk() {
  if (!objet?.userData.piecesEclatees) return;
  MK_VUES[clefModele()] = { rotation: objet.rotation.toArray(), echelle: objet.scale.x, eclate: objet.userData.eclate || 0,
    morceaux: Object.fromEntries(objet.userData.piecesEclatees.map(m => [clePieceMk(m), { visible: m.visible, deplacement: m.userData.deplacementManuel?.toArray() || [0, 0, 0] }])) };
  try { localStorage.setItem("happy_mk_vues_v1", JSON.stringify(MK_VUES)); etat("Vue de l’armure enregistrée sur ce PC."); }
  catch { etat("Impossible d’enregistrer la vue dans le navigateur."); }
  majArmureMk();
}
function chargerVueMk() {
  const vue = MK_VUES[clefModele()];
  if (!vue || !objet?.userData.piecesEclatees) { etat("Aucune vue enregistrée pour cette armure."); return; }
  if (Array.isArray(vue.rotation)) objet.rotation.fromArray(vue.rotation);
  objet.userData.echelle = vue.echelle || 1; objet.scale.setScalar(objet.userData.echelle);
  objet.userData.zoneOuverte = null; objet.userData.pieceIso = objet.userData.pieceMasquee = null;
  objet.userData.assemblageInitial = false; objet.userData.cinemaAssemblage = false;
  objet.userData.eclate = objet.userData.cible = Math.max(0, Math.min(1, vue.eclate || 0));
  for (const m of objet.userData.piecesEclatees) {
    const ep = vue.morceaux?.[clePieceMk(m)];
    m.userData.cacheeManuel = ep ? !ep.visible : false; m.visible = ep ? !!ep.visible : true;
    const v = ep?.deplacement || [0, 0, 0]; m.userData.deplacementManuel = new THREE.Vector3(v[0], v[1], v[2]);
    positionnerPieceEclatee(m, objet.userData.eclate * (S.mode === "atelier" ? 0.75 : 1));
  }
  $("#piece-focus").hidden = true; majNotes(); majArmureMk(); etat("Vue enregistrée restaurée.");
}
function majArmureMk() {
  const panneau = $("#armure-mk"), liste = $("#armure-liste"), zones = $("#armure-zones"), actions = $("#armure-actions");
  const morceaux = demontable() ? objet.userData.piecesEclatees : [];
  panneau.hidden = morceaux.length === 0 || !!MERE;                    // une pièce ouverte se suffit : son titre et ses étiquettes
  if (!morceaux.length) { liste.textContent = ""; zones.textContent = ""; actions.textContent = ""; return; }
  zones.textContent = ""; actions.textContent = ""; liste.textContent = ""; $("#armure-titre").textContent = objet.userData.decoupe ? "MODÈLE · PIÈCES" : "ARMURE · PIÈCES";
  for (const [cle, lib] of zonesPieces()) {
    const b = document.createElement("button"); b.textContent = lib; b.classList.toggle("on", objet.userData.zoneOuverte === cle); b.onclick = () => ouvrirZoneMk(cle); zones.appendChild(b);
  }
  const action = (lib, fn, special = false) => { const b = document.createElement("button"); b.textContent = lib; if (special) b.className = "on"; b.onclick = fn; actions.appendChild(b); };
  action("Remettre en place", remettrePieceSelectionnee);
  action("Tout rétablir", restaurerPieces);
  action(S.favorisSeulement ? "★ Favoris" : "☆ Favoris", () => { S.favorisSeulement = !S.favorisSeulement; majArmureMk(); }, S.favorisSeulement);
  action("Enregistrer la vue", enregistrerVueMk);
  action("Charger la vue", chargerVueMk, !!MK_VUES[clefModele()]);
  const d = objet.userData.decoupe;
  if (d && !d.happy) for (const [lib, n] of [["Pièces plus fines", 1], ["Moins de pièces", -1]]) if (d.niveau + n >= -1 && d.niveau + n <= 2) action(lib, () => regler("3d_niveau", { nom: d.cle, niveau: d.niveau + n }).then(() => montrerObjet(d.cle)));
  const favoris = new Set(favorisModeleMk());
  for (const [cle, lib, zonesFamille] of zonesPieces()) {
    const items = morceaux.map((m, i) => ({ m, i })).filter(({ m }) => zonesFamille.includes(m.userData.zoneArmure) && (!S.favorisSeulement || favoris.has(clePieceMk(m)))).sort((a, b) => (a.m.userData.rang || 0) - (b.m.userData.rang || 0));
    if (!items.length) continue;
    const titre = document.createElement("div"); titre.className = "titre-zone"; titre.textContent = `${lib.toUpperCase()} · ${items.length}`; liste.appendChild(titre);
    for (const { m, i } of items) {
      const ligne = document.createElement("div"); ligne.className = "piece-ligne";
      const choisir = document.createElement("button"); choisir.className = "piece-choisir"; choisir.textContent = m.userData.nomPiece || m.name || `Pièce ${i + 1}`; choisir.title = choisir.textContent + (m.userData.role ? "\n" + m.userData.role : "");
      choisir.classList.toggle("on", objet.userData.pieceIso === m); choisir.onclick = () => { objet.userData.zoneOuverte = null; isolerPiece(m); majArmureMk(); };
      const clePiece = clePieceMk(m), favori = document.createElement("button"); favori.className = "piece-mini"; favori.textContent = favoris.has(clePiece) ? "★" : "☆"; favori.title = favoris.has(clePiece) ? "Retirer des favoris" : "Ajouter aux favoris";
      favori.onclick = () => { const l = favorisModeleMk(), idx = l.indexOf(clePiece); if (idx >= 0) l.splice(idx, 1); else l.push(clePiece); majFavorisMk(); majArmureMk(); };
      const visible = document.createElement("button"); visible.className = "piece-mini"; visible.textContent = m.userData.cacheeManuel ? "◌" : "◉"; visible.title = m.userData.cacheeManuel ? "Afficher cette pièce" : "Masquer cette pièce";
      visible.onclick = () => { m.userData.cacheeManuel = !m.userData.cacheeManuel; m.visible = !m.userData.cacheeManuel; if (objet.userData.pieceIso === m || objet.userData.pieceMasquee === m) restaurerPieces(); else majArmureMk(); };
      ligne.append(choisir, favori, visible); ligne.dataset.pieceIndex = String(i); liste.appendChild(ligne);
    }
  }
  if (S.favorisSeulement && !liste.children.length) { const vide = document.createElement("div"); vide.className = "titre-zone"; vide.textContent = "Aucune pièce favorite"; liste.appendChild(vide); }
}
function ouvrirZoneMk(cle) {
  if (!objet?.userData.piecesEclatees) return;
  const prochaine = objet.userData.zoneOuverte === cle ? null : cle;
  restaurerPieces();
  objet.userData.zoneOuverte = prochaine;
  if (prochaine) {
    const zones = zonesPieces().find(x => x[0] === prochaine)[2];
    for (const m of objet.userData.piecesEclatees) m.visible = !m.userData.cacheeManuel && zones.includes(m.userData.zoneArmure);
  }
  majArmureMk(); majNotes();
}
function remettrePieceSelectionnee() {
  const m = objet?.userData.pieceIso || objet?.userData.pieceMasquee;
  if (!m) { etat("Sélectionne une pièce de l’armure pour la remettre en place."); return; }
  if (objet.userData.pieceMasquee === m) { objet.userData.piecesMasquees?.delete(m); m.visible = !m.userData.cacheeManuel; objet.userData.pieceMasquee = null; }
  m.userData.deplacementManuel?.set(0, 0, 0); m.userData.forceBase = true;
  if (objet.userData.pieceIso === m) { objet.userData.pieceIso = null; for (const x of objet.userData.piecesEclatees) x.visible = !x.userData.cacheeManuel; }
  if (!objet.userData.zoneOuverte) $("#piece-focus").hidden = true;
  etat("Pièce remise en place."); majArmureMk(); majNotes();
}
function assemblerMkCinema() {
  if (!objet?.userData.piecesEclatees?.length) return;
  restaurerPieces(); objet.userData.zoneOuverte = null;
  const ordre = { bottes: 0.05, jambieres: 0.18, genoux: 0.31, cuisses: 0.44, bassin: 0.57, abdomen: 0.7, plastron: 0.83,
    bras: 0.98, epaules: 1.12, coudes: 1.27, avantBras: 1.42, gantelets: 1.57, reacteur: 1.72, propulseurs: 1.84, casque: 2.08, optiques: 2.28, masque: 2.48 };
  const rangs = new Map([...objet.userData.piecesEclatees].sort((a, b) => a.userData.eclatement.base.y - b.userData.eclatement.base.y).map((m, i, l) => [m, i / l.length]));      // un modèle quelconque se monte de bas en haut
  for (const [i, m] of objet.userData.piecesEclatees.entries()) {
    m.visible = true; m.userData.deplacementManuel?.set(0, 0, 0); m.userData.forceBase = false;
    m.userData.assemblageDelai = (objet.userData.decoupe ? 0.05 + 2.4 * rangs.get(m) : ordre[m.userData.zoneArmure] ?? 0.85) + (i % 3) * 0.018;
    const p = m.userData.eclatement; m.position.copy(p.base).addScaledVector(p.ecart, S.mode === "atelier" ? 0.75 : 1);
  }
  objet.userData.eclate = 1; objet.userData.cible = 0; objet.userData.assemblageInitial = true; objet.userData.assemblageTemps = 0; objet.userData.cinemaAssemblage = true;
  etat(objet.userData.decoupe ? "Assemblage, pièce par pièce." : "Séquence d’assemblage : bottes, jambes, torse, bras, casque… visière verrouillée en dernier.");
  majArmureMk();
}
$("#piece-focus-retirer").addEventListener("click", () => { if (objet?.userData.pieceMasquee) remettrePieceMasquee(); else retirerPieceIso(); });
$("#piece-focus-retablir").addEventListener("click", restaurerPieces);
$("#piece-focus-detailler").addEventListener("click", () => { const m = objet?.userData.pieceIso || objet?.userData.pieceMasquee; if (m) grosPlans([m], true); });
$("#piece-focus-renommer").addEventListener("click", () => {
  const z = $("#piece-focus-saisie"); z.value = $("#piece-focus-nom").textContent; z.hidden = false; $("#piece-focus-nom").hidden = true; z.focus(); z.select();
});
$("#piece-focus-saisie").addEventListener("keydown", async e => {
  e.stopPropagation(); if (e.key !== "Enter" && e.key !== "Escape") return;
  const m = objet?.userData.pieceIso || objet?.userData.pieceMasquee, d = objet?.userData.decoupe, nom = e.target.value.trim(); e.target.hidden = true; $("#piece-focus-nom").hidden = false;
  if (e.key === "Escape" || !m || !d || !nom) return;
  const r = await regler("3d_renommer_piece", { nom: d.cle, n: m.userData.numero, nouveau: nom, niveau: d.niveau, nombre: d.nombre }); if (!r?.ok) return;
  m.userData.nomPiece = m.userData.nom = m.userData.aToi = r.nom; $("#piece-focus-nom").textContent = r.nom; NOTES.obj = null; majArmureMk(); majNotes(); annoncerPieces();
});
function pointGlobe(x, y) {
  if (S.mode !== "terre") return null;                  // le globe est masqué : ne pas le « toucher » à travers l'atelier
  rayon.setFromCamera(ndc(x, y), camera); const i = rayon.intersectObject(sphere)[0]; if (!i) return null;
  const p = i.point.clone().normalize(); const lat = 90 - THREE.MathUtils.radToDeg(Math.acos(p.y));
  const lon = THREE.MathUtils.radToDeg(Math.atan2(p.z, -p.x)) - 180; return { lat, lon: ((lon + 540) % 360) - 180 };
}
// ---- manipulation du modèle : les gestes donnent une cible, chaque image s'en approche. La webcam ne donne que 15 à 30 positions
// par seconde : sans ce lissage, le modèle avançait par à-coups. Lâché en mouvement, il continue un peu sur sa lancée.
const MANIP = { resteX: 0, resteY: 0, vx: 0, vy: 0 };
const tenuObjet = () => !!((tir && tir.cible === "objet") || (saisieMain && saisieMain.cible === "objet") || deuxMains);
function echelleObjet(k) { if (!objet) return; const u = objet.userData; u.echelle = Math.max(0.2, Math.min(5, (u.echelle || 1) * k)); }
function tournerObjetManuellement(dx, dy, facteur = 0.01) {
  if (!objet) return;
  objet.userData.rotationManuelle = true; MANIP.resteY += dx * facteur; MANIP.resteX += dy * facteur;
}
function animerManipulation(dt) {
  if (!objet) return;
  const a = 1 - Math.exp(-dt * 16), x = MANIP.resteX * a, y = MANIP.resteY * a;
  MANIP.resteX -= x; MANIP.resteY -= y;
  if (!saisieMain || Math.abs(objet.rotation.x + x) < Math.max(1.3, Math.abs(objet.rotation.x))) objet.rotation.x += x;     // à la main, il se penche sans jamais se retourner
  objet.rotation.y += y;
  if (saisieMain || deuxMains) MANIP.vx = MANIP.vy = 0;                        // à la main, il s'arrête où on le lâche ; à la souris, il garde son élan
  else if (tenuObjet()) { const k = Math.min(1, dt * 12); MANIP.vx += (x / dt - MANIP.vx) * k; MANIP.vy += (y / dt - MANIP.vy) * k; }
  else {
    const f = Math.exp(-dt * 2.6); MANIP.vx *= f; MANIP.vy *= f;
    if (Math.abs(MANIP.vx) + Math.abs(MANIP.vy) < 0.02) MANIP.vx = MANIP.vy = 0;
    objet.rotation.x += MANIP.vx * dt; objet.rotation.y += MANIP.vy * dt;
  }
  const c = objet.userData.decaleCible; if (c) (objet.userData.decale ||= new THREE.Vector3()).lerp(c, 1 - Math.exp(-dt * 14));
  const e = objet.userData.echelle;
  if (e && Math.abs(objet.scale.x - e) > 1e-5) objet.scale.setScalar(objet.scale.x + (e - objet.scale.x) * (1 - Math.exp(-dt * 12)));
  if (saisieMain && saisieMain.piece) {                        // la pièce tenue suit la main, lissée elle aussi
    const s = saisieMain, q = 1 - Math.exp(-dt * 18); s.px += ((s.vx ?? s.px) - s.px) * q; s.py += ((s.vy ?? s.py) - s.py) * q;
    deplacerPieceGlissee(s.piece, s.px, s.py);
  }
}

// ============================================================ mains (reçues du PC ~20 fois par seconde)
const MAINS = { liste: [], t: 0 };
const SUIVI = new SuiviMains(), GESTE = new Geste();
function lireMains(mains) {
  const t = performance.now(), v = S.page ? S.page.video : null, aspect = v && v.videoWidth ? v.videoWidth / v.videoHeight : fondAR.naturalWidth ? fondAR.naturalWidth / fondAR.naturalHeight : 0;
  if (t - MAINS.t > (TABLETTE.ouverte ? 900 : 300)) { SUIVI.oublier(); lacherMains(false); }          // main retirée puis remise (la tablette, elle, reçoit aussi les images sans main : un trou n'y est qu'un PC qui rame) : on repart de zéro (pas de « glissade »)
  MAINS.liste = SUIVI.lire(mains.map(m => ({ ...m, aspect })), t, innerWidth, innerHeight, recaler);
  MAINS.t = t; GANT.voir(MAINS.liste, t);
  interpreter();
}
let deuxMains = null, saisieMain = null, gesteVu = "";
/** Le geste compris, écrit en bas de l'écran : on sait tout de suite ce que fait la main. */
function montrerGeste(nom, detail = "") {
  const cle = nom + "|" + detail; if (cle === gesteVu) return;
  gesteVu = cle; const z = $("#geste"); z.classList.toggle("la", !!nom);
  document.querySelectorAll("#gestes-aide [data-geste]").forEach(e => e.classList.toggle("on", e.dataset.geste === nom || (nom === "Pièce saisie" && e.dataset.geste === "Déplacer")));
  if (nom) { $("#geste-nom").textContent = nom; $("#geste-detail").textContent = detail; }
}
/** Met fin au geste en cours. `clic` : une pince brève et sans mouvement vaut un clic. */
function lacherMains(clic = true) {
  const s = saisieMain, a = s && s.main; saisieMain = deuxMains = null; lacherFenetre(); GESTE.annuler();
  if (!s) return;
  if (s.piece) etat("Pièce déplacée : " + (s.piece.mesh.userData.nomPiece || s.piece.mesh.name));
  if (!clic || s.engage || s.forme === "poing") return;
  S.dernierClic = { duree: performance.now() - a.debutPince, bouge: Math.hypot(a.x - s.x0, a.y - s.y0) };
  if (S.dernierClic.duree < 600 && S.dernierClic.bouge < 40) cliquer(s.x0, s.y0);
}
const NOMS_GESTES = { tourner: "Tourner", agrandir: "Agrandir", deplacer: "Déplacer", separer: "Séparer les pièces" };
const versDroite = new THREE.Vector3(), versHaut = new THREE.Vector3();
/** Décale le modèle de dx, dy pixels, dans le plan de l'écran : il reste sous la main. */
function decalerObjet(dx, dy) {
  const u = objet.userData, c = u.decaleCible ||= new THREE.Vector3(), k = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.distanceTo(objets.position) / innerHeight;
  versDroite.setFromMatrixColumn(camera.matrixWorld, 0); versHaut.setFromMatrixColumn(camera.matrixWorld, 1);
  c.addScaledVector(versDroite, dx * k).addScaledVector(versHaut, -dy * k); c.y = Math.max(-0.5, Math.min(0.75, c.y));
  if (Math.hypot(c.x, c.z) > 1.3) { const r = 1.3 / Math.hypot(c.x, c.z); c.x *= r; c.z *= r; }                      // jamais hors de l'écran
}
/** Les gestes sur le modèle, à l'atelier et en mode Réalité. */
function manipulerObjet() {
  const g = GESTE.lire(MAINS.liste, MAINS.t, innerWidth, innerHeight), u = objet.userData;
  if (!g) {
    if (saisieMain || deuxMains) { GESTE.g = null; const attendre = GESTE.attendre; lacherMains(!deuxMains); GESTE.attendre = attendre; }
    montrerGeste("");
    const libre = MAINS.liste.find(m => m.forme === "libre");                                // la pièce qu'un poing prendrait s'éclaire avant qu'on la prenne
    if (libre && peutEclater(objet) && u.eclate > 0.18) { SURVOL.x = libre.px; SURVOL.y = libre.py; SURVOL.aFaire = true; }
    return;
  }
  const m = g.mains[0];
  if (g.mains.length === 2) {
    if (saisieMain) {                                    // la première main avait commencé seule, un instant avant l'autre : ce début n'était pas voulu
      const s = saisieMain; saisieMain = null; lacherFenetre();
      if (s.engage && !s.piece && MAINS.t - s.g.debut < 900) { MANIP.resteX = MANIP.resteY = 0; objet.rotation.copy(s.rotation); if (s.decale) u.decaleCible.copy(s.decale); }
    }
    if (!deuxMains || deuxMains.g !== g) deuxMains = { g, echelle: u.echelle || 1, ecart: u.cible || 0 };
    const dit = g.nom === "agrandir" || !peutEclater(objet) ? "agrandir" : "separer";       // un modèle d'un seul bloc ne se sépare pas
    if (g.engage) {
      u.rotationManuelle = true;
      if (dit === "agrandir") u.echelle = Math.max(0.4, Math.min(3.2, deuxMains.echelle * g.ecart));
      else eclater(deuxMains.ecart + (g.ecart - 1) * g.d0 / (innerWidth * 0.32));
    }
    montrerGeste(NOMS_GESTES[dit], Math.round((dit === "agrandir" ? u.echelle || 1 : u.cible || 0) * 100) + " %");
    return;
  }
  deuxMains = null;
  if (!saisieMain || saisieMain.g !== g) {
    const f = g.forme === "pince" ? fenetreSous(m.x, m.y) : null;
    m.debutPince = saisieMain ? m.debutPince : performance.now();
    saisieMain = { main: m, g, forme: g.forme, engage: false, cible: f ? "fenetre" : "objet", x: m.px, y: m.py, x0: m.depart.x, y0: m.depart.y, px: m.px, py: m.py, piece: null,
      rotation: objet.rotation.clone(), decale: (u.decaleCible ||= new THREE.Vector3()).clone() };
    if (f) glisser(f, m.px, m.py);
    else if (g.forme === "poing" && !(S.ar && S.arMain)) saisieMain.piece = saisirPiece(m.px, m.py);
    MANIP.vx = MANIP.vy = 0;
  }
  const s = saisieMain; s.engage = g.engage; s.x = m.px; s.y = m.py;
  if (s.cible === "fenetre") { montrerGeste("Déplacer"); if (g.engage && m.sure) deplacerFenetre(m.px, m.py); return; }
  montrerGeste(s.piece ? "Pièce saisie" : NOMS_GESTES[g.nom], s.piece ? (s.piece.mesh.userData.nomPiece || "").split(" · ")[0] : "");
  if (!g.engage) return;
  u.rotationManuelle = true;
  if (s.piece) { if (m.sure) { s.vx = m.px; s.vy = m.py; } }                                // animerManipulation la déplace, à chaque image
  else if (g.nom === "deplacer") { if (!(S.ar && S.arMain)) decalerObjet(g.dx, g.dy); }
  else { const [dx, dy] = redresser(g.dx, g.dy); tournerObjetManuellement(dx, dy, 2.5 * Math.PI / innerWidth); }       // la largeur de l'écran = un tour et quart
}
/** La pièce visée par la pince : les doigts cachent ce qu'ils visent, on cherche donc aussi juste autour. */
function saisirPiece(x, y) {
  for (const [dx, dy] of [[0, 0], [0, -22], [22, 0], [-22, 0], [0, 22], [34, -34], [-34, -34]]) { const p = debuterGlisserPiece(x + dx, y + dy); if (p) return p; }
  return null;
}
function interpreter() {
  if (MAINS.liste.length) S.dernierGeste = performance.now();
  if (PRESENTOIR.ouvert) { if (saisieMain || deuxMains) lacherMains(false); montrerGeste(PRESENTOIR.mains(MAINS.liste)); return; }
  if (TABLETTE.ouverte) { if (saisieMain || deuxMains) lacherMains(false); if (!VOLS.objet || !MAINS.liste.some(m => m.poing)) montrerGeste("");
    const prises = VOLS.mains(MAINS.liste, MAINS.t); const libres = MAINS.liste.filter(m => m.forme === "libre" && !prises.has(m.cle)); TABLETTE.mains(libres); for (const v of VOLS.liste) if (v.T && !v.fin) v.T.mains(libres);
    const quads = panneaux().map(p => dansQuad(p.coins)); MATIERE.doigts(libres.map(m => ({ cle: m.cle, x: (1 - m.p[8][0]) * innerWidth, y: m.p[8][1] * innerHeight })).filter(d => quads.some(f => f(d.x, d.y) > 0))); return; }
  if (S.mode === "atelier" && objet) { manipulerObjet(); if (!saisieMain && !deuxMains) balayerFenetres(); return; }
  const pincees = MAINS.liste.filter(m => m.pince);
  // sur la Terre : une pince la fait tourner, deux pinces zooment
  if (pincees.length === 2) {
    const [a, b] = pincees, d = Math.hypot(a.x - b.x, a.y - b.y);
    if (!deuxMains) deuxMains = { d, sur: objet && (S.mode === "atelier" || surObjet((a.x + b.x) / 2, (a.y + b.y) / 2)) };
    const k = d / Math.max(deuxMains.d, 1);
    if (deuxMains.sur) { objet.userData.rotationManuelle = true; echelleObjet(k); montrerGeste("Agrandir"); } else zoomer(Math.pow(k, 1.6), true);
    deuxMains.d = d; saisieMain = null; lacherFenetre(); return;
  }
  deuxMains = null;
  const m = pincees[0];
  if (!m) {
    montrerGeste(""); lacherMains(); balayerFenetres();
    return;
  }
  if (!saisieMain) {
    const f = fenetreSous(m.x, m.y); m.debutPince = performance.now();
    saisieMain = { main: m, forme: "pince", engage: false, cible: f ? "fenetre" : cibleDe(m.x, m.y), x: m.px, y: m.py, x0: m.depart.x, y0: m.depart.y, piece: null };
    montrerGeste(f ? "Déplacer" : saisieMain.cible === "objet" ? "Tourner" : "");
    if (saisieMain.cible === "objet" && objet) objet.userData.rotationManuelle = true;
    if (f) glisser(f, m.px, m.py);
    return;
  }
  if (!m.sure || m.saut) { saisieMain.x = m.px; saisieMain.y = m.py; return; }                     // les doigts s'ouvrent : on ne bouge plus
  const dx = m.px - saisieMain.x, dy = m.py - saisieMain.y; saisieMain.x = m.px; saisieMain.y = m.py;
  if (saisieMain.cible === "fenetre") deplacerFenetre(m.px, m.py);
  else if (saisieMain.cible === "objet" && objet) tournerObjetManuellement(dx, dy, 2.5 * Math.PI / innerWidth);
  else tourner(dx, dy);
}
/** Balayer une fenêtre, main ouverte, la ferme. */
function balayerFenetres() {
  for (const o of MAINS.liste) if (o.ouverte && o.trace.length >= 3) {
    const t0 = o.trace[0], t1 = o.trace[o.trace.length - 1], v = (t1.x - t0.x) / Math.max(t1.t - t0.t, 1);
    if (Math.abs(v) > 0.8 && Math.abs(t1.x - t0.x) > 150) {      // la fenêtre balayée : sous n'importe quel point du geste (pas seulement son début)
      let f = null; for (const p of o.trace) if ((f = fenetreSous(p.x, p.y))) break;
      if (f) { fermerFenetre(f.dataset.nom, Math.sign(v)); o.trace = []; }
    }
  }
}
function fenetreSous(x, y) { for (const el of document.elementsFromPoint(x, y)) { const f = el.closest && el.closest(".fenetre"); if (f) return f; } return null; }
function cliquerBouton(x, y) { for (const el of document.elementsFromPoint(x, y)) if (el.tagName === "BUTTON") { el.click(); return true; } return false; }
function cliquer(x, y) { if (cliquerBouton(x, y)) return;
  if (S.mode === "atelier") { if (objet && objet.userData.eclate > 0.5) isolerPieceAt(x, y); return; }       // armure assemblée : une pince brève ne la démonte plus
  const p = pointGlobe(x, y); if (p) allerA(p.lat, p.lon, Math.max((vue.dist - 1) / 3, 0.0004)); }
const OS = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17]];
const VUS = {};                // mains telles qu'affichées : elles glissent vers la dernière position reçue (20/s) à chaque image
let aideVue = false;
function dessinerMains(dt) {
  const g = dessinMains.getContext("2d"), k = devicePixelRatio;
  const visibles = performance.now() - MAINS.t <= 600 && MAINS.liste.length;
  const aide = !!(visibles && S.mode === "atelier" && objet && !TABLETTE.ouverte); if (aide !== aideVue) { aideVue = aide; $("#gestes-aide").classList.toggle("la", aide); }
  if (!visibles) { if (S.mainsDessinees) { g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, dessinMains.width, dessinMains.height); S.mainsDessinees = false; } return; }
  g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, innerWidth, innerHeight); S.mainsDessinees = true;
  const a = 1 - Math.exp(-dt * 40);
  for (const cle of Object.keys(VUS)) if (!MAINS.liste.some(m => String(m.cle) === cle)) delete VUS[cle];
  for (const reelle of MAINS.liste) {
    let v = VUS[reelle.cle];
    if (!v) v = VUS[reelle.cle] = { p: reelle.p.map(q => [q[0], q[1]]), x: reelle.x, y: reelle.y };
    v.p.forEach((q, i) => { q[0] += (reelle.p[i][0] - q[0]) * a; q[1] += (reelle.p[i][1] - q[1]) * a; });
    v.x = reelle.x; v.y = reelle.y;                     // le curseur est déjà filtré (One Euro)
    const poing = reelle.poing, m = { p: v.p, x: poing ? reelle.px : v.x, y: poing ? reelle.py : v.y, pince: reelle.pince || poing }, rond = poing ? 24 : m.pince ? 9 : 16;
    const pt = i => [(1 - m.p[i][0]) * innerWidth, m.p[i][1] * innerHeight];
    if (S.ar) {                // en Réalité, on voit sa vraie main : seulement le curseur de pincement
      g.strokeStyle = m.pince ? "#ffc247" : "rgba(90,216,255,.7)"; g.lineWidth = 2; g.beginPath(); g.arc(m.x, m.y, Math.min(rond, poing ? 24 : 12), 0, 7); g.stroke();
      if (m.pince) { g.fillStyle = "rgba(255,194,71,.35)"; g.fill(); }
      continue;
    }
    g.strokeStyle = "rgba(90,216,255,.45)"; g.lineWidth = 1.5; g.beginPath();
    for (const [a, b] of OS) { const [x1, y1] = pt(a), [x2, y2] = pt(b); g.moveTo(x1, y1); g.lineTo(x2, y2); } g.stroke();
    g.fillStyle = "rgba(205,243,255,.8)"; for (let i = 0; i < 21; i++) { const [x, y] = pt(i); g.beginPath(); g.arc(x, y, 2.2, 0, 7); g.fill(); }
    g.strokeStyle = m.pince ? "#ffc247" : "#5ad8ff"; g.lineWidth = 2.5; g.beginPath(); g.arc(m.x, m.y, rond, 0, 7); g.stroke();
    if (m.pince) { g.fillStyle = "rgba(255,194,71,.35)"; g.fill(); }
  }
}

// ============================================================ commandes vocales (holo_cmd) et événements
// ============================================================ mode Réalité (webcam en fond, modèle sur la main)
const fondAR = $("#fond-ar");
// L'image est recadrée pour remplir l'écran (object-fit: cover) : les points de la main suivent le même recadrage.
function recaler(p) {
  const l = S.page ? S.page.video.videoWidth : fondAR.naturalWidth, h = S.page ? S.page.video.videoHeight : fondAR.naturalHeight;
  if (!S.ar || !l || !h) return p;
  const k = Math.max(innerWidth / l, innerHeight / h);
  const dx = (l * k - innerWidth) / 2, dy = (h * k - innerHeight) / 2;
  return p.map(([x, y, z]) => [(x * l * k - dx) / innerWidth, (y * h * k - dy) / innerHeight, z]);
}
function basculerAR(oui) {
  const actif = oui == null ? !S.ar : !!oui;
  if (actif === !!S.ar) return;
  S.ar = actif; posAR.pose = false; posAR.echelle = 0; posAR.vis = 0; posAR.vu = 0; quatMain.identity();
  $("#b-ar").classList.toggle("on", actif); document.body.classList.toggle("ar", actif); $("#b-ar-main").hidden = !actif;
  $("#b-ar-tab").hidden = $("#b-ar-gant").hidden = $("#b-ar-casque").hidden = $("#b-ar-analyse").hidden = !actif; if (!actif) { if (ANALYSE.phase) ANALYSE.fermer(); seul(false); basculerCasque(false); basculerTablette(false); if (GANT.actif) basculerGant(false); }
  majFondAR();
  if (actif) mode("atelier");
  poserAR(S.arMain);
  if (actif) { if (!S.mains) basculerMains(true); setTimeout(() => { if (S.ar && S.arMain && !posAR.pose) etat("Réalité : montre ta main ouverte à la caméra, le modèle se pose dessus."); }, 2500); }
  else { socleAR.visible = false; atelier.visible = S.mode === "atelier"; objets.visible = true; objets.quaternion.identity(); objets.scale.setScalar(S.mode === "atelier" ? 1.35 : 1); vivant(); }
}
/** Où est le modèle en Réalité : posé devant toi sur son socle, en bleu, ou au-dessus de ta main ouverte, en doré. */
function poserAR(main) {
  basculerTablette(false); S.arMain = !!main; try { localStorage.setItem("holo_ar_main", main ? "1" : ""); } catch (e) { }
  const surMain = S.ar && S.arMain; document.body.classList.toggle("ar-main", surMain); $("#b-ar-main").classList.toggle("on", S.arMain);
  rendu.setClearColor(0x000000, surMain ? 1 : 0);        // sur la main : fond noir, effacé et doré par le filtre de la page ; sur le socle : fond transparent
  HOLO.voile.value = S.ar && !S.arMain ? 0.62 : 1; posAR.pose = false; posAR.vis = 0; posAR.echelle = 0; socleAR.visible = S.ar && !S.arMain;
  if (S.ar && !S.arMain) { objets.visible = true; objets.quaternion.identity(); objets.scale.setScalar(1.35); Object.assign(ATC, { d: 2.75, el: 0.16, az: 0 }); etat("Le modèle est devant toi : pince pour le tourner, deux pinces pour l'agrandir, ou dis le nom d'une pièce."); }
}
const socleAR = new THREE.Mesh(new THREE.PlaneGeometry(1.75, 1.75).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: imageDuSocle(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })); socleAR.visible = false; scene.add(socleAR);
$("#b-ar-main").onclick = () => poserAR(!S.arMain);
// ------------------------------------------------------------ la tablette : l'écran de HAPPY posé sur une feuille tenue devant la webcam
const MATIERE = creerMatiere($("#matiere"));
const GANT = creerGant({ toile: $("#gant"), poser: (x, y) => MATIERE.etinceler(x, y, 5, 170, true), tirer: (x, y) => { MATIERE.presser(x, y); MATIERE.etinceler(x, y, 60, 900); VOLS.souffler(x, y); } });
/** L'image de la webcam seule avec ses trucages, sans le modèle posé devant toi ; il revient dès que tu en demandes un. */
const seul = oui => document.body.classList.toggle("ar-seul", oui);
/** Le gant d'armure, sur chaque main que la webcam voit. */
function basculerGant(oui) {
  const voulu = oui == null ? !GANT.actif : !!oui; if (voulu && !S.ar) basculerAR(true); if (voulu && !S.mains) basculerMains(true);
  if (!GANT.mettre(voulu)) etat("Le gant a besoin de la carte graphique, et elle ne répond pas."); else if (voulu) etat("Montre ta main à la webcam : le gant se pose dessus. Paume ouverte vers elle, il se charge ; pousse la main, il tire.");
  $("#b-ar-gant").classList.toggle("on", GANT.actif); seul(GANT.actif);
}
$("#b-ar-gant").onclick = () => basculerGant();
/** Le casque vu de l'intérieur : ton visage est cherché dans la page, à la place des mains. */
const CASQUE = creerCasque({ boite: $("#casque"), api, stats: () => S.stats, locale: () => HappyLangue.locale() });
const REGARD = creerRegard({ genre: "visage", modele: `/api/holo/modele_visage?t=${encodeURIComponent(JETON)}`, video: () => S.page?.video || null, surVue: r => CASQUE.visage(r.visage) });
async function basculerCasque(oui) {
  const voulu = oui == null ? !CASQUE.actif : !!oui; if (voulu === CASQUE.actif) return;
  if (voulu) { if (!S.ar) basculerAR(true); if (!S.mains) basculerMains(true); else if (!S.page && !S.pageEnCours) { S.pageRefus = null; suiviPage(); } }
  CASQUE.mettre(voulu); $("#b-ar-casque").classList.toggle("on", voulu); $("#casque-sortir").hidden = !voulu; vivant();
  if (!voulu) return REGARD.fermer(); const raison = await REGARD.ouvrir(); if (raison && CASQUE.actif) { const t = `Le casque ne trouve pas ton visage (${raison}).`; CASQUE.aider(t); etat(t, true); }
}
/** L'analyse d'un objet montré à la webcam. */
const ANALYSE = creerAnalyse({ boite: $("#analyse"), video: () => S.page?.video || null, mains: () => performance.now() - MAINS.t < 600 ? MAINS.points || [] : [], envoyer: url => regler("analyser", url), etat: t => etat(t, true), naitre: c => MATIERE.naitre(() => c, 150, .3),
  regard: creerRegard({ genre: "objets", modele: `/api/holo/modele_objets?t=${encodeURIComponent(JETON)}`, video: () => S.page?.video || null, repos: 90, surVue: r => ANALYSE.vue(r) }),
  versEcran: (x, y) => { const v = S.page?.video, l = v?.videoWidth || 16, h = v?.videoHeight || 9, k = Math.max(innerWidth / l, innerHeight / h); return [innerWidth / 2 - (x - .5) * l * k, innerHeight / 2 + (y - .5) * h * k]; } });
function analyser(oui = true) {
  if (!oui) return ANALYSE.fermer(); if (CASQUE.actif) basculerCasque(false); if (!S.ar) basculerAR(true); if (!S.mains) basculerMains(true); else if (!S.page && !S.pageEnCours) { S.pageRefus = null; suiviPage(); }
  if (!TABLETTE.ouverte) seul(true); ANALYSE.lancer();
}
$("#b-ar-analyse").onclick = () => analyser(!ANALYSE.phase);
$("#b-ar-casque").onclick = () => basculerCasque(); $("#casque-sortir").onclick = () => basculerCasque(false);
const FICHE_TAB = { api, presse: (x, y) => MATIERE.presser(x, y), agir: (quoi, valeur) => quoi === "parler" ? api("ecouter", {}).then(r => r && { ok: !!r.ok, message: r.ok ? "" : "Je n'ai pas pu ouvrir le micro." }) : regler("tablette_agir", { quoi, valeur }),
  image: async u => u + "?t=" + encodeURIComponent(JETON), stats: () => S.stats, etat: t => etat(t) };
const TABLETTE = creerTablette({ ...FICHE_TAB, seule: () => !VOLS.liste.length });
/** Où le modèle 3D est dessiné : le panneau qui porte la page « Modèle », en vol ou sur la feuille. */
const vitreModele = () => VOLS.porteur("modele") || (TABLETTE.coins && TABLETTE.page === "modele" ? TABLETTE : null);
function placeModele(T) {
  const c = T.coins, x = c.reduce((s, p) => s + p[0], 0) / 4, y = c.reduce((s, p) => s + p[1], 0) / 4, haut = Math.min(Math.hypot(c[3][0] - c[0][0], c[3][1] - c[0][1]), Math.hypot(c[2][0] - c[1][0], c[2][1] - c[1][1]));
  return { x, y: y - haut * 0.06, h: haut * 0.62 };
}
/** Les panneaux allumés : celui de la feuille, et ceux en vol. */
const panneaux = () => [...(TABLETTE.ouverte && TABLETTE.coins ? [{ cle: "mere", coins: TABLETTE.coins }] : []), ...VOLS.liste.filter(v => v.boite && !v.fin).map(v => ({ cle: v, coins: v.coins, discret: true }))];
/** La matière suit : un panneau jeté se désagrège dans son élan. */
function suivreMatiere(dt) {
  if (TABLETTE.ouverte) for (const v of VOLS.liste) if (v.fin && !v.parti) { v.parti = true; if (v.fin.vers || !v.boite) MATIERE.oublier(v); else MATIERE.lancer(v, v.coins, v.vx, v.vy); }
  MATIERE.suivre(panneaux()); GANT.animer(dt); MATIERE.animer(dt); CASQUE.animer(dt); ANALYSE.animer(dt);
}
let poingsVol = null;
const VOLS = creerVols({ mere: TABLETTE, creer: (boite, depart) => creerTablette({ ...FICHE_TAB, boite, depart }), etat: t => etat(t), objet: () => { const T = objet && vitreModele(); return T ? placeModele(T) : null; },
  mainOuverte: m => { const p = paumeAR(m.p, innerWidth, innerHeight), l = Math.max(innerHeight * .16, Math.min(innerHeight * .5, p.taille * 1.5)); return { x: p.bx + Math.sin(p.roulis) * l * .5, y: Math.max(l * .5, p.by - Math.cos(p.roulis) * l * .5), l }; },
  surObjet: mains => {                                     // un poing tourne le modèle sorti, deux poings l'éclatent
    if (!objet || !mains.length) { poingsVol = null; return; }
    const deux = mains.length > 1, [a, b] = mains, d = deux ? Math.hypot(a.px - b.px, a.py - b.py) : 0, cle = mains.map(m => m.cle).join(); if (!poingsVol || poingsVol.cle !== cle) poingsVol = { cle, d, ecart: objet.userData.cible || 0, x: a.px, y: a.py };
    if (mains.some(m => !m.sure || m.saut)) { poingsVol.x = a.px; poingsVol.y = a.py; return; }
    if (deux) { if (peutEclater(objet) && Math.abs(d - poingsVol.d) > innerWidth * .03) { eclater(poingsVol.ecart + (d - poingsVol.d) / (innerWidth * 0.32)); montrerGeste(NOMS_GESTES.separer, Math.round((objet.userData.cible || 0) * 100) + " %"); } return; }
    const [dx, dy] = redresser(a.px - poingsVol.x, a.py - poingsVol.y); poingsVol.x = a.px; poingsVol.y = a.py; tournerObjetManuellement(dx, dy, 2.5 * Math.PI / innerWidth); montrerGeste(NOMS_GESTES.tourner);
  } });
function basculerTablette(oui, page) {
  const voulu = oui == null ? !TABLETTE.ouverte : !!oui;
  if (voulu && !S.ar) basculerAR(true);
  if (voulu && S.arMain) { const garde = S.arMain; poserAR(false); try { localStorage.setItem("holo_ar_main", garde ? "1" : ""); } catch (e) { } }
  if (voulu) {
    TABLETTE.ouvrir(page); if (!S.page && !S.pageEnCours) { S.pageRefus = null; if (S.mains) suiviPage(); }        // le PC ne sait pas la suivre : la page réessaie toujours elle-même
    if (!S.mains) basculerMains(true); if (S.pageRefus) etat(`La tablette a besoin de la webcam dans cette page (${S.pageRefus}).`); }
  else if (TABLETTE.ouverte) { VOLS.vider(); TABLETTE.fermer(); if (S.page) S.page.debut = performance.now(); if (S.ar && !S.arMain) { objets.visible = true; objets.quaternion.identity(); objets.scale.setScalar(1.35); } }
  document.body.classList.toggle("ar-tablette", TABLETTE.ouverte); if (TABLETTE.ouverte) seul(false); else if (GANT.actif) seul(true); $("#b-ar-tab").classList.toggle("on", TABLETTE.ouverte); vivant();
}
$("#b-ar-tab").onclick = () => basculerTablette();
document.querySelectorAll("[data-feuille]").forEach(b => b.onclick = () => regler("feuille_tablette"));
const quatTab = new THREE.Quaternion(), axesTab = [0, 1, 2].map(() => new THREE.Vector3());
/** Page « Modèle » : l'hologramme sort de la vitre, incliné comme elle. Ailleurs, rien n'est dessiné en 3D : tout le PC sert à la fluidité. */
function suivreTablette(dt) {
  VOLS.animer(dt); const libre = VOLS.objet, T = libre ? null : vitreModele(); socleAR.visible = false; objets.visible = !!(libre || T); if (!objets.visible) return;
  camera.updateMatrixWorld(); camera.getWorldDirection(planAR.normal); planAR.constant = -planAR.normal.dot(objets.position);
  const q = libre ? { x: libre.x, y: libre.y, h: libre.l * (libre.fin ? Math.max(.01, 1 - libre.fin.t / 330) : 1) } : placeModele(T);
  rayonAR.setFromCamera(ndc(q.x, q.y), camera); if (rayonAR.ray.intersectPlane(planAR, viseAR)) objets.position.copy(viseAR);
  objets.scale.setScalar(q.h * 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.distanceTo(objets.position) / innerHeight);
  const s = libre ? { x: [Math.cos(libre.ry), 0, -Math.sin(libre.ry)], y: [0, 1, 0], z: [Math.sin(libre.ry), 0, Math.cos(libre.ry)] } : T.sens?.(); if (s) quatTab.slerp(quatCible.setFromRotationMatrix(matAR.makeBasis(...[s.x, s.y, s.z].map((v, i) => axesTab[i].set(...v)))), Math.min(1, dt * 12));
  objets.quaternion.copy(camera.quaternion).multiply(quatTab);
}
const posAR = { p: new THREE.Vector3(), pose: false, echelle: 0, vis: 0, roulis: 0, lacet: 0, vu: 0 },
  rayonAR = new THREE.Raycaster(), planAR = new THREE.Plane(), viseAR = new THREE.Vector3(), quatAR = new THREE.Quaternion(), eulerAR = new THREE.Euler(),
  quatMain = new THREE.Quaternion(), quatCible = new THREE.Quaternion(), matAR = new THREE.Matrix4();
// Orientation réelle de la paume d'après les points 3D en mètres (MediaPipe « world landmarks ») : axe Y = vers les doigts,
// axe Z = normale de la paume (tournée vers la caméra). Repère de la caméra, image miroir (pur, testable).
// Renvoie null si la main est trop mal vue pour en tirer une orientation.
function orientationMonde(w) {
  if (!w || w.length < 18) return null;
  const v = i => new THREE.Vector3(-w[i][0], -w[i][1], -w[i][2]);   // miroir horizontal, y vers le haut, z vers la caméra
  const o = v(0), haut = v(9).sub(o), a = v(5).sub(o), b = v(17).sub(o);
  if (haut.lengthSq() < 1e-6) return null;
  haut.normalize();
  const n = new THREE.Vector3().crossVectors(a, b); if (n.lengthSq() < 1e-8) return null;
  n.sub(haut.clone().multiplyScalar(n.dot(haut))).normalize();
  if (n.z < 0) n.negate();                                          // paume ou dos de la main : le modèle reste face à la caméra
  const x = new THREE.Vector3().crossVectors(haut, n).normalize();
  return new THREE.Quaternion().setFromRotationMatrix(matAR.makeBasis(x, haut, n));
}
// La paume telle que la webcam la voit (pur, testable) : centre (pixels, image miroir), taille apparente, inclinaison
// (roulis, autour de l'axe de vue) et orientation gauche-droite (lacet, d'après la profondeur relative index / auriculaire).
function paumeAR(p, l, h) {
  const px = i => (1 - p[i][0]) * l, py = i => p[i][1] * h, idx = [0, 5, 9, 13, 17];
  const cx = idx.reduce((a, i) => a + px(i), 0) / 5, cy = idx.reduce((a, i) => a + py(i), 0) / 5;
  // taille : poignet -> base du majeur, et largeur index -> auriculaire (la plus grande des deux résiste mieux à la rotation)
  const taille = Math.max(Math.hypot(px(9) - px(0), py(9) - py(0)), 1.25 * Math.hypot(px(17) - px(5), py(17) - py(5)));
  const roulis = Math.atan2(px(9) - px(0), -(py(9) - py(0)));          // 0 = doigts vers le haut
  const largeur = Math.hypot(px(17) - px(5), py(17) - py(5)) || 1;
  const lacet = Math.max(-1.1, Math.min(1.1, Math.atan2((p[17][2] - p[5][2]) * l, largeur)));
  // bout des doigts : le plus haut des bouts de l'index, du majeur et de l'annulaire, dans l'axe de la main
  const dir = [Math.sin(roulis), -Math.cos(roulis)], bouts = [8, 12, 16].map(i => (px(i) - px(0)) * dir[0] + (py(i) - py(0)) * dir[1]);
  const portee = Math.max(...bouts, taille);
  return { cx, cy, taille, roulis, lacet, bx: px(0) + dir[0] * portee, by: py(0) + dir[1] * portee };
}
function suivreMainAR(dt) {                       // le modèle flotte au-dessus de la paume de la main ouverte
  // la main ouverte porte le modèle ; on garde la même tant qu'elle reste ouverte
  const recentes = performance.now() - MAINS.t <= 400;
  const ouvertes = recentes ? MAINS.liste.filter(x => x.ouverte) : [];
  const m = ouvertes.find(x => x.cle === posAR.cle) || ouvertes[0] || null;
  if (m) { posAR.cle = m.cle; posAR.vu = performance.now(); }
  const saisie = MAINS.liste.some(x => x.forme !== "libre") && recentes;              // pendant une saisie, il reste en place
  if (m && !saisie) {
    const pa = paumeAR(m.p, innerWidth, innerHeight);
    camera.updateMatrixWorld();
    camera.getWorldDirection(planAR.normal); planAR.constant = -planAR.normal.dot(objets.position);
    // l'échelle suit la taille apparente de la main : main proche de la caméra = modèle plus gros
    const cible = Math.max(0.3, Math.min(1.8, pa.taille / (innerHeight * 0.22))) * 0.75;
    posAR.echelle = posAR.echelle ? posAR.echelle + (cible - posAR.echelle) * Math.min(1, dt * 8) : cible;
    // flotte au-dessus du bout des doigts, à une distance proportionnelle à la taille de la main (et du modèle)
    const marge = pa.taille * 0.8;
    rayonAR.setFromCamera(ndc(pa.bx + Math.sin(pa.roulis) * marge, Math.max(innerHeight * 0.12, pa.by - Math.cos(pa.roulis) * marge)), camera);
    if (rayonAR.ray.intersectPlane(planAR, viseAR)) {
      if (posAR.pose) posAR.p.lerp(viseAR, Math.min(1, dt * 14)); else { posAR.p.copy(viseAR); posAR.pose = true; }
    }
    const k = Math.min(1, dt * 10);
    posAR.roulis += (pa.roulis - posAR.roulis) * k; posAR.lacet += (pa.lacet - posAR.lacet) * k;
    const q3 = orientationMonde(m.monde);
    if (q3) { quatCible.copy(q3); posAR.monde = true; }
    else { eulerAR.set(0, posAR.lacet, -posAR.roulis * 0.8, "YXZ"); quatCible.setFromEuler(eulerAR); posAR.monde = false; }
    quatMain.slerp(quatCible, k);
  }
  // apparaît quand une main ouverte est vue, s'efface en douceur 0,4 s après qu'elle a disparu
  const voulu = m || (saisie && posAR.pose) || performance.now() - posAR.vu < 400 ? 1 : 0;
  posAR.vis += (voulu - posAR.vis) * Math.min(1, dt * (voulu ? 6 : 4));
  if (!voulu && posAR.vis < 0.02) { posAR.vis = 0; posAR.pose = false; posAR.echelle = 0; }
  objets.visible = posAR.vis > 0.01;
  objets.scale.setScalar(Math.max(0.0001, (posAR.echelle || 0.75) * (0.6 + 0.4 * posAR.vis)));
  if (posAR.pose) objets.position.copy(posAR.p);
  // orientation de la main (repère de la caméra) -> repère de la scène
  objets.quaternion.copy(camera.quaternion).multiply(quatMain);
  S.arVisible = posAR.vis;
}

function commande(c) {
  if (c.cmd === "presentoir") return c.action === "montrer" ? premierEtat.then(() => ouvrirPresentoir(c.sujet, c.fichiers)) : PRESENTOIR.commande(c);
  if (["objet", "allumage", "projet", "presentation", "aller", "lieux", "ar", "tablette"].includes(c.cmd)) PRESENTOIR.fermer();
  if (c.cmd === "aller") return aller(c);
  if (c.cmd === "lieux") return afficherLieux(c);
  if (c.cmd === "effacer_lieux") return effacerLieux();
  if (c.cmd === "mode") return mode(c.mode);
  if (c.cmd === "zoomer") return S.mode === "atelier" ? echelleObjet(1.5) : zoomer(4);
  if (c.cmd === "recentrer") { objet?.userData.decaleCible?.set(0, 0, 0); return; }
  if (c.cmd === "dezoomer") { if (MERE) return refermerPiece(); if (S.mode === "atelier" && objet) { objet.userData.echelle = 1; objet.userData.decaleCible?.set(0, 0, 0); return; } vol = null; S.inclUser = 0; cible.dist = 3.1; ATC.d = 3.0; ATC.el = 0.3; return; }
  if (c.cmd === "tourner") { S.rotationAuto = true; S.dernierGeste = 0; return; }
  if (c.cmd === "fixer") { S.rotationAuto = false; return; }
  if (c.cmd === "rendu") return changerRendu(c.mode);
  if (c.cmd === "source") return changerSource(c.source);
  if (c.cmd === "tablette") return basculerTablette(c.actif !== false, c.page);
  if (c.cmd === "tablette_page") { if (TABLETTE.ouverte) { const T = !TABLETTE.coins && VOLS.actif?.T || TABLETTE; if (c.sens) T.suivante(c.sens); else T.montrer(c.page); } return; }
  if (c.cmd === "analyse") { if (c.resultat) ANALYSE.recevoir(c.resultat); else analyser(c.actif); return; }
  if (c.cmd === "casque") { basculerCasque(c.actif); return; }
  if (c.cmd === "gant") { if (c.acte === "tirer") GANT.tirer(); else basculerGant(c.actif); return; }
  if (c.cmd === "vols") { if (TABLETTE.ouverte) ({ ranger: VOLS.ranger, detacher: () => VOLS.decrocher(), agrandir: VOLS.agrandir, sortir: VOLS.sortir })[c.acte]?.(); return; }
  if (c.cmd === "fenetre") return TABLETTE.ouverte && TABLETTE.montrer({ meteo: "accueil", minuteurs: "minuteurs" }[c.nom] || c.nom) || fenetre(c.nom);
  if (c.cmd === "fermer_fenetres") { for (const n of [...fenetres.keys()]) fermerFenetre(n); return; }
  if (c.cmd === "objet") { seul(false); S.objetCentre = !!c.centre; if (S.mode !== "atelier" && !c.centre && INTEGRES[String(c.nom || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()]) mode("atelier"); if (TABLETTE.ouverte) TABLETTE.montrer("modele"); return montrerObjet(c.nom); }      // centre : démo vidéo (format vertical)
  if (c.cmd === "fermer_objet") return rangerObjet();
  if (c.cmd === "noms") return noms(c);
  if (c.cmd === "piece") return commandePiece(c);
  if (c.cmd === "eclater") return eclater(c.actif ? 1 : 0);
  if (c.cmd === "mains") { basculerMains(c.actif); regler("mains_voulues", S.mains); return; }
  if (c.cmd === "ar") { if (c.main != null) { if (!S.ar) { S.arMain = c.main; basculerAR(true); } else poserAR(c.main); return; } return basculerAR(c.actif); }
  if (c.cmd === "cinema") return cinema(c.actif);
  if (c.cmd === "allumage") return premierEtat.then(() => allumerAtelier(c));       // la page vient peut-être de s'ouvrir : son premier état d'abord
  if (c.cmd === "projet") return premierEtat.then(() => ouvrirProjet(c));
  if (c.cmd === "projet_acces") return SCENE.acces(c.secret);
  if (c.cmd === "photo") {                          // « regarde-moi » : la page tient la webcam, elle donne l'image qu'elle voit
    const v = S.page?.video; if (!v?.videoWidth) return regler("photo", "");
    const t = document.createElement("canvas"); t.width = v.videoWidth; t.height = v.videoHeight; t.getContext("2d").drawImage(v, 0, 0); return regler("photo", t.toDataURL("image/jpeg", 0.85));
  }
  if (c.cmd === "presentation") return premierEtat.then(() => presentation(c));
  if (c.cmd === "agrandir") { if (objet) { if (c.sens < 0) echelleObjet(0.7); else echelleObjet(1.4); } return; }
  if (c.cmd === "oublier_cible") {                  // la fiche et le repère du lieu précédent s'effacent
    S.verrou = null; clearInterval(S.frappe); $("#viseur").classList.remove("actif"); $("#viseur").style.display = "none";
    if (etiquette) etiquette.style.visibility = "hidden";
    if (marqueur) { globe.remove(marqueur); marqueur = null; }
    effacerLieux();
    return;
  }
}
// HAPPY présent dans l'hologramme : son état, le vrai niveau de la voix, le dernier échange et le geste tenu.
const ETATS_HAPPY = { ecoute: "Je t'écoute", reflechit: "Je réfléchis", traitement: "Je réfléchis", parle: "Je te réponds" };
let presenceFin = 0;
function presence(m) {
  const z = $("#presence"); if (CASQUE.actif) CASQUE.dire(m); if (TABLETTE.ouverte) { TABLETTE.dire(m); VOLS.dire(m); if (m.type === "niveau") S.voix = m.v; }
  if (m.type === "niveau") { PRESENTATION.niveau = Math.min(1, m.v || 0); z.style.setProperty("--n", Math.min(1, (m.v || 0) * 1.4)); return; }
  if (m.type === "etat") {
    const e = m.traitement && m.etat === "veille" ? "reflechit" : m.etat;
    z.dataset.etat = ETATS_HAPPY[e] ? e : "";
    if (ETATS_HAPPY[e]) $("#pr-etat").textContent = ETATS_HAPPY[e]; else z.style.setProperty("--n", 0);
  } else if (m.type === "message" && (m.role === "toi" || m.role === "jarvis")) $("#pr-texte").textContent = (m.role === "toi" ? "› " : "") + m.texte;
  else if (m.type === "geste_fait") { $("#pr-etat").textContent = m.libelle; $("#pr-texte").textContent = ""; }
  else return;
  z.classList.add("la"); derniereActivite = performance.now(); clearTimeout(presenceFin);
  if (!z.dataset.etat) presenceFin = setTimeout(() => z.classList.remove("la"), 7000);
}
function ecouter() {
  const es = new EventSource("/events?t=" + encodeURIComponent(JETON));
  es.onopen = () => regler("pret");                    // à partir d'ici, HAPPY peut lancer une scène : la page l'entendra
  es.onmessage = ev => {
    let m; try { m = JSON.parse(ev.data); } catch { return; }
    if (m.type === "holo_mains") lireMains(m.mains || []);
    else if (m.type === "holo_cmd") commande(m);
    else if (m.type === "filme") recevoirFilme(m, () => regler("filmer_stop").then(r => { if (r?.message) etat(r.message); }));
    else if (m.type === "stats") { S.stats = m; majSysteme(); }
    else if (m.type === "economie") reglerEconomie(m.actif);
    else if (m.type === "camera_acces") {
      recevoirCamera(m, api);
      if (m.accorde && S.pageRefus) { S.pageRefus = ""; if (S.mains || S.ar || fenetres.has("camera")) suiviPage(); }      // la page reprend la webcam elle-même
    }
    else presence(m);
  };
}

// ============================================================ boutons, rendu, battement de cœur
/** La ligne du bas. Un message `important` y reste six secondes : les mesures, écrites chaque seconde, attendent. */
function etat(t, important = false) { $("#etat").textContent = t; if (important) S.etatTenu = performance.now() + 6000; }
function mesure(t) { if (!(performance.now() < S.etatTenu)) etat(t); }
function changerRendu(mode) {
  S.rendu = mode === "realiste" ? "realiste" : "holo";
  $("#b-rendu").textContent = "Rendu : " + (S.rendu === "holo" ? "holo" : "réaliste");
  appliquerRendu();
  if (objet && !objet.userData.systeme && !objet.userData.integre) {
    if (S.rendu === "holo") holographier(objet);
  }
}
function basculerMains(oui) {
  S.mains = oui == null ? !S.mains : !!oui; $("#b-mains").classList.toggle("on", S.mains);
  etat(S.mains ? "Suivi des mains : démarrage de la webcam…" : "Suivi des mains coupé.");
  if (S.mains) suiviPage(); else if (!S.ar && !fenetres.has("camera")) arreterSuiviPage();
  vivant();
}
// ------------------------------------------------------------ suivi des mains dans la page (sinon : par le PC)
// La page lit la webcam et cherche les mains sur la carte graphique : l'image et les mains viennent de la même image vidéo.
// Le PC libère d'abord la webcam (une webcam ne sert qu'à un programme à la fois sous Windows).
async function suiviPage() {
  if (S.page || S.pageEnCours || S.pageRefus) return;
  let force = ""; try { force = localStorage.getItem("holo_suivi") || ""; } catch (e) { }
  if (force === "pc") { S.pageRefus = "suivi par le PC choisi"; return; }
  S.pageEnCours = true;
  await regler("vivant", { mains: false, camera: false, webcam_page: true });
  await new Promise(r => setTimeout(r, 700));
  const r = await demarrerSuivi({ modele: `/api/holo/modele_mains?t=${encodeURIComponent(JETON)}`,
    pleine: () => S.ar, surFlux: () => { if (S.page) { majFondAR(); remplacerFluxCamera(); } }, surMains: (mains, info) => { if (info.image) dessinerFondPage(info.image); MAINS.points = mains.map(m => m.points); lireMains(mains); },
    marques: () => S.ar && (TABLETTE.ouverte || CASQUE.actif), mainsUtiles: () => !CASQUE.actif && (GANT.actif || !!TABLETTE.coins || VOLS.liste.length > 0), surImage: (image, marques, t) => { TABLETTE.image(marques, t, image.width, image.height); dessinerFondPage(image); } });
  S.pageEnCours = false;
  if (!r.ok) { S.pageRefus = r.raison; etat(TABLETTE.ouverte ? `La tablette a besoin de la webcam dans cette page (${r.raison}).` : `Suivi des mains par le PC (${r.raison}).`); vivant(); return; }
  if (!S.mains && !S.ar && !fenetres.has("camera")) { r.arreter(); vivant(); return; }
  S.page = r; r.debut = performance.now();
  etat(`Suivi des mains dans la page${r.gpu ? " (carte graphique)" : ""} · webcam ${r.video.videoWidth}×${r.video.videoHeight}`);
  majFondAR(); remplacerFluxCamera(); vivant();
}
function arreterSuiviPage() {
  if (!S.page) return;
  S.page.arreter(); S.page = null; majFondAR(); vivant();
}
function remplacerFluxCamera() {          // la fenêtre « caméra » déjà ouverte passe sur l'image de la page
  const f = fenetres.get("camera"); if (!f || !S.page) return;
  const img = f.querySelector("img.flux"), vid = f.querySelector("video.flux"), sel = f.querySelector("select");
  if (!vid || (sel && sel.value !== "0")) return;
  vid.srcObject = S.page.flux; vid.hidden = false; if (img) { img.removeAttribute("src"); img.hidden = true; }
}
const fondPage = $("#fond-ar-page"), devant = $("#tablette-devant"), MONTAGE = creerMontage(), sansFeuille = document.createElement("canvas"); let relais = 0;
function majFondAR() {
  const page = !!(S.ar && S.page);
  // le PC reprend la webcam : il lui faut quelques secondes, la dernière image reste affichée au lieu d'un fond noir
  clearInterval(relais); const attend = S.ar && !page && !fondPage.hidden && fondPage.width > 0;
  fondPage.hidden = !page && !attend; fondAR.hidden = !S.ar || page;
  if (attend) relais = setInterval(() => { if (fondAR.naturalWidth || S.page) { clearInterval(relais); if (!S.page) fondPage.hidden = true; } }, 200);
  if (S.ar && !S.page && !S.pageEnCours) { if (!fondAR.getAttribute("src")) fondAR.src = srcCam(0); }
  else fondAR.removeAttribute("src");
}
function dessinerFondPage(image) {      // même image que celle où les mains ont été cherchées
  if (!S.ar || !S.page || fondPage.hidden) return;
  if (CASQUE.actif && !$("#casque").hidden) { CASQUE.image(image); return; }
  const l = image.videoWidth || image.width, h = image.videoHeight || image.height; if (!l || !h) return;
  const k = Math.min(devicePixelRatio || 1, 1.5), W = Math.round(innerWidth * k), H = Math.round(innerHeight * k);
  if (fondPage.width !== W || fondPage.height !== H) { fondPage.width = W; fondPage.height = H; }
  const e = Math.max(W / l, H / h), dw = l * e, dh = h * e, g = fondPage.getContext("2d");
  g.setTransform(-1, 0, 0, 1, W, 0);                                   // miroir
  g.drawImage(image, (W - dw) / 2, (H - dh) / 2, dw, dh);
  // la tablette : la feuille est effacée de l'image, et la main qui passe devant est redessinée par-dessus le panneau (un PC à la peine s'en passe)
  const vue = TABLETTE.ouverte && TABLETTE.support, peine = performance.now() < MONTAGE.repos;
  const pret = vue && MONTAGE.image(image, l, h, vue, peine ? null : performance.now() - MAINS.t < 600 ? MAINS.points || [] : []);
  if (TABLETTE.ouverte) TABLETTE.verre(!!pret);
  // la lumière : ce qui est près d'un panneau prend sa couleur. Tout est calculé en pixels d'écran, sur l'image de la webcam
  const allumes = panneaux(), enPixels = points => points.map(p => [W / 2 - (p[0] - .5) * dw, H / 2 + (p[1] - .5) * dh]), mainsVues = performance.now() - MAINS.t < 600 ? (MAINS.points || []).map(enPixels) : [];
  const lampe = (coins, force) => { const m = [0, 1].map(i => coins.reduce((s, p) => s + p[i], 0) / 4 * k); return { x: m[0], y: m[1], r: Math.hypot(coins[2][0] - coins[0][0], coins[2][1] - coins[0][1]) / 2 * k, force }; };
  const lampes = performance.now() < (MATIERE.nuit || 0) ? [] : [...allumes.map(p => lampe(p.coins, .8 + .2 * Math.min(1, S.voix || 0))), ...(VOLS.objet && !VOLS.objet.fin ? [lampe(VOLS.objet.coins, .7)] : []), ...[...GANT.lampes(), ...ANALYSE.lampes()].map(p => ({ ...p, x: p.x * k, y: p.y * k, r: p.r * k }))];
  g.setTransform(1, 0, 0, 1, 0, 0); eclairer(g, lampes, mainsVues, W, H);
  // les mains devant : au-dessus de la feuille, découpées sur le papier ; au-dessus d'un panneau en vol, découpées là où elles ont été vues
  const main = pret && MONTAGE.main, quads = peine ? [] : allumes.filter(p => p.cle !== "mere").map(p => p.coins.map(q => [q[0] * k, q[1] * k])), dessus = quads.length ? (MAINS.points || []).filter((_, i) => mainsVues[i] && quads.some(q => { const f = dansQuad(q); return mainsVues[i].some(p => f(p[0], p[1]) > 0); })) : [];
  const toutes = dessus.length ? MONTAGE.mains(image, l, h, dessus, !vue) : null; devant.hidden = !main && !toutes;
  if (main || toutes) {
    if (devant.width !== W || devant.height !== H) { devant.width = W; devant.height = H; }
    const c = devant.getContext("2d"); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, W, H);
    if (toutes) { c.save(); c.beginPath(); for (const q of quads) { q.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); } c.clip(); c.setTransform(-1, 0, 0, 1, W, 0); c.drawImage(toutes, (W - dw) / 2, (H - dh) / 2, dw, dh); c.restore(); }
    if (main) { c.setTransform(-1, 0, 0, 1, W, 0); c.drawImage(main, (W - dw) / 2, (H - dh) / 2, dw, dh); c.setTransform(1, 0, 0, 1, 0, 0); }
    c.globalCompositeOperation = "source-in"; c.drawImage(fondPage, 0, 0); c.globalCompositeOperation = "source-atop";
    // sur la peau qui passe devant, la lumière du panneau, éteinte avant ses bords : le poignet garde sa couleur, sans raccord
    for (const p of allumes) { const { x, y, r } = lampe(p.coins, 1), d = c.createRadialGradient(x, y, 0, x, y, r * .8); d.addColorStop(0, "rgba(70, 200, 255, .13)"); d.addColorStop(1, "rgba(70, 200, 255, 0)"); c.fillStyle = d; c.fillRect(0, 0, W, H); }
  }
  // l'image sans la feuille, éclairée pareil, par-dessus ses carrés
  if (pret) { const f = MONTAGE.fond, a = f.width, b = f.height; if (lampes.length) { if (sansFeuille.width !== a || sansFeuille.height !== b) { sansFeuille.width = a; sansFeuille.height = b; }
      const c = sansFeuille.getContext("2d"); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, a, b); c.drawImage(f, 0, 0); c.setTransform(-a / dw, 0, 0, b / dh, (W + dw) / 2 * a / dw, -(H - dh) / 2 * b / dh); eclairer(c, lampes, [], W, H); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "destination-in"; c.drawImage(f, 0, 0); }
    g.setTransform(-1, 0, 0, 1, W, 0); g.drawImage(lampes.length ? sansFeuille : f, (W - dw) / 2, (H - dh) / 2, dw, dh); }
}
function vivant() {
  const page = !!(S.page || S.pageEnCours);
  regler("vivant", { mains: S.mains && !page, camera: !page && (S.ar || fenetres.has("camera")), webcam_page: page, tablette: TABLETTE.ouverte, gant: GANT.actif, casque: CASQUE.actif }).then(r => {
    const i = $("#info-cam");
    if (S.page && S.page.stats.perdue) { arreterSuiviPage(); S.pageRefus = "webcam occupée ou absente"; etat(`Suivi des mains par le PC (${S.pageRefus}).`); return; }
    // une webcam lente le serait tout autant lue par le PC : on ne change que si c'est le calcul qui ne suit pas
    if (S.page && !TABLETTE.ouverte && !CASQUE.actif && S.page.stats.fps && S.page.stats.fps < 12 && S.page.stats.fps < S.page.stats.webcam * 0.7 && performance.now() - S.page.debut > 8000) {
      const lent = S.page.stats.fps; arreterSuiviPage(); S.pageRefus = `trop lent dans la page : ${lent} img/s`; etat(`Suivi des mains par le PC (${S.pageRefus}).`); return;
    }
    if (S.page) {
      const s = S.page.stats, txt = `${s.fps} IMG/S · ${Math.round(s.calcul_ms)} MS${S.page.gpu ? " · GPU" : ""}`;
      if (i) i.textContent = txt;
      if (TABLETTE.ouverte) {
        const peine = s.fps > 0 && s.fps < 15 && s.fps < s.webcam * 0.7; TABLETTE.calmer(peine); MATIERE.calme = peine; GANT.calmer(peine);
        // deux fois de suite à la peine : la lumière s'éteint une minute, puis deux, puis quatre, plutôt que de clignoter
        MATIERE.lent = peine && !S.qualiteFixe && performance.now() > (MATIERE.nuit || 0) ? (MATIERE.lent || 0) + 1 : 0; if (MATIERE.lent >= 2) { MATIERE.lent = 0; MATIERE.fois = Math.min(5, (MATIERE.fois || 0) + 1); MATIERE.nuit = performance.now() + 30000 * 2 ** MATIERE.fois; }
        // trop lent trois fois de suite avec la main découpée : elle est laissée de côté un moment, de plus en plus long, sinon elle clignoterait
        MONTAGE.lent = peine && MONTAGE.main ? (MONTAGE.lent || 0) + 1 : 0;
        if (MONTAGE.lent >= 3 && !S.qualiteFixe) { MONTAGE.lent = 0; MONTAGE.essais = Math.min(6, (MONTAGE.essais || 0) + 1); MONTAGE.repos = performance.now() + 15000 * 2 ** MONTAGE.essais; }
        if (TABLETTE.coins) mesure(`Tablette · ${s.fps} images/s · marqueurs trouvés en ${Math.round(s.marques_ms)} ms`); return; }
      if (S.mains) mesure(s.lumiere < 14 ? "Il fait trop sombre pour bien voir tes mains : allume une lampe devant toi."
        : s.gain >= 1.25 ? `Image éclaircie, suivi des mains dans la page · ${s.largeur}×${s.hauteur} · ${txt.toLowerCase()}`
        : `Suivi des mains dans la page · ${s.largeur}×${s.hauteur} · ${txt.toLowerCase()}`);
      return;
    }
    if (r && r.message && S.mains) etat(r.message + (r.fps ? ` · ${r.fps} img/s` : "") + (r.latence_ms != null ? ` · ${r.latence_ms} ms` : "") + (S.pageRefus ? ` · ${S.pageRefus}` : ""));
    if (i && r) i.textContent = r.fps ? `${Math.round(r.fps)} IMG/S${r.latence_ms != null ? " · " + r.latence_ms + " MS" : ""}` : "";
  });
}
setInterval(() => { vivant(); demanderNoms(); }, 3000);
$("#b-mains").onclick = () => { basculerMains(); regler("mains_voulues", S.mains); };
$("#b-ar").onclick = () => basculerAR();
$("#b-rendu").onclick = () => changerRendu(S.rendu === "holo" ? "realiste" : "holo");
$("#b-objets").onclick = menuObjets;
$("#b-presentoir").onclick = () => PRESENTOIR.ouvert ? PRESENTOIR.fermer() : ouvrirPresentoir();
$("#b-mode").onclick = () => mode(S.mode === "atelier" ? "terre" : "atelier");
$("#b-fermer").onclick = () => { regler("ferme"); setTimeout(() => window.close(), 300); };
document.querySelectorAll("[data-fen]").forEach(b => b.onclick = () => fenetre(b.dataset.fen));
$("#chercher").addEventListener("keydown", e => { if (e.key === "Enter") { chercher(e.target.value); e.target.blur(); } });
addEventListener("keydown", e => {
  if (document.activeElement === $("#chercher")) return;
  if (PRESENTOIR.ouvert ? PRESENTOIR.touche(e) : (e.key === "p" || e.key === "P") && !PRESENTATION.enCours && ouvrirPresentoir()) return;
  if (e.key === "Escape") { if (PRESENTATION.enCours) { regler("presentation_stop"); PRESENTATION.recevoir({ acte: "coupe" }); if (!objet) montrerObjet("reacteur"); return; } if (CASQUE.actif) { basculerCasque(false); return; } if (MERE) { refermerPiece(); return; } $("#b-fermer").click(); }
  if (e.key === "c" || e.key === "C") { cinema(!S.cinema); regler("cinema", S.cinema); }
  if ((e.key === "e" || e.key === "E") && peutEclater(objet)) eclater(objet.userData.cible > 0.5 ? 0 : 1);
  if (e.key === "r" || e.key === "R") changerRendu(S.rendu === "holo" ? "realiste" : "holo");
  if ((e.key === "t" || e.key === "T")) mode(S.mode === "atelier" ? "terre" : "atelier");
  if ((e.key === "v" || e.key === "V") && S.mode === "terre") S.inclUser = -INCL_MAX;          // vue à la verticale
  if ((e.key === "b" || e.key === "B") && S.mode === "terre") S.inclUser = 0;                  // inclinaison automatique
});
let economie = false;        // mode Économie : pas de lueur (bloom), 30 images/s
let cadence = 16;            // millisecondes entre deux images : 16, ou 33 en Économie et quand rien ne bouge
let derniereActivite = performance.now();
for (const e of ["pointermove", "pointerdown", "wheel", "keydown", "touchstart"]) addEventListener(e, () => { derniereActivite = performance.now(); }, { passive: true, capture: true });
/** Personne ne touche à rien depuis 10 s et rien ne vole : l'hologramme tourne doucement, 30 images/s suffisent. */
function auCalme(t) { return !vol && !tir && t - derniereActivite > 10000 && t - (S.dernierGeste || 0) > 10000 && !(S.mains && MAINS.liste.length) && !S.ar; }
function reglerEconomie(oui) {
  if (!!oui === economie) return;
  economie = !!oui; FX.actif = !economie; FX.coupeParPerf = false;
}
// Ouvert par « T'es là ? » : l'atelier reste dans le noir jusqu'à son allumage. Sinon, le réacteur arrive comme d'habitude.
S.depart = true;
const premierEtat = Promise.race([api("hologramme"), new Promise(f => setTimeout(f, 2500))]).then(r => {
  S.depart = false;
  if (!r || r.scene !== "allumage") SCENE.nue(false);              // les boutons, cachés à l'ouverture, reviennent
  if (r && r.scene === "allumage") allumerAtelier({ son: r.son });
  else if (r && r.scene === "presentation") atelier.visible = S.mode === "atelier";
  else {
    const o = r && r.ouverture;                                    // « montre ma collection », « affiche le modèle dragon » : on commence par là
    if (o) { S.depart = true; mode("atelier"); S.depart = false; atelier.visible = true; return o.cmd === "presentoir" ? ouvrirPresentoir(o.sujet, o.fichiers) : o.cmd === "tablette" ? commande(o) : montrerObjet(o.nom); }
    mode(S.mode);
  }
});
api("hologramme").then(r => { if (r && r.cinema) cinema(true); reglerEconomie(r && r.effets_reduits); bati(r?.modeles || []); });
addEventListener("beforeunload", () => { if (S.page) S.page.arreter(); regler("ferme"); });
setTimeout(() => { $("#aide").style.opacity = "0"; }, 12000);

// ============================================================ boucle d'animation
const horloge = new THREE.Clock();
function boucle() {
  if (document.hidden || S.pause) { planifier(boucle, 200, false); horloge.getDelta(); PERF.t0 = performance.now(); PERF.images = 0; return; }      // fenêtre cachée : pas de calcul 3D
  cadence = economie || auCalme(performance.now()) ? 33 : 16;
  planifier(boucle, cadence);
  const dt = Math.min(horloge.getDelta(), 0.1), t = horloge.elapsedTime;
  if (vol) {
    const a = Math.min(1, (performance.now() - vol.debut) / vol.duree), e = a < 0.5 ? 2 * a * a : 1 - Math.pow(-2 * a + 2, 2) / 2;
    cible.lat = vol.de.lat + (vol.vers.lat - vol.de.lat) * e; cible.lon = vol.de.lon + (vol.vers.lon - vol.de.lon) * e;
    const montee = Math.sin(Math.PI * Math.min(1, a * 1.15)), base = vol.de.dist + (vol.vers.dist - vol.de.dist) * Math.pow(e, 1.6);
    cible.dist = base + Math.max(0, vol.haut - base) * montee;
    Object.assign(vue, cible);
    S.roulis = Math.sin(Math.PI * a) * 0.13 * vol.sens;
    if (a >= 1) { const l = vol.lieu; vol = null; if (l) verrouiller(l); }
  } else {
    appliquerElan(dt);
    if (S.rotationAuto && performance.now() - S.dernierGeste > 8000 && vue.dist > 1.8) cible.lon += dt * 4;
    vue.lat += (cible.lat - vue.lat) * Math.min(1, dt * 8); vue.lon += (cible.lon - vue.lon) * Math.min(1, dt * 8);
    vue.dist += (cible.dist - vue.dist) * Math.min(1, dt * 6);
    S.roulis = (S.roulis || 0) * Math.max(0, 1 - dt * 4);
  }
  const terre = S.mode === "terre";
  if (terre) { placerCamera(); majDetails(performance.now()); animerDetails(performance.now(), dt); } else { animerAtelier(dt, t); SCENE.animer(t); }
  if (FX.sortie) FX.sortie.uniforms.devant.value = S.ar && !S.arMain ? 1 : 0;
  suivreMatiere(dt);
  if (TABLETTE.ouverte && !terre) suivreTablette(dt);
  else if (S.ar && !terre) { if (S.arMain) suivreMainAR(dt); else { socleAR.rotation.y = t * 0.12; socleAR.position.y = 0.62 - 0.405 * 1.35; socleAR.visible = APPROCHE.part < 0.5; } }
  if (S.baseSale && t - (S.baseMaj || 0) > 0.33) { textureBase.needsUpdate = true; S.baseSale = false; S.baseMaj = t; }
  const ouv = Math.min(1, t / 1.6), e3 = 1 - Math.pow(1 - ouv, 3);                 // le globe se « matérialise » à l'ouverture
  globe.scale.setScalar(0.55 + 0.45 * e3); sphere.material.uniforms.opacite.value = e3;
  sphere.material.uniforms.grille.value = Math.max(0, Math.min(1, (vue.dist - 1.08) / 0.6));
  etoiles.rotation.y = t * 0.004;
  if (terre) { animerArcs(performance.now(), t); animerSatellites(t); }
  const lueurTerre = 0.08 + 0.34 * Math.max(0, Math.min(1, (S.altKm ?? 9999) / 600));      // près du sol : image nette, sans halo
  if (FX.bloom) FX.bloom.strength += ((S.forceLueur || (S.rendu === "holo" ? (terre ? lueurTerre : 0.6) : (terre ? Math.min(0.2, lueurTerre) : 0.2))) - FX.bloom.strength) * Math.min(1, dt * 3);
  if (t - (S.telemetrie || 0) > 0.12) { S.telemetrie = t; telemetrie(); }
  // De l'espace, le globe reste holographique ; en descendant sous ≈ 400 km, les vraies couleurs reviennent (comme
  // Google Earth), puis le voile des lointains et le ciel apparaissent quand la vue se penche.
  const altKm = S.altKm ?? (vue.dist - 1) * 6371, pres = terre ? Math.max(0, Math.min(1, (400 - altKm) / 340)) : 0;
  const holo = S.rendu === "holo" ? 1 - pres : 0, incl = terre ? inclinaison() : 0; S.holoGlobe = holo;
  const voile = terre ? Math.min(1, incl / 0.6) * Math.max(0, Math.min(1, (250 - altKm) / 200)) : 0;
  for (const m of materiaux) {
    m.uniforms.temps.value = t; m.uniforms.holo.value += (holo - m.uniforms.holo.value) * Math.min(1, dt * 4);
    if (m.uniforms.voile) { m.uniforms.voile.value = voile; m.uniforms.sol.value = pres; }
  }
  ciel.visible = terre && voile > 0.01;
  if (ciel.visible) { ciel.position.copy(camera.position); ciel.material.uniforms.haut.value.copy(camera.position).normalize(); ciel.material.uniforms.opacite.value = voile; }
  halo.visible = terre && vue.dist > 1.15;
  if (terre) globe.children.forEach(o => { if (o.userData.vitesse) { o.rotation.z += dt * o.userData.vitesse; o.visible = vue.dist > 1.4; } });   // de près, ils barraient le sol
  if (marqueur) {           // taille constante à l'écran : le repère rétrécit quand on s'approche du sol
    const k = Math.max(0.0015, Math.min(1, (vue.dist - 1) / 0.25));
    marqueur.children.forEach(o => {
      if (o.userData.pulse) o.scale.setScalar(k * (1 + 0.4 * Math.sin(t * 4)));
      else { o.scale.setScalar(k); o.position.copy(versXYZ(marqueur.userData.lat, marqueur.userData.lon, 1 + hauteurA(marqueur.userData.lat, marqueur.userData.lon) + 0.03 * k)); }   // la tige part du sol
    });
  }
  animerLieux(t, terre);
  if (objet) {
    if (terre) { objets.position.copy(posObjet()); objets.lookAt(camera.position); }       // à l'atelier, animerAtelier() le pose au centre de la table
    if (!(saisieMain && saisieMain.cible === "objet") && !(tir && tir.cible === "objet") && !deuxMains && !objet.userData.rotationManuelle) objet.rotation.y += dt * 0.25;
    animerManipulation(dt); animerPieces(dt); if (!PRESENTOIR.ouvert) animerSurvol(performance.now());
    if (surbrillancePiece && pieceSurvolee) { surbrillancePiece.position.copy(pieceSurvolee.position); surbrillancePiece.quaternion.copy(pieceSurvolee.quaternion); surbrillancePiece.scale.copy(pieceSurvolee.scale); }
    if (!PRESENTOIR.ouvert) majNotes();
    if (objet.userData.coeur) objet.userData.coeur.rotation.y = t;
    if (objet.userData.film) objet.userData.film.update(dt);
  }
  if (etiquette && marqueur && terre) {
    const sol = versXYZ(marqueur.userData.lat, marqueur.userData.lon, 1), dos = sol.clone().sub(camera.position).dot(sol) > 0;   // de l'autre côté de la Terre
    const p = versXYZ(marqueur.userData.lat, marqueur.userData.lon, 1 + Math.min(0.03, (vue.dist - 1) * 0.15));
    p.project(camera); etiquette.style.display = dos || vol ? "none" : "block";
    etiquette.style.left = ((p.x + 1) / 2 * innerWidth) + "px"; etiquette.style.top = ((1 - p.y) / 2 * innerHeight) + "px";
    const v = $("#viseur");
    if (S.verrou && !dos && !vol) { const q = sol.clone().project(camera); v.style.left = ((q.x + 1) / 2 * innerWidth) + "px"; v.style.top = ((1 - q.y) / 2 * innerHeight) + "px"; v.style.display = "block"; }
    else v.style.display = "none";
  }
  if (gesteVu.length > 1 && performance.now() - MAINS.t > 700) { montrerGeste(""); PRESENTOIR.oublierMains(); lacherMains(false); }
  dessinerMains(dt);
  ajusterQualite(performance.now());               // avant le dessin : changer de définition efface la toile, l'image suivante doit la remplir aussitôt
  const vitre = TABLETTE.ouverte && !objets.visible;                    // la tablette seule : la 3D est effacée une fois, puis laissée en paix
  if (vitre) { if (!S.vitre) rendu.clear(); } else if (FX.composer && FX.actif) FX.composer.render(dt); else rendu.render(scene, camera);
  S.vitre = vitre;
  if (S.copie) recopier();
  S.images = (S.images || 0) + 1;
  if (S.sonde) { const f = S.sonde; S.sonde = null; f(luminosite()); }
}
function telemetrie() {
  if (S.mode === "atelier") {
    const u = objet && objet.userData, rot = objet ? ((objet.rotation.y * 180 / Math.PI) % 360 + 360) % 360 : 0;
    const eclatable = peutEclater(objet);
    $("#tm-k1").textContent = "MODÈLE"; $("#tm-lat").textContent = objet ? (NOMS[S.objetNom] || String(S.objetNom || "PERSONNALISÉ").replace(/\.[^.]+$/, "").toUpperCase()) : "—";
    $("#tm-k2").textContent = "PIÈCES"; $("#tm-lon").textContent = u && u.integre ? String(objet.children.length) : u && u.eclatable ? String(u.piecesEclatees.length) : "—";
    $("#tm-k3").textContent = "ÉCLATÉ"; $("#tm-alt").textContent = eclatable ? Math.round((u.eclate || 0) * 100) + " %" : `${Math.round(rot)}°`;
    return;
  }
  $("#tm-k1").textContent = "LAT"; $("#tm-k2").textContent = "LON"; $("#tm-k3").textContent = "ALT";
  const lat = vue.lat, lon = ((vue.lon + 540) % 360) - 180, alt = S.altKm ?? (vue.dist - 1) * 6371;   // au-dessus du sol
  $("#tm-lat").textContent = `${Math.abs(lat).toFixed(3)}° ${lat >= 0 ? "N" : "S"}`;
  $("#tm-lon").textContent = `${Math.abs(lon).toFixed(3)}° ${lon >= 0 ? "E" : "O"}`;
  $("#tm-alt").textContent = alt >= 10 ? `${Math.round(alt).toLocaleString(HappyLangue.locale())} km` : `${Math.round(alt * 1000).toLocaleString(HappyLangue.locale())} m`;
}
redimensionner(); ecouter(); vivant(); bati(); mode(S.mode); boucle();
$("#lieux-fermer").addEventListener("click", effacerLieux);
api("hologramme").then(r => { if (r && r.lieux && !LIEUX.r) afficherLieux(r.lieux); });   // recherche faite juste avant l'ouverture
window.__holo = { VOLS, MATIERE, GANT, basculerGant, CASQUE, REGARD, basculerCasque, ANALYSE, MONTAGE, TABLETTE, basculerTablette, objets, camera, ouvrirPiece, refermerPiece, poserAR, basculerAR, get mere() { return MERE; }, SCENE, PRESENTATION, PRESENTOIR, ouvrirPresentoir, montrerObjet, rendu, HOLO, MANIP, GESTE, get saisie() { return saisieMain; }, presence, hauteurA, inclinaison, RELIEF_PRET, ciel, afficherLieux, effacerLieux, cadrerLieux, LIEUX, paumeAR, orientationMonde, posAR, basculerAR, mode, ATC, S, PERF, FX, arcs, satellites, cinema, vue, cible, aller, commande, lireMains, MAINS, fenetres, montrerObjet, eclater, details: TUILES, AFFICHEES, get objet() { return objet; } };   // pour les tests


// ---- 6.3 : source des images (Esri détaillé / NASA « Terre d'hier ») et date des photos à l'endroit regardé ----
function changerSource(source) {
  S.source = source === "nasa" ? "nasa" : "esri";
  try { localStorage.setItem("holo_source", S.source); } catch (e) { }
  for (const t of [...TUILES.values()]) liberer(t);
  AFFICHEES.clear();
  $("#b-source").textContent = "Images : " + (S.source === "nasa" ? "Terre d'hier" : "détaillées");
  $("#b-source").title = S.source === "nasa" ? "Mosaïque d'hier du satellite VIIRS (NASA) : nuages compris, floue de près."
                                              : "Photos satellite Esri : très précises, mais d'âge variable selon l'endroit.";
  if (S.baseChargee) chargerBase();
  $("#attribution").textContent = S.source === "nasa"
    ? "Images : NASA Worldview / GIBS, satellite Suomi NPP (VIIRS) · mosaïque d'hier · Relief : Mapzen Terrain Tiles"
    : "Images satellite : Esri, Maxar, Earthstar Geographics et la communauté des utilisateurs SIG · Powered by Esri · Relief : Mapzen Terrain Tiles (SRTM, GMTED, ETOPO1…)";
  S.dateCle = ""; majDateImages(true);
  etat(S.source === "nasa" ? "Terre d'hier (NASA) : la vraie Terre de la veille, floue de près." : "Images détaillées (Esri).");
}
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
function dateFr(iso) { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ""); return m ? `${+m[3]} ${MOIS[+m[2] - 1]} ${m[1]}` : ""; }
function zoomVue() { const h = Math.max(vue.dist - 1, 0.00003); return Math.max(3, Math.min(19, Math.round(Math.log2(1 / h)) + 3)); }
let dateMinuteur = 0;
async function majDateImages(force) {
  const z = zoomVue(), lat = Math.round(vue.lat * 50) / 50, lon = Math.round(((vue.lon + 540) % 360 - 180) * 50) / 50;
  const cle = `${S.source}|${lat}|${lon}|${z}`;
  if (!force && cle === S.dateCle) return;
  S.dateCle = cle;
  const el = $("#date-images"); if (!el) return;
  if (S.source !== "nasa" && z < 8) { el.textContent = "Rapproche-toi pour voir la date des photos"; return; }
  const r = await api(`holo/date?lat=${lat}&lon=${lon}&z=${z}&s=${S.source}`);
  if (cle !== S.dateCle) return;                         // la vue a bougé entre-temps
  if (!r || r.erreur || !r.date) { el.textContent = "Date des photos inconnue ici"; return; }
  const an = +r.date.slice(0, 4), age = new Date().getFullYear() - an;
  el.textContent = r.nasa ? `Terre d'hier : ${dateFr(r.date)} · NASA · ≈ 250 m`
    : `Photos du ${dateFr(r.date)}${r.source ? " · " + r.source : ""}${r.precision_m ? " · " + String(r.precision_m).replace(".", ",") + " m" : ""}${age >= 3 ? " · anciennes ici" : ""}`;
  el.classList.toggle("vieille", !r.nasa && age >= 3);
}
setInterval(() => { if (!vol && S.mode === "terre") majDateImages(false); }, 1500);
$("#b-source").onclick = () => changerSource(S.source === "nasa" ? "esri" : "nasa");
$("#b-source").textContent = "Images : " + (S.source === "nasa" ? "Terre d'hier" : "détaillées");     // chargerBase() du démarrage suit S.source
if (S.source === "nasa") $("#attribution").textContent = "Images : NASA Worldview / GIBS, satellite Suomi NPP (VIIRS) · mosaïque d'hier";
