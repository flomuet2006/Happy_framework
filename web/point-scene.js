// H.A.P.P.Y. — Le dessin du point : les mêmes points de lumière passent d'une forme à l'autre, sur un socle d'anneaux.
import * as THREE from "./vendor/three.module.min.js";
import { economie, planifier } from "./economie.js";
import { fabriquer } from "./point-formes.js";

const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const ORANGE = new THREE.Color("#ff7a1f"), TAU = Math.PI * 2, PASSAGE = .95, BAS = -.95, MONTE = .14;   // le socle monte un peu : la place du grand chiffre
const lisse = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

const COMMUN = `uniform vec3 uCouleur, uOr, uSouciC; uniform float uSouci, uForce;
  vec3 teinte(float eclat, float or_) { vec3 c = mix(mix(uCouleur, uOr, or_), uSouciC, uSouci * (1. - .35 * or_)); return mix(c, vec3(1.), uForce * eclat * eclat * .35); }`;
const POINTS_V = `attribute vec3 aVers; attribute vec4 aEclat; attribute float aHasard, aRetard;
  uniform float uM, uTemps, uTaille, uNiveau, uProfondeur; varying float vE; varying float vOr;
  void main() {
    // un tourbillon : les points se resserrent autour de l'axe, font un tour, et la forme suivante se bâtit de bas en haut (même calcul dans ici())
    float k = clamp(uM * 1.6 - aRetard * .6, 0., 1.); k = k * k * (3. - 2. * k);
    vec3 p = mix(position, aVers, k); float vol = sin(k * 3.14159), a = k * 6.28319;
    p.xz = mat2(cos(a), -sin(a), sin(a), cos(a)) * p.xz * (1. - vol * .45); p.y *= 1. - vol * .3;
    p += .006 * sin(uTemps * (1.2 + aHasard) + aHasard * 40. + vec3(0., 2., 4.));
    vec4 v = modelViewMatrix * vec4(p, 1.); vE = mix(aEclat.x, aEclat.y, k) * (.82 + .18 * sin(uTemps * 2.5 + aHasard * 60.)) + uNiveau * .25 + vol * .3;
    vE *= mix(1., smoothstep(-.75, .35, v.z - modelViewMatrix[3].z), uProfondeur);
    vOr = mix(aEclat.z, aEclat.w, k); gl_Position = projectionMatrix * v; gl_PointSize = uTaille * (.7 + .8 * aHasard) * (1. + uNiveau * .3) / -v.z;
  }`;
const POINTS_F = `${COMMUN} varying float vE; varying float vOr;
  void main() { float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; gl_FragColor = vec4(teinte(vE, vOr), vE * (exp(-d * d * 5.) + (1. - d) * .18)); }`;
const LIGNES_V = `attribute vec2 aE; varying float vE; varying float vOr; varying float vY; uniform float uProfondeur;
  void main() { vec4 v = modelViewMatrix * vec4(position, 1.); vE = aE.x * mix(1., smoothstep(-.75, .35, v.z - modelViewMatrix[3].z), uProfondeur); vOr = aE.y; vY = position.y; gl_Position = projectionMatrix * v; }`;
const LIGNES_F = `${COMMUN} uniform float uVu, uOpacite; varying float vE; varying float vOr; varying float vY;
  void main() { float y = (vY + 1.) / 2.4, bord = uVu - y; if (bord < 0.) discard; float f = exp(-bord * 14.) * (1. - step(1.05, uVu)); gl_FragColor = vec4(teinte(vE + f, vOr), (vE * .75 + f) * uOpacite); }`;

