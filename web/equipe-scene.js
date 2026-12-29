// H.A.P.P.Y. -- la salle de contrôle de l'équipe en 3D : HAPPY au centre, un poste holographique par agent, et le travail qui circule.
// Cette scène ne décide rien : equipe.js lui donne l'état réel (maj), elle le montre et dit où écrire les noms (placer).
//   faisceau HAPPY -> agent : une partie lui est confiée ; agent -> HAPPY : son résultat part dans le rapport ;
//   balayage au sol : HAPPY répartit le travail ou rédige le rapport ; arc agent -> agent : l'un attend ou reçoit le travail de l'autre ; cristaux autour du noyau : les faits retenus.
// Mode Économie : aucune animation, une image seulement quand quelque chose change.
import * as THREE from "./vendor/three.module.min.js";
import { economie, planifier } from "./economie.js";

const TAU = Math.PI * 2, RAYON_X = 4, RAYON_Z = 3, HAUT = 1.05, FAITS_MAX = 150;
const AMBRE = "#ff9c2e", ROUGE = "#ff5a4d";
export const borne = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const lisse = v => { v = borne(v); return v * v * (3 - 2 * v); };
export const vers = (a, b, dt, vitesse) => a + (b - a) * (1 - Math.exp(-dt * vitesse));
export const teinte = (c, cible = new THREE.Color()) => cible.setStyle(c, THREE.LinearSRGBColorSpace);

export const HOLO_V = `varying vec3 vN, vV; varying float vY; void main() { vec4 p = modelViewMatrix * vec4(position, 1.); vN = normalize(normalMatrix * normal); vV = normalize(-p.xyz); vY = (modelMatrix * vec4(position, 1.)).y; gl_Position = projectionMatrix * p; }`;
export const HOLO_F = `uniform vec3 uC; uniform float uO, uT, uClair; varying vec3 vN, vV; varying float vY;
  void main() { float bord = pow(1. - abs(dot(normalize(vN), normalize(vV))), 2.); float trame = .72 + .28 * sin(vY * 120. - uT * 3.);
    gl_FragColor = vec4(uC, (.1 + .75 * bord + .12 * uClair) * trame * uO); }`;
const CONE_V = `varying vec2 vU; void main() { vU = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`;
const CONE_F = `uniform vec3 uC; uniform float uO, uT; varying vec2 vU; void main() { float h = 1. - vU.y; float raie = .8 + .2 * sin(vU.x * 88. + uT); gl_FragColor = vec4(uC, h * h * .34 * uO * raie); }`;
const FLUX_F = `uniform vec3 uC, uC2; uniform float uO, uT, uV, uFlux; varying vec2 vU;
  void main() { float x = fract(vU.x * 2.5 - uT * uV); float paquet = smoothstep(.55, .97, x) * (1. - smoothstep(.97, 1., x)); float bout = smoothstep(0., .06, vU.x) * smoothstep(1., .94, vU.x);
    gl_FragColor = vec4(mix(uC, uC2, vU.x), (.16 + paquet * uFlux * 1.1) * bout * uO); }`;
const ARC_F = `uniform vec3 uC; uniform float uO, uP; varying vec2 vP; void main() { float a = fract(atan(vP.x, vP.y) / 6.28318); float cran = step(.18, fract(a * 48.)); float plein = 1. - step(uP, a); gl_FragColor = vec4(uC, (.13 + .87 * plein) * cran * uO); }`;
const SOL_F = `uniform vec3 uC, uOr; uniform vec4 uP[6]; uniform vec3 uPc[6]; uniform float uT, uClair, uOuvre, uBalai; varying vec2 vP;
  float trait_(float d, float e) { return 1. - smoothstep(0., e, abs(d)); }
  void main() { float r = length(vP), a = atan(vP.y, vP.x), e = fwidth(r) * 1.3 + .004; float portee = smoothstep(uOuvre, uOuvre - 1.2, r);
    float cercles = trait_(fract(r * .8 + .5) - .5, e * .8) * .32 + trait_(r - 5.6, e * 2.) * .7 + trait_(r - 1.72, e * 1.6) * .8;
    float rayons = trait_(fract(a / 6.28318 * 36. + .5) - .5, 36. / 6.28318 * fwidth(a) * 1.2) * .2 * smoothstep(1.9, 2.4, r) * step(abs(a), 3.12);
    float crans = step(.6, fract(a / 6.28318 * 120.)) * trait_(r - 5.85, .06) * .5;
    float balai = pow(fract((a - uT * .35) / 6.28318), 9.) * .2 * uBalai * smoothstep(5.6, 5.4, r);
    vec3 c = uC * (cercles + rayons + crans + balai); float alpha = cercles + rayons + crans + balai;
    float coeur = exp(-r * 1.15) * .55; c += uOr * coeur; alpha += coeur;
    for (int i = 0; i < 6; i++) { float d = length(vP - uP[i].xy); float g = exp(-d * d * 2.6) * uP[i].z; c += uPc[i] * g; alpha += g; float on = trait_(d - uP[i].w, .035) * step(.01, uP[i].w) * (1. - uP[i].w / 1.9); c += uPc[i] * on; alpha += on; }
    float loin = exp(-r * r * .018) * portee; alpha = min(alpha, 1.) * loin; gl_FragColor = vec4(uClair > .5 ? c / max(alpha / max(loin, .001), .001) : c / max(min(1., alpha / max(loin, .001)), .001), alpha); }`;
