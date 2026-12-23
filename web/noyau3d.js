// Noyau HAPPY en 3D : coque de filaments dorés, arcs orbitaux et cœur incandescent.
import * as THREE from "./vendor/three.module.min.js";

const TAU = Math.PI * 2;
const borne = (v, min = 0, max = 1) => Math.max(min, Math.min(max, v));
const sortie = v => 1 - Math.pow(1 - borne(v), 3);
export const COULEUR_NOYAU = [255, 170, 56];
const COULEUR_ERREUR = [255, 82, 64];
const ENCRE = new THREE.Color(0.46, 0.27, 0.12);          // sur fond clair : l'or devient un brun orangé

export class NoyauDemarrage {
  constructor(canvas, opts = {}) {
    this.canvas = canvas;
    this.ok = false;
    this.vivant = !!opts.vivant;
    this.o = opts;
    this.hud = opts.hud !== false;
    this.onProgres = opts.onProgres || null;
    this.calme = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
    this.cible = this.vivant ? 1 : 0;
    this.valeur = this.vivant ? 1 : 0;
    this.pctAffiche = -1;
    this.tPret = null;
    this.enErreur = false;
    this.actif = true;
    this.etat = "veille";
    this.niveau = 0;
    this.tOnde = -1e9;
    this.t0 = performance.now();
    this.dernier = this.t0;
    this.phase = 0;
    this.vitesse = 0.16;
    this.couleur = (opts.couleur || COULEUR_NOYAU).slice();
    this.couleurHud = [255, 170, 56];
    this.matieres = [];
    this.matieresTheme = [];
    this.lignes = [];
    try {
      this.renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
      this.renderer.setClearColor(0x000000, 0);
      this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
      this.scene = new THREE.Scene();
      this.camera = new THREE.PerspectiveCamera(36, 1, 0.1, 50);
      this.camera.position.set(0, 0.05, 4.1);
      this.rig = new THREE.Group();
      this.scene.add(this.rig);
      this.construire();
      this.ok = true;
      this.obs = new ResizeObserver(() => this.redim());
      this.obs.observe(canvas);
      this.redim();
      this.boucle = this.boucle.bind(this);
      if (opts.autonome !== false) this.raf = requestAnimationFrame(this.boucle);
    } catch (e) {
      console.warn("Noyau 3D indisponible", e);
      this.renderer?.dispose();
    }
  }

