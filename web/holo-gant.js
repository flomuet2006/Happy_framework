// H.A.P.P.Y. — Hologramme : le gant. Des plaques de métal se posent une à une sur ta main filmée, du poignet au bout des doigts, et la suivent.
// Paume ouverte vers la webcam : le réacteur de la paume se charge ; main poussée en avant : il tire.
// Tout est placé d'après les 21 points de la main (MediaPipe) ; l'écran est vu de face, un pixel vaut une unité.
import * as THREE from "./vendor/three.module.min.js";

const DUREE = 1.7, REVENIR = 4000;                        // s pour s'assembler ; ms : une main perdue moins longtemps retrouve son gant déjà mis
const CHARGER = .9, PRET = .96;                           // s pour charger le réacteur de la paume
const ROUGE = 0x9c0b12, OR = 0xd9a441, NOIR = 0x23272e;
const DOIGTS = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]], EPAIS = [.15, .135, .138, .13, .115];
const doux = x => { const k = Math.max(0, Math.min(1, x)); return k * k * (3 - 2 * k); };
const v3 = (x, y, z) => new THREE.Vector3(x, y, z);

/** Une gaine : des anneaux [y, demi-largeur, demi-épaisseur] reliés. La section est un rond un peu carré, comme une plaque pliée. */
export function gaine(anneaux, n = 26, carre = 2.7) {
  const pos = [], uv = [], idx = [], m = anneaux.length;
  anneaux.forEach(([y, a, b], j) => { for (let i = 0; i <= n; i++) { const t = i / n * Math.PI * 2, c = Math.cos(t), s = Math.sin(t), f = (Math.abs(c) ** carre + Math.abs(s) ** carre) ** (-1 / carre); pos.push(c * f * a, y, s * f * b); uv.push(i / n, j / (m - 1)); } });
  for (let j = 0; j < m - 1; j++) for (let i = 0; i < n; i++) { const p = j * (n + 1) + i, q = p + n + 1; idx.push(p, q, p + 1, p + 1, q, q + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
  const N = g.attributes.normal; for (let j = 0; j < m; j++) { const p = j * (n + 1), q = p + n, x = N.getX(p) + N.getX(q), y = N.getY(p) + N.getY(q), z = N.getZ(p) + N.getZ(q), l = Math.hypot(x, y, z) || 1; for (const k of [p, q]) N.setXYZ(k, x / l, y / l, z / l); }      // pas de couture là où le tour se referme
  return g;
}
/** Les lignes de coupe des plaques, dessinées une fois. */
function traits(dessiner, l = 256, h = 256) {
  const t = Object.assign(document.createElement("canvas"), { width: l, height: h }), g = t.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, l, h); g.strokeStyle = "#15181c"; g.lineWidth = 4; g.lineCap = "round"; dessiner(g, l, h);
  const x = new THREE.CanvasTexture(t); x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 4; return x;
}
function halo() {
  const t = Object.assign(document.createElement("canvas"), { width: 256, height: 256 }), g = t.getContext("2d"), d = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  for (const [k, c] of [[0, "rgba(255,255,255,1)"], [.12, "rgba(225,248,255,.9)"], [.28, "rgba(110,205,255,.4)"], [.65, "rgba(50,140,255,.12)"], [1, "rgba(20,90,255,0)"]]) d.addColorStop(k, c); g.fillStyle = d; g.fillRect(0, 0, 256, 256); return new THREE.CanvasTexture(t);
}

/** D'après ses points, tournés vers l'écran : le dos de la main est-il de notre côté ? `cote` : « Right » ou « Left », la vraie main. */
export function repere(P, cote) {
  const a = P[5].clone().sub(P[0]), b = P[17].clone().sub(P[0]), dos = a.cross(b); if (cote === "Left") dos.negate(); if (dos.lengthSq() < 1e-6) dos.set(0, 0, 1);
  const haut = P[9].clone().sub(P[0]).normalize(); dos.sub(haut.clone().multiplyScalar(dos.dot(haut))).normalize(); return { haut, dos, cote: v3(0, 0, 0).crossVectors(haut, dos) };
}
/** Les 21 points, en pixels d'écran (x à droite, y en haut, z vers toi) : la position vient de l'image, la profondeur des mesures en mètres. */
export function placer(m, l, h) {
  const plat = i => [(1 - m.p[i][0]) * l, h - m.p[i][1] * h], w = m.monde; let k = 0;
  if (w) { const d = (i, j) => { const [a, b] = plat(i), [c, e] = plat(j); return [Math.hypot(a - c, b - e), Math.hypot(w[i][0] - w[j][0], w[i][1] - w[j][1])]; }; let s = 0, r = 0; for (const [i, j] of [[0, 9], [0, 5], [0, 17], [5, 17]]) { const [a, b] = d(i, j); s += a; r += b; } k = r > 1e-4 ? s / r : 0; }
  return m.p.map((_, i) => v3(...plat(i), w ? -w[i][2] * k : 0));
}

const QY = v3(0, 1, 0), base = new THREE.Matrix4(), tmp = v3(0, 0, 0);
function orienter(o, axe, dos) { const z = tmp.copy(dos).addScaledVector(axe, -dos.dot(axe)); if (z.lengthSq() < 1e-6) { o.quaternion.setFromUnitVectors(QY, axe); return; } z.normalize(); o.quaternion.setFromRotationMatrix(base.makeBasis(v3(0, 0, 0).crossVectors(axe, z), axe, z)); }

/** @param {{ toile: HTMLCanvasElement, poser?: (x: number, y: number) => void, tirer?: (x: number, y: number, r: number) => void }} o */
export function creerGant({ toile, poser = () => { }, tirer = () => { } }) {
  const G = { actif: false, mains: new Map() }; let R = null, scene, camera, M, geo, ratio = 1;

  function preparer() {
    if (R) return true;
    try { R = new THREE.WebGLRenderer({ canvas: toile, alpha: true, antialias: true }); } catch { return false; }
    R.toneMapping = THREE.ACESFilmicToneMapping; R.toneMappingExposure = 1.1; scene = new THREE.Scene(); camera = new THREE.OrthographicCamera(0, 1, 1, 0, -6000, 6000);
    // les reflets : une pièce sombre, une fenêtre chaude en haut à gauche, un écran froid à droite
    const pm = new THREE.PMREMGenerator(R), e = new THREE.Scene(), plan = (l, h, x, y, z, c, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(l, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); e.add(m); };
    e.add(new THREE.Mesh(new THREE.SphereGeometry(12, 24, 12), new THREE.MeshBasicMaterial({ color: 0x1b2026, side: THREE.BackSide }))); plan(5, 3, -5, 5, 5, 0xfff0dc, 11); plan(2, 7, 6, 1, 3, 0x8fdcff, 7); plan(7, 1, 0, 7, 1, 0xffffff, 8); plan(5, 2, 1, -5, 4, 0xffb060, 1.6);
    scene.environment = pm.fromScene(e, .03).texture; pm.dispose(); const cle = new THREE.DirectionalLight(0xfff1dd, 1.6); cle.position.set(-1, 1.4, 2); scene.add(cle);
    const metal = (color, roughness = .3, plus = {}) => new THREE.MeshStandardMaterial({ color, metalness: .92, roughness, ...plus });
    const phal = traits((g, l, h) => { g.beginPath(); g.moveTo(0, h * .2); g.lineTo(l, h * .2); g.moveTo(0, h * .86); g.lineTo(l, h * .86); g.stroke(); g.lineWidth = 2; for (const x of [.1, .4, .6, .9]) { g.beginPath(); g.moveTo(l * x, h * .2); g.lineTo(l * x, h * .86); g.stroke(); } });
    const dosT = traits((g, l, h) => { const t = p => { g.beginPath(); p.forEach(([x, y], i) => i ? g.lineTo(x * l, y * h) : g.moveTo(x * l, y * h)); g.stroke(); }; t([[.1, 0], [.24, .3], [.24, .62], [.12, 1]]); t([[.9, 0], [.76, .3], [.76, .62], [.88, 1]]); t([[.24, .3], [.5, .2], [.76, .3]]); t([[.24, .62], [.5, .74], [.76, .62]]); g.lineWidth = 2; t([[.5, .74], [.5, 1]]); g.fillStyle = "#15181c"; for (const [x, y] of [[.3, .36], [.7, .36], [.3, .56], [.7, .56]]) { g.beginPath(); g.arc(x * l, y * h, 4, 0, 7); g.fill(); } });
    const bras = traits((g, l, h) => { for (const y of [.12, .2, .78]) { g.beginPath(); g.moveTo(0, h * y); g.lineTo(l, h * y); g.stroke(); } for (const x of [0, .17, .33, .5, .67, .83]) { g.beginPath(); g.moveTo(l * (x + .02), h * .2); g.lineTo(l * (x + .06), h * .5); g.lineTo(l * (x + .02), h * .78); g.stroke(); } });
    M = { rouge: metal(ROUGE, .28, { map: phal }), or: metal(OR, .24, { map: phal }), noir: metal(NOIR, .45), dos: metal(ROUGE, .28, { map: dosT, side: THREE.DoubleSide }), bras: metal(ROUGE, .3, { map: bras, side: THREE.DoubleSide }), cercle: metal(OR, .22), lampe: new THREE.MeshBasicMaterial({ color: 0xbfeeff }), halo: new THREE.SpriteMaterial({ map: halo(), blending: THREE.AdditiveBlending, depthTest: false, transparent: true, toneMapped: false }) };
    geo = { phalange: gaine([[-.02, .78, .78], [.04, .98, .98], [.12, 1.04, 1.04], [.5, 1, 1], [.84, .95, .95], [.9, .84, .84], [1, .78, .78]]), bout: gaine([[-.02, .8, .8], [.05, 1, 1], [.45, .97, .95], [.85, .84, .78], [1.12, .55, .5], [1.24, .02, .02]]), boule: new THREE.SphereGeometry(1, 18, 12),
      noeud: gaine([[-.6, .1, .1], [-.5, .75, .6], [-.2, 1, .95], [.25, 1, .95], [.5, .72, .6], [.6, .1, .1]]), bras: gaine([[-.06, .8, .66], [0, 1, .84], [.1, 1.05, .9], [.14, .98, .83], [.7, 1.16, 1.02], [.76, 1.25, 1.1], [1, 1.28, 1.12]], 40, 2.4), cerceau: new THREE.TorusGeometry(1, .09, 10, 48), disque: new THREE.CircleGeometry(1, 40) };
    return true;
  }
  function fabriquer() {
    const g = new THREE.Group(), pieces = [], piece = (o, ordre, suivre) => { const a = Math.random() * 7; o.userData = { ordre, suivre, loin: v3(Math.cos(a), Math.sin(a), .4), tour: (Math.random() - .5) * 7, pose: false }; g.add(o); pieces.push(o); return o; }, forme = (q, m) => new THREE.Mesh(q, m);
    piece(forme(geo.bras, M.bras), 0, (o, r) => { const axe = r.haut.clone().negate(); o.position.copy(r.P[0]).addScaledVector(axe, r.t * .06); orienter(o, axe, r.dos); o.scale.set(r.t * .44, r.t * 1.5, r.t * .42); });
    piece(forme(geo.cerceau, M.cercle), .1, (o, r) => { o.position.copy(r.P[0]).addScaledVector(r.haut, -r.t * .2); orienter(o, r.dos, r.haut); o.scale.set(r.t * .45, r.t * .37, r.t * .5); });
    // le dos et la paume : une coque tendue entre le poignet et les quatre jointures
    const coque = new THREE.BufferGeometry(), NU = 12, NV = 8, n = (NU + 1) * (NV + 1); coque.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 6), 3)); { const uv = [], idx = []; for (let f = 0; f < 2; f++) for (let j = 0; j <= NV; j++) for (let i = 0; i <= NU; i++) uv.push(i / NU, j / NV); for (let f = 0; f < 2; f++) for (let j = 0; j < NV; j++) for (let i = 0; i < NU; i++) { const p = f * n + j * (NU + 1) + i, q = p + NU + 1; idx.push(...(f ? [p, q, p + 1, p + 1, q, q + 1] : [p, p + 1, q, p + 1, q + 1, q])); } coque.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); coque.setIndex(idx); }
    const main = piece(forme(coque, M.dos), .2, (o, r) => {
      const { P, t, dos } = r, a = coque.attributes.position, bord = P[5].clone().sub(P[17]).multiplyScalar(.27), haut = [P[5].clone().add(bord), P[9], P[13], P[17].clone().sub(bord)], bas = [P[0].clone().addScaledVector(r.large, t * .33), P[0].clone().addScaledVector(r.large, -t * .33)], pouce = P[1].clone().lerp(P[2], .45).addScaledVector(r.large, t * .12), c = P[0].clone().lerp(P[9], .5);
      for (let j = 0; j <= NV; j++) { const v = j / NV; for (let i = 0; i <= NU; i++) {
        const u = i / NU, k = Math.min(2, Math.floor(u * 3)), h = haut[k].clone().lerp(haut[k + 1], u * 3 - k).addScaledVector(r.haut, t * .02), b = bas[0].clone().lerp(bas[1], u), q = b.lerp(h, v); q.lerp(pouce, Math.max(0, 1 - u * 2.2) ** 1.6 * Math.max(0, 1 - Math.abs(v - .42) * 2.4) * .9);
        const e = t * .17 * (Math.max(0, 1 - (2 * u - 1) ** 4)) ** .5 * (.9 + .25 * Math.sin(v * Math.PI)); q.sub(c); for (const f of [0, 1]) { const z = f ? -e * .85 : e, id = f * n + j * (NU + 1) + i; a.setXYZ(id, q.x + dos.x * z, q.y + dos.y * z, q.z + dos.z * z); } } }
      a.needsUpdate = true; coque.computeVertexNormals(); coque.computeBoundingSphere(); o.position.copy(c); o.quaternion.identity(); o.scale.setScalar(1); }); main.frustumCulled = false;
    DOIGTS.forEach((d, k) => {
      for (let s = 0; s < 3; s++) { const ordre = .34 + s * .16 + k * .025; 
        piece(forme(s === 2 ? geo.bout : geo.phalange, s === 1 ? M.or : M.rouge), ordre, (o, r) => { const A = r.P[d[s]], B = r.P[d[s + 1]], axe = B.clone().sub(A), l = axe.length() || 1, e = r.t * EPAIS[k] * (k || s ? 1 - s * .08 : 1.45); axe.divideScalar(l); o.position.copy(A); orienter(o, axe, r.dos); o.scale.set(e, l, e); }); }
      for (const s of k ? [1, 2] : [1, 2]) piece(forme(geo.boule, M.noir), .34 + s * .16 + k * .025, (o, r) => { o.position.copy(r.P[d[s]]); o.quaternion.identity(); o.scale.setScalar(r.t * EPAIS[k] * .96); });
      if (k) piece(forme(geo.noeud, M.cercle), .3 + k * .025, (o, r) => { const A = r.P[d[0]], axe = r.P[d[1]].clone().sub(A).normalize().add(r.haut).normalize(); o.position.copy(A).addScaledVector(r.dos, r.t * .11); orienter(o, axe, r.dos); o.scale.set(r.t * .12, r.t * .25, r.t * .075); });
    });
    // le réacteur de la paume
    const centre = (o, r, z) => { o.position.copy(r.P[0]).lerp(r.P[9], .56).addScaledVector(r.large, r.t * .02).addScaledVector(r.dos, -r.t * z); orienter(o, r.haut, r.dos.clone().negate()); };
    piece(forme(geo.disque, M.noir), .8, (o, r) => { centre(o, r, .168); o.scale.setScalar(r.t * .235); }); piece(forme(geo.cerceau, M.cercle), .84, (o, r) => { centre(o, r, .17); o.scale.setScalar(r.t * .215); });
    const lampe = piece(forme(geo.disque, M.lampe.clone()), .88, (o, r) => { centre(o, r, .18); o.scale.setScalar(r.t * .165); }), lueur = new THREE.Sprite(M.halo.clone()); lueur.visible = false; lueur.renderOrder = 5; g.add(lueur); scene.add(g);
    return { g, pieces, lampe, lueur, coque, k: 0, charge: 0, tir: 0, P: null, vu: 0, tailles: [] };
  }
  function jeter(h) { scene.remove(h.g); h.coque.dispose(); h.lampe.material.dispose(); h.lueur.material.dispose(); }

  G.mettre = oui => { if (oui && !preparer()) return false; if (oui && !G.actif) { for (const h of G.mains.values()) h.k = Math.min(h.k, 0); } G.actif = oui; return true; };
  /** Les mains vues dans cette image : { cle, p, monde, cote, ouverte }. */
  G.voir = (liste, t = performance.now()) => {
    if (!G.actif) return;
    for (const m of liste.slice(0, 2)) {
      if (!m.p || m.sure === false && !G.mains.has(m.cle)) continue;
      let h = G.mains.get(m.cle); if (!h) { const ancien = [...G.mains].find(([cle, x]) => x.cote === m.cote && t - x.vu < REVENIR && !liste.some(q => q.cle === cle)); if (ancien) { G.mains.delete(ancien[0]); h = ancien[1]; h.P = null; } else h = fabriquer(); G.mains.set(m.cle, h); }
      h.vers = placer(m, innerWidth, innerHeight); h.vu = t; h.ouverte = m.ouverte; if (h.vote == null || m.cote === h.cote) h.vote = Math.min(6, (h.vote || 0) + 1); else if (--h.vote <= 0) { h.cote = m.cote; h.vote = 1; } h.cote ||= m.cote;
      const P = h.vers, t2 = Math.max(P[0].distanceTo(P[9]), 1.1 * P[5].distanceTo(P[17])); h.tailles.push([t, t2]); while (h.tailles[0][0] < t - 350) h.tailles.shift();
      if (h.charge > PRET && h.tailles.length > 2 && t2 > h.tailles[0][1] * 1.16) G.tirer(h);                 // la main poussée vers la webcam grandit
    }
  };
  G.tirer = h => { const l = h ? [h] : [...G.mains.values()].filter(h => h.charge > .5); for (const h of l) { h.tir = 1; h.charge = .15; tirer(h.lampe.position.x, innerHeight - h.lampe.position.y, h.t); } return l.length > 0; };
  /** Les lumières que le gant jette sur l'image. */
  G.lampes = () => [...G.mains.values()].filter(h => h.g.visible && h.charge + h.tir > .1).map(h => ({ x: h.lampe.position.x, y: innerHeight - h.lampe.position.y, r: h.t * (1.4 + 3 * h.tir), force: Math.min(1, h.charge * .75 + h.tir) }));
  let dessine = false;
  G.animer = (dt, t = performance.now()) => {
    if (!R) return; let vivant = false;
    for (const [cle, h] of G.mains) {
      const la = t - h.vu < 220; h.g.visible = la && !!h.vers; if (t - h.vu > REVENIR || (!G.actif && h.k <= 0)) { jeter(h); G.mains.delete(cle); continue; } if (!h.g.visible) continue;
      vivant = true; const a = 1 - Math.exp(-dt * 30); if (!h.P) h.P = h.vers.map(p => p.clone()); else h.P.forEach((p, i) => p.lerp(h.vers[i], a));
      h.k = Math.max(0, Math.min(1, h.k + (G.actif ? dt : -dt * 1.6) / DUREE)); const P = h.P, r = { P, ...repere(P, h.cote) }; r.large = P[5].clone().sub(P[17]).normalize(); r.t = h.t = Math.max(P[0].distanceTo(P[9]), 1.1 * P[5].distanceTo(P[17]));
      for (const o of h.pieces) { const u = o.userData, e = doux((h.k * 1.3 - u.ordre) / .3), f = 1 - e; o.visible = e > .01; u.suivre(o, r); if (f > 0) { o.position.addScaledVector(u.loin, r.t * 2.6 * f * f); o.scale.multiplyScalar(.35 + .65 * e); o.rotateY(u.tour * f); o.rotateZ(u.tour * .6 * f); } if (e >= 1 && !u.pose) { u.pose = true; if (o.material !== M.noir) poser(o.position.x, innerHeight - o.position.y); } else if (e < .9) u.pose = false; }
      // le réacteur : la paume, ouverte, nous regarde
      const paume = -r.dos.z; h.charge = h.ouverte && paume > .35 && h.k >= 1 ? Math.min(1, h.charge + dt / CHARGER) : Math.max(0, h.charge - dt * 2.2); h.tir = Math.max(0, h.tir - dt * 2.4);
      const f = Math.min(1.6, h.charge * (.92 + .08 * Math.sin(t / 38)) + h.tir * 1.4); h.lampe.material.color.setRGB(.12 + f * .9, .3 + f * .9, .42 + f * .9); h.lueur.visible = paume > .15 && f > .03; h.lueur.position.copy(h.lampe.position).addScaledVector(r.dos, -r.t * .1); h.lueur.scale.setScalar(r.t * (.4 + f * 1.25 + h.tir * 3.5)); h.lueur.material.opacity = Math.min(1, f * 1.1) * Math.min(1, paume * 2);
    }
    if (!vivant) { if (dessine) { R.clear(); dessine = false; toile.hidden = true; } return; }
    toile.hidden = false; const q = Math.min(devicePixelRatio || 1, 1.5) * ratio; if (toile.width !== Math.round(innerWidth * q) || toile.height !== Math.round(innerHeight * q)) { R.setPixelRatio(q); R.setSize(innerWidth, innerHeight, false); camera.right = innerWidth; camera.top = innerHeight; camera.updateProjectionMatrix(); }
    R.render(scene, camera); dessine = true;
  };
  G.calmer = oui => { ratio = oui ? .6 : 1; };
  return G;
}