export const PLAN_V = `varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`;
const GRAIN_V = `attribute float aH; uniform float uT, uA, uE; varying float vA; void main() { float k = fract(aH * 7. + uT * (.18 + .3 * aH)); vec3 p = position; p.xz *= .35 + k * .9; p.y = .12 + k * 1.5; vec4 v = modelViewMatrix * vec4(p, 1.); vA = sin(k * 3.14159) * uA; gl_Position = projectionMatrix * v; gl_PointSize = uE * (.6 + aH) / -v.z; }`;
const GRAIN_F = `uniform vec3 uC; varying float vA; void main() { float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; gl_FragColor = vec4(uC, vA * (1. - d)); }`;

/** Les places : jamais un poste juste devant HAPPY, et les deux du fond bien visibles entre les autres. */
const PLACES = [[-.5, -1], [.5, -1], [1.08, -.12], [.66, .92], [-.66, .92], [-1.08, -.12]].map(([x, z]) => new THREE.Vector3(x * RAYON_X, 0, z * RAYON_Z));

export class SceneEquipe {
  /** @param {{ placer: (id: string, x: number, y: number, dessus: boolean, visible: number) => void, choisir: (id: string) => void, visible: () => boolean, perdu: () => void }} o */
  constructor(toile, o) {
    this.toile = toile; this.o = o; this.t = 0; this.postes = new Map(); this.liens = new Map(); this.matieres = []; this.anime = []; this.faits = []; this.choisi = "";
    this.rendu = new THREE.WebGLRenderer({ canvas: toile, antialias: true, powerPreference: "high-performance" });
    this.rendu.outputColorSpace = THREE.LinearSRGBColorSpace;                 // les couleurs du thème sortent telles quelles
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(36, 1, .1, 60);
    this.cam = { az: 0, el: .46, d: 11.2, x: 0, y: .75, z: 0 }; this.but = { ...this.cam }; this.marge = { g: 0, d: 0, h: 0, b: 0 }; this.margeVue = { ...this.marge };
    this.uT = { value: 0 }; this.uClair = { value: 0 }; this.accent = new THREE.Color(); this.or = new THREE.Color();
    this.niveau = 0; this.moyenne = 16; this.images = 0; this.ouverture = economie.actif ? 1 : 0; this.actif = false; this.sale = 3;
    this.boucle = this.boucle.bind(this);
    this.sol(); this.noyau(); this.cristaux(); this.theme();
    this.vueTaille = new ResizeObserver(() => this.taille()); this.vueTaille.observe(toile);
    this.vueTheme = new MutationObserver(() => this.theme()); this.vueTheme.observe(document.documentElement, { attributes: true });
    economie.suivre(oui => { this.eco = oui; if (oui) this.ouverture = 1; this.taille(); this.sale = 3; });
    this.gestes(); this.taille(); this.effets();
  }

  // ------------------------------------------------------------------ matières
  matiere(vs, fs, uniforms, plus = {}) {
    const m = new THREE.ShaderMaterial({ vertexShader: vs, fragmentShader: fs, uniforms: { uT: this.uT, uClair: this.uClair, uO: { value: 1 }, ...uniforms }, transparent: true, depthWrite: false, side: THREE.DoubleSide, ...plus });
    this.matieres.push(m); return m;
  }
  trait(uC, opacite) { const m = new THREE.LineBasicMaterial({ transparent: true, opacity: opacite, depthWrite: false }); m.color = uC.value; this.matieres.push(m); return m; }
  lumiere(uC, opacite = 1) { const m = new THREE.MeshBasicMaterial({ transparent: true, opacity: opacite, depthWrite: false }); m.color = uC.value; this.matieres.push(m); return m; }
  metal() { return this._metal ||= new THREE.MeshLambertMaterial({ color: 0x14283a }); }

  theme() {
    const cs = getComputedStyle(document.documentElement), clair = document.documentElement.dataset.mode === "clair", lire = (n, d) => cs.getPropertyValue(n).trim() || d;
    this.uClair.value = clair ? 1 : 0; teinte(lire("--accent", "#5ad8ff"), this.accent); teinte(lire("--gold", "#ffc247"), this.or);
    const fond = teinte(lire("--bg", "#04070d")); this.rendu.setClearColor(fond, 1); this.scene.fog = new THREE.Fog(fond, 13, 26);
    this.metal().color.copy(clair ? teinte("#c3d2de") : teinte("#14283a").lerp(this.accent, .08));
    for (const m of this.matieres) { m.blending = clair ? THREE.NormalBlending : THREE.AdditiveBlending; m.needsUpdate = true; }
    for (const p of this.postes.values()) this.colorer(p);
    this.sale = 3;
  }
  /** Sur fond clair, une couleur de lumière devient une encre plus foncée. */
  colorer(p) { teinte(p.couleur, p.uC.value); if (this.uClair.value) p.uC.value.multiplyScalar(.55); }

