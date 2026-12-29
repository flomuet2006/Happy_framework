// H.A.P.P.Y. -- la maison en 3D, vue de dessus : des pièces, et dedans les vrais appareils avec leur vrai état.
// Cette scène ne décide rien : maison.js lui donne l'état (maj), elle le montre, dit où écrire les noms (placer) et ce qui est touché.
//   lampe allumée : elle éclaire sa pièce ; télé allumée : son écran vit et colore le sol ; PS5 allumée : son liseré ; volet : baissé ou levé.
// Unités : un mètre = 1. Mode Économie : aucune animation, une image seulement quand quelque chose change.
import * as THREE from "./vendor/three.module.min.js";
import { economie, planifier } from "./economie.js";
import { borne, lisse, vers, teinte, HOLO_V, HOLO_F, PLAN_V } from "./equipe-scene.js";

const MUR = .5, PAS = .5, MINI = 2, MAXI = 9;
const CHAUD = "#ffc27a", MARGE = .45;
const SOL_F = `uniform vec3 uC, uL, uE; uniform vec2 uD; uniform float uT, uClair, uLum, uEcran, uChoix, uO; varying vec2 vP;
  float trait_(float d, float e) { return 1. - smoothstep(0., e, abs(d)); }
  void main() { vec2 e = fwidth(vP) * 1.2, q = abs(fract(vP + .5) - .5); float grille = max(trait_(q.x, e.x), trait_(q.y, e.y)) * .13;
    vec2 b = uD * .5 - abs(vP); float bord = exp(-min(b.x, b.y) * 5.) * (.16 + .3 * uChoix);
    float lampe = exp(-dot(vP, vP) * 1.6 / max(uD.x * uD.y * .25, 1.)) * uLum; vec2 v = vP - vec2(0., uD.y * .5 - .7); float ecran = exp(-dot(v, v) * .55) * uEcran * (.86 + .14 * sin(uT * 2.3));
    float a = grille + bord + .075 + .05 * uChoix; vec3 c = uC * a + uL * lampe * .5 + uE * ecran * .55; float alpha = clamp(a + lampe * .5 + ecran * .55, 0., 1.);
    gl_FragColor = vec4(uClair > .5 ? c / max(alpha, .001) : c, alpha * uO); }`;
const ECRAN_F = `uniform vec3 uC; uniform float uT, uOn, uO; varying vec2 vP;
  void main() { float o = sin(vP.x * 3. + uT * .9) * .5 + sin(vP.y * 5. - uT * .7 + vP.x * 2.) * .5; vec3 c = mix(uC, vec3(1.), .25 + .25 * o); gl_FragColor = vec4(c, (.06 + uOn * (.7 + .2 * o)) * uO); }`;
// des meubles en traits légers, seulement pour reconnaître la pièce : [largeur, hauteur, profondeur, x, z] depuis le centre, en part de la pièce
const MEUBLES = [[/salon|sejour|living/, [[1.7, .26, .7, 0, .2], [2, .52, .16, 0, .3], [.16, .38, .7, -.18, .2], [.16, .38, .7, .18, .2], [.9, .18, .5, 0, -.02]]], [/chambre/, [[1.5, .28, 1.9, 0, .08], [1.6, .6, .08, 0, .46], [.36, .3, .36, .28, .4]]],
  [/cuisine/, [[2.4, .55, .55, 0, .36], [1.1, .5, .7, 0, -.02]]], [/bureau/, [[1.4, .5, .65, 0, .1], [.45, .3, .45, 0, .34]]], [/bain|douche/, [[1.5, .35, .7, 0, .3]]], [/garage/, [[1.7, .6, 2, 0, .02]]]];
const sansAccent = t => String(t).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");