export class ScenePoint {
  constructor(toile) {
    this.toile = toile;
    this.rendu = new THREE.WebGLRenderer({ canvas: toile, alpha: true, antialias: true });
    this.rendu.setPixelRatio(Math.min(devicePixelRatio || 1, economie.actif ? 1 : 1.75));
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(36, 1, .1, 20);
    this.camera.position.set(0, .95, 4.45); this.camera.lookAt(0, .02, 0);
    this.n = economie.actif ? 4500 : 11000; this.m = 1; this.socle = 0; this.vise = 0; this.souci = 0; this.souciVise = 0; this.niveau = 0; this.angle = 0; this.elan = 0; this.pretes = new Map(); this.images = []; this.t = 0; this.traces = [];
    this.u = { uCouleur: { value: new THREE.Color() }, uOr: { value: new THREE.Color() }, uSouciC: { value: ORANGE }, uSouci: { value: 0 }, uForce: { value: 1 }, uTemps: { value: 0 },
      uTaille: { value: 40 }, uNiveau: { value: 0 }, uProfondeur: { value: .5 } };
    this.corps = new THREE.Group(); this.scene.add(this.corps);
    this.theme(); this.poserPoints(); this.poserAnneaux(); this.poserOnde(); this.poserLueur();
    const essai = this.tracer({ p: new Float32Array(6), l: new Float32Array(2), or: new Float32Array(2) }); this.corps.add(essai.o);
    this.rendu.compile(this.scene, this.camera); this.corps.remove(essai.o); essai.o.geometry.dispose();      // les programmes sont prêts avant le premier sujet
    this.voir = new ResizeObserver(() => this.taille()); this.voir.observe(toile); this.taille();
    this.suivreTheme = new MutationObserver(() => { this.theme(); }); this.suivreTheme.observe(document.documentElement, { attributes: true });
    this.actif = true; this.avant = performance.now(); this.boucle = this.boucle.bind(this); this.boucle(this.avant);
  }
  theme() {
    const cs = getComputedStyle(document.documentElement), clair = document.documentElement.dataset.mode === "clair";
    this.u.uCouleur.value.setStyle(cs.getPropertyValue("--accent").trim() || "#5ad8ff", THREE.LinearSRGBColorSpace);
    this.u.uOr.value.setStyle(cs.getPropertyValue("--gold").trim() || "#ffc247", THREE.LinearSRGBColorSpace);
    ORANGE.setStyle(clair ? "#b84a00" : "#ff7a1f", THREE.LinearSRGBColorSpace);
    this.u.uForce.value = clair ? 0 : 1;                              // fond clair : à l'encre, sans lumière qui s'ajoute
    this.fusion = clair ? THREE.NormalBlending : THREE.AdditiveBlending;
    this.scene.traverse(o => { if (o.material) { o.material.blending = this.fusion; o.material.needsUpdate = true; } });
  }
  matiere(v, f, propres) { return new THREE.ShaderMaterial({ vertexShader: v, fragmentShader: f, uniforms: { ...this.u, ...propres }, transparent: true, depthWrite: false, depthTest: false, blending: this.fusion }); }
  poserPoints() {
    const f = fabriquer("noyau", null, this.n), g = new THREE.BufferGeometry(), e = new Float32Array(this.n * 4);
    for (let i = 0; i < this.n; i++) { e[i * 4] = e[i * 4 + 1] = f.l[i]; e[i * 4 + 2] = e[i * 4 + 3] = f.or[i]; }
    g.setAttribute("position", new THREE.BufferAttribute(f.p.slice(), 3)); g.setAttribute("aVers", new THREE.BufferAttribute(f.p, 3)); g.setAttribute("aEclat", new THREE.BufferAttribute(e, 4));
    g.setAttribute("aHasard", new THREE.BufferAttribute(Float32Array.from({ length: this.n }, Math.random), 1));
    g.setAttribute("aRetard", new THREE.BufferAttribute(new Float32Array(this.n), 1));
    this.uM = { value: 1 }; this.points = new THREE.Points(g, this.matiere(POINTS_V, POINTS_F, { uM: this.uM })); this.points.frustumCulled = false; this.corps.add(this.points); this.forme = f;
  }
  poserAnneaux() {
    this.anneaux = new THREE.Group(); this.scene.add(this.anneaux);
    this.uAnneaux = { value: 0 };
    for (let k = 0; k < 8; k++) {
      const r = .5 + k * .1, large = k === 6 ? .035 : k % 3 === 0 ? .016 : .006, p = [], e = [], morceaux = k === 6 ? 40 : 6 + k * 3;
      for (let i = 0; i < morceaux; i++) {
        if (k !== 0 && Math.random() < .2) continue;
        const a0 = i / morceaux * TAU, a1 = a0 + TAU / morceaux * (k === 0 ? 1 : k === 6 ? .72 : .5 + Math.random() * .5), pas = Math.ceil((a1 - a0) / .06), v = k === 6 ? .35 + Math.random() * .65 : .3 + Math.random() * .4, or = k === 6 && i % 13 < 4 ? 1 : 0;
        for (let j = 0; j < pas; j++) { const x = a0 + (a1 - a0) * j / pas, y = a0 + (a1 - a0) * (j + 1) / pas, q = [[x, r], [y, r], [y, r + large], [x, r], [y, r + large], [x, r + large]]; for (const [a, d] of q) { p.push(Math.cos(a) * d, Math.sin(a) * d, 0); e.push(v, or); } }
      }
      const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); g.setAttribute("aE", new THREE.Float32BufferAttribute(e, 2));
      const m = this.matiere(LIGNES_V, LIGNES_F, { uVu: { value: 9 }, uOpacite: this.uAnneaux, uProfondeur: { value: 0 } }); m.side = THREE.DoubleSide;
      const anneau = new THREE.Mesh(g, m); anneau.userData.v = (k % 2 ? -1 : 1) * (.12 + (7 - k) * .03); this.anneaux.add(anneau);
    }
  }
  /** Une onde part du socle à chaque changement de forme. */
  poserOnde() {
    this.onde = new THREE.Mesh(new THREE.RingGeometry(.975, 1, 96), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false, depthTest: false, blending: this.fusion, side: THREE.DoubleSide, toneMapped: false }));
    this.anneaux.add(this.onde); this.tOnde = 9;
  }
  poserLueur() {
    const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
    g.addColorStop(0, "rgba(255,255,255,1)"); g.addColorStop(.25, "rgba(255,255,255,.35)"); g.addColorStop(1, "rgba(255,255,255,0)"); x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    const map = new THREE.CanvasTexture(c), faire = (l, h) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(l, h), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, depthTest: false, blending: this.fusion, toneMapped: false })); this.scene.add(m); return m; };
    this.lueur = faire(2.6, 2.6); this.coeur = faire(.9, .9); this.nappe = faire(3, 3);
  }
  taille() {
    const l = this.toile.clientWidth, h = this.toile.clientHeight; if (!l || !h) return;
    this.rendu.setSize(l, h, false); this.camera.aspect = l / h; this.camera.fov = l < h ? 2 * Math.atan(Math.tan(18 * Math.PI / 180) * h / l) * 180 / Math.PI : 36; this.camera.updateProjectionMatrix();
    this.u.uTaille.value = h * this.rendu.getPixelRatio() / 26;
  }
  tracer(l) {
    const lg = new THREE.BufferGeometry(), a = new Float32Array(l.l.length * 2); l.l.forEach((x, i) => { a[i * 2] = x; a[i * 2 + 1] = l.or[i]; });
    lg.setAttribute("position", new THREE.BufferAttribute(l.p, 3)); lg.setAttribute("aE", new THREE.BufferAttribute(a, 2));
    const vu = { value: calme ? 9 : -.2 }, op = { value: 1 }, o = new THREE.LineSegments(lg, this.matiere(LIGNES_V, LIGNES_F, { uVu: vu, uOpacite: op })); o.frustumCulled = false;
    return { o, vu, op, part: false };
  }
  /** Calcule une forme d'avance, quand la page a le temps : le changement lui-même ne coûte presque rien. */
  preparer(nom, donnees) {
    if (this.pretes.has(nom)) return;
    this.pretes.set(nom, null);
    (window.requestIdleCallback || setTimeout)(() => { if (this.actif && !this.pretes.get(nom)) this.pretes.set(nom, this.mouler(nom, donnees)); });
  }
  mouler(nom, donnees) {
    const f = fabriquer(nom, donnees, this.n), h = this.points.geometry.attributes.aHasard.array; f.retard = new Float32Array(this.n);
    for (let i = 0; i < this.n; i++) f.retard[i] = .65 * Math.max(0, Math.min(1, (f.p[i * 3 + 1] + .9) / 1.8)) + .35 * h[i];
    return f;
  }
  /** Où est chaque point en ce moment, tourbillon compris (le même calcul que POINTS_V). */
  ici(g) {
    const de = g.attributes.position.array, vers = g.attributes.aVers.array, e = g.attributes.aEclat.array, retard = g.attributes.aRetard.array;
    for (let i = 0; i < this.n; i++) {
      const k = lisse(this.m * 1.6 - retard[i] * .6), j = i * 3, q = i * 4, vol = Math.sin(k * Math.PI), a = k * TAU, c = Math.cos(a), s = Math.sin(a), r = 1 - vol * .45;
      const x = de[j] + (vers[j] - de[j]) * k, y = de[j + 1] + (vers[j + 1] - de[j + 1]) * k, z = de[j + 2] + (vers[j + 2] - de[j + 2]) * k;
      de[j] = (c * x + s * z) * r; de[j + 1] = y * (1 - vol * .3); de[j + 2] = (c * z - s * x) * r;
      e[q] += (e[q + 1] - e[q]) * k; e[q + 2] += (e[q + 3] - e[q + 2]) * k;
    }
  }
  /** La forme suivante. Les points partent de l'endroit exact où ils sont, même au milieu d'un passage. */
  devenir(nom, donnees, souci = false) {
    const g = this.points.geometry, { position: de, aVers: vers, aEclat: e, aRetard: retard } = g.attributes, f = this.pretes.get(nom) || this.mouler(nom, donnees);
    this.pretes.set(nom, f);
    this.ici(g);
    const angle = f.angle || 0, tour = this.corps.rotation.y - (angle + (f.balance || 0) * Math.sin(-.35)), c = Math.cos(tour), s = Math.sin(tour);
    for (let i = 0; i < this.n; i++) {
      const j = i * 3, x = de.array[j], z = de.array[j + 2]; de.array[j] = x * c + z * s; de.array[j + 2] = z * c - x * s;
      e.array[i * 4 + 1] = f.l[i]; e.array[i * 4 + 3] = f.or[i];
    }
    vers.array.set(f.p); retard.array.set(f.retard); de.needsUpdate = vers.needsUpdate = e.needsUpdate = retard.needsUpdate = true;
    for (const t of this.traces) { t.part = true; t.o.rotation.y += tour; }                  // les anciens traits s'effacent sans sauter
    this.corps.rotation.y -= tour;
    this.m = calme ? 1 : 0; this.forme = f; this.angle = angle; this.tDebut = this.t; this.vise = f.socle; this.souciVise = souci ? 1 : 0; this.nom = nom;
    this.elan = calme ? 0 : 1; this.tOnde = calme ? 9 : 0;
    if (f.lignes) { const t = this.tracer(f.lignes); this.corps.add(t.o); this.traces.push(t); }
  }
  avancer(dt) {
    this.t += dt; const suit = v => 1 - Math.exp(-dt * v);
    this.m = Math.min(1, this.m + dt / PASSAGE); this.uM.value = this.m; this.u.uTemps.value = this.t;
    this.elan *= Math.exp(-dt * 2.4); this.camera.position.z = 4.45 + .3 * this.elan * (1 - this.elan) * 2;
    this.socle += (this.vise - this.socle) * (calme ? 1 : suit(3.6)); this.souci += (this.souciVise - this.souci) * (calme ? 1 : suit(4)); this.u.uSouci.value = this.souci; this.scene.position.y = MONTE * this.socle;
    this.u.uNiveau.value += (this.niveau - this.u.uNiveau.value) * suit(9); const n = this.u.uNiveau.value;
    const f = this.forme, vie = this.t - (this.tDebut || 0);
    this.corps.rotation.y = calme ? this.angle : f.balance ? this.angle + f.balance * Math.sin(vie * .55 - .35) : this.angle + (f.tourne || 0) * vie;
    this.u.uProfondeur.value += ((f.profondeur ? 1 : .45) - this.u.uProfondeur.value) * suit(4);
    this.anneaux.rotation.x = -Math.PI / 2 * this.socle; this.anneaux.position.y = BAS * this.socle; this.uAnneaux.value += ((this.nom ? 1 : .55) - this.uAnneaux.value) * suit(2);
    if (!calme) for (const a of this.anneaux.children) a.rotation.z += dt * (a.userData.v || 0) * (1 + n * 2 + this.souci * 2 + this.elan * 9);
    this.traces = this.traces.filter(t => {
      t.vu.value += dt * 1.6; if (t.part) t.op.value -= dt * 4;
      if (t.op.value > 0) return true; this.corps.remove(t.o); t.o.geometry.dispose(); t.o.material.dispose(); return false;
    });
    const teinte = this.u.uCouleur.value.clone().lerp(ORANGE, this.souci), fort = this.u.uForce.value, bat = 1 + .12 * Math.sin(this.t * (2 + this.souci * 4));
    this.tOnde += dt; const onde = Math.min(1, this.tOnde / .85); this.onde.scale.setScalar(.35 + 1.15 * (1 - Math.pow(1 - onde, 3)));
    this.onde.material.color.copy(teinte); this.onde.material.opacity = .9 * (1 - onde) * (1 - onde);
    this.lueur.material.color.copy(teinte); this.lueur.material.opacity = (fort ? .2 : .1) * (1 + n) * (1 - .35 * this.socle); this.lueur.lookAt(this.camera.position);
    this.coeur.material.color.copy(this.u.uOr.value).lerp(ORANGE, this.souci); this.coeur.material.opacity = (fort ? .85 : .4) * (1 - this.socle) * bat; this.coeur.scale.setScalar((1 + n * .5) * bat); this.coeur.lookAt(this.camera.position);
    this.nappe.material.color.copy(teinte); this.nappe.material.opacity = (fort ? .42 : .12) * this.socle * (1 + n * .6 + this.elan * .9); this.nappe.rotation.x = -Math.PI / 2; this.nappe.position.y = BAS;
  }
  dessiner() { this.rendu.render(this.scene, this.camera); }
  boucle(t) {
    if (!this.actif) return;
    planifier(this.boucle, economie.actif && this.elan < .05 ? 33 : 16, !document.hidden);
    const dt = Math.min(.05, Math.max(0, (t - this.avant) / 1000)); this.avant = t;
    this.doser(dt);
    if (!document.hidden) { this.avancer(dt); this.dessiner(); }
  }
  /** Le PC ne suit pas (moins de 45 images/s) : une image moins fine, puis moins de points, plutôt que des saccades. */
  doser(dt) {
    if (economie.actif || document.hidden) { this.images.length = 0; return; }
    this.images.push(dt); if (this.images.length < 45) return;
    const moyenne = this.images.reduce((a, b) => a + b) / this.images.length; this.images.length = 0;
    if (moyenne < 1 / 45) return;
    if (this.rendu.getPixelRatio() > 1) { this.rendu.setPixelRatio(1); this.taille(); } else this.points.geometry.setDrawRange(0, Math.round(this.n * .55));
  }
  /** Le bord du socle (ou de l'anneau) du côté `sens` (-1 à gauche, 1 à droite), en pixels dans la toile. */
  bord(sens, socle) {
    const v = new THREE.Vector3(1.2 * sens, socle ? BAS + MONTE : 0, 0).project(this.camera); return [(v.x + 1) / 2 * this.toile.clientWidth, (1 - v.y) / 2 * this.toile.clientHeight];
  }
  fermer() {
    this.actif = false; this.voir.disconnect(); this.suivreTheme.disconnect();
    this.scene.traverse(o => { o.geometry?.dispose(); o.material?.map?.dispose(); o.material?.dispose(); }); this.rendu.dispose(); this.rendu.forceContextLoss();
  }
}