  construire() {
    const seed = 20260;
    let s = seed;
    const rnd = () => { s = (s + 0x6D2B79F5) | 0; let v = Math.imul(s ^ (s >>> 15), 1 | s); v = (v + Math.imul(v ^ (v >>> 7), 61 | v)) ^ v; return ((v ^ (v >>> 14)) >>> 0) / 4294967296; };
    this.rnd = rnd;
    const gold = new THREE.Color(0xffa33a), pale = new THREE.Color(0xffd998);
    const cylindres = (segments, radius, material) => {
      const mesh = new THREE.InstancedMesh(new THREE.CylinderGeometry(radius, radius, 1, 6), material, segments.length / 2);
      const dummy = new THREE.Object3D(), up = new THREE.Vector3(0, 1, 0), direction = new THREE.Vector3(), center = new THREE.Vector3();
      for (let i = 0; i < segments.length; i += 2) {
        direction.subVectors(segments[i + 1], segments[i]);
        const len = direction.length();
        center.addVectors(segments[i], segments[i + 1]).multiplyScalar(0.5);
        dummy.position.copy(center);
        dummy.quaternion.setFromUnitVectors(up, direction.normalize());
        dummy.scale.set(1, len, 1);
        dummy.updateMatrix();
        mesh.setMatrixAt(i / 2, dummy.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
      mesh.computeBoundingSphere();
      return mesh;
    };

    // Un cœur compact et clair, entouré de deux halos très doux.
    const coeur = new THREE.Mesh(new THREE.SphereGeometry(0.105, 28, 20), new THREE.MeshBasicMaterial({ color: 0xffefc6 }));
    this.rig.add(coeur); this.coeur = coeur;
    const aura = new THREE.Mesh(new THREE.SphereGeometry(0.28, 24, 18), new THREE.MeshBasicMaterial({ color: 0xffa32f, transparent: true, opacity: 0.19, blending: THREE.AdditiveBlending, depthWrite: false }));
    this.rig.add(aura); this.aura = aura;
    const auraLarge = new THREE.Mesh(new THREE.SphereGeometry(0.56, 20, 16), new THREE.MeshBasicMaterial({ color: 0xff7c1d, transparent: true, opacity: 0.045, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.BackSide }));
    this.rig.add(auraLarge); this.auraLarge = auraLarge;

    // Volutes de plasma au centre : des filaments épais en 3D qui tournent
    // autour du point chaud, pour donner au cœur une forme vivante.
    this.plasma = new THREE.Group();
    this.rig.add(this.plasma);
    this.volutes = [];
    for (let i = 0; i < 7; i++) {
      const points = [], phase = i / 7 * TAU + rnd() * 0.35;
      const tours = 1.15 + rnd() * 0.65;
      const rayonBase = 0.12 + rnd() * 0.055;
      const amplitudeZ = 0.25 + rnd() * 0.015;
      for (let j = 0; j <= 72; j++) {
        const u = j / 72, a = phase + u * TAU * tours;
        const enveloppe = 0.55 + 0.45 * Math.sin(Math.PI * u);
        const r = rayonBase * enveloppe + 0.045 * Math.sin(a * 1.7 + phase) * Math.sin(Math.PI * u);
        const z = (u - 0.5) * amplitudeZ + 0.045 * Math.sin(a * 0.8 + phase);
        points.push(new THREE.Vector3(Math.cos(a) * r, Math.sin(a) * r, z));
      }
      const geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 144, 0.012 + rnd() * 0.008, 7, false);
      const material = new THREE.MeshBasicMaterial({
        color: i % 3 === 0 ? 0xffedbd : i % 2 ? 0xffb33e : 0xff7c1d,
        transparent: true, opacity: 0.62 + rnd() * 0.2,
        blending: THREE.AdditiveBlending, depthWrite: false
      });
      material.userData.baseOpacity = material.opacity;
      const filament = new THREE.Mesh(geometry, material);
      filament.userData.phase = phase;
      filament.userData.speed = (0.22 + rnd() * 0.42) * (i % 2 ? 1 : -1);
      filament.userData.baseScale = 0.88 + rnd() * 0.32;
      this.plasma.add(filament);
      this.volutes.push(filament);
      this.matieres.push(material);
    }

    // Deux anneaux fins, inclinés autour du point chaud, comme un champ de confinement.
    this.orbites = [];
    for (let i = 0; i < 2; i++) {
      const m = new THREE.MeshBasicMaterial({ color: i ? 0xffc267 : 0xffe1a3, transparent: true, opacity: i ? 0.32 : 0.24,
        blending: THREE.AdditiveBlending, depthWrite: false });
      m.userData.baseOpacity = m.opacity;
      const ring = new THREE.Mesh(new THREE.TorusGeometry(i ? 0.34 : 0.25, 0.008, 6, 96), m);
      ring.rotation.set(i ? 0.95 : 0.42, i ? 0.22 : 0.85, i * 0.4);
      this.rig.add(ring); this.orbites.push(ring); this.matieres.push(m);
    }

    // Particules légères sur une coque légèrement irrégulière.
    const positions = [], colors = [], sizes = [];
    const ajouterParticules = (n, rMin, rMax, alpha) => {
      for (let i = 0; i < n; i++) {
        const y = rnd() * 2 - 1, phi = rnd() * TAU, r = rMin + (rMax - rMin) * rnd();
        const radial = Math.sqrt(1 - y * y), wobble = 1 + 0.035 * Math.sin(phi * 3 + y * 8) + 0.02 * Math.sin(phi * 7 - y * 13);
        positions.push(Math.cos(phi) * radial * r * wobble, y * r * wobble, Math.sin(phi) * radial * r * wobble);
        const c = rnd() < 0.13 ? pale : gold;
        colors.push(c.r * (0.5 + rnd() * 0.5) * alpha, c.g * (0.5 + rnd() * 0.45) * alpha, c.b * (0.55 + rnd() * 0.45) * alpha);
        sizes.push(0.6 + rnd() * 1.4);
      }
    };
    ajouterParticules(1280, 0.68, 1.03, 1);
    ajouterParticules(145, 0.3, 0.65, 0.75);
    ajouterParticules(92, 0.08, 0.26, 1.1);
    const pg = new THREE.BufferGeometry();
    pg.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    pg.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    pg.setAttribute("aSize", new THREE.Float32BufferAttribute(sizes, 1));
    const pm = new THREE.PointsMaterial({ color: 0xffffff, size: 0.016, vertexColors: true, transparent: true, opacity: 0.8, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true });
    pm.userData.baseOpacity = 0.8;
    this.particles = new THREE.Points(pg, pm); this.rig.add(this.particles); this.matieres.push(pm);

    // Quelques arcs incomplets et courbes, espacés pour laisser respirer le globe.
    for (let i = 0; i < 76; i++) {
      let ax = rnd() * 2 - 1, ay = rnd() * 2 - 1, az = rnd() * 2 - 1;
      const al = Math.hypot(ax, ay, az) || 1; ax /= al; ay /= al; az /= al;
      let ux = Math.abs(ay) < 0.8 ? 0 : 1, uy = Math.abs(ay) < 0.8 ? 1 : 0, uz = 0;
      const d = ux * ax + uy * ay + uz * az; ux -= d * ax; uy -= d * ay; uz -= d * az;
      const ul = Math.hypot(ux, uy, uz) || 1; ux /= ul; uy /= ul; uz /= ul;
      const vx = ay * uz - az * uy, vy = az * ux - ax * uz, vz = ax * uy - ay * ux;
      const debut = rnd() * TAU, span = 0.65 + rnd() * 2.35, rayon = 0.72 + rnd() * 0.28, phase = rnd() * TAU;
      const pts = [];
      const count = 18 + Math.floor(rnd() * 17);
      for (let j = 0; j <= count; j++) {
        const a = debut + span * j / count, r = rayon + 0.025 * Math.sin(a * 3 + phase) + 0.013 * Math.sin(a * 7 - phase);
        const z = 0.025 * Math.sin(a * 2.3 + phase);
        pts.push(new THREE.Vector3(r * (ux * Math.cos(a) + vx * Math.sin(a)) + ax * z,
          r * (uy * Math.cos(a) + vy * Math.sin(a)) + ay * z,
          r * (uz * Math.cos(a) + vz * Math.sin(a)) + az * z));
      }
      const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), count * 2, 0.009, 5, false);
      const m = new THREE.MeshBasicMaterial({ color: i % 7 === 0 ? 0xffe2ad : 0xffa33a, transparent: true, opacity: 0.11 + rnd() * 0.19, blending: THREE.AdditiveBlending, depthWrite: false });
      m.userData.baseOpacity = m.opacity;
      const line = new THREE.Mesh(g, m); this.rig.add(line); this.lignes.push(line); this.matieres.push(m);
    }