export class SceneMaison {
  /** @param {{ placer: (cle: string, x: number, y: number, vue: number) => void, toucher: (id: string, piece: string) => void, deplacer: (pieces: object[]) => void, visible: () => boolean, perdu: () => void }} o */
  constructor(toile, o) {
    this.toile = toile; this.o = o; this.t = 0; this.pieces = new Map(); this.apps = new Map(); this.matieres = []; this.choisi = ""; this.arrange = false; this.sale = 3;
    this.rendu = new THREE.WebGLRenderer({ canvas: toile, antialias: true, powerPreference: "high-performance" }); this.rendu.outputColorSpace = THREE.LinearSRGBColorSpace;
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(34, 1, .1, 200); this.monde = new THREE.Group(); this.scene.add(this.monde);
    this.cam = { az: .35, el: .92, d: 14, x: 0, z: 0 }; this.but = { ...this.cam }; this.marge = { g: 0, d: 0, h: 0, b: 0 }; this.margeVue = { ...this.marge };
    this.uT = { value: 0 }; this.uClair = { value: 0 }; this.accent = { value: new THREE.Color() }; this.chaud = { value: teinte(CHAUD) }; this.gris = { value: new THREE.Color() };
    this.scene.add(new THREE.HemisphereLight(0xcfe8ff, 0x0a1420, 1.7)); const l = new THREE.DirectionalLight(0xffffff, 1.4); l.position.set(4, 9, 6); this.scene.add(l);
    this.boucle = this.boucle.bind(this); this.niveau = 0; this.moyenne = 16; this.images = 0; this.theme(); this._v = new THREE.Vector3();
    this.vueTaille = new ResizeObserver(() => this.taille()); this.vueTaille.observe(toile);
    new MutationObserver(() => this.theme()).observe(document.documentElement, { attributes: true });
    economie.suivre(oui => { this.eco = oui; this.taille(); }); this.gestes(); this.taille();
  }

  // ------------------------------------------------------------------ matières
  matiere(vs, fs, uniforms) { const m = new THREE.ShaderMaterial({ vertexShader: vs, fragmentShader: fs, uniforms: { uT: this.uT, uClair: this.uClair, uO: { value: 1 }, ...uniforms }, transparent: true, depthWrite: false, side: THREE.DoubleSide }); return this.suivre(m); }
  trait(uC, opacite) { const m = new THREE.LineBasicMaterial({ transparent: true, opacity: opacite, depthWrite: false }); m.color = uC.value; return this.suivre(m); }
  lueur(uC, opacite = 1) { const m = new THREE.MeshBasicMaterial({ transparent: true, opacity: opacite, depthWrite: false }); m.color = uC.value; return this.suivre(m); }
  suivre(m) { m.blending = this.uClair.value ? THREE.NormalBlending : THREE.AdditiveBlending; this.matieres.push(m); return m; }
  plein() { return this._plein ||= new THREE.MeshLambertMaterial({ color: 0x14283a }); }
  blanc() { return this._blanc ||= new THREE.MeshLambertMaterial({ color: 0xdfe8ee }); }
  theme() {
    const cs = getComputedStyle(document.documentElement), clair = document.documentElement.dataset.mode === "clair", lire = (n, d) => cs.getPropertyValue(n).trim() || d;
    this.uClair.value = clair ? 1 : 0; teinte(lire("--accent", "#5ad8ff"), this.accent.value); if (clair) this.accent.value.multiplyScalar(.6); teinte(clair ? "#c47a18" : CHAUD, this.chaud.value); teinte(lire("--muted", "#7d95a8"), this.gris.value);
    this.rendu.setClearColor(teinte(lire("--bg", "#04070d")), 1); this.plein().color.copy(clair ? teinte("#b9c9d6") : teinte("#14283a").lerp(this.accent.value, .1));
    for (const m of this.matieres) { m.blending = clair ? THREE.NormalBlending : THREE.AdditiveBlending; m.needsUpdate = true; } this.sale = 3;
  }
  boite(g, [l, h, p], [x, y, z], uC, voile = .5, arete = .5) {
    const geo = new THREE.BoxGeometry(l, h, p), b = new THREE.Group(); b.position.set(x, y + h / 2, z);
    b.add(new THREE.Mesh(geo, this.matiere(HOLO_V, HOLO_F, { uC, uO: { value: voile } })), new THREE.LineSegments(new THREE.EdgesGeometry(geo), this.trait(uC, arete))); g.add(b); return b;
  }
  /** Un meuble : un volume sombre et ses arêtes, pour laisser la vedette aux appareils. */
  meuble(g, [l, h, p], [x, y, z]) { const geo = new THREE.BoxGeometry(l, h, p), b = new THREE.Group(); b.position.set(x, y + h / 2, z); b.add(new THREE.Mesh(geo, this.plein()), new THREE.LineSegments(new THREE.EdgesGeometry(geo), this.trait(this.accent, .28))); g.add(b); }
  /** Rend la mémoire de la carte graphique : les pièces sont redessinées à chaque changement de taille. */
  vider(g) {
    g.traverse(e => { e.geometry?.dispose(); const m = e.material; if (m && m !== this._plein && m !== this._blanc) { m.dispose(); const i = this.matieres.indexOf(m); if (i >= 0) this.matieres.splice(i, 1); } }); g.removeFromParent();
  }