  // ------------------------------------------------------------------ le décor
  sol() {
    this.uSol = { uC: { value: this.accent }, uOr: { value: this.or }, uP: { value: PLACES.map(p => new THREE.Vector4(p.x, -p.z, .1, 0)) }, uPc: { value: PLACES.map(() => new THREE.Color()) }, uOuvre: { value: 14 }, uBalai: { value: 0 } };
    const s = new THREE.Mesh(new THREE.CircleGeometry(13, 96), this.matiere(PLAN_V, SOL_F, this.uSol)); s.rotation.x = -Math.PI / 2; this.scene.add(s);
    this.scene.add(new THREE.HemisphereLight(0xcfe8ff, 0x0a1420, 1.6)); const l = new THREE.DirectionalLight(0xffffff, 1.5); l.position.set(3, 7, 5); this.scene.add(l);
    const lampe = new THREE.PointLight(0xffc27a, 8, 7, 1.6); lampe.position.set(0, 1.4, 0); this.scene.add(lampe); this.lampe = lampe;
  }
  noyau() {
    const g = new THREE.Group(), uA = { value: this.accent }, uO = { value: this.or }; this.coeur = g; this.scene.add(g);
    for (const [r, h, y] of [[1.5, .1, .05], [1.12, .12, .16], [.74, .14, .29]]) {
      const c = new THREE.Mesh(new THREE.CylinderGeometry(r, r + .05, h, 72), this.metal()); c.position.y = y; g.add(c);
      const a = new THREE.Mesh(new THREE.TorusGeometry(r, .012, 6, 96), this.lumiere(uA, .9)); a.rotation.x = Math.PI / 2; a.position.y = y + h / 2; g.add(a);
    }
    // la couronne de bobines du réacteur
    const couronne = new THREE.Group(); couronne.position.y = .41; g.add(couronne);
    for (let i = 0; i < 10; i++) { const b = new THREE.Mesh(new THREE.BoxGeometry(.25, .1, .13), i % 2 ? this.metal() : this.lumiere(uA, .75)), a = i / 10 * TAU; b.position.set(Math.cos(a) * .56, 0, Math.sin(a) * .56); b.rotation.y = -a + Math.PI / 2; couronne.add(b); }
    const c = new THREE.Mesh(new THREE.CylinderGeometry(.62, .3, 1.1, 48, 1, true), this.matiere(CONE_V, CONE_F, { uC: uO })); c.position.y = .92; g.add(c);
    const boule = new THREE.Group(); boule.position.y = 1.42; g.add(boule);
    const pale = { value: new THREE.Color(1, .93, .76) };
    this.graine = new THREE.Mesh(new THREE.SphereGeometry(.13, 32, 20), this.lumiere(pale)); boule.add(this.graine);
    this.halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.imageHalo(), transparent: true, depthWrite: false, opacity: .8 })); this.halo.material.color = this.or; this.halo.scale.setScalar(1.7); boule.add(this.halo); this.matieres.push(this.halo.material);
    const filaments = new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.IcosahedronGeometry(.42, 2)), this.trait(uO, .45)), peau = new THREE.Mesh(new THREE.SphereGeometry(.44, 40, 28), this.matiere(HOLO_V, HOLO_F, { uC: uO, uO: { value: .7 } }));
    boule.add(filaments, peau);
    const bagues = [[.6, uA, .014, .9], [.7, uO, .009, .7], [.8, uA, .007, .6]].map(([r, u, e, op], i) => { const b = new THREE.Group(); b.add(new THREE.Mesh(new THREE.TorusGeometry(r, e, 8, 110, i === 2 ? TAU * .72 : TAU), this.lumiere(u, op)));
      for (let k = 0; k < 4 - i; k++) { const n = new THREE.Mesh(new THREE.SphereGeometry(.028, 10, 8), this.lumiere(u)); const a = k / (4 - i) * TAU; n.position.set(Math.cos(a) * r, Math.sin(a) * r, 0); b.add(n); } boule.add(b); return b; });
    const z = new THREE.Mesh(new THREE.SphereGeometry(.85, 10, 8), new THREE.MeshBasicMaterial({ visible: false })); z.position.y = 1.35; z.userData.id = "coeur"; g.add(z); this.zoneCoeur = z;
    this.bagues = bagues; this.boule = boule;
    this.anime.push((t, force) => { couronne.rotation.y = t * .25; filaments.rotation.set(t * .12, t * .2, 0); bagues[0].rotation.set(1.25 + .15 * Math.sin(t * .6), t * .7, 0); bagues[1].rotation.set(.5, -t * .5, t * .25); bagues[2].rotation.set(1.9, t * .33, t * .2);
      const s = 1 + .05 * Math.sin(t * 2.1) + force * .1 * Math.sin(t * 6); this.graine.scale.setScalar(s); this.halo.scale.setScalar((1.6 + force * .25) * s); });
  }
  imageHalo() {
    const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
    for (const [k, a] of [[0, .95], [.15, .5], [.4, .14], [1, 0]]) g.addColorStop(k, `rgba(255,255,255,${a})`); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c);
  }
  cristaux() {
    const m = this.lumiere({ value: new THREE.Color(1, 1, 1) }, .95), i = new THREE.InstancedMesh(new THREE.OctahedronGeometry(.045), m, FAITS_MAX); i.count = 0; i.frustumCulled = false;
    i.setColorAt(0, new THREE.Color(1, 1, 1)); this.gemmes = i; this.scene.add(i); this._o = new THREE.Object3D(); this._v = new THREE.Vector3();
  }

  // ------------------------------------------------------------------ un poste par agent
  /** Une pièce d'hologramme : un voile lumineux et ses arêtes. */
  piece(groupe, geo, uC, { x = 0, y = 0, z = 0, voile = 1, arete = .9, angle = 20 } = {}) {
    const g = new THREE.Group(); g.position.set(x, y, z); g.add(new THREE.Mesh(geo, this.matiere(HOLO_V, HOLO_F, { uC, uO: { value: voile } })), new THREE.LineSegments(new THREE.EdgesGeometry(geo, angle), this.trait(uC, arete))); groupe.add(g); return g;
  }
  ligne(groupe, points, uC, op = .9) { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(p => new THREE.Vector3(...p))), this.trait(uC, op)); groupe.add(l); return l; }
  embleme(id, uC) {
    const g = new THREE.Group(), v = THREE; let bouge = null;
    if (id === "iris") {                                                       // un globe balayé par un anneau de recherche
      g.add(new v.LineSegments(new v.EdgesGeometry(new v.SphereGeometry(.4, 16, 10), 1), this.trait(uC, .5)), new v.Mesh(new v.SphereGeometry(.39, 32, 22), this.matiere(HOLO_V, HOLO_F, { uC })));
      const a = new v.Mesh(new v.TorusGeometry(.44, .012, 6, 64), this.lumiere(uC)); a.rotation.x = Math.PI / 2; g.add(a); const o = new v.Group(); o.rotation.z = .5; const s = new v.Mesh(new v.OctahedronGeometry(.045), this.lumiere(uC)); s.position.x = .58; o.add(new v.Mesh(new v.TorusGeometry(.58, .005, 6, 70).rotateX(Math.PI / 2), this.lumiere(uC, .6)), s); g.add(o);
      bouge = (t, k) => { const y = Math.sin(t * (.8 + k)) * .36; a.position.y = y; a.scale.setScalar(Math.sqrt(Math.max(.05, 1 - (y / .43) ** 2))); o.rotation.y = t * (1 + k); };
    } else if (id === "otto") {                                                // trois serveurs empilés
      const l = [-.27, 0, .27].map(y => { const b = this.piece(g, new v.BoxGeometry(.74, .2, .5), uC, { y }); for (let i = 0; i < 3; i++) { const d = new v.Mesh(new v.BoxGeometry(.05, .05, .02), this.lumiere(uC)); d.position.set(-.27 + i * .11, 0, .27); b.add(d); } this.ligne(b, [[.05, 0, .26], [.3, 0, .26]], uC); return b; });
      bouge = (t, k) => l.forEach((b, i) => { b.position.x = Math.sin(t * 1.3 + i * 2.1) * .05 * (1 + k * 2); b.children.slice(2, 5).forEach((d, n) => { d.visible = Math.sin(t * (4 + k * 8) + i * 2.3 + n * 1.7) > -.3; }); });
    } else if (id === "milo") {                                                // un calendrier et ses aiguilles
      this.piece(g, new v.BoxGeometry(.78, .7, .07), uC); this.ligne(g, [[-.39, .2, .045], [.39, .2, .045]], uC); const jours = [];
      for (let i = 0; i < 15; i++) { const d = new v.Mesh(new v.PlaneGeometry(.1, .1), this.lumiere(uC, .3)); d.position.set(-.29 + (i % 5) * .145, .1 - Math.floor(i / 5) * .145, .05); jours.push(d); g.add(d); }
      const h = new v.Group(); h.position.set(.36, -.3, .16); h.add(new v.Mesh(new v.TorusGeometry(.2, .014, 8, 44), this.lumiere(uC))); const grande = this.ligne(h, [[0, 0, 0], [0, .16, 0]], uC), petite = this.ligne(h, [[0, 0, 0], [0, .1, 0]], uC); g.add(h);
      bouge = (t, k) => { grande.rotation.z = -t * (.7 + k * 2); petite.rotation.z = -t * .12; const n = Math.floor(t * (.5 + k * 2)) % 15; jours.forEach((d, i) => { d.material.opacity = i === n ? 1 : .28; }); };
    } else if (id === "plume") {                                               // une plume qui écrit sur sa page
      const page = new v.Group(); page.rotation.x = -1.05; page.position.y = -.25; this.piece(page, new v.BoxGeometry(.66, .74, .02), uC, { voile: .7 }); const lignes = [0, 1, 2, 3, 4].map(i => { const l = new v.Mesh(new v.PlaneGeometry(.46, .018).translate(.23, 0, 0), this.lumiere(uC, .8)); l.position.set(-.23, .24 - i * .12, .02); page.add(l); return l; }); g.add(page);
      const pl = new v.Group(), axe = k => [.5 * k * .55, k * .82, -.16 * k * k]; this.ligne(pl, Array.from({ length: 14 }, (_, i) => axe(i / 13)), uC, 1); const forme = [];
      for (let i = 3; i < 26; i++) { const k = i / 26, a = axe(k), w = .15 * Math.sin(Math.min(1, (k - .1) * 1.25) * Math.PI) + .015; forme.push(...a, a[0] + w, a[1] + w * .5, a[2], ...a, a[0] - w, a[1] + w * 1.1, a[2]); }
      const b = new v.BufferGeometry(); b.setAttribute("position", new v.Float32BufferAttribute(forme, 3)); pl.add(new v.LineSegments(b, this.trait(uC, .8))); g.add(pl);
      bouge = (t, k) => { const c = t * (.35 + k * .6) % 5, i = Math.floor(c), f = c - i; lignes.forEach((l, n) => { l.scale.x = n < i ? 1 : n === i ? Math.max(.01, f) : .01; }); const y = .24 - i * .12; pl.position.set(-.23 + .46 * f, -.24 + y * .5, .05 - y * .87 + .02); pl.rotation.z = -.1 + Math.sin(t * 9) * .05 * (.3 + k); };
    } else if (id === "zoe") {                                                 // une enveloppe et ses ondes
      this.piece(g, new v.BoxGeometry(.84, .54, .08), uC); this.ligne(g, [[-.42, .27, .05], [0, -.03, .05], [.42, .27, .05]], uC, 1); this.ligne(g, [[-.42, -.27, .05], [-.12, .06, .05]], uC, .5); this.ligne(g, [[.42, -.27, .05], [.12, .06, .05]], uC, .5);
      const o = [0, 1, 2].map(() => { const a = new v.Mesh(new v.TorusGeometry(.5, .008, 6, 60), this.lumiere(uC, .5)); g.add(a); return a; });
      bouge = (t, k) => o.forEach((a, i) => { const x = (t * (.25 + k * .5) + i / 3) % 1; a.scale.setScalar(.7 + x * .75); a.position.z = -.06 - x * .2; a.material.opacity = (1 - x) * .6; });
    } else {                                                                   // un bouclier et sa coche
      const s = new v.Shape(); s.moveTo(0, .48); s.lineTo(.4, .33); s.lineTo(.36, -.12); s.quadraticCurveTo(.26, -.4, 0, -.54); s.quadraticCurveTo(-.26, -.4, -.36, -.12); s.lineTo(-.4, .33); s.closePath();
      this.piece(g, new v.ExtrudeGeometry(s, { depth: .08, bevelEnabled: false, curveSegments: 8 }).translate(0, 0, -.04), uC); const c = new v.CatmullRomCurve3([[-.17, -.02], [-.04, -.17], [.2, .16]].map(p => new v.Vector3(p[0], p[1], .06)), false, "catmullrom", 0);
      g.add(new v.Mesh(new v.TubeGeometry(c, 24, .022, 6), this.lumiere(uC))); const b = new v.Mesh(new v.PlaneGeometry(.92, .014), this.lumiere(uC)); g.add(b);
      bouge = (t, k) => { b.position.set(0, Math.sin(t * (1 + k * 1.6)) * .5, .08); };
    }
    return { g, bouge };
  }
  poste(id, i, couleur) {
    const p = { id, i, couleur, uC: { value: new THREE.Color() }, etat: "libre", force: 0, avance: 0, avanceVue: 0, onde: 0, place: PLACES[i], uO: { value: .4 }, uP: { value: 0 }, uA: { value: 0 }, uAnneau: { value: new THREE.Color() } };
    const g = new THREE.Group(); g.position.copy(p.place); this.scene.add(g); p.g = g;
    for (const [r, h, y] of [[.72, .08, .04], [.52, .08, .12]]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(r, r + .04, h, 6 * 8), this.metal()); c.position.y = y; g.add(c); }
    const bord = new THREE.Mesh(new THREE.TorusGeometry(.52, .012, 6, 72), this.lumiere(p.uC)); bord.rotation.x = Math.PI / 2; bord.position.y = .165; g.add(bord);
    const arc = p.arc = new THREE.Mesh(new THREE.RingGeometry(.58, .68, 72), this.matiere(PLAN_V, ARC_F, { uC: p.uAnneau, uP: p.uP, uO: { value: 1 } })); arc.rotation.x = -Math.PI / 2; arc.position.y = .09; g.add(arc);
    const cone = new THREE.Mesh(new THREE.CylinderGeometry(.6, .4, 1.25, 48, 1, true), this.matiere(CONE_V, CONE_F, { uC: p.uC, uO: p.uO })); cone.position.y = .79; g.add(cone);
    const geo = new THREE.BufferGeometry(), n = 46, pos = new Float32Array(n * 3), h = new Float32Array(n); for (let k = 0; k < n; k++) { const a = k * 2.4, r = .15 + .3 * ((k * 37 % 46) / 46); pos[k * 3] = Math.cos(a) * r; pos[k * 3 + 2] = Math.sin(a) * r; h[k] = (k * 29 % 46) / 46; }
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("aH", new THREE.BufferAttribute(h, 1)); const grains = new THREE.Points(geo, this.matiere(GRAIN_V, GRAIN_F, { uC: p.uC, uA: p.uA, uE: this.uE ||= { value: 40 } })); grains.frustumCulled = false; g.add(grains);
    const { g: e, bouge } = this.embleme(id, p.uC); e.position.y = HAUT; e.rotation.y = -Math.atan2(p.place.x, 9) * .4; p.angle = e.rotation.y; g.add(e); p.embleme = e; p.bouge = bouge;
    // son coéquipier : un poste plus petit à côté, relié au sien, montré seulement quand les binômes sont activés
    const s = p.second = new THREE.Group(), cote = p.place.x < 0 ? -1 : 1; s.position.set(cote * 1.02, 0, .34); s.visible = false; g.add(s); p.uS = { value: .4 };
    const socle = new THREE.Mesh(new THREE.CylinderGeometry(.3, .33, .08, 40), this.metal()); socle.position.y = .04; s.add(socle);
    const tour = new THREE.Mesh(new THREE.TorusGeometry(.3, .01, 6, 56), this.lumiere(p.uC)); tour.rotation.x = Math.PI / 2; tour.position.y = .085; s.add(tour);
    const cone2 = new THREE.Mesh(new THREE.CylinderGeometry(.26, .2, .6, 32, 1, true), this.matiere(CONE_V, CONE_F, { uC: p.uC, uO: p.uS })); cone2.position.y = .38; s.add(cone2);
    const joyau = p.joyau = this.piece(s, new THREE.IcosahedronGeometry(.19, 0), p.uC, { y: .58, angle: 1 }); joyau.add(new THREE.Mesh(new THREE.SphereGeometry(.05, 14, 10), this.lumiere(p.uC)));
    this.ligne(s, [[-cote * .3, .09, -.1], [-cote * .5, .09, -.17]], p.uC, .8);
    const zone2 = new THREE.Mesh(new THREE.CylinderGeometry(.34, .34, .95, 8), new THREE.MeshBasicMaterial({ visible: false })); zone2.position.y = .45; zone2.userData.id = id; s.add(zone2); p.zone2 = zone2;
    const zone = new THREE.Mesh(new THREE.CylinderGeometry(.78, .78, 1.9, 10), new THREE.MeshBasicMaterial({ visible: false })); zone.position.y = .9; zone.userData.id = id; g.add(zone); p.zone = zone;
    const c = new THREE.QuadraticBezierCurve3(new THREE.Vector3(0, 1.42, 0), new THREE.Vector3(p.place.x * .5, 2.25, p.place.z * .5), new THREE.Vector3(p.place.x, HAUT + .1, p.place.z));
    p.lien = { uV: { value: .5 }, uFlux: { value: 0 }, uO: { value: 0 } }; const f = new THREE.Mesh(new THREE.TubeGeometry(c, 40, .02, 6), this.matiere(CONE_V, FLUX_F, { uC: { value: this.or }, uC2: p.uC, ...p.lien })); this.scene.add(f);
    this.colorer(p); this.postes.set(id, p); return p;
  }

  // ------------------------------------------------------------------ l'état réel
  /** @param {{ agents: {id, couleur, etat, avance, ton}[], phase: string, passages: {de, vers, vif}[], retour: string[], faits: string[] }} e */
  maj(e) {
    e.agents.forEach((a, i) => { const p = this.postes.get(a.id) || (i < 6 ? this.poste(a.id, i, a.couleur) : null); if (!p) return; if (p.etat !== a.etat || (p.ia && a.ia && p.ia !== a.ia)) p.onde = .01; Object.assign(p, { ia: a.ia, etat: a.etat, avance: a.avance, ton: a.ton, travailSecond: a.second }); p.second.visible = !!a.duo; });
    const duos = e.agents.some(a => a.duo); if (duos !== !!this.duos) { this.duos = duos; if (!this.choisi) this.but.d = this.recul(); }
    this.phase = e.phase; this.retour = new Set(e.retour);
    const voulus = new Map(e.passages.map(x => [`${x.de}>${x.vers}`, x]));
    for (const [k, l] of this.liens) if (!voulus.has(k)) { this.scene.remove(l.m); l.m.geometry.dispose(); l.m.material.dispose(); this.matieres.splice(this.matieres.indexOf(l.m.material), 1); this.liens.delete(k); }
    for (const [k, x] of voulus) {
      const a = this.postes.get(x.de), b = this.postes.get(x.vers); if (!a || !b || a === b) continue; let l = this.liens.get(k);
      if (!l) { const milieu = a.place.clone().add(b.place).multiplyScalar(.5), loin = milieu.length() < .6 ? new THREE.Vector3(0, 0, 1.9) : milieu.clone().multiplyScalar(1.22), c = new THREE.QuadraticBezierCurve3(a.place.clone().setY(.75), loin.setY(1.5), b.place.clone().setY(.75));
        const u = { uV: { value: .55 }, uFlux: { value: 0 }, uO: { value: 0 } }; l = { u, m: new THREE.Mesh(new THREE.TubeGeometry(c, 44, .015, 6), this.matiere(CONE_V, FLUX_F, { uC: a.uC, uC2: b.uC, ...u })) }; l.m.material.blending = this.uClair.value ? THREE.NormalBlending : THREE.AdditiveBlending; this.scene.add(l.m); this.liens.set(k, l); }
      l.vif = x.vif;
    }
    const deja = this.faits.length; this.faits = e.faits.slice(0, FAITS_MAX).map((id, i) => ({ id, ne: i < deja || !this.vu || this.eco ? -9 : this.t })); this.vu = true; this.gemmes.count = this.faits.length;
    this.faits.forEach((f, i) => this.gemmes.setColorAt(i, this.postes.get(f.id)?.uC.value || this.accent)); this.gemmes.instanceColor.needsUpdate = true;
    this.sale = 3;
  }
  /** La place prise par les panneaux, en pixels : la scène se recentre dans ce qui reste. */
  reserver(g, d, h, b) { this.marge = { g, d, h, b }; this.sale = 3; }
  choisir(id) {
    if (id === this.choisi) return; this.choisi = id; const p = this.postes.get(id);
    Object.assign(this.but, p ? { x: p.place.x * .72, y: .95, z: p.place.z * .72, d: 7.2, az: p.place.x * .07, el: .3 } : { x: 0, y: .75, z: 0, d: this.recul(), az: 0, el: .46 }); this.sale = 3;
  }
  /** Avec les coéquipiers, la salle est plus large : la vue d'ensemble recule un peu. */
  recul() { return this.duos ? 13 : 11.2; }
  recentrer() { this.choisi = null; this.choisir(""); this.o.choisir(""); }

  // ------------------------------------------------------------------ souris, doigt, molette
  gestes() {
    const t = this.toile, rayon = new THREE.Raycaster(), v = new THREE.Vector2(); let pris = null;
    const sous = e => { const r = t.getBoundingClientRect(); v.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2); rayon.setFromCamera(v, this.camera); return rayon.intersectObjects([this.zoneCoeur, ...[...this.postes.values()].flatMap(p => p.second.visible ? [p.zone, p.zone2] : [p.zone])])[0]?.object.userData.id || ""; };
    t.addEventListener("pointerdown", e => { pris = { x: e.clientX, y: e.clientY, az: this.but.az, el: this.but.el, bouge: false }; t.setPointerCapture(e.pointerId); });
    t.addEventListener("pointermove", e => {
      if (!pris) { t.style.cursor = sous(e) ? "pointer" : "grab"; return; }
      const dx = e.clientX - pris.x, dy = e.clientY - pris.y; if (Math.hypot(dx, dy) > 5) pris.bouge = true;
      if (pris.bouge) { t.style.cursor = "grabbing"; this.but.az = pris.az - dx * .006; this.but.el = borne(pris.el + dy * .004, .08, 1.35); this.sale = 3; }
    });
    const fin = e => { if (pris && !pris.bouge && e.type === "pointerup") this.o.choisir(sous(e)); pris = null; t.style.cursor = "grab"; };
    t.addEventListener("pointerup", fin); t.addEventListener("pointercancel", fin); t.addEventListener("dblclick", () => this.recentrer());
    t.addEventListener("wheel", e => { e.preventDefault(); this.but.d = borne(this.but.d * Math.exp(e.deltaY * .0009), 4.5, 17); this.sale = 3; }, { passive: false });
    t.addEventListener("webglcontextlost", e => { e.preventDefault(); this.o.perdu?.(); });
  }

  // ------------------------------------------------------------------ dessin
  /** Les lueurs : si le PC ne suit pas, elles partent en premier (voir mesurer). */
  async effets() {
    try {
      const [a, b, c] = await Promise.all(["EffectComposer", "RenderPass", "UnrealBloomPass"].map(n => import(`./vendor/three-effets/${n}.js`)));
      const cible = new THREE.WebGLRenderTarget(4, 4, { samples: 4, type: THREE.HalfFloatType }); this.fx = new a.EffectComposer(this.rendu, cible); this.fx.addPass(new b.RenderPass(this.scene, this.camera)); this.fx.addPass(new c.UnrealBloomPass(new THREE.Vector2(4, 4), .42, .5, .32)); this.taille();
    } catch (e) { this.fx = null; }                                            // sans lueurs, la scène reste complète
  }
  taille() {
    const l = this.toile.clientWidth, h = this.toile.clientHeight; if (!l || !h) return;
    const dpr = Math.min(devicePixelRatio || 1, this.eco || this.niveau > 1 ? 1 : 1.75); this.rendu.setPixelRatio(dpr); this.rendu.setSize(l, h, false); this.fx?.setPixelRatio(dpr); this.fx?.setSize(l, h);
    if (this.uE) this.uE.value = h * dpr * .055; this.sale = 3;
  }
  mesurer(ms) {
    if (ms > 250 || this.eco) return; this.moyenne += (ms - this.moyenne) * .04;
    if (++this.images < 90 || this.moyenne < 38) return; this.images = 0; this.moyenne = 16;
    if (++this.niveau <= 2) this.taille(); else economie.rame();                // d'abord sans lueurs, puis moins fin, puis sans animation
  }
  activer(oui) { if (oui === this.actif) return; this.actif = oui; if (oui) { this.avant = performance.now(); this.sale = 3; planifier(this.boucle, 16); } }
  boucle(maintenant) {
    if (!this.actif) return; if (!this.o.visible()) { this.actif = false; return; }
    const ms = Math.max(0, maintenant - this.avant), dt = Math.min(.05, ms / 1000); this.avant = maintenant; this.mesurer(ms);
    if (!this.eco) this.t += dt; const bouge = this.avancer(this.eco ? 1 : dt);
    if (!this.eco || this.sale > 0 || bouge) { this.dessiner(); this.sale--; }
    planifier(this.boucle, this.eco ? 120 : 16);
  }
  avancer(dt) {
    const t = this.t, n = this.cam, b = this.but; let ecart = 0; this.uT.value = t; if (this.ouverture < 1) this.ouverture = Math.min(1, this.ouverture + dt / 1.9);
    for (const k in n) { const v = vers(n[k], b[k], dt, 4.2); ecart += Math.abs(v - n[k]); n[k] = v; } for (const k in this.marge) { const v = vers(this.margeVue[k], this.marge[k], dt, 5); ecart += Math.abs(v - this.margeVue[k]) * .01; this.margeVue[k] = v; }
    const actifs = [...this.postes.values()].some(p => p.etat !== "libre"), force = this.phase ? 1 : actifs ? .35 : 0; this.elan = vers(this.elan || 0, force, dt, 3);
    this.uSol.uBalai.value = this.phase && !this.eco ? this.elan : Math.max(0, this.uSol.uBalai.value - dt * 1.5); this.uSol.uOuvre.value = 1 + 14 * lisse(this.ouverture * 1.3); this.coeur.scale.setScalar(.2 + .8 * lisse(this.ouverture * 2)); for (const f of this.anime) f(t, this.elan); this.lampe.intensity = (this.uClair.value ? 3 : 8) * (1 + this.elan * .35);
    for (const p of this.postes.values()) {
      if (p.second.visible) { p.uS.value = vers(p.uS.value, p.travailSecond ? 1 : .4, dt, 4); if (!this.eco) p.joyau.rotation.set(t * .3, t * (p.travailSecond ? 2.4 : .5), 0); }
      const vif = p.etat === "travaille", alerte = p.etat === "oui" || p.etat === "pause", la = lisse(this.ouverture * 2.6 - .7 - p.i * .16), choix = this.choisi === p.id;
      p.force = vers(p.force, vif ? 1 : alerte ? .4 : 0, dt, 4); p.avanceVue = vers(p.avanceVue, p.avance, dt, 3); p.uP.value = vif ? .25 : p.avanceVue; p.arc.rotation.z = vif && !this.eco ? -t * 1.6 : 0; const bat = alerte && !this.eco ? .55 + .45 * Math.sin(t * (p.etat === "oui" ? 5 : 2)) : 1;
      if (alerte) teinte(AMBRE, p.uAnneau.value); else if (p.ton === "echec") teinte(ROUGE, p.uAnneau.value); else p.uAnneau.value.copy(p.uC.value); if (alerte) p.uAnneau.value.multiplyScalar(this.uClair.value ? 1 : bat); if (p.etat === "oui") p.uP.value = 1;
      p.uO.value = (.5 + p.force * 1.1 + (choix ? .4 : 0)) * la; p.uA.value = p.force * .9; p.g.scale.setScalar(Math.max(.001, la)); p.g.position.y = (1 - la) * -.6;
      p.phase = (p.phase || p.i) + (this.eco ? 0 : dt); p.bouge(p.phase * (1 + p.force * .6), p.force); p.embleme.position.y = HAUT + (this.eco ? 0 : Math.sin(t * 1.1 + p.i) * .035); p.embleme.rotation.y = p.angle + (this.eco ? 0 : Math.sin(t * .5 + p.i * 1.3) * .28);
      const revient = this.phase === "rapport" && this.retour.has(p.id), part = this.phase === "repartition", ouvert = vif || alerte || revient || part;
      p.lien.uO.value = vers(p.lien.uO.value, (ouvert ? 1 : .22) * la, dt, 4); p.lien.uFlux.value = vers(p.lien.uFlux.value, vif || revient ? 1 : part ? .6 : 0, dt, 4); p.lien.uV.value = revient ? -.7 : .6;
      if (p.onde > 0) { p.onde += dt * 1.6; if (p.onde > 1.9 || this.eco) p.onde = 0; } if (p.etat === "oui" && !p.onde && !this.eco) p.onde = .01;
      const s = this.uSol.uP.value[p.i]; s.z = (.1 + p.force * .3 + (choix ? .15 : 0)) * la; s.w = p.onde; this.uSol.uPc.value[p.i].copy(p.etat === "oui" ? p.uAnneau.value : p.uC.value);
    }
    for (const l of this.liens.values()) { l.u.uO.value = vers(l.u.uO.value, l.vif ? 1 : .4, dt, 3); l.u.uFlux.value = vers(l.u.uFlux.value, l.vif ? 1 : 0, dt, 3); }
    this.faits.forEach((f, i) => {
      const a = i * 2.39996 + t * (.16 + .02 * (i % 5)), r = 1.02 + .09 * (i % 7), y = 1.42 + .62 * Math.sin(i * 1.7) + .03 * Math.sin(t + i), k = lisse((t - f.ne) / 1.6), p = this.postes.get(f.id)?.place; this._o.position.set(Math.cos(a) * r, y, Math.sin(a) * r);
      if (k < 1 && p) { this._v.set(p.x, HAUT, p.z); this._o.position.lerpVectors(this._v, this._o.position, k); this._o.position.y += Math.sin(k * Math.PI) * .9; }
      this._o.rotation.set(t + i, t * .7 + i, 0); this._o.scale.setScalar(1 + (1 - k) * 1.4); this._o.updateMatrix(); this.gemmes.setMatrixAt(i, this._o.matrix);
    }); this.gemmes.instanceMatrix.needsUpdate = true;
    return ecart > .002;
  }
  dessiner() {
    const l = this.toile.clientWidth, h = this.toile.clientHeight; if (!l || !h) return; const c = this.cam, m = this.margeVue, libre = Math.max(200, l - m.g - m.d), haut = Math.max(160, h - m.h - m.b);
    // reculer quand la place manque : les six postes restent visibles
    const ratio = Math.max(1, 1.5 / (libre / haut)), d = c.d * Math.min(1.9, ratio * h / haut * .97), az = c.az + (this.eco ? 0 : Math.sin(this.t * .16) * .05), pr = Math.cos(c.el) * d;
    this.camera.position.set(c.x + Math.sin(az) * pr, c.y + Math.sin(c.el) * d, c.z + Math.cos(az) * pr); this.camera.lookAt(c.x, c.y, c.z);
    this.camera.aspect = l / h; this.camera.setViewOffset(l, h, -(m.g - m.d) / 2, -(m.h - m.b) / 2, l, h); this.camera.updateProjectionMatrix(); this.camera.updateMatrixWorld(); this.scene.fog.near = d + 2; this.scene.fog.far = d + 13;
    if (this.fx && !this.eco && !this.niveau && !this.uClair.value) this.fx.render(); else { this.rendu.setRenderTarget(null); this.rendu.render(this.scene, this.camera); }
    for (const p of this.postes.values()) { const fond = p.place.z < 0, choix = x => x.id === this.choisi; this._v.set(p.place.x, fond ? 1.7 : -.05, p.place.z + (fond ? 0 : .75)).project(this.camera); this.o.placer(p.id, (this._v.x + 1) / 2 * l, (1 - this._v.y) / 2 * h, fond, lisse(this.ouverture * 2.6 - .8 - p.i * .16) * (this.choisi && !choix(p) ? .3 : 1)); }
  }
}