    // Traits radiaux cassés, comme des étincelles tirées du cœur vers la coque.
    const rayons = [];
    for (let i = 0; i < 78; i++) {
      let dx = rnd() * 2 - 1, dy = rnd() * 2 - 1, dz = rnd() * 2 - 1;
      const dl = Math.hypot(dx, dy, dz) || 1; dx /= dl; dy /= dl; dz /= dl;
      let ux = Math.abs(dy) < 0.85 ? 0 : 1, uy = Math.abs(dy) < 0.85 ? 1 : 0, uz = 0;
      const dot = ux * dx + uy * dy + uz * dz; ux -= dot * dx; uy -= dot * dy; uz -= dot * dz;
      const ul = Math.hypot(ux, uy, uz) || 1; ux /= ul; uy /= ul; uz /= ul;
      const vx = dy * uz - dz * uy, vy = dz * ux - dx * uz, vz = dx * uy - dy * ux;
      const start = 0.18 + rnd() * 0.48, end = 0.72 + rnd() * 0.34, phase = rnd() * TAU, bend = 0.025 + rnd() * 0.055;
      let prev = null;
      for (let j = 0; j <= 5; j++) {
        const u = j / 5, r = start + (end - start) * u;
        const wave = bend * Math.sin(u * 4.2 + phase) * u;
        const p = new THREE.Vector3(dx * r + ux * wave, dy * r + vy * wave, dz * r + vz * wave);
        if (prev) rayons.push(prev, p);
        prev = p;
      }
    }
    const rayonMat = new THREE.MeshBasicMaterial({ color: 0xffc36e, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false });
    rayonMat.userData.baseOpacity = rayonMat.opacity;
    const rayonMesh = cylindres(rayons, 0.0045, rayonMat);
    this.rig.add(rayonMesh); this.matieres.push(rayonMat);