  // ------------------------------------------------------------------ une pièce
  batir(p) {
    const g = new THREE.Group(), d = { ...p, g, uLum: { value: 0 }, uEcran: { value: 0 }, uChoix: { value: 0 }, lum: 0, ecran: 0 }, { l, p: q } = p; this.monde.add(g);
    const sol = new THREE.Mesh(new THREE.PlaneGeometry(l, q), this.matiere(PLAN_V, SOL_F, { uC: this.accent, uL: this.chaud, uE: this.accent, uD: { value: new THREE.Vector2(l, q) }, uLum: d.uLum, uEcran: d.uEcran, uChoix: d.uChoix })); sol.rotation.x = -Math.PI / 2; sol.userData.piece = p.nom; g.add(sol); d.sol = sol;
    const pts = [[-l / 2, -q / 2], [l / 2, -q / 2], [l / 2, q / 2], [-l / 2, q / 2]], seg = [];
    pts.forEach((a, i) => { const b = pts[(i + 1) % 4]; seg.push(a[0], .01, a[1], b[0], .01, b[1], a[0], MUR, a[1], b[0], MUR, b[1], a[0], 0, a[1], a[0], MUR, a[1]);
      const m = new THREE.Mesh(new THREE.PlaneGeometry(Math.hypot(b[0] - a[0], b[1] - a[1]), MUR), this.matiere(HOLO_V, HOLO_F, { uC: this.accent, uO: { value: .3 } })); m.position.set((a[0] + b[0]) / 2, MUR / 2, (a[1] + b[1]) / 2); m.rotation.y = i % 2 ? Math.PI / 2 : 0; g.add(m); });
    const t = new THREE.BufferGeometry(); t.setAttribute("position", new THREE.Float32BufferAttribute(seg, 3)); g.add(new THREE.LineSegments(t, this.trait(this.accent, .55)));
    for (const [l2, h, p2, x, z] of (MEUBLES.find(([r]) => r.test(sansAccent(p.nom)))?.[1] || [])) if (l2 < l - .8 && p2 < q - .8) this.meuble(g, [l2, h, p2], [x * l, 0, borne(z * q, -q / 2 + p2 / 2 + .1, q / 2 - p2 / 2 - .1)]);
    const coin = new THREE.Mesh(new THREE.BoxGeometry(.42, .16, .42), this.lueur(this.chaud, .9)); coin.position.set(l / 2 - .21, .1, q / 2 - .21); coin.userData.coin = p.nom; coin.visible = this.arrange; g.add(coin); d.coin = coin;
    return d;
  }