    // Trois grands arcs orbitaux inclinés donnent la lecture du volume sans fermer la sphère.
    for (let i = 0; i < 3; i++) {
      const pts = [], start = rnd() * TAU, span = 1.5 + rnd() * 2.5, radius = 1.17 + i * 0.075;
      for (let j = 0; j <= 56; j++) {
        const a = start + span * j / 56;
        pts.push(new THREE.Vector3(Math.cos(a) * radius, Math.sin(a) * radius * 0.28, 0));
      }
      const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 112, 0.009, 6, false);
      const m = new THREE.MeshBasicMaterial({ color: 0xffbd66, transparent: true, opacity: 0.26, blending: THREE.AdditiveBlending, depthWrite: false });
      m.userData.baseOpacity = m.opacity;
      const arc = new THREE.Mesh(g, m); arc.rotation.set(0.45 + i * 0.38, i * 0.73, 0.28 - i * 0.19);
      this.rig.add(arc); this.lignes.push(arc); this.matieres.push(m);
    }

    // Graduation HUD très fine, activée seulement sur les noyaux permanents.
    if (this.hud) {
      const ticks = [];
      for (let i = 0; i < 72; i++) {
        const a = i / 72 * TAU, r0 = i % 6 === 0 ? 1.19 : 1.22, r1 = i % 6 === 0 ? 1.29 : 1.25;
        ticks.push(new THREE.Vector3(Math.cos(a) * r0, Math.sin(a) * r0, 0), new THREE.Vector3(Math.cos(a) * r1, Math.sin(a) * r1, 0));
      }
      const m = new THREE.MeshBasicMaterial({ color: 0xffbc69, transparent: true, opacity: 0.42, depthWrite: false });
      m.userData.baseOpacity = m.opacity;
      this.graduations = cylindres(ticks, 0.0038, m); this.rig.add(this.graduations); this.matieres.push(m); this.matieresTheme.push(m);
    }
  }

  redim() {
    if (!this.renderer || !this.canvas) return;
    const w = Math.max(60, this.canvas.clientWidth), h = Math.max(60, this.canvas.clientHeight);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  // mode Économie : définition ramenée à 1 (au lieu de 1,6 au maximum) ; le noyau reste identique, un peu moins net
  qualite(reduit) {
    if (!this.renderer) return;
    this.renderer.setPixelRatio(reduit ? 1 : Math.min(window.devicePixelRatio || 1, 1.6));
    this.redim();
  }

  progres(v) { this.cible = borne(v); }
  echec() { this.enErreur = true; this.couleur = COULEUR_ERREUR.slice(); this.appliquerCouleurs(); }
  eclat() {
    this.cible = 1; this.tPret = performance.now();
    return new Promise(resolve => setTimeout(resolve, this.calme ? 20 : 950));
  }
  // Fond clair : la lumière ne s'ajoute plus (elle deviendrait blanche), les mêmes formes se dessinent à l'encre.
  fond() {
    const clair = !!(this.o.clair && this.o.clair());
    if (clair === this.fondClair) return;
    this.fondClair = clair;
    this.rig.traverse(o => {
      const m = o.material; if (!m) return;
      const d = m.userData; d.fusion ??= m.blending; d.teinte ??= m.color.clone(); d.base ??= d.baseOpacity;
      m.blending = clair ? THREE.NormalBlending : d.fusion;
      m.color.copy(d.teinte); if (clair) m.color.multiply(ENCRE);
      if (d.base) d.baseOpacity = clair ? Math.min(1, d.base * 1.9) : d.base;
      m.needsUpdate = true;
    });
    this.appliquerCouleurs();
  }
  couleurs() {
    const c = this.o.couleurDe && this.o.couleurDe(this.etat);
    if (c) { this.couleurHud = c.slice(); this.appliquerCouleurs(); }
  }
  appliquerCouleurs() {
    if (!this.ok || !this.matieresTheme) return;
    const color = this.enErreur ? COULEUR_ERREUR : [255, 164, 50];
    this.aura.material.color.setRGB(color[0] / 255, color[1] / 255, color[2] / 255);
    this.auraLarge.material.color.setRGB(color[0] / 255, color[1] / 255, color[2] / 255);
    if (this.fondClair) { this.aura.material.color.multiply(ENCRE); this.auraLarge.material.color.multiply(ENCRE); }
    const rgb = new THREE.Color(`rgb(${this.enErreur ? color.join(",") : this.couleurHud.join(",")})`);
    if (this.fondClair && !this.o.couleurDe) rgb.multiply(ENCRE);                       // couleurDe donne déjà une couleur du thème clair
    for (const m of this.matieresTheme) m.color.copy(rgb);
  }
  definirEtat(etat) { if (etat === this.etat) return; this.etat = etat; this.tOnde = performance.now(); this.couleurs(); }
  reveiller() { this.t0 = performance.now(); }

  boucle(now) {
    if (!this.actif) return;
    this.raf = requestAnimationFrame(this.boucle);
    if (document.hidden) { this.dernier = now; return; }
    const dt = Math.min(0.05, Math.max(0, (now - this.dernier) / 1000)); this.dernier = now;
    this.dessiner(now, dt);
  }

  dessiner(now, dt = 1 / 60) {
    if (!this.ok || !this.renderer) return;
    const t = (now - this.t0) / 1000;
    this.valeur += (this.cible - this.valeur) * Math.min(1, dt * 2.8);
    if (Math.abs(this.cible - this.valeur) < 0.001) this.valeur = this.cible;
    const pct = Math.round(this.valeur * 100);
    if (pct !== this.pctAffiche) { this.pctAffiche = pct; this.onProgres?.(this.valeur, pct); }
    const build = this.vivant ? 1 : Math.max(0.12, sortie((t - 0.2) / 2.2), this.valeur);
    let audio = 0;
    if (this.vivant) {
      const raw = this.o.niveau ? this.o.niveau() : null;
      audio = raw != null && ["ecoute", "parle"].includes(this.etat) ? raw
        : this.etat === "parle" ? 0.32 + 0.34 * Math.abs(Math.sin(t * 3.2))
          : this.etat === "ecoute" ? 0.18 + 0.12 * Math.sin(t * 4)
            : this.etat === "reflexion" ? 0.16 + 0.1 * Math.sin(t * 6) : 0.045 + 0.025 * Math.sin(t * 1.2);
      this.niveau += (audio - this.niveau) * Math.min(1, dt * 7);
      if (now - (this.tc || 0) > 800) { this.couleurs(); this.tc = now; }
    }
    const err = this.enErreur ? 0.65 + 0.35 * Math.abs(Math.sin(t * 7)) : 1;
    const pulse = this.tPret == null ? 0 : Math.exp(-Math.max(0, (now - this.tPret - 300) / 1000) * 2.8);
    const motion = this.calme ? 0 : 1;
    this.phase += dt * motion * (0.12 + this.niveau * 0.18 + (this.etat === "reflexion" ? 0.12 : 0));
    this.vitesse += ((this.etat === "reflexion" ? 0.3 : 0.12 + this.niveau * 0.12) - this.vitesse) * Math.min(1, dt * 1.5);
    this.rig.rotation.y = this.phase;
    this.rig.rotation.x = 0.16 + motion * Math.sin(t * 0.11) * 0.055;
    this.rig.rotation.z = motion * Math.sin(t * 0.09) * 0.035;
    const scale = (0.9 + build * 0.1) * (1 + this.niveau * 0.035 + pulse * 0.06);
    this.rig.scale.setScalar(scale);
    const vacillement = motion * (0.045 * Math.sin(t * 7.1) + 0.025 * Math.sin(t * 11.7 + 1.8) + 0.018 * Math.sin(t * 17.3));
    this.coeur.scale.setScalar(1 + this.niveau * 0.26 + 0.1 * Math.sin(t * 2.2) + vacillement);
    this.aura.material.opacity = (0.14 + 0.065 * Math.sin(t * 1.6) + vacillement + this.niveau * 0.17 + pulse * 0.2) * build * err;
    this.auraLarge.material.opacity = (0.035 + this.niveau * 0.05 + pulse * 0.08 + Math.max(0, vacillement) * 0.4) * build * err;
    this.plasma.rotation.set(0.35 + Math.sin(t * 0.72) * 0.16, t * 0.19, Math.sin(t * 0.53) * 0.22);
    for (const filament of this.volutes) {
      const p = filament.userData.phase, beat = Math.sin(t * 3.4 + p) * 0.5 + Math.sin(t * 6.2 + p * 1.7) * 0.25;
      filament.rotation.z = t * filament.userData.speed;
      filament.rotation.x = Math.sin(t * 0.8 + p) * 0.16;
      filament.scale.setScalar(filament.userData.baseScale * (1 + this.niveau * 0.08 + beat * 0.08));
      filament.material.opacity = (filament.material.userData.baseOpacity + beat * 0.1 + this.niveau * 0.08) * build * err;
    }
    this.orbites.forEach((ring, i) => { ring.rotation.z += motion * dt * (i ? -0.11 : 0.16); });
    this.particles.material.opacity = (0.15 + build * 0.65 + this.niveau * 0.18) * err;
    for (const m of this.matieres) if (m !== this.particles.material) m.opacity = (m.userData.baseOpacity || 0.2) * build * err;
    this.fond();
    this.renderer.render(this.scene, this.camera);
  }

  arreter() {
    this.actif = false;
    if (this.raf) cancelAnimationFrame(this.raf);
    this.obs?.disconnect();
    this.renderer?.dispose();
  }
}

export class NoyauVivant extends NoyauDemarrage {
  constructor(canvas, opts = {}) {
    super(canvas, { ...opts, vivant: true, autonome: false });
    this.hud = opts.hud !== false;
    this.couleurs();
  }
  dessiner(now, visible = true) {
    if (!this.ok || !visible) return;
    const dt = Math.min(0.1, Math.max(0, (now - this.dernier) / 1000));
    this.dernier = now;
    super.dessiner(now, dt);
  }
}