  // ------------------------------------------------------------------ un appareil
  objet(a) {
    const g = new THREE.Group(), T = THREE, o = { g, haut: .7, bouge: () => {} }, uC = { value: new T.Color() }; o.uC = uC; o.uOn = { value: 0 };
    const pose = (geo, m, x = 0, y = 0, z = 0) => { const e = new T.Mesh(geo, m); e.position.set(x, y, z); g.add(e); return e; };
    if (a.type === "tele" || a.type === "media_player") {
      pose(new T.BoxGeometry(1.7, .22, .36), this.plein(), 0, .11); pose(new T.BoxGeometry(1.62, .94, .05), this.plein(), 0, .8, -.05); pose(new T.BoxGeometry(.3, .12, .16), this.plein(), 0, .28, -.05);
      pose(new T.PlaneGeometry(1.54, .86), this.matiere(PLAN_V, ECRAN_F, { uC, uOn: o.uOn }), 0, .8, -.02); g.add(new T.LineSegments(new T.EdgesGeometry(new T.BoxGeometry(1.62, .94, .05)).translate(0, .8, -.05), this.trait(uC, .9))); o.haut = 1.35;
    } else if (a.type === "ps5") {
      pose(new T.CylinderGeometry(.17, .19, .04, 32), this.plein(), 0, .02); pose(new T.BoxGeometry(.1, .62, .38), this.plein(), 0, .36);
      for (const s of [-1, 1]) { const c = new T.Shape(); c.moveTo(-.22, -.33); c.quadraticCurveTo(-.27, 0, -.2, .36); c.quadraticCurveTo(.05, .4, .24, .33); c.quadraticCurveTo(.2, 0, .24, -.33); c.closePath(); const f = pose(new T.ExtrudeGeometry(c, { depth: .025, bevelEnabled: false, curveSegments: 10 }), this.blanc(), s * .085 - .0125, .37, 0); f.rotation.y = Math.PI / 2; f.rotation.z = 0; }
      const li = this.lueur(uC, .1); for (const s of [-1, 1]) pose(new T.BoxGeometry(.012, .58, .012), li, s * .058, .37, .195); o.bouge = () => { li.opacity = .12 + .88 * o.uOn.value; }; o.haut = .95;
    } else if (a.type === "light") {
      pose(new T.CylinderGeometry(.13, .16, .04, 24), this.plein(), 0, .02); pose(new T.CylinderGeometry(.014, .014, .75, 8), this.plein(), 0, .4); const m = this.lueur(uC, .3); pose(new T.SphereGeometry(.13, 24, 16), m, 0, .86); const h = this.matiere(HOLO_V, HOLO_F, { uC, uO: { value: .2 } }); pose(new T.SphereGeometry(.26, 24, 16), h, 0, .86);
      o.bouge = () => { m.opacity = .3 + .7 * o.uOn.value; h.uniforms.uO.value = .25 + .75 * o.uOn.value; }; o.haut = 1.2;
    } else if (a.type === "cover") {
      const c = this.boite(g, [1.2, .9, .04], [0, .1, 0], uC, .2, .8); const v = pose(new T.PlaneGeometry(1.14, .86).translate(0, -.43, 0), this.matiere(HOLO_V, HOLO_F, { uC, uO: { value: 1.4 } }), 0, .98, .03); c.name = "cadre"; o.fermeture = v; o.ferme = 1; o.haut = 1.15;
    } else if (a.type === "climate" || a.type === "water_heater" || a.type === "humidifier") {
      for (let i = 0; i < 6; i++) pose(new T.BoxGeometry(.1, .5, .1), this.lueur(uC, .55), (i - 2.5) * .14, .33); o.haut = .8;
    } else if (a.type === "fan" || a.type === "vacuum") {
      pose(new T.CylinderGeometry(.24, .26, .1, 32), this.plein(), 0, .1); const h = new T.Group(); h.position.y = .2; for (let i = 0; i < 3; i++) { const b = new T.Mesh(new T.BoxGeometry(.4, .012, .1).translate(.2, 0, 0), this.lueur(uC, .8)); b.rotation.y = i * 2.094; h.add(b); } g.add(h); o.bouge = dt => { h.rotation.y += dt * 9 * o.uOn.value; }; o.haut = .5;
    } else if (a.type === "sensor") {
      pose(new T.CylinderGeometry(.04, .04, .4, 16), this.lueur(uC, .6), 0, .32); pose(new T.SphereGeometry(.08, 16, 12), this.lueur(uC, .9), 0, .12); o.haut = .75;
    } else {
      this.boite(g, [.32, .32, .16], [0, .14, 0], uC, 1, .9); pose(new T.CircleGeometry(.06, 20), this.lueur(uC, .9), 0, .3, .085); o.haut = .65;
    }
    const z = new T.Mesh(new T.BoxGeometry(Math.max(.7, a.type === "tele" || a.type === "media_player" ? 1.7 : .7), o.haut + .1, .7), new T.MeshBasicMaterial({ visible: false })); z.position.y = o.haut / 2; z.userData.id = a.id; g.add(z); o.zone = z;
    return o;
  }
  /** Où poser chaque appareil : la télé au milieu du mur du fond, la console à côté, le reste le long des murs. */
  ranger(piece, apps) {
    const { l, p } = piece, w = l / 2 - MARGE, q = p / 2 - MARGE, places = [], autres = []; let teles = 0;
    for (const a of apps) { if (a.type === "tele" || a.type === "media_player") places.push([a, (teles++) * 1.9 - (teles > 1 ? 0 : 0), -q + .05, 0]); else if (a.type === "ps5") places.push([a, Math.min(w, 1.5), -q + .05, 0]); else autres.push(a); }
    const n = autres.length, tour = [[-w, -q], [-w, q], [w, q], [w, -q]], murs = tour.slice(1).map((b, i) => [tour[i], b, Math.hypot(b[0] - tour[i][0], b[1] - tour[i][1])]), total = murs.reduce((s, m) => s + m[2], 0);
    autres.forEach((a, i) => { let r = total * (i + .5) / n; for (const [d, f, long] of murs) { if (r <= long) { const k = r / long; places.push([a, d[0] + (f[0] - d[0]) * k, d[1] + (f[1] - d[1]) * k, d[0] === f[0] ? (d[0] < 0 ? Math.PI / 2 : -Math.PI / 2) : Math.PI]); return; } r -= long; } });
    return places;
  }

  // ------------------------------------------------------------------ l'état réel
  maj({ pieces, appareils }) {
    const noms = new Set(pieces.map(p => p.nom)), ids = new Set(appareils.map(a => a.id));
    for (const [n, p] of this.pieces) if (!noms.has(n)) { this.vider(p.g); this.pieces.delete(n); }
    for (const [i, a] of this.apps) if (!ids.has(i)) { this.vider(a.g); this.apps.delete(i); }
    for (const p of pieces) {
      let v = this.pieces.get(p.nom); if (v && (v.l !== p.l || v.p !== p.p)) { this.vider(v.g); this.pieces.delete(p.nom); v = null; }
      if (!v) { v = this.batir(p); this.pieces.set(p.nom, v); } Object.assign(v, { x: p.x, z: p.z }); v.g.position.set(p.x + p.l / 2, 0, p.z + p.p / 2);
    }
    for (const p of this.pieces.values()) {
      const l = appareils.filter(a => a.piece === p.nom); p.ecran = l.some(a => (a.type === "tele" || a.type === "media_player") && a.allume) ? 1 : 0; const lampes = l.filter(a => a.type === "light"); p.lum = lampes.length ? lampes.reduce((s, a) => s + (a.allume ? (a.niveau ?? 100) / 100 : 0), 0) / lampes.length : 0;
      for (const [a, x, z, r] of this.ranger(p, l)) { let o = this.apps.get(a.id); if (!o) { o = this.objet(a); this.apps.set(a.id, o); this.monde.add(o.g); o.uOn.value = a.allume ? 1 : 0; } o.a = a; o.g.position.set(p.g.position.x + x, 0, p.g.position.z + z); o.g.rotation.y = r; o.zone.userData.piece = p.nom; }
    }
    const cle = JSON.stringify(pieces); if (cle !== this._cadre && !this.pris) { this._cadre = cle; this.cadrer(); } this.sale = 4;
  }
  cadrer() {
    const v = [...this.pieces.values()]; if (!v.length) return; const c = v.find(p => p.nom === this.piece), dans = this.arrange || !c ? v : [c];
    const x0 = Math.min(...dans.map(p => p.x)), x1 = Math.max(...dans.map(p => p.x + p.l)), z0 = Math.min(...dans.map(p => p.z)), z1 = Math.max(...dans.map(p => p.z + p.p));
    Object.assign(this.but, { x: (x0 + x1) / 2, z: (z0 + z1) / 2, d: borne(Math.max(x1 - x0, (z1 - z0) * 1.35) * (dans.length > 1 ? 1.62 : 2), 7, 46) }); this.sale = 4;
  }
  reserver(g, d, h, b) { this.marge = { g, d, h, b }; this.sale = 3; }
  choisir(id, piece) { if (id === this.choisi && piece === this.piece) return; const autre = piece !== this.piece; this.choisi = id; this.piece = piece; if (autre) this.cadrer(); this.sale = 4; }
  arranger(oui) { this.arrange = oui; for (const p of this.pieces.values()) p.coin.visible = oui; Object.assign(this.but, oui ? { az: 0, el: 1.3 } : { az: .35, el: .92 }); this.cadrer(); }

  // ------------------------------------------------------------------ souris, doigt, molette
  gestes() {
    const t = this.toile, rayon = new THREE.Raycaster(), v = new THREE.Vector2(), plan = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), pt = new THREE.Vector3();
    const viser = e => { const r = t.getBoundingClientRect(); v.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2); rayon.setFromCamera(v, this.camera); };
    const sous = e => { viser(e); const p = [...this.pieces.values()]; return (rayon.intersectObjects(this.arrange ? p.map(x => x.coin) : [...this.apps.values()].map(a => a.zone))[0] || rayon.intersectObjects(p.map(x => x.sol))[0])?.object.userData || {}; };
    const sol = e => { viser(e); return rayon.ray.intersectPlane(plan, pt) ? { x: pt.x, z: pt.z } : null; }, cran = x => Math.round(x / PAS) * PAS;
    t.addEventListener("pointerdown", e => {
      const u = sous(e), nom = this.arrange && (u.coin || u.piece), p = nom && this.pieces.get(nom), s = p && sol(e);
      this.pris = { x: e.clientX, y: e.clientY, az: this.but.az, el: this.but.el, bouge: false, u, ...(s ? { p, s, coin: !!u.coin, o: { x: p.x, z: p.z, l: p.l, p: p.p } } : {}) }; t.setPointerCapture(e.pointerId);
    });
    t.addEventListener("pointermove", e => {
      const q = this.pris; if (!q) { const u = sous(e); t.style.cursor = u.coin ? "nwse-resize" : u.id || (this.arrange && u.piece) ? "pointer" : "grab"; if (this.survol !== (u.id || "")) { this.survol = u.id || ""; this.sale = 2; } return; }
      const dx = e.clientX - q.x, dy = e.clientY - q.y; if (Math.hypot(dx, dy) > 5) q.bouge = true; if (!q.bouge) return;
      if (q.p) {
        const s = sol(e); if (!s) return; const n = q.p.nom, mx = s.x - q.s.x, mz = s.z - q.s.z;
        const neuf = q.coin ? { ...q.o, l: borne(cran(q.o.l + mx), MINI, MAXI), p: borne(cran(q.o.p + mz), MINI, MAXI) } : { ...q.o, x: borne(cran(q.o.x + mx), -40, 40), z: borne(cran(q.o.z + mz), -40, 40) }, cle = JSON.stringify(neuf);
        if (cle !== q.cle) { q.cle = cle; this.o.deplacer([...this.pieces.values()].map(x => ({ nom: x.nom, ...(x.nom === n ? neuf : { x: x.x, z: x.z, l: x.l, p: x.p }) })), false); }
        return;
      }
      t.style.cursor = "grabbing"; this.but.az = q.az - dx * .006; this.but.el = borne(q.el + dy * .004, .3, 1.45); this.sale = 3;
    });
    const fin = e => { const q = this.pris; this.pris = null; t.style.cursor = "grab"; if (!q || e.type !== "pointerup") return; if (q.p && q.bouge) this.o.deplacer(null, true); else if (!q.bouge) this.o.toucher(q.u.id || "", q.u.piece || q.u.coin || ""); };
    t.addEventListener("pointerup", fin); t.addEventListener("pointercancel", fin); t.addEventListener("dblclick", () => { if (!this.arrange) Object.assign(this.but, { az: .35, el: .92 }); this.cadrer(); });
    t.addEventListener("wheel", e => { e.preventDefault(); this.but.d = borne(this.but.d * Math.exp(e.deltaY * .0009), 4, 60); this.sale = 3; }, { passive: false });
    t.addEventListener("webglcontextlost", e => { e.preventDefault(); this.o.perdu?.(); });
  }

  // ------------------------------------------------------------------ dessin
  taille() { const l = this.toile.clientWidth, h = this.toile.clientHeight; if (!l || !h) return; this.rendu.setPixelRatio(Math.min(devicePixelRatio || 1, this.eco || this.niveau ? 1 : 1.75)); this.rendu.setSize(l, h, false); this.sale = 3; }
  mesurer(ms) { if (ms > 250 || this.eco) return; this.moyenne += (ms - this.moyenne) * .04; if (++this.images < 90 || this.moyenne < 38) return; this.images = 0; this.moyenne = 16; if (++this.niveau <= 1) this.taille(); else economie.rame(); }
  activer(oui) { if (oui === !!this.actif) return; this.actif = oui; if (oui) { this.avant = performance.now(); this.sale = 3; planifier(this.boucle, 16); } }
  boucle(maintenant) {
    if (!this.actif) return; if (!this.o.visible()) { this.actif = false; return; }
    const ms = Math.max(0, maintenant - this.avant), dt = Math.min(.05, ms / 1000); this.avant = maintenant; this.mesurer(ms); if (!this.eco) this.t += dt; const ecart = this.avancer(this.eco ? 1 : dt);
    const vivant = !this.eco && [...this.apps.values()].some(o => o.a.allume); if (vivant || ecart > .002 || this.sale > 0) { this.dessiner(); this.sale--; }
    planifier(this.boucle, this.eco ? 120 : 16);
  }
  avancer(dt) {
    let ecart = 0; const n = this.cam, b = this.but; this.uT.value = this.t; for (const k in n) { const v = vers(n[k], b[k], dt, 4.5); ecart += Math.abs(v - n[k]); n[k] = v; } for (const k in this.marge) { const v = vers(this.margeVue[k], this.marge[k], dt, 5); ecart += Math.abs(v - this.margeVue[k]) * .01; this.margeVue[k] = v; }
    const suivre = (u, but) => { const v = vers(u.value, but, dt, 5); ecart += Math.abs(v - u.value); u.value = v; };
    for (const p of this.pieces.values()) { suivre(p.uLum, p.lum); suivre(p.uEcran, p.ecran); suivre(p.uChoix, p.nom === this.piece ? 1 : 0); }
    for (const o of this.apps.values()) {
      const a = o.a; suivre(o.uOn, a.allume ? 1 : 0); o.uC.value.copy(a.absent || !a.allume && a.type !== "sensor" ? this.gris.value : a.type === "light" ? this.chaud.value : this.accent.value); if (a.id === this.choisi) o.uC.value.lerp(this.accent.value, .6);
      if (o.fermeture) { const f = 1 - (a.ouverture ?? 0) / 100; o.ferme = vers(o.ferme, f, dt, 3); ecart += Math.abs(o.ferme - f) * .05; o.fermeture.scale.y = Math.max(.03, o.ferme); } o.bouge(this.eco ? 0 : dt);
      const s = vers(o.g.scale.x, a.id === this.choisi || a.id === this.survol ? 1.12 : 1, dt, 8); ecart += Math.abs(s - o.g.scale.x); o.g.scale.setScalar(s);
    }
    return ecart;
  }
  dessiner() {
    const l = this.toile.clientWidth, h = this.toile.clientHeight; if (!l || !h) return; const c = this.cam, m = this.margeVue, libre = Math.max(200, l - m.g - m.d), haut = Math.max(160, h - m.h - m.b);
    const d = c.d * Math.max(1, 1.45 / (libre / haut)) * h / haut * .9, pr = Math.cos(c.el) * d; this.camera.position.set(c.x + Math.sin(c.az) * pr, Math.sin(c.el) * d, c.z + Math.cos(c.az) * pr); this.camera.lookAt(c.x, 0, c.z);
    this.camera.aspect = l / h; this.camera.setViewOffset(l, h, -(m.g - m.d) / 2, -(m.h - m.b) / 2, l, h); this.camera.updateProjectionMatrix(); this.camera.updateMatrixWorld(); this.rendu.render(this.scene, this.camera);
    const ecrire = (cle, x, y, z, vue) => { this._v.set(x, y, z).project(this.camera); this.o.placer(cle, (this._v.x + 1) / 2 * l, (1 - this._v.y) / 2 * h, vue); }, peu = this.apps.size <= 8;
    for (const p of this.pieces.values()) ecrire("p:" + p.nom, p.x + p.l / 2, 0, p.z + p.p - .25, !this.piece || this.piece === p.nom || this.arrange ? 1 : .35);
    for (const [id, o] of this.apps) ecrire("a:" + id, o.g.position.x, o.haut, o.g.position.z, !this.arrange && (id === this.choisi || id === this.survol || (this.piece ? o.a.piece === this.piece : peu)) ? 1 : 0);
  }
}
