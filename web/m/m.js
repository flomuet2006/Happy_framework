// HAPPY — page mobile. Parle au serveur « téléphone » du PC (voir happy_mobile.py).
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // ---- stockage (peut être indisponible : on s'en passe) ----
  const mem = {};
  const stock = {
    lire(k, d = null) { try { const v = localStorage.getItem(k); return v === null ? (k in mem ? mem[k] : d) : v; } catch { return k in mem ? mem[k] : d; } },
    ecrire(k, v) { mem[k] = v; try { localStorage.setItem(k, v); } catch {} },
    effacer(k) { delete mem[k]; try { localStorage.removeItem(k); } catch {} },
  };

  const S = { jeton: stock.lire("jarvis_jeton"), nom: stock.lire("jarvis_nom", ""), nomIA: stock.lire("jarvis_nom_ia", ""), attente: false, ecoute: null, sondage: null, hors: 0, chat: null, messages: [], chats: [] };

// Palettes : /palette.js (le même fichier que sur le PC : 16 thèmes + thèmes personnels).
const P = window.JarvisPalette;
const V = window.HappyModes;          // modes de vie : couleurs, caractères, luminosité (modes.js, le même fichier que sur le PC)
function melange(a, b, t) { return P.melange(a, b, t); }

  const cssVar = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const hexA = (hex, a) => { const n = parseInt((hex || "#5ad8ff").slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };
  const sphères = [];
  const fond = { c: null, g: null, parts: [], grille: null, w: 0, h: 0, dernier: 0, t0: performance.now() };

  // Langue : celle du PC, ou celle choisie ici pour ce téléphone (Réglages › Langue). La traduction est faite par langue.js.
  function majLangue(l) {
    if (l) S.langue = l; if (!S.langue || !S.langue.disponibles) return;
    const choix = stock.lire("happy_langue_tel", "pc"), dispo = S.langue.disponibles.map(x => x.code), L = window.HappyLangue;
    const code = choix === "pc" ? S.langue.langue : choix === "auto" ? L.systeme(dispo) : dispo.includes(choix) ? choix : S.langue.langue;
    const m = $("#opt-langue");
    if (m && m.options.length !== dispo.length + 2) {
      m.innerHTML = `<option value="pc">Comme sur le PC</option><option value="auto">Langue du téléphone</option>` + S.langue.disponibles.map(x => `<option value="${x.code}" lang="${x.code}" translate="no">${x.nom}</option>`).join("");
      m.onchange = () => { stock.ecrire("happy_langue_tel", m.value); majLangue(); };
    }
    if (m) m.value = choix;
    if ($("#info-langue")) $("#info-langue").textContent = code === "fr" ? "" : "Les réponses de HAPPY suivent la langue choisie sur le PC.";
    if (L.code() !== code) L.changer(code);
  }

  // Thème : suit celui choisi sur le PC (couleur + mode clair/sombre), mémorisé pour le prochain lancement.
  // Ce téléphone peut imposer son propre clair ou sombre et un contraste renforcé (Réglages › Apparence) : dehors, au soleil, le PC n'en sait rien.
  const contrasteFort = () => stock.lire("happy_contraste_tel") === "1" || !!(window.matchMedia && matchMedia("(prefers-contrast: more)").matches);
  function appliquerTheme(nom, mode, perso) {
    if (Array.isArray(perso)) {
      const cle = JSON.stringify(perso);
      if (cle !== S.themesPerso) { S.themesPerso = cle; S.ambiance = null; stock.ecrire("jarvis_themes_perso", cle); }
      P.definirPerso(perso);
    }
    if (!P.existe(nom)) nom = "stark"; S.modePC = mode = mode === "clair" ? "clair" : "sombre";
    const choix = stock.lire("happy_apparence_tel", "pc"), fort = contrasteFort(); if (choix !== "pc") mode = choix;
    const { actuel, valeurs } = V.etat, ambiance = [nom, mode, fort, actuel, valeurs.couleur, valeurs.luminosite].join("|");
    if (S.ambiance === ambiance) return;
    S.ambiance = ambiance; S.theme = nom; S.choix = mode; S.fort = fort; stock.ecrire("happy_theme", nom + "|" + mode);
    S.mode = V.lumiere(mode);                                         // la nuit est toujours sombre
    const html = document.documentElement, t = V.palette(nom, mode, fort);
    html.dataset.mode = S.mode; html.dataset.contraste = fort ? "fort" : "";
    V.appliquer(t, html, fort);
    teinter(actuel !== "perso" && valeurs.couleur !== "mienne", fort);
    const meta = document.querySelector('meta[name="theme-color"]'); if (meta) meta.content = t.bg;
    fond.grille = null; sphères.forEach(s => s.maj());
    window.dispatchEvent(new Event("happy:theme"));                    // la trame de l'interface HUD se redessine
  }
  // Un mode de vie qui a ses propres couleurs remplace aussi celles que les feuilles de style écrivent en dur : data-teinte, et les
  // mêmes couleurs en « r, g, b » pour les filets et les fonds transparents. L'interface HUD écrit les siennes sur <body> (m-hud.css).
  const HUD_TEXTES = ["--text", "--soft", "--muted", "--pale", "--accent", "--gold", "--amber", "--red", "--green"];
  const HUD_RVB = { "--hb": "--accent", "--hb-or": "--gold", "--hb-rouge": "--red", "--hb-vert": "--green", "--hb-gris": "--muted" };
  const HUD_HABITUEL = { sombre: { bg: "#02070c", text: "#e2fbff", accent: "#3fe4ff", gold: "#ffb12e" }, clair: { bg: "#e1e7eb", text: "#22303a", accent: "#0f6978", gold: "#7d540f" } };   // aperçu, dans les réglages des modes
  function teinter(teinte, fort) {
    const html = document.documentElement, b = document.body; html.toggleAttribute("data-teinte", teinte);
    for (const k in HUD_RVB) html.style.removeProperty(k);
    const s = getComputedStyle(b), lire = k => s.getPropertyValue(k).trim(), card = lire("--card");
    if (html.classList.contains("hud")) V.ajuster(b, HUD_TEXTES, { bg: lire("--bg"), bg2: lire("--bg2"), card: P.hexOk(card) ? card : lire("--hb-tete"), card2: lire("--card2") }, fort);   // écran assombri par le mode : textes éclaircis d'autant
    if (teinte) for (const k in HUD_RVB) { const n = parseInt(lire(HUD_RVB[k]).slice(1), 16); html.style.setProperty(k, `${n >> 16}, ${n >> 8 & 255}, ${n & 255}`); }
  }

  // Noyau de secours (PC éteint) : même esprit que le noyau 3D du PC, en 2D léger : coque de filaments dorés qui tournent
  // autour d'un cœur incandescent, volutes de plasma et arcs extérieurs segmentés. Même API qu'avant
  // (definirEtat, externe, niveau) : les 4 états du PC pilotent la couleur, la vitesse et l'intensité,
  // et la voix réelle (externe) fait respirer le noyau.
  class Sphere2D {
    constructor(canvas, n = 230) {
      this.c = canvas; this.g = canvas.getContext("2d"); this.n = n; this.etat = "veille"; this.niveau = 0; this.externe = null; this.rot = 0; this.t0 = performance.now(); this.dernier = this.t0;
      // graine fixe : le noyau a le même dessin à chaque ouverture
      let graine = 20241129; const alea = () => (graine = (Math.imul(graine, 1664525) + 1013904223) >>> 0) / 4294967296;
      // 1) coque de filaments : des boucles orbitales qui se tordent et tournent chacune à leur rythme (comme le noyau 3D du PC)
      const norm = v => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
      const croix = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
      this.fil = []; const M = 44;
      for (let i = 0, nf = Math.round(n * 0.3); i < nf; i++) {
        const plasma = i % 6 === 0, z = alea() * 2 - 1, ph = alea() * 6.2832, sz = Math.sqrt(1 - z * z);
        const nn = [sz * Math.cos(ph), z, sz * Math.sin(ph)], u = norm(croix(nn, Math.abs(nn[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), w = croix(nn, u);
        const r = plasma ? 0.18 + alea() * 0.24 : 0.6 + alea() * 0.48, a1 = 0.05 + alea() * 0.17, m1 = 2 + Math.floor(alea() * 4), a2 = 0.05 + alea() * 0.14, m2 = 1 + Math.floor(alea() * 3), p1 = alea() * 6.2832, p2 = alea() * 6.2832;
        const p = new Float32Array(M * 3);
        for (let j = 0; j < M; j++) { const th = j / M * 6.2832, rr = r * (1 + a1 * Math.sin(m1 * th + p1)); p[j * 3] = Math.cos(th) * rr; p[j * 3 + 1] = Math.sin(th) * rr; p[j * 3 + 2] = r * a2 * Math.sin(m2 * th + p2); }
        this.fil.push({ M, p, u, w, n: nn, plasma, v: (0.25 + alea() * 0.6) * (alea() < 0.5 ? 1 : -1) * (plasma ? 2.2 : 1), ph: alea() * 40 });
      }
      // 4) arcs extérieurs segmentés
      this.arcs = [[1.82, 0.06, 1], [1.88, -0.045, 0.8], [1.94, 0.03, 0.6]].map(([r, v, a]) => {
        const L = []; let p = 0; while (p < 6.2832) { p += 0.05 + alea() * 0.35; const l = Math.min(0.15 + alea() * 0.9, 6.2832 - p); if (l > 0.02) L.push([p, l]); p += l; }
        return { r, v, a, L };
      });
      this.q = new Float32Array(6);
      this.maj(); sphères.push(this);
    }
    maj() {   // couleur dorée du thème (second ton de la palette), ambre en réflexion
      const clair = document.documentElement.dataset.mode === "clair", ok = s => /^#[0-9a-f]{6}$/i.test(s);
      let col = cssVar(this.etat === "reflexion" ? "--amber" : "--gold"); if (!ok(col)) col = "#ffc247";
      let vif = clair ? melange(col, "#000000", 0.2) : melange(col, "#fff6dc", 0.6); if (!ok(vif)) vif = clair ? col : "#fff1c9";
      this.col = col; this.vif = vif;
    }
    definirEtat(e) { if (e !== this.etat) { this.etat = e; this.maj(); } }
    dessiner(now) {
      const c = this.c, w = c.clientWidth, h = c.clientHeight; if (!w || !h) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2), W = Math.round(w * dpr), H = Math.round(h * dpr);
      if (c.width !== W || c.height !== H) { c.width = W; c.height = H; }
      const g = this.g, t = (now - this.t0) / 1000, dt = Math.min(0.1, (now - this.dernier) / 1000); this.dernier = now;
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
      let cible;
      if (this.externe != null && (this.etat === "ecoute" || this.etat === "parle")) cible = this.externe;
      else if (this.etat === "parle") cible = 0.35 + 0.35 * Math.abs(Math.sin(t * 7.3) * Math.sin(t * 3.1 + 1));
      else if (this.etat === "ecoute") cible = 0.18 + 0.12 * Math.sin(t * 4);
      else if (this.etat === "reflexion") cible = 0.14 + 0.1 * Math.sin(t * 9);
      else cible = 0.04 + 0.03 * Math.sin(t * 1.4);
      this.niveau += (Math.min(1, cible) - this.niveau) * 0.25; const L = this.niveau;
      const vit = this.etat === "reflexion" ? 1.9 : this.etat === "ecoute" ? 0.7 : this.etat === "parle" ? 0.6 + L : 0.22;
      this.rot += dt * 0.24 * vit;
      const clair = document.documentElement.dataset.mode === "clair", col = this.col, vif = this.vif, fa = clair ? 1.35 : 1;
      const R = Math.min(w, h) * 0.25, cx = w / 2, cy = h / 2, vue = 4.5, q = this.q;
      const ry = this.rot, rx = 0.12 + Math.sin(t * 0.3) * 0.1, cyy = Math.cos(ry), syy = Math.sin(ry), cxx = Math.cos(rx), sxx = Math.sin(rx), k = 1 + 0.012 * Math.sin(t * 1.6) + L * 0.09;
      const proj = (x, y, z, i) => {   // rotation de la sphère puis perspective -> q[i], q[i+1] (écran), q[i+2] (profondeur)
        x *= k; y *= k; z *= k; const x1 = x * cyy + z * syy, z1 = -x * syy + z * cyy, y2 = y * cxx - z1 * sxx, z2 = y * sxx + z1 * cxx, s = vue / (vue - z2);
        q[i] = cx + x1 * R * s; q[i + 1] = cy + y2 * R * s; q[i + 2] = z2;
      };
      g.globalCompositeOperation = clair ? "source-over" : "lighter"; g.lineCap = "round";

      // arcs extérieurs, qui tournent lentement en sens contraires
      g.lineWidth = 1.1;
      for (const o of this.arcs) {
        g.strokeStyle = hexA(col, Math.min(1, (0.16 + L * 0.3) * o.a * fa)); g.beginPath();
        const r = R * o.r * (1 + L * 0.02), base = t * o.v * (0.6 + vit);
        for (const [p, l] of o.L) { g.moveTo(cx + r * Math.cos(base + p), cy + r * Math.sin(base + p)); g.arc(cx, cy, r, base + p, base + p + l); }
        g.stroke();
      }

      // coque de filaments : arrière pâle, milieu, avant vif ; quelques filaments « sous tension » qui changent en continu
      const pB = new Path2D(), pM = new Path2D(), pF = new Path2D(), pH = new Path2D(), pP = new Path2D(), seuil = 0.94 - L * 0.4;
      for (const f of this.fil) {
        const al = t * f.v * (0.5 + vit * 1.6), ca = Math.cos(al), sa = Math.sin(al), chaud = !f.plasma && Math.sin(t * (1.1 + L * 2) + f.ph) > seuil, p = f.p, u = f.u, wv = f.w, nv = f.n;
        let px = 0, py = 0, pz = 0;
        for (let i = 0; i <= f.M; i++) {
          const o = (i % f.M) * 3, x0 = p[o] * ca - p[o + 1] * sa, y0 = p[o] * sa + p[o + 1] * ca, z0 = p[o + 2];
          proj(x0 * u[0] + y0 * wv[0] + z0 * nv[0], x0 * u[1] + y0 * wv[1] + z0 * nv[1], x0 * u[2] + y0 * wv[2] + z0 * nv[2], 0);
          if (i) { const zm = (q[2] + pz) / 2, c = f.plasma ? pP : chaud ? pH : zm > 0.35 ? pF : zm > -0.2 ? pM : pB; c.moveTo(px, py); c.lineTo(q[0], q[1]); }
          px = q[0]; py = q[1]; pz = q[2];
        }
      }
      g.lineWidth = 0.6; g.strokeStyle = hexA(col, (0.07 + L * 0.1) * fa); g.stroke(pB);
      g.lineWidth = 3.4; g.strokeStyle = hexA(col, (0.07 + L * 0.12) * fa); g.stroke(pP);
      // cœur incandescent
      const rc = R * (0.62 + L * 0.7 + 0.04 * Math.sin(t * 3.1)), gr = g.createRadialGradient(cx, cy, 0, cx, cy, rc);
      gr.addColorStop(0, hexA(vif, clair ? 0.8 : 0.98)); gr.addColorStop(0.22, hexA(col, 0.95)); gr.addColorStop(0.55, hexA(col, 0.3 + L * 0.15)); gr.addColorStop(1, hexA(col, 0));
      g.fillStyle = gr; g.fillRect(cx - rc, cy - rc, rc * 2, rc * 2);
      g.lineWidth = 0.7; g.strokeStyle = hexA(col, Math.min(1, (0.16 + L * 0.2) * fa)); g.stroke(pM);
      g.lineWidth = 0.95; g.strokeStyle = hexA(col, Math.min(1, (0.34 + L * 0.3) * fa)); g.stroke(pF);
      g.lineWidth = 1.4; g.strokeStyle = hexA(vif, 0.95); g.stroke(pH);
      g.globalCompositeOperation = "source-over"; g.lineCap = "butt";
    }
  }
  function initFond() {
    fond.c = $("#fond"); fond.g = fond.c.getContext("2d");
    const redim = () => { fond.w = fond.c.width = innerWidth; fond.h = fond.c.height = innerHeight; fond.grille = null;
      fond.parts = Array.from({ length: Math.round(Math.min(46, fond.w * fond.h / 14000)) }, () => ({ x: Math.random() * fond.w, y: Math.random() * fond.h, r: 0.6 + Math.random() * 1.3, vx: (Math.random() - .5) * .1, vy: -0.05 - Math.random() * .14, a: .15 + Math.random() * .4 })); };
    addEventListener("resize", redim); redim();
  }
  function dessinerFond(now) {
    const g = fond.g, w = fond.w, h = fond.h, t = (now - fond.t0) / 1000; if (!g || !w) return;
    if (!fond.grille) {
      const c = document.createElement("canvas"); c.width = w; c.height = h; const k = c.getContext("2d");
      k.fillStyle = cssVar("--bg"); k.fillRect(0, 0, w, h);
      const r = k.createRadialGradient(w * .78, h * .16, 0, w * .78, h * .16, Math.max(w, h) * .6); r.addColorStop(0, cssVar("--bg2")); r.addColorStop(1, hexA(cssVar("--bg2"), 0)); k.fillStyle = r; k.fillRect(0, 0, w, h);
      k.strokeStyle = cssVar("--grille"); k.lineWidth = 1; k.globalAlpha = .75;
      for (let x = 0; x < w; x += 40) { k.beginPath(); k.moveTo(x + .5, 0); k.lineTo(x + .5, h); k.stroke(); }
      for (let y = 0; y < h; y += 40) { k.beginPath(); k.moveTo(0, y + .5); k.lineTo(w, y + .5); k.stroke(); }
      fond.grille = c;
    }
    g.drawImage(fond.grille, 0, 0);
    const acc = cssVar("--accent"); g.fillStyle = acc;
    for (const p of fond.parts) {
      p.x += p.vx; p.y += p.vy; if (p.y < -5) { p.y = h + 5; p.x = Math.random() * w; } if (p.x < -5) p.x = w + 5; if (p.x > w + 5) p.x = -5;
      g.globalAlpha = p.a * (.6 + .4 * Math.sin(t * 1.3 + p.x)); g.beginPath(); g.arc(p.x, p.y, p.r, 0, 6.2832); g.fill();
    }
    g.globalAlpha = 1;
  }
  // Une seule boucle d'animation : sphères visibles + fond. Rien ne tourne quand l'appli est en arrière-plan.
  // le même noyau 3D que sur le PC ; l'ancien globe reste en secours (WebGL indisponible)
  // écran de démarrage : 3 s pour l'allumage du réacteur, jamais plus de 4,5 s
  function fermerDemarrage() {
    const e = $("#demarrage-happy");
    if (!e || e.classList.contains("fini")) return;
    setTimeout(() => { e.classList.add("fini"); setTimeout(() => e.remove(), 500); }, Math.max(0, 3000 - performance.now()));
  }
  // PC éteint ou en veille : la page vient du cache du téléphone, on ne tente pas le noyau 3D (il vit sur le PC)
  async function pcRepond() {
    const ctl = new AbortController(), m = setTimeout(() => ctl.abort(), 2500);
    try { await fetch((S.base || "") + "/api/etat", { signal: ctl.signal, cache: "no-store" }); return true; }   // n'importe quelle réponse HTTP prouve que le PC est là
    catch { return false; } finally { clearTimeout(m); }
  }
  async function noyauDuPC() {
    setTimeout(fermerDemarrage, 4500);
    if (!(await pcRepond())) {
      S.sans3d = true;
      document.documentElement.classList.remove("noyau-attente"); fermerDemarrage();
      return;
    }
    try {
      const { NoyauVivant } = await import("/noyau3d.js");
      for (const cle of ["sphAccueil", "sphEtat", "sphConv"]) {
        const ancien = cle === "sphAccueil" ? $("#sphere-accueil") : S[cle] && S[cle].c;
        if (!ancien) continue;
        const c = ancien.cloneNode(false); ancien.replaceWith(c);   // un canvas déjà dessiné en 2D ne peut pas passer en 3D
        let n; n = new NoyauVivant(c, { hud: true, niveau: () => n && n.externe, clair: () => document.documentElement.dataset.mode === "clair" });
        if (!n.ok) { c.replaceWith(ancien); continue; }
        n.c = c; n.externe = null; n.maj = () => {};
        const i = sphères.indexOf(S[cle]); if (i >= 0) sphères.splice(i, 1);
        if (S[cle]) n.definirEtat(S[cle].etat);
        sphères.push(n); S[cle] = n;
      }
    } catch (e) { console.warn("Noyau 3D indisponible", e); }
    finally { document.documentElement.classList.remove("noyau-attente"); fermerDemarrage(); }
  }
  function demarrerAnimations() {
    const reduit = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches; let dernier = 0;
    const boucle = now => {
      requestAnimationFrame(boucle);
      if (document.hidden || now - dernier < (reduit ? 400 : 33)) return; dernier = now;
      dessinerFond(now);
      for (const s of sphères) if (s.c.isConnected && s.c.getClientRects().length) s.dessiner(now);
    };
    requestAnimationFrame(boucle);
  }

  // ---- PC du groupe : si celui qu'on utilise ne répond plus, on passe sur un autre ----
  // S.base = "" -> le PC qui a servi cette page ; sinon l'adresse d'un autre PC du groupe (https://….ts.net).
  const ORIGINE = location.origin;
  const origineValide = u => { try { const x = new URL(u); return x.protocol === "https:" && x.hostname.endsWith(".ts.net") && x.origin; } catch { return ""; } };
  function lirePcs() { try { const l = JSON.parse(stock.lire("jarvis_pcs", "[]")); return Array.isArray(l) ? l.filter(p => p && origineValide(p.url)) : []; } catch { return []; } }
  S.pcs = lirePcs();
  S.base = (() => { const b = origineValide(stock.lire("jarvis_base", "") || ""); return b && b !== ORIGINE && S.pcs.some(p => origineValide(p.url) === b) ? b : ""; })();
  S.pcNom = "";
  const urlApi = chemin => (S.base || "") + "/api/" + chemin;
  function choisirBase(b) { S.base = b && b !== ORIGINE ? b : ""; stock.ecrire("jarvis_base", S.base); }
  async function joignable(base, delai = 5000) {
    const ctl = new AbortController(), m = setTimeout(() => ctl.abort(), delai);
    try {
      const r = await fetch((base === ORIGINE ? "" : base) + "/api/etat", { signal: ctl.signal, cache: "no-store", headers: S.jeton ? { Authorization: "Bearer " + S.jeton } : {} });
      return r.ok;
    } catch { return false; } finally { clearTimeout(m); }
  }
  const ecartes = {};                     // PC qui ont refusé le jeton : écartés 2 minutes
  let bascule = null;
  function basculer() {
    // une seule recherche à la fois, partagée par tous les appels en échec
    if (!bascule) bascule = (async () => {
      const actuelle = S.base || ORIGINE;
      const candidats = [ORIGINE, ...S.pcs.map(p => origineValide(p.url))].filter((u, i, t) => u && u !== actuelle && t.indexOf(u) === i);
      for (const c of candidats) if (!(ecartes[c] > Date.now()) && await joignable(c)) { choisirBase(c); return true; }
      return false;
    })().finally(() => { setTimeout(() => { bascule = null; }, 3000); });
    return bascule;
  }
  // en secours sur un autre PC : de temps en temps, on revient au PC habituel s'il est rallumé
  let dernierRetour = 0;
  async function revenirSiPossible() {
    if (!S.base || Date.now() - dernierRetour < 60000) return;
    dernierRetour = Date.now();
    if (await joignable(ORIGINE, 4000)) choisirBase("");
  }

  // ---- réseau ----
  async function requete(chemin, corps, delai) {
    const ctl = new AbortController();
    const minuteur = setTimeout(() => ctl.abort(), delai);
    try {
      const r = await fetch(urlApi(chemin), {
        method: corps === undefined ? "GET" : "POST", signal: ctl.signal,
        headers: { "Content-Type": "application/json", ...(S.jeton ? { Authorization: "Bearer " + S.jeton } : {}) },
        body: corps === undefined ? undefined : JSON.stringify(corps), cache: "no-store",
      });
      let donnees = {}; try { donnees = await r.json(); } catch {}
      return { ok: r.ok, statut: r.status, ...donnees };
    } catch (e) {
      return { ok: false, statut: 0, reseau: true, erreur: e.name === "AbortError" ? "Le PC met trop de temps à répondre." : "PC injoignable." };
    } finally { clearTimeout(minuteur); }
  }
  async function api(chemin, corps, delai = 15000) {
    let r = await requete(chemin, corps, delai);
    // PC éteint ou injoignable : on essaie les autres PC du groupe, puis on refait la demande
    if (r.reseau && chemin !== "appairer" && S.pcs.length > 1 && await basculer()) r = await requete(chemin, corps, delai);
    if (r.statut === 401 && S.jeton) {
      if (S.base) {          // un autre PC qui ne connaît pas (encore) ce téléphone : on ne déconnecte pas pour autant
        alerte("Ce PC ne reconnaît pas encore ce téléphone. Les deux PC sont-ils reliés (Réglages › Téléphone › Plusieurs PC) ?");
        ecartes[S.base] = Date.now() + 120000; choisirBase(""); return { ...r, erreur: r.erreur || "Ce PC ne reconnaît pas ce téléphone." };
      }
      deconnecter("Ce téléphone n'est plus autorisé. Reconnecte-le avec un nouveau code.");
    }
    if (r.statut === 423) window.HAPPY_VERROU?.demander();      // appli restée fermée trop longtemps : Face ID, puis elle reprend là où elle en était
    return r;
  }

  function alerte(texte) {
    const a = $("#alerte"); if (!texte) { a.hidden = true; return; }
    a.textContent = texte; a.hidden = false; clearTimeout(alerte.t); alerte.t = setTimeout(() => { a.hidden = true; }, 5000);
  }

  // pont pour l'interface HUD (m-hud.js) : elle réutilise la même connexion au PC, les mêmes pages et le même sondage
  window.HAPPY_M = { api: (c, b, d) => api(c, b, d), alerte: t => alerte(t), changerMode: c => changerMode(c), hms: s => hms(s), jourCourt: i => jourCourt(i), S, allerPage: n => allerPage(n), sonder: () => sonder(),
    envoyer: t => envoyer(t), lire: t => lire(t, true), dire: t => lire(t), taire: () => { if (C.stopParole) C.stopParole(); arreterVoix(); }, voix: () => ({ niveau: Math.min(1, SON.niveau * 4), part: SON.part }), ouvrirVoix: () => { arreterVoix(); debloquerVoix(); }, parle: () => !!SON.parle, nouvelle: () => nouvelleDiscussion(),
    converser: oui => oui ? demarrerConversation() : arreterConversation(), enConversation: () => !!C.actif, toucher: () => toucherOrbe(), image: u => chargerImage(u),
    formater: (el, t) => { el.dataset.brut = t; rendreCorps(el); } };

  // ---- vues ----
  function montrer(vue) { $("#vue-appairage").hidden = vue !== "appairage"; $("#vue-app").hidden = vue !== "app"; }
  /** Téléphone déconnecté : les pages gardées pour le hors-ligne (agenda, notes, courses…) s'effacent aussi. */
  function oublierPages() { try { Object.keys(localStorage).filter(k => k.startsWith("happy.f.")).forEach(k => localStorage.removeItem(k)); } catch {} }
  function deconnecter(message) {
    S.jeton = null; stock.effacer("jarvis_jeton"); window.HAPPY_VERROU?.oublier(); oublierPages(); stock.effacer("jarvis_fil"); S.chat = null; S.messages = []; S.chats = [];
    clearInterval(S.sondage); S.sondage = null; arreterVoix(); if (typeof arreterConversation === "function") arreterConversation();
    montrer("appairage"); $("#msg-appairage").textContent = message || "";
  }

  // ---- appairage ----
  function initAppairage() {
    const champ = $("#code");
    const m = /[#&?]code=([A-Za-z0-9-]{6,12})/.exec(location.hash || "");
    const formater = () => {
      const v = champ.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
      champ.value = v.length > 4 ? v.slice(0, 4) + "-" + v.slice(4) : v;
    };
    if (m) { champ.value = m[1]; formater(); try { history.replaceState(null, "", location.pathname); } catch {} }
    $("#nom").value = S.nom || defautNom();
    champ.addEventListener("input", formater);
    $("#btn-appairer").onclick = appairer;
    champ.addEventListener("keydown", e => { if (e.key === "Enter") appairer(); });
  }
  function defautNom() {
    const ua = navigator.userAgent || "";
    return /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) ? "iPad" : /Android/.test(ua) ? "Téléphone Android" : "Mon téléphone";
  }
  async function appairer() {
    const code = $("#code").value.trim(), nom = $("#nom").value.trim() || defautNom(), msg = $("#msg-appairage"), btn = $("#btn-appairer");
    if (code.replace(/-/g, "").length < 8) { msg.textContent = "Entre le code à 8 caractères affiché sur le PC."; return; }
    btn.disabled = true; msg.textContent = "Connexion…"; delete msg.dataset.erreur;
    const r = await api("appairer", { code, nom });
    btn.disabled = false;
    if (!r.ok || !r.jeton) { msg.dataset.erreur = "1"; msg.textContent = r.erreur || "Connexion impossible."; return; }
    S.jeton = r.jeton; S.nom = nom; stock.ecrire("jarvis_jeton", r.jeton); stock.ecrire("jarvis_nom", nom);
    msg.textContent = ""; $("#code").value = ""; demarrerApp();
  }

  // ---- application ----
  function demarrerApp() {
    montrer("app"); $("#info-appareil").textContent = "Appareil : " + (S.nom || "ce téléphone");
    stock.effacer("jarvis_fil");                      // ancien stockage local : les discussions sont maintenant sur le PC
    if (!/[?&](partage=1|action=(nouveau|piece))/.test(location.search)) ouvrirDiscussionDuJour();   // un partage ouvre sa propre discussion
    traiterLancement();
    sonder(); clearInterval(S.sondage); S.sondage = setInterval(() => { if (!document.hidden) sonder(); }, 5000);
  }

  // ---- réveil à distance (5.12) : le PC ne répond plus -> bouton « Réveiller » (raccourci iPhone) ----
  function infosReveil() { try { return JSON.parse(stock.lire("happy_allumage", "null")); } catch { return null; } }
  function initPlanSiri() {
    if (S.initPlanSiri) return; S.initPlanSiri = true;
    $("#plan-valider").onclick = () => agirPlan($("#carte-plan").dataset.autorisation ? "autoriser" : "valider");
    $("#plan-annuler").onclick = () => agirPlan($("#carte-plan").dataset.autorisation ? "refuser" : "annuler");
    $("#btn-siri").onclick = preparerSiri; $("#btn-batterie").onclick = preparerBatterie; $("#carte-batterie").hidden = !IOS;
    $("#btn-reviser").onclick = reviser;
    $("#rv-fermer").onclick = () => { $("#rv").hidden = true; majRevision(true); };
    document.querySelectorAll("[data-copie]").forEach(b => b.onclick = async () => {
      const t = $("#" + b.dataset.copie).textContent;
      try { await navigator.clipboard.writeText(t); b.textContent = "Copié ✓"; } catch { b.textContent = "Sélectionne et copie"; }
      setTimeout(() => { b.textContent = "Copier"; }, 2000); });
    // lien d'une notification (« Plan à valider ») : /?plan=<id>
    try { const id = new URLSearchParams(location.search).get("plan"); if (id) { S.planDemande = id; history.replaceState(null, "", "/"); } } catch {}
    if (navigator.serviceWorker) navigator.serviceWorker.addEventListener("message", e => {
      const d = e.data || {}; if (d.type === "ouvrir" && d.plan) { S.planDemande = d.plan; sonder(); }
      else if (d.type === "ouvrir" && d.url) suivreLien(new URL(d.url, ORIGINE).searchParams.get("action"));
      if (d.type === "reabonner") garderNotifs();
      if (d.type === "action" && d.message) alerte(d.message);
    });
  }

  function majBandeauReveil() {
    const info = infosReveil(), b = $("#bandeau-reveil");
    if (S.hors === 0 && info && info.repos) {                // joignable, écran éteint : réveil direct par le réseau
      b.hidden = false; $("#btn-reveiller").hidden = false; $("#reveil-texte").textContent = "🌙 PC en mode repos (écran éteint, HAPPY en ligne).";
      $("#btn-reveiller").textContent = "⚡ Réveiller le PC"; return;
    }
    if (!info || !info.actif || S.hors < 2) { b.hidden = true; return; }
    // 10.1 : un téléphone ne peut pas sortir un PC de la veille (Safari n'envoie pas le signal de réveil).
    b.hidden = false;
    $("#reveil-texte").textContent = "💤 Ton PC ne répond pas (en veille ou éteint) : rallume-le sur place. La prochaine fois, choisis « Mode repos » : il reste réveillable d'ici.";
    $("#btn-reveiller").hidden = true;
  }
  async function reveiller() {
    const info = infosReveil(); if (!info) return;
    if (S.hors === 0) {                                       // mode repos : le PC répond, on rallume l'écran
      const r = await api("allumage", { action: "reveiller" });
      alerte(r.ok ? "⚡ " + (r.message || "PC réveillé.") : (r.erreur || "Impossible."));
      if (r.ok) { info.repos = false; stock.ecrire("happy_allumage", JSON.stringify(info)); majBandeauReveil(); }
      return;
    }
  }

  // mise à jour du PC : la page ouverte sur le téléphone se recharge toute seule (jamais en pleine saisie ou conversation)
  let pageVue = "";
  function suivreMiseAJour(page) {
    if (!page || S.base) return;             // en secours sur un autre PC : ses fichiers ne sont pas ceux de cette page
    if (!pageVue) pageVue = page;
    else if (page !== pageVue && !S.attente && !S.ecoute && !C.actif && !$("#saisie").value.trim() && !$("#demande-texte").value.trim()) location.reload();
  }
  function majReacteur(pc) {
    for (const [cle, valeur] of [["cpu", pc.cpu], ["ram", pc.ram]]) {
      const n = Number(valeur), ok = valeur != null && Number.isFinite(n);
      $("#arc-" + cle).style.strokeDasharray = (ok ? Math.max(0, Math.min(100, n)) : 0) + " 100";
      const el = $("#r-" + cle), ecrire = v => { el.textContent = (cle === "ram" ? "RAM " : "") + v + " %"; };
      cancelAnimationFrame(el.raf);
      if (!ok) { el.textContent = (cle === "ram" ? "RAM " : "") + "—"; el.valeur = undefined; continue; }
      const de = el.valeur ?? 0, t0 = performance.now();
      const pas = t => { const k = Math.max(0, Math.min(1, (t - t0) / 600)); el.valeur = de + (n - de) * (1 - Math.pow(1 - k, 3)); ecrire(Math.round(el.valeur)); if (k < 1) el.raf = requestAnimationFrame(pas); };
      el.raf = requestAnimationFrame(pas);
    }
  }
  // arrêt et redémarrage : maintenir le doigt, relâcher annule
  function maintenir(b, agir) {
    let minuteur = null;
    const stop = () => { clearTimeout(minuteur); minuteur = null; b.classList.remove("charge"); };
    const debut = () => { if (minuteur || b.disabled) return; b.classList.add("charge"); minuteur = setTimeout(() => { stop(); agir(); }, 1500); };
    b.onclick = null; b.oncontextmenu = e => e.preventDefault();
    b.addEventListener("pointerdown", debut);
    for (const ev of ["pointerup", "pointerleave", "pointercancel", "blur", "keyup"]) b.addEventListener(ev, stop);
    b.addEventListener("keydown", e => { if ((e.key === "Enter" || e.key === " ") && !e.repeat) { e.preventDefault(); debut(); } });
  }
  // icônes dessinées (mêmes traits partout) à la place des emojis
  const TRAITS = {
    code: "M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16", globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
    note: "M9 18V5l11-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM20 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z", dossier: "M3 6h6l2 3h10v10H3z",
    cadenas: "M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4", lune: "M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11z", veille: "M5 5h6l-6 7h6M13 13h6l-6 7h6",
    tour: "M20 11a8 8 0 1 0-2 6M20 5v6h-6", marche: "M12 3v9M7 6a8 8 0 1 0 10 0", croix: "M6 6l12 12M18 6L6 18", ecran: "M3 4h18v12H3zM8 21h8M12 16v5",
    prec: "M6 5v14M19 5L9 12l10 7z", lecture: "M5 5l9 7-9 7zM17 5v14M21 5v14", suiv: "M18 5v14M5 5l10 7-10 7z",
    moins: "M4 9h4l5-4v14l-5-4H4zM17 12h4", plus: "M4 9h4l5-4v14l-5-4H4zM17 12h5M19.5 9.5v5", muet: "M4 9h4l5-4v14l-5-4H4zM16 9l6 6M22 9l-6 6",
    heure: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l4 2", etoile: "M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z", chrono: "M12 6a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 10v4M9 2h6",
  };
  const ICONES = [
    ['[data-pc="vscode"], [data-secteur="applis"]', "code"], ['[data-pc="chrome"]', "globe"], ['[data-pc="spotify"], [data-secteur="son"]', "note"], ['[data-pc="explorateur"]', "dossier"],
    ['[data-tc="verrouiller"]', "cadenas"], ["#btn-repos-pc", "lune"], ["#btn-veille-pc", "veille"], ['[data-pc="redemarrer"]', "tour"], ['[data-pc="eteindre"], [data-secteur="energie"]', "marche"],
    ['[data-pc="annuler"]', "croix"], ['[data-secteur="ecran"], .acc-raccourcis [data-aller="etat"]', "ecran"], ['[data-tc="precedent"]', "prec"], ['[data-tc="lecture"]', "lecture"], ['[data-tc="suivant"]', "suiv"],
    ['[data-tc="volume-"]', "moins"], ['[data-tc="volume+"]', "plus"], ['[data-tc="muet"]', "muet"], ['.acc-raccourcis [data-dire^="Résume"]', "heure"], ['.acc-raccourcis [data-aller="reviser"]', "etoile"], ['.acc-raccourcis [data-dire^="Lance"]', "chrono"],
  ];
  const icone = nom => {
    const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "trait"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", TRAITS[nom]); s.appendChild(p); return s;
  };
  function placerCurseur() {
    const barre = $("#onglets"), actif = barre.querySelector("button[data-page].actif");
    let c = $("#curseur-onglet");
    if (!c) { c = document.createElement("i"); c.id = "curseur-onglet"; barre.appendChild(c); }
    c.style.opacity = actif && actif.offsetWidth ? 1 : 0;
    if (actif) c.style.transform = "translateX(" + (actif.offsetLeft + actif.offsetWidth / 2 - 18) + "px)";
  }
  // activation « casque » à chaque changement de page : viseurs et balayage (ne bloque jamais le toucher)
  function activerHud() {
    let h = $("#hud-activation");
    if (!h) {
      h = document.createElement("div"); h.id = "hud-activation"; h.setAttribute("aria-hidden", "true");
      for (const c of ["coin hg", "coin hd", "coin bg", "coin bd", "faisceau"]) { const e = document.createElement("i"); e.className = c; h.appendChild(e); }
      document.body.appendChild(h);
    }
    h.classList.remove("joue"); void h.offsetWidth; h.classList.add("joue");
    clearTimeout(h.fin); h.fin = setTimeout(() => h.classList.remove("joue"), 650);
  }
  function initStyle() {
    let pageHud = document.body.dataset.onglet;
    new MutationObserver(() => { if (document.body.dataset.onglet !== pageHud) { pageHud = document.body.dataset.onglet; activerHud(); } })
      .observe(document.body, { attributes: true, attributeFilter: ["data-onglet"] });
    // suit l'onglet actif, quel que soit le code qui le change, et la taille de la barre
    const suivi = new MutationObserver(placerCurseur);
    $$("#onglets button[data-page]").forEach(b => suivi.observe(b, { attributes: true, attributeFilter: ["class"] }));
    new ResizeObserver(placerCurseur).observe($("#onglets"));
    placerCurseur();
    for (const [selecteur, nom] of ICONES) for (const b of $$(selecteur)) {
      const ancien = b.querySelector("span.ico, span[aria-hidden]");
      if (ancien) ancien.replaceWith(icone(nom)); else b.replaceChildren(icone(nom));   // boutons son : l'emoji seul
    }
    $("#btn-ecran").replaceChildren(icone("ecran"), " Voir l'écran");
    // onde lumineuse au toucher
    document.addEventListener("pointerdown", e => {
      const b = e.target.closest && e.target.closest(".tuiles button, .telecommande button, .reacteur button, .acc-raccourcis button, #vues-pc button, .bouton");
      if (!b || b.disabled) return;
      const z = b.getBoundingClientRect(), o = document.createElement("i");
      o.className = "vague"; o.style.left = (e.clientX - z.left) + "px"; o.style.top = (e.clientY - z.top) + "px";
      if (getComputedStyle(b).position === "static") b.style.position = "relative";
      b.style.overflow = "hidden"; b.appendChild(o); setTimeout(() => o.remove(), 500);
    });
  }
  function initReacteur() {
    $$("[data-secteur]").forEach(b => b.onclick = () => {
      $("#carte-telecommande").dataset.secteurActif = b.dataset.secteur;
      if (navigator.vibrate) navigator.vibrate(15);
    });
    $$('[data-pc="eteindre"], [data-pc="redemarrer"]').forEach(b => maintenir(b, async () => {
      b.disabled = true; const r = await api("pc", { action: b.dataset.pc, confirme: true }); b.disabled = false;
      alerte(r.ok ? r.message : r.erreur || "Action impossible.");
    }));
    $("#demande-pc").onsubmit = e => {
      e.preventDefault(); const texte = $("#demande-texte").value.trim();
      if (!texte || S.attente) return;
      $("#demande-texte").value = ""; allerPage("chat"); envoyer(texte);
    };
  }
  async function sonder() {
    initPlanSiri(); majBatterie();
    const r = await api("etat");
    try { window.dispatchEvent(new CustomEvent("happy:etat", { detail: r })); } catch {}
    if (!r.ok) {
      if (S.publication?.ici === 3 && S.publication.etat === "en_cours") $("#envoi-texte").textContent = "HAPPY ne répond plus. Si ton PC fabrique l'installeur lui-même, c'est normal : HAPPY se rouvre tout seul à la fin.";
      if (r.statut !== 401) { majBandeauReveil(); majIle("", true); }
      if (r.statut !== 401) { S.hors++; $("#point").className = "point hors"; $("#sous-titre").textContent = S.pcs.length > 1 ? "Aucun PC joignable" : "PC injoignable"; if (S.hors === 3) alerte(S.pcs.length > 1 ? "Aucun de tes PC ne répond. L'un d'eux est-il allumé, avec HAPPY ouvert ?" : "Je n'arrive plus à joindre ton PC. Est-il allumé et HAPPY ouvert ?"); }
      return;
    }
    if (S.hors >= 2 && S.reveilDemande && Date.now() - S.reveilDemande < 150000) { alerte("⚡ PC réveillé : HAPPY est en ligne."); clearInterval(S.sondeReveil); }
    S.reveilDemande = 0;
    S.hors = 0; S.voixPc = !!r.voix_pc;
    // le PC est revenu : on recharge la page pour retrouver le noyau et le modèle 3D (jamais en pleine saisie)
    if (S.sans3d && !S.attente && !S.ecoute && !C.actif && !$("#saisie").value.trim() && !$("#demande-texte").value.trim() && !document.body.classList.contains("armure-ouverte")) { location.reload(); return; }
    suivreMiseAJour(r.page);
    $("#bandeau-relancer").hidden = !!S.base || r.a_relancer === false;      // absent : la page est neuve, mais le HAPPY qui répond date d'avant
    majReacteur(r.pc || {});
    if (r.allumage) stock.ecrire("happy_allumage", JSON.stringify(r.allumage));
    majBandeauReveil();
    $("#btn-veille-pc").hidden = true;                           // 10.1 : une veille ne se réveille pas d'ici -> mode repos
    $("#btn-repos-pc").hidden = !(r.allumage && r.allumage.repos_possible) || !!(r.allumage && r.allumage.repos);
    if (Array.isArray(r.pcs)) {           // liste des PC du groupe, gardée pour la prochaine panne
      const pcs = r.pcs.filter(p => p && origineValide(p.url)).map(p => ({ nom: String(p.nom || "PC").slice(0, 40), url: origineValide(p.url) }));
      if (pcs.length) { S.pcs = pcs; stock.ecrire("jarvis_pcs", JSON.stringify(pcs)); }
    }
    S.pcNom = S.pcs.length > 1 ? String(r.pc_nom || "") : "";
    revenirSiPossible();
    if (r.nom && r.nom !== S.nomIA) {    // 6.2 : le nom que l'utilisateur a donné à son assistant (HAPPY par défaut)
      S.nomIA = String(r.nom).slice(0, 20); stock.ecrire("jarvis_nom_ia", S.nomIA);
      const l = S.nomIA.replace(/\./g, ""); $(".titre .marque").textContent = /^[A-Za-zÀ-ÿ]{2,8}$/.test(l) ? l.toUpperCase().split("").join(".") + "." : S.nomIA.toUpperCase();
      if (!S.chat) $("#titre-chat").textContent = S.nomIA;
    }
    if (r.langue) majLangue(r.langue);
    if (r.mode_vie) V.recevoir(r.mode_vie, true);
    if (r.theme) { appliquerTheme(r.theme.nom, r.theme.mode, r.theme.perso); const cat = P.catalogue(); $("#info-theme").textContent = V.coeur() ? "En ce moment, ce sont les couleurs du mode " + V.etat.nom + "." : "Thème actuel : " + (cat[r.theme.nom] ? cat[r.theme.nom].libelle : r.theme.nom) + (S.mode === "clair" ? " · clair" : " · sombre"); }
    const libelle = { veille: "En ligne", reflexion: "Réflexion…", ecoute: "Écoute sur le PC", parle: "Parle sur le PC" };
    $("#sous-titre").textContent = (r.ia ? (libelle[r.etat] || "En ligne") : "IA non configurée") + (S.pcNom ? " · " + S.pcNom : "");
    $("#point").className = "point " + (!r.ia ? "hors" : (r.etat === "veille" ? "ok" : "travail"));
    const b = r.pc && r.pc.batterie, puce = $("#puce-pc");
    if (b) { puce.textContent = `PC ${b.pct}%${b.secteur ? " ⚡" : ""}`; puce.className = "puce " + (b.pct <= 20 && !b.secteur ? "bas" : "ok"); }
    else { puce.textContent = "PC en ligne"; puce.className = "puce ok"; }
    majEtat(r);
    majPlan(r.plan); majPublication(r.publication);
    $("#acc-plan").hidden = $("#carte-plan").hidden; $("#acc-plan").textContent = r.plan?.visage ? "🚀 HAPPY attend ton accord ›" : "🧭 Un plan attend ta validation ›";
    majRevision();
  }

  // ---- 6.0 : révision (mêmes paquets que sur le PC) ----
  const RV = { cartes: [], i: 0, bons: 0 };
  async function majRevision(force) {
    if (!force && Date.now() - (S.rvT || 0) < 60000) return;
    S.rvT = Date.now();
    const r = await api("revision"); const c = $("#carte-revision"); if (!c || !r.ok && r.statut) return;
    const n = (r.paquets || []).length; c.hidden = !n;
    $("#t-rv-n").textContent = n ? String(r.dues || 0) : "–";
    $("#t-rv-arc").style.setProperty("--p", n ? Math.min(100, (r.dues || 0) * 5) : 0);
    $("#rv-info").textContent = r.dues ? `${r.dues} carte${r.dues > 1 ? "s" : ""} à revoir · ${n} paquet${n > 1 ? "s" : ""}` : `Rien de dû pour l'instant · ${n} paquet${n > 1 ? "s" : ""}`;
  }
  async function reviser() {
    const r = await api("revision", { cle: "session", valeur: { n: 10 } });
    if (!r.cartes || !r.cartes.length) { alerte("Rien à réviser pour l'instant."); return; }
    Object.assign(RV, { cartes: r.cartes, i: 0, bons: 0 }); $("#rv").hidden = false; carteRevision();
  }
  function carteRevision() {
    const c = RV.cartes[RV.i], z = $("#rv-scene"); z.textContent = "";
    $("#rv-prog").textContent = `${RV.i + 1} / ${RV.cartes.length}`;
    const carte = document.createElement("div"); carte.className = "rv-carte";
    const s = document.createElement("small"); s.textContent = c.paquet_titre; const q = document.createElement("div"); q.className = "q"; q.textContent = c.question;
    carte.append(s, q); z.appendChild(carte);
    const suite = () => { RV.i++; RV.i < RV.cartes.length ? carteRevision() : finRevision(); };
    const bouton = (texte, prim, f) => { const b = document.createElement("button"); b.type = "button"; b.className = "bouton" + (prim ? " primaire" : ""); b.textContent = texte; b.onclick = f; return b; };
    if (c.type === "qcm") {
      const box = document.createElement("div"); box.className = "rv-choix";
      c.choix.forEach((t, k) => { const b = document.createElement("button"); b.type = "button"; b.textContent = `${"ABCD"[k]}. ${t}`;
        b.onclick = async () => { box.querySelectorAll("button").forEach(x => x.disabled = true);
          const r = await api("revision", { cle: "repondre", valeur: { paquet: c.paquet, carte: c.id, choix: k } }); if (!r.ok) return;
          box.children[r.bonne].classList.add("bonne"); if (r.reussi) RV.bons++; else b.classList.add("fausse");
          const e = document.createElement("p"); e.className = "rv-expl"; e.textContent = (r.reussi ? "✓ Exact. " : "✕ Raté. ") + (r.explication || "");
          z.append(e, bouton(RV.i + 1 < RV.cartes.length ? "Suivante" : "Terminer", true, suite)); };
        box.appendChild(b); });
      z.appendChild(box);
    } else {
      const rep = document.createElement("div"); rep.className = "r"; rep.textContent = c.reponse; rep.hidden = true; carte.appendChild(rep);
      const voir = bouton("Voir la réponse", true, () => { rep.hidden = false; voir.remove();
        const repondre = ok => async () => { await api("revision", { cle: "repondre", valeur: { paquet: c.paquet, carte: c.id, reussi: ok } }); if (ok) RV.bons++; suite(); };
        z.append(bouton("✓ Je savais", true, repondre(true)), bouton("✕ À revoir", false, repondre(false))); });
      z.appendChild(voir);
    }
  }
  function finRevision() {
    const z = $("#rv-scene"); z.textContent = ""; $("#rv-prog").textContent = "";
    const f = document.createElement("div"); f.className = "rv-fin"; const b = document.createElement("b"); b.textContent = `${RV.bons} / ${RV.cartes.length}`;
    const p = document.createElement("p"); p.textContent = RV.bons === RV.cartes.length ? "Parfait !" : "Les cartes ratées reviennent bientôt.";
    f.append(b, p); z.appendChild(f); majRevision(true);
  }

  // ---- 6.0 : plan de l'agent (à valider ici : le téléphone appairé, c'est toi) ----
  const NIV = { lecture: "lecture", ecriture: "écriture", action: "action" };
  function majPlan(p) {
    const c = $("#carte-plan"); if (!c) return;
    if (!p) { c.hidden = true; return; }
    c.hidden = false; c.dataset.id = p.id;
    const nom = p.mode === "travail" ? "Travail" : "Plan";
    const envoi = p.mode === "envoi";                                  // le code de HAPPY, testé, attend ton « oui » pour partir sur GitHub
    $("#plan-statut").textContent = envoi ? "🚀 Envoi sur GitHub à valider" : p.mode === "publication" ? "🚀 Publication à lancer" : p.mode === "signature" ? "✍️ Installeur à signer" : p.mode === "signature_preparer" ? "✍️ Signature à préparer" : p.autorisation ? "🔐 Autorisation demandée" : ({ propose: `🧭 ${nom} à valider`, en_cours: `⚙️ ${nom} en cours`, termine: `✅ ${nom} terminé`, echec: `⚠️ ${nom} interrompu` }[p.etat] || nom);
    $("#plan-titre").textContent = p.titre || "";
    const ol = $("#plan-etapes"); ol.textContent = "";
    p.etapes.forEach(e => { const li = document.createElement("li"); li.className = e.etat; li.textContent = e.libelle;
      const em = document.createElement("em"); em.textContent = NIV[e.niveau] || e.niveau; li.appendChild(em); ol.appendChild(li); });
    $("#plan-message").textContent = p.autorisation ? "HAPPY veut : " + p.autorisation : (p.message || "");
    $("#plan-boutons").hidden = !(p.etat === "propose" || p.autorisation);
    $("#plan-valider").textContent = envoi ? "Envoyer" : p.mode === "publication" ? "Lancer" : p.mode === "signature" ? "Signer et publier" : p.mode === "signature_preparer" ? "Préparer" : p.autorisation ? "Autoriser" : p.mode === "travail" ? "Démarrer" : "Valider et lancer";
    $("#plan-annuler").textContent = envoi ? "Ne pas envoyer" : p.autorisation ? "Refuser" : "Annuler";
    c.dataset.autorisation = p.autorisation ? "1" : ""; c.dataset.visage = p.visage ? "1" : "";
    if (S.planDemande === p.id) { S.planDemande = null; allerPage("chat"); c.classList.add("surligne"); c.scrollIntoView({ block: "nearest" }); }
  }
  // ---- la publication de HAPPY, étape par étape ; pas de pourcentage quand la durée est inconnue ----
  function majPublication(p) {
    const c = $("#carte-envoi"); S.publication = p; c.hidden = !p; if (!p) return;
    c.dataset.etat = p.etat; $("#envoi-titre").textContent = "🚀 " + p.titre;
    $("#envoi-part").textContent = p.etat === "fini" ? "✓" : p.part === null ? `${p.ici + 1} / ${p.etapes.length}` : Math.floor(p.part * 100) + " %";
    const ol = $("#envoi-etapes"); if (ol.children.length !== p.etapes.length) ol.replaceChildren(...p.etapes.map(() => { const li = document.createElement("li"); li.append(document.createElement("i"), document.createElement("span")); li.firstChild.append(document.createElement("b")); return li; }));
    [...ol.children].forEach((li, n) => {
      const ici = n === p.ici && p.etat !== "fini"; li.className = ici ? "ici" : n <= p.ici ? "fait" : ""; li.lastChild.textContent = p.etapes[n];
      li.classList.toggle("indet", ici && p.etat === "en_cours" && p.part === null);
      li.querySelector("b").style.width = ici && p.part !== null ? Math.max(3, p.part * 100) + "%" : "";
      if (ici) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    });
    $("#envoi-texte").textContent = p.texte; $("#envoi-tests").textContent = p.tests || ""; $("#envoi-tests").hidden = !p.tests;
  }
  async function agirPlan(action) {
    const c = $("#carte-plan"), id = c.dataset.id; let preuve = {};
    if (action === "valider" && c.dataset.visage) {            // publier HAPPY : Face ID (ou l'empreinte) à chaque fois, vérifié par le PC pour cette demande-là
      const d = await api("agent", { action: "defi", id }); if (!d.ok) { alerte(d.message || d.erreur || "PC injoignable : réessaie."); return; }
      try { preuve = await window.HAPPY_VERROU.signer(d); } catch { alerte("Pas reconnu, ou annulé. Rien n'est parti."); return; }
    }
    const r = await api("agent", { action, id, ...preuve });
    if (r.message) alerte(r.message);
    if (r.ok) majPlan(r.plan);
  }

  // ---- la batterie de l'iPhone, envoyée par un raccourci ----
  const relevee = d => { const j = new Date(d.t * 1000), h = j.toLocaleString(HappyLangue.locale(), { ...(j.toDateString() === new Date().toDateString() ? {} : { weekday: "short" }), hour: "2-digit", minute: "2-digit" }); return d.charge ? `${d.niveau} %, en charge, relevé à ${h}` : `${d.niveau} %, relevé à ${h}`; };
  async function majBatterie(attendue = 0) {
    const r = await api("batterie"), d = r.ok && r.derniere, z = $("#bat-info"); if (!r.ok || (attendue && (!d || d.t < attendue))) return false;
    z.textContent = d ? relevee(d) : r.relie ? "Adresse prête : j'attends le premier envoi du raccourci." : ""; if (r.relie) $("#btn-batterie").textContent = "Refaire l'adresse"; return true;
  }
  async function preparerBatterie() {
    const deja = await api("batterie"); if (deja.relie && !confirm(HappyLangue.t("Faire une nouvelle adresse ? L'ancienne ne marchera plus, il faudra la recoller dans le raccourci."))) return;
    const r = await api("batterie/jeton", {}); if (!r.ok || !r.jeton) { alerte(r.erreur || "Impossible de créer l'adresse."); return; }
    $("#bat-url").textContent = `${S.base || location.origin}/api/batterie/${r.jeton}?niveau=`; $("#bat-guide").hidden = false; await majBatterie();
    const tour = preparerBatterie.tour = Date.now(), debut = tour / 1000 - 1;                                  // l'essai ▶ s'affiche ici, sans rien toucher
    const guetter = async () => { if (preparerBatterie.tour !== tour || Date.now() - tour > 1200000 || !$("#bat-url").isConnected) return; if (!document.hidden && await majBatterie(debut)) return alerte("Batterie reçue : le raccourci marche."); setTimeout(guetter, 4000); }; guetter();
  }

  // ---- 6.0 : raccourci Siri ----
  async function preparerSiri() {
    if (!confirm("Créer un jeton pour le raccourci Siri ? (un éventuel ancien jeton Siri de ce téléphone sera révoqué)")) return;
    const r = await api("siri/jeton", {});
    if (!r.ok || !r.jeton) { alerte(r.erreur || "Impossible de créer le jeton."); return; }
    $("#siri-url").textContent = (S.base || location.origin) + "/api/discuter";
    $("#siri-jeton").textContent = "Bearer " + r.jeton;
    $("#siri-guide").hidden = false;
  }

  function majEtat(r) {
    const LIB = { veille: ["En veille", "--muted"], ecoute: ["À l'écoute", "--gold"], reflexion: ["Réflexion", "--amber"], parle: ["Réponse", "--accent"] };
    const [lib, couleur] = LIB[r.etat] || LIB.veille;
    if (S.sphEtat) S.sphEtat.definirEtat(LIB[r.etat] ? r.etat : "veille");
    if (S.sphAccueil) S.sphAccueil.definirEtat(LIB[r.etat] ? r.etat : "veille");
    const leg = $("#legende-etat"); leg.textContent = lib; leg.style.color = "var(" + couleur + ")";
    const jauges = $("#jauges"); jauges.textContent = "";
    for (const [nom, val] of [["CPU", r.pc.cpu], ["Mémoire", r.pc.ram], ["Disque", r.pc.disque]]) {
      const d = document.createElement("div"); d.className = "jauge-r"; const c = document.createElement("div"); c.className = "cercle";
      c.style.setProperty("--p", val == null ? 0 : val); c.style.setProperty("--c", val > 88 ? "var(--red)" : val > 70 ? "var(--gold)" : "var(--accent)");
      const b = document.createElement("b"); b.textContent = val == null ? "—" : val; c.appendChild(b);
      const s = document.createElement("small"); s.textContent = nom; d.append(c, s); jauges.appendChild(d);
    }
    rendreModes(r.modes || []);
    majAccueil(r);
    MIN.liste = r.minuteurs || []; MIN.conc = r.concentration || null; MIN.recu = Date.now(); rendreMinuteurs();
    $("#carte-telecommande").hidden = !r.telecommande;
    if (r.securite) {
      $("#carte-securite").hidden = false; S.securite = r.securite.arme;
      $("#securite-etat").textContent = r.securite.arme ? "ACTIF : en cas d'intrusion, photo sur Telegram et PC verrouillé." : "Inactif. Active-le en partant : je surveille ton PC.";
      $("#btn-securite").textContent = r.securite.arme ? "Désactiver" : "Activer";
      $("#btn-securite").classList.toggle("danger", !!r.securite.arme);
    }
    const b = r.pc.batterie;
    $("#batterie").textContent = b ? `Batterie : ${b.pct} % — ${b.secteur ? "sur secteur" : "sur batterie"}` : "Pas de batterie détectée (PC fixe).";
    liste($("#liste-agenda"), r.agenda.map(e => [e.titre, e.quand]), "Rien de prévu.");
    rendreTaches(r.taches || []);
    liste($("#liste-notifs"), r.notifs.map(n => [n.texte, n.heure]), "Aucune notification récente.");
  }
  function rendreModes(modes) {
    const zone = $("#liste-modes"); zone.textContent = "";
    if (!modes.length) { const p = document.createElement("div"); p.className = "mode vide"; p.textContent = "Aucune routine. Crée-les sur le PC : Réglages › Modes (ex : « routine travail » ouvre VS Code et Spotify)."; zone.appendChild(p); return; }
    for (const m of modes) {
      const b = document.createElement("button"); b.type = "button"; b.className = "mode";
      const ic = document.createElement("i"); ic.textContent = "▶"; const t = document.createElement("span");
      const n = document.createElement("b"); n.textContent = m.nom; const d = document.createElement("small"); d.textContent = (m.etapes || []).join(" · ");
      t.append(n, d); b.append(ic, t);
      b.onclick = async () => { if (m.eteint && !confirm("Cette routine ÉTEINT ton PC (compte à rebours annulable). Continuer ?")) return; b.disabled = true; const r = await api("mode", { nom: m.nom, confirme: !!m.eteint }); b.disabled = false; alerte(r.ok ? (r.message || "Routine lancée.") : (r.erreur || "Impossible de lancer cette routine.")); };
      zone.appendChild(b);
    }
  }
  // ---- tâches à faire : ajouter, cocher, supprimer ----
  function jourCourt(iso) { const d = new Date(iso + "T00:00:00"); return isNaN(d) ? iso : d.toLocaleDateString(HappyLangue.locale(), { day: "numeric", month: "short" }); }
  function rendreTaches(taches) {
    const ul = $("#liste-taches"), signature = JSON.stringify(taches);
    if (ul.dataset.signature === signature) return;          // rien n'a changé : on ne retouche pas l'affichage
    ul.dataset.signature = signature; ul.textContent = "";
    if (!taches.length) { const li = document.createElement("li"); li.className = "vide"; li.textContent = "Aucune tâche en attente."; ul.appendChild(li); return; }
    for (const t of taches) {
      const li = document.createElement("li"); li.className = "tache" + (t.fait ? " fait" : "");
      const coche = document.createElement("button"); coche.type = "button"; coche.className = "coche";
      coche.setAttribute("aria-label", t.fait ? "Marquer comme à faire : " + t.texte : "Marquer comme terminée : " + t.texte);
      const case_ = document.createElement("span"); case_.className = "case"; case_.textContent = t.fait ? "✓" : ""; coche.appendChild(case_);
      const corps = document.createElement("div"); corps.className = "tache-corps";
      const texte = document.createElement("span"); texte.className = "tache-texte"; texte.textContent = t.texte; corps.appendChild(texte);
      const infos = [];
      if (t.priorite === "haute") infos.push(["▲ haute", "haute"]); else if (t.priorite === "basse") infos.push(["▽ basse", ""]);
      if (t.echeance) infos.push([(t.en_retard ? "en retard · " : "") + jourCourt(t.echeance), t.en_retard ? "retard" : ""]);
      if (infos.length) {
        const petit = document.createElement("small"); petit.className = "tache-info";
        infos.forEach(([lib, cls], i) => { const b = document.createElement("span"); if (cls) b.className = cls; b.textContent = lib; if (i) petit.append(" · "); petit.appendChild(b); });
        corps.appendChild(petit);
      }
      const suppr = document.createElement("button"); suppr.type = "button"; suppr.className = "tache-suppr"; suppr.textContent = "✕";
      suppr.setAttribute("aria-label", "Supprimer la tâche : " + t.texte);
      coche.onclick = () => agirTache({ action: "basculer", id: t.id }, coche);
      suppr.onclick = () => { if (confirm("Supprimer cette tâche ?\n« " + t.texte + " »")) agirTache({ action: "supprimer", id: t.id }, suppr); };
      li.append(coche, corps, suppr); ul.appendChild(li);
    }
  }
  async function agirTache(corps, bouton) {
    if (bouton) bouton.disabled = true;
    const r = await api("taches", corps);
    if (bouton) bouton.disabled = false;
    if (Array.isArray(r.taches)) rendreTaches(r.taches);
    const msg = r.ok ? (corps.action === "ajouter" ? r.message : "") : (r.message || r.erreur || "Action impossible pour le moment.");
    if (msg) alerte(msg);
    return r;
  }
  $("#form-tache").onsubmit = async e => {
    e.preventDefault();
    const champ = $("#tache-texte"), texte = champ.value.trim();
    if (!texte) { alerte("Écris d'abord la tâche."); champ.focus(); return; }
    const r = await agirTache({ action: "ajouter", texte, echeance: $("#tache-echeance").value, priorite: $("#tache-priorite").value }, $("#btn-tache"));
    if (r.ok) { champ.value = ""; $("#tache-echeance").value = ""; $("#tache-priorite").value = "normale"; }
  };

  function liste(ul, lignes, vide) {
    ul.textContent = "";
    if (!lignes.length) { const li = document.createElement("li"); li.className = "vide"; li.textContent = vide; ul.appendChild(li); return; }
    for (const [texte, petit] of lignes) {
      const li = document.createElement("li"), a = document.createElement("span"); a.textContent = texte; li.appendChild(a);
      if (petit) { const s = document.createElement("small"); s.textContent = petit; li.appendChild(s); }
      ul.appendChild(li);
    }
  }

  // ---- discussion ----
  const SUGGESTIONS = ["Quelle heure est-il ?", "Qu'est-ce que j'ai de prévu ?", "Quel temps fait-il ?", "Fais le bilan de ma journée"];
  function afficherFil() {
    const fil = $("#fil"); fil.textContent = "";
    $("#titre-chat").textContent = (S.chat && S.chat.titre) || S.nomIA || "HAPPY";
    if (!S.messages.length) {
      const a = document.createElement("div"); a.className = "accueil";
      if (!S.cvAccueil) { S.cvAccueil = document.createElement("canvas"); S.cvAccueil.className = "sphere"; S.cvAccueil.setAttribute("aria-hidden", "true"); S.sphAccueil = new Sphere2D(S.cvAccueil); }
      const salut = document.createElement("div"); salut.className = "salut"; salut.append("Bonjour", Object.assign(document.createElement("b"), { textContent: S.nom ? " · " + S.nom : "" }));
      const t = document.createElement("p"); t.className = "sous"; t.textContent = "Je suis " + (S.nomIA || "HAPPY") + ", joignable depuis ton PC.";
      const sug = document.createElement("div"); sug.className = "suggestions";
      for (const x of SUGGESTIONS) { const b = document.createElement("button"); b.type = "button"; b.textContent = x; b.onclick = () => envoyer(x); sug.appendChild(b); }
      a.append(S.cvAccueil, salut, t, sug); fil.appendChild(a); return;
    }
    for (const m of S.messages) bulle(m.role, m.texte, false, m.t);
    fil.scrollTop = fil.scrollHeight;
  }
  const heureDe = t => { const d = t ? new Date(t * 1000) : new Date(); return d.toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" }); };
  function bulle(role, texte, defiler = true, t = null) {
    const d = document.createElement("div"); d.className = "bulle " + role;
    if (role === "toi" || role === "jarvis") {                                 // même présentation que sur le PC : nom + heure, puis le texte
      const nom = document.createElement("div"); nom.className = "nom";
      const n = document.createElement("span"); n.textContent = role === "toi" ? "Vous" : "Happy"; const h = document.createElement("em"); h.textContent = heureDe(t);
      nom.append(n, h); const corps = document.createElement("div"); corps.className = "corps"; d.append(nom, corps);
      if (role === "jarvis") { d._texte = texte; corps.dataset.brut = texte; rendreCorps(corps); } else corps.textContent = texte;
    } else d.textContent = texte;
    const fil = $("#fil"); fil.appendChild(d); if (defiler) fil.scrollTop = fil.scrollHeight; return d;
  }

  // ---- mise en forme des réponses : le même moteur Markdown que le Chat IA du PC (web/md.js) ----
  let MD = null;
  import("/md.js").then(m => { MD = m; $$(".bulle .corps[data-brut]").forEach(rendreCorps); }).catch(() => {});
  function rendreCorps(corps) {
    const t = corps.dataset.brut || "";
    if (!MD) { corps.textContent = t; return; }                  // pas encore chargé : texte brut, refait au chargement
    delete corps.dataset.brut; corps.classList.add("md");
    corps.innerHTML = MD.rendreMarkdown(t);                      // tout est échappé AVANT la mise en forme (md.js)
    imagesIA(corps); dessinerDiagrammes(corps);
  }
  // images créées par HAPPY : chargées avec le jeton du téléphone (pas d'adresse lisible sans lui)
  const chargerImage = async src => { const r = await fetch(urlApi(src.replace(/^\/api\//, "")), { headers: { Authorization: "Bearer " + S.jeton } }); return r.ok ? URL.createObjectURL(await r.blob()) : null; };
  function imagesIA(racine) {
    racine.querySelectorAll("img.img-ia[data-src]").forEach(async img => {
      const src = img.dataset.src; img.removeAttribute("data-src");
      try {
        const u = await chargerImage(src); if (u) img.src = u; else img.alt = "Image introuvable sur ce PC.";
      } catch { img.alt = "Image indisponible (PC injoignable)."; }
    });
  }
  let mermaidPret = null, nDiag = 0;
  function chargerMermaid() {
    if (!mermaidPret) mermaidPret = new Promise((ok, ko) => {
      const sc = document.createElement("script"); sc.src = "/vendor/mermaid.min.js";
      sc.onload = () => { window.mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: document.documentElement.dataset.mode === "clair" ? "default" : "dark" }); ok(window.mermaid); };
      sc.onerror = () => { mermaidPret = null; ko(new Error("mermaid")); }; document.head.appendChild(sc);
    });
    return mermaidPret;
  }
  async function dessinerDiagrammes(racine) {
    const blocs = [...racine.querySelectorAll(".bloc.diag:not([data-fait])")]; if (!blocs.length) return;
    let mm; try { mm = await chargerMermaid(); } catch { return; }
    for (const b of blocs) {
      b.dataset.fait = "1"; const id = "mdiag" + (++nDiag), zone = b.querySelector(".diag-zone");
      try { const { svg } = await mm.render(id, b.querySelector(".diag-code code").textContent); zone.innerHTML = svg; b.classList.add("dessine"); }
      catch { zone.innerHTML = '<div class="diag-err">Diagramme non dessiné : demande « corrige le diagramme ».</div>'; }
      finally { const tmp = document.getElementById("d" + id); if (tmp && tmp.parentElement === document.body) tmp.remove(); }
    }
  }
  function initBlocs() {   // boutons des blocs de code et des diagrammes (copier, enregistrer)
    $("#fil").addEventListener("click", async e => {
      const b = e.target.closest("button"); if (!b) return;
      const bloc = b.closest(".bloc"); if (!bloc) return;
      if (b.hasAttribute("data-copier")) {
        const code = (bloc.querySelector(".diag-code code") || bloc.querySelector("pre code") || {}).textContent || "";
        try { await navigator.clipboard.writeText(code); alerte("Copié."); } catch { alerte("Copie impossible sur ce téléphone."); }
      } else if (b.hasAttribute("data-diag-svg")) {
        const svg = bloc.querySelector(".diag-zone svg"); if (!svg) return;
        const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([svg.outerHTML], { type: "image/svg+xml" }));
        a.download = "diagramme.svg"; document.body.appendChild(a); a.click(); a.remove();
      }
    });
    $("#fil").addEventListener("click", e => {          // liens : toujours dans un nouvel onglet, hors de l'appli
      const a = e.target.closest("a[data-externe]"); if (a) { e.preventDefault(); window.open(a.href, "_blank", "noopener"); }
    });
  }

  // ---- photos et documents ----
  S.photos = []; S.docs = [];
  const EXT_DOCS = /\.(pdf|docx|pptx|xlsx|odt|ods|odp|txt|md|csv|json|py|js|ts|html|css|java|c|cpp|cs|php|sql|sh)$/i;
  function rendrePieces() {
    setTimeout(majSaisie, 0);
    const z = $("#pieces"); z.textContent = "";
    z.hidden = !S.photos.length && !S.docs.length; if (z.hidden) return;
    for (const d of S.docs) {
      const c = document.createElement("span"); c.className = "piece doc" + (d.avertissement ? " alerte" : "");
      const t = document.createElement("span"); t.textContent = (d.avertissement ? "⚠ " : "📄 ") + d.nom; t.title = d.avertissement || "Document de la discussion";
      const x = document.createElement("button"); x.type = "button"; x.textContent = "×"; x.setAttribute("aria-label", "Retirer " + d.nom);
      x.onclick = async () => { const r = await api("piece/retirer", { chat: S.chat && S.chat.id, id: d.id }); if (r.ok) { S.docs = r.documents || []; rendrePieces(); } };
      c.append(t, x); z.appendChild(c);
    }
    for (const ph of S.photos) {
      const c = document.createElement("span"); c.className = "piece photo";
      const i = document.createElement("img"); i.src = ph.url; i.alt = ph.nom;
      const x = document.createElement("button"); x.type = "button"; x.textContent = "×"; x.setAttribute("aria-label", "Retirer la photo");
      x.onclick = () => { URL.revokeObjectURL(ph.url); S.photos = S.photos.filter(p => p !== ph); rendrePieces(); };
      c.append(i, x); z.appendChild(c);
    }
  }
  // photo réduite sur le téléphone (1600 px, JPEG) : envoi rapide, et assez net pour lire une page de cahier
  async function reduireImage(f) {
    try {
      const bmp = await createImageBitmap(f, { imageOrientation: "from-image" });
      const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height)), c = document.createElement("canvas");
      c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k); c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
      return await new Promise(ok => c.toBlob(b => ok(b || f), "image/jpeg", 0.85));
    } catch { return f; }
  }
  async function envoyerPiece(f) {
    const image = /^image\//.test(f.type) && !/svg/.test(f.type);
    if (!image && !EXT_DOCS.test(f.name || "")) { alerte(`« ${f.name} » : format non lu (photos, PDF, Word, PowerPoint, Excel, texte).`); return; }
    const corps = image ? await reduireImage(f) : f;
    if (corps.size > 15 * 1024 * 1024) { alerte(`« ${f.name} » dépasse 15 Mo.`); return; }
    const nom = image ? (f.name || "photo").replace(/\.[^.]*$/, "") + ".jpg" : f.name;
    alerte(image ? "Envoi de la photo…" : `Lecture de « ${nom} » sur le PC…`);
    let r = {};
    try {
      const rep = await fetch(urlApi("piece"), { method: "POST", body: corps, headers: {
        Authorization: "Bearer " + S.jeton, "Content-Type": image ? "image/jpeg" : (f.type || "application/octet-stream"),
        "X-Nom": encodeURIComponent(nom), "X-Chat": (S.chat && S.chat.id) || "" } });
      try { r = await rep.json(); } catch {}
      r.ok = rep.ok && r.ok !== false;
    } catch { r = { ok: false, erreur: "PC injoignable." }; }
    if (!r.ok) { alerte(r.erreur || "Envoi impossible."); return; }
    if (r.chat && (!S.chat || S.chat.id !== r.chat.id)) { S.chat = r.chat; $("#titre-chat").textContent = r.chat.titre || "HAPPY"; }
    if (r.type === "image") S.photos.push({ id: r.id, nom, url: URL.createObjectURL(corps) });
    else { S.docs = r.documents || []; alerte(r.message || "Document lu."); }
    rendrePieces();
  }
  function initPieces() {
    $("#btn-piece").onclick = () => $("#fichier").click();
    $("#fichier").onchange = async e => { const fs = [...e.target.files]; e.target.value = ""; for (const f of fs.slice(0, 6)) await envoyerPiece(f); };
  }

  // ---- partage depuis une autre appli + raccourcis de l'icône ----
  /** Un raccourci de l'icône ou une notification : /?action=<écran>. Les pages du PC (m-fonctions.js) se chargent juste après ce fichier. */
  function suivreLien(action) {
    if (action === "etat") return allerPage("etat");
    if (action === "parler") return void $("#btn-voix").click();
    if (!action || action === "nouveau" || action === "piece") return;
    const aller = () => { const F = window.HAPPY_FONCTIONS; if (F && (action === "tout" || F.connait(action))) F.ouvrir(action); };
    if (window.HAPPY_FONCTIONS) aller(); else addEventListener("happy:fonctions", aller, { once: true });
  }
  async function traiterLancement() {
    const q = new URLSearchParams(location.search), action = q.get("action"), partage = q.get("partage");
    if (action || partage) { try { history.replaceState(null, "", "/"); } catch {} }
    suivreLien(action);
    if (action === "nouveau" || action === "piece" || partage === "1") allerPage("chat");
    if (action === "nouveau") nouvelleDiscussion();
    if (action === "piece") { nouvelleDiscussion(); $("#btn-piece").classList.add("appel"); alerte("Touche 📎 pour prendre une photo ou choisir un document."); }
    if (partage !== "1" || !("caches" in window)) return;
    try {
      const c = await caches.open("jarvis-partage"), m = await c.match("/partage/meta"); if (!m) return;
      const meta = await m.json(); nouvelleDiscussion();
      for (let i = 0; i < (meta.n || 0); i++) {
        const r = await c.match("/partage/f/" + i); if (!r) continue;
        await envoyerPiece(new File([await r.blob()], meta.noms[i] || "partage", { type: meta.types[i] || "" }));
      }
      for (const k of await c.keys()) await c.delete(k);
      if (meta.lien) $("#saisie").value = "Résume-moi cette page : " + meta.lien;
      else if (meta.texte || meta.titre) $("#saisie").value = [meta.titre, meta.texte].filter(Boolean).join(" — ");
      else if (meta.n) $("#saisie").value = S.photos.length ? "Que vois-tu sur cette photo ?" : "Fais-moi un résumé de ce document.";
      alerte("Partagé avec HAPPY : complète ta demande puis envoie.");
    } catch { alerte("Le contenu partagé n'a pas pu être lu."); }
  }

  // ---- minuteurs (compte à rebours en direct) et télécommande ----
  const MIN = { liste: [], conc: null, recu: 0 };
  const hms = s => { s = Math.max(0, Math.round(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = s % 60; return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0"); };
  function rendreMinuteurs() {
    const ec = (Date.now() - MIN.recu) / 1000, lignes = MIN.liste.map(m => [m.libelle || "Minuteur", hms(m.reste_s - ec)]);
    if (MIN.conc) lignes.unshift([`Concentration ${MIN.conc.cycle}/${MIN.conc.cycles} · ${MIN.conc.phase}${MIN.conc.tache ? " · " + MIN.conc.tache : ""}`, hms(MIN.conc.reste_s - ec)]);
    $("#carte-minuteurs").hidden = !lignes.length;
    if (lignes.length) liste($("#liste-minuteurs"), lignes, "");
  }
  setInterval(() => { if (!document.hidden && !$("#page-etat").hidden && (MIN.liste.length || MIN.conc)) rendreMinuteurs(); }, 1000);
  function initTelecommande() {
    $("#btn-reveiller").onclick = reveiller;
    $("#btn-repos-pc").onclick = async () => {
      if (!confirm("Mode repos : écran éteint et session verrouillée, mais HAPPY reste en ligne. Tu le réveilles d'ici, instantanément. Continuer ?")) return;
      const r = await api("allumage", { action: "repos", confirme: true });
      alerte(r.message || r.erreur || "Impossible."); sonder();
    };
    $("#btn-veille-pc").onclick = async () => {
      if (!confirm("Mettre le PC en veille ? Tu pourras le réveiller depuis ici (bouton « Réveiller le PC »).")) return;
      const r = await api("allumage", { action: "veille", confirme: true });
      alerte(r.message || r.erreur || "Impossible.");
    };
    $("#btn-securite").onclick = async () => {
      const r = await api("securite", { action: S.securite ? "desactiver" : "activer" });
      alerte(r.message || r.erreur || "Impossible."); sonder();
    };
    $$("[data-pc]").forEach(b => b.onclick = async () => {
      const action = b.dataset.pc, arret = action === "eteindre" || action === "redemarrer";
      if (arret && !confirm((action === "eteindre" ? "Éteindre" : "Redémarrer") + " le PC dans 60 secondes ? Enregistre ton travail avant.")) return;
      b.disabled = true; const r = await api("pc", { action, confirme: arret }); b.disabled = false;
      alerte(r.ok ? r.message : r.erreur || "Action impossible.");
    });
    initReacteur();
    $$("#vues-pc button").forEach(b => b.onclick = () => {
      $("#page-etat .grille").dataset.actif = b.dataset.vue;
      $$("#vues-pc button").forEach(x => x.classList.toggle("actif", x === b));
    });
    initDirect();
    $("#btn-ecran").onclick = async () => {
      arreterDirect();
      const b = $("#btn-ecran"), img = $("#img-ecran"); b.disabled = true;
      try {
        const r = await fetch(urlApi("pc"), { method: "POST", cache: "no-store", headers: { "Content-Type": "application/json", Authorization: "Bearer " + S.jeton }, body: JSON.stringify({ action: "ecran" }) });
        if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erreur || "code " + r.status);
        if (img.src) URL.revokeObjectURL(img.src);
        img.src = URL.createObjectURL(await r.blob()); img.hidden = false;
      } catch (e) { alerte("Impossible de voir l'écran : " + e.message); }
      b.disabled = false;
    };
    $$("[data-tc]").forEach(b => b.onclick = async () => {
      if (b.dataset.tc === "verrouiller" && !confirm("Verrouiller la session du PC ? Il faudra ton mot de passe Windows pour revenir.")) return;
      b.disabled = true; const r = await api("telecommande", { action: b.dataset.tc }); b.disabled = false;
      if (navigator.vibrate) navigator.vibrate(15);
      if (!r.ok) alerte(r.erreur || "Action impossible.");
      else if (b.dataset.tc === "verrouiller") alerte("PC verrouillé.");
    });
  }

  // ---- écran du PC en direct : une seule réponse qui contient les images à la suite ----
  let direct = null;
  function arreterDirect() {
    const d = direct; if (!d) return;
    direct = null; d.ctl.abort(); clearInterval(d.compteur);
    d.envoyer({ stop: true });
    $("#btn-direct").textContent = "🔴 En direct"; $("#vue-direct").hidden = true; $("#direct-info").hidden = true;
  }
  async function lancerDirect() {
    const toile = $("#vue-direct"), dessin = toile.getContext("2d"), info = $("#direct-info");
    const ident = Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
    const url = urlApi("direct"), entetes = { "Content-Type": "application/json", Authorization: "Bearer " + S.jeton };
    const envoyer = corps => fetch(url, { method: "POST", cache: "no-store", headers: entetes, body: JSON.stringify({ id: ident, ...corps }) }).catch(() => {});
    const d = direct = { ctl: new AbortController(), envoyer, images: 0 };
    let vu = 0, envoye = 0, enCours = false;
    const accuser = async () => {            // un seul accusé en route à la fois, toujours avec le dernier numéro
      if (enCours || direct !== d) return;
      enCours = true;
      while (envoye < vu && direct === d) { envoye = vu; await envoyer({ vu }); }
      enCours = false;
    };
    $("#btn-direct").textContent = "⏹ Arrêter le direct";
    $("#img-ecran").hidden = true; info.hidden = false; info.textContent = "Connexion…";
    d.compteur = setInterval(() => { info.textContent = d.images + " images/s"; d.images = 0; }, 1000);
    try {
      const r = await fetch(url, { method: "POST", cache: "no-store", headers: entetes, body: JSON.stringify({ id: ident }), signal: d.ctl.signal });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erreur || "code " + r.status);
      const lecteur = r.body.getReader();
      let tampon = new Uint8Array(0);
      for (;;) {
        const { value, done } = await lecteur.read();
        if (done || direct !== d) break;
        const suite = new Uint8Array(tampon.length + value.length);
        suite.set(tampon); suite.set(value, tampon.length); tampon = suite;
        let debut = 0, jpg = null, numero = 0;
        while (tampon.length - debut >= 8) {             // si plusieurs images sont arrivées, seule la dernière est affichée
          const v = new DataView(tampon.buffer, debut, 8), taille = v.getUint32(0);
          if (tampon.length - debut - 8 < taille) break;
          if (taille) { jpg = tampon.subarray(debut + 8, debut + 8 + taille); numero = v.getUint32(4); }
          debut += 8 + taille;
        }
        if (jpg) {
          const image = await createImageBitmap(new Blob([jpg], { type: "image/jpeg" }));
          if (direct !== d) { image.close(); break; }
          if (toile.width !== image.width || toile.height !== image.height) { toile.width = image.width; toile.height = image.height; }
          dessin.drawImage(image, 0, 0); image.close();
          toile.hidden = false; d.images++; vu = numero; accuser();
        }
        tampon = tampon.slice(debut);
      }
      if (direct === d) alerte("Le direct s'est arrêté.");
    } catch (e) { if (direct === d) alerte("Impossible de voir l'écran : " + e.message); }
    if (direct === d) arreterDirect();
  }
  function initDirect() {
    $("#btn-direct").onclick = () => direct ? arreterDirect() : lancerDirect();
    $("#vue-direct").onclick = () => {
      const c = $("#vue-direct");
      if (document.fullscreenElement) document.exitFullscreen();
      else if (c.requestFullscreen) c.requestFullscreen().catch(() => {});
    };
    // appli en arrière-plan ou carte plus visible : le PC arrête de filmer
    document.addEventListener("visibilitychange", () => { if (document.hidden) arreterDirect(); });
    new IntersectionObserver(v => { if (!v[v.length - 1].isIntersecting && !document.fullscreenElement) arreterDirect(); })
      .observe($("#btn-direct").parentElement);
  }

  // ---- armurerie HAPPY : séquence cinématique, puis commandes sûres déjà exposées au téléphone ----
  function initArmurerie() {
    const vue = $("#vue-armure"), scene = $("#armure-scene"), action = $("#btn-armure-activer");
    let sequence = 0, pret = false;
    const canvas = $("#armure-canvas"), etatModele = $("#armure-modele-etat");
    let promesseModele = null, trois = null, renderer = null, scene3d = null, camera = null, modele = null, composer = null;
    let pivot = null, plein = false, glisse = null;      // vue « modèle en entier » : pivot qui tourne avec le doigt
    let versionChoisie = "mark7", versionActive = null, changementVersion = 0;
    const nomVersion = v => v === "mark2" ? "Mark II" : "Mark VII";
    const urlVersion = v => v === "mark2" ? "/modeles/IronMan-MarkII-opt.glb" : "/modeles/IronMan-Reshade-opt.glb";
    const boutonsVersion = [...vue.querySelectorAll(".armure-selecteur [data-version]")];
    function majSelecteurVersion() { boutonsVersion.forEach(b => { const actif = b.dataset.version === versionChoisie; b.classList.toggle("actif", actif); b.setAttribute("aria-pressed", String(actif)); }); }
    function libererModele(m) {
      if (!m) return;
      const geos = new Set(), mats = new Set(), textures = new Set();
      m.traverse(o => { if (o.geometry) geos.add(o.geometry); for (const mat of [].concat(o.material || [])) if (mat) { mats.add(mat); for (const v of Object.values(mat)) if (v && v.isTexture) textures.add(v); } });
      geos.forEach(g => g.dispose()); mats.forEach(m => m.dispose()); textures.forEach(t => t.dispose());
    }
    function reglerMateriaux(m, version) {
      const aniso = renderer.capabilities.getMaxAnisotropy();
      m.traverse(o => {
        if (!o.isMesh) return;
        o.frustumCulled = false;
        for (const mat of [].concat(o.material || [])) {
          for (const k of ["map", "normalMap", "metalnessMap", "roughnessMap", "emissiveMap", "aoMap"]) {
            const t = mat[k]; if (!t) continue;
            t.anisotropy = aniso; t.generateMipmaps = true; t.minFilter = trois.LinearMipmapLinearFilter; t.magFilter = trois.LinearFilter; t.needsUpdate = true;
          }
          mat.envMapIntensity = 1.0;
          if (version === "mark7") {
            const BASE = 0.15, ECHELLE = 0.85;
            mat.onBeforeCompile = sh => { sh.fragmentShader = sh.fragmentShader.replace("#include <roughnessmap_fragment>",
              `#include <roughnessmap_fragment>\n roughnessFactor = clamp(roughnessFactor * ${ECHELLE.toFixed(2)} + ${BASE.toFixed(2)}, 0.0, 1.0);`); };
            mat.customProgramCacheKey = () => "mark7-rugueux";
          }
          if (mat.normalScale) mat.normalScale.set(1, 1);
          if (mat.emissiveMap) { mat.emissiveIntensity = version === "mark7" ? 3.8 : 2.8; mat.emissive.set(version === "mark7" ? 0xd6f1ff : 0xe7f5ff); }
          mat.needsUpdate = true;
        }
      });
    }
    function centrerModeleCharge(nouveau, version) {
      const ancien = modele;
      if (pivot) scene3d.remove(pivot);
      modele = nouveau; reglerMateriaux(modele, version);
      let boite = new trois.Box3().setFromObject(modele), taille = boite.getSize(new trois.Vector3());
      const facteur = 2.45 / Math.max(taille.x, taille.y, taille.z, 0.01); modele.scale.setScalar(facteur);
      modele.updateMatrixWorld(true); boite = new trois.Box3().setFromObject(modele); modele.position.sub(boite.getCenter(new trois.Vector3()));
      pivot = new trois.Group(); pivot.add(modele); scene3d.add(pivot);
      if (feux?.groupe) pivot.add(feux.groupe);
      versionActive = version;
      if (ancien && ancien !== modele) libererModele(ancien);
      redimensionnerModele(); cadrer(); dessiner();
    }
    // un seul point de rendu : avec lueur (composer) si disponible, sinon rendu direct
    function dessiner() { if (!renderer || !scene3d || !camera) return; try { composer ? composer.render() : renderer.render(scene3d, camera); } catch (_) { composer = null; renderer.render(scene3d, camera); } }
    const doigts = new Map(); let distancePincee = 0;
    function appliquerZoom(facteur) {
      if (!camera) return;
      camera.position.z = Math.max(0.82, Math.min(9, camera.position.z * facteur));
      camera.updateProjectionMatrix();
      dessiner();
    }
    function distanceDoigts() {
      const points = [...doigts.values()];
      return points.length < 2 ? 0 : Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y);
    }
    // un doigt (ou la souris) qui glisse : l'armure tourne
    canvas.addEventListener("pointerdown", e => { if (plein) { glisse = { id: e.pointerId, x: e.clientX, y: e.clientY }; try { canvas.setPointerCapture(e.pointerId); } catch (_) {} } });
    canvas.addEventListener("pointermove", e => {
      if (!plein || !pivot || !glisse || glisse.id !== e.pointerId) return;
      if (doigts.size < 2) {
        pivot.rotation.y += (e.clientX - glisse.x) * 0.012;
        pivot.rotation.x = Math.max(-0.6, Math.min(0.6, pivot.rotation.x + (e.clientY - glisse.y) * 0.006));
        dessiner();
      }
      glisse.x = e.clientX; glisse.y = e.clientY;
    });
    for (const fin of ["pointerup", "pointercancel"]) canvas.addEventListener(fin, e => { if (glisse && glisse.id === e.pointerId) glisse = null; });
    function cadrer() {
      if (!camera || !pivot) return;
      pivot.rotation.set(0, 0, 0);
      if (!plein) { camera.position.set(0, 0.77, 1.88); camera.lookAt(0, 0.77, 0); return; }
      const t = new trois.Box3().setFromObject(modele).getSize(new trois.Vector3());
      const tan = Math.tan(trois.MathUtils.degToRad(camera.fov / 2));
      const z = Math.max(t.y / 2 / tan, Math.max(t.x, t.z) / 2 / (tan * camera.aspect)) * 1.1 + t.z / 2;
      camera.position.set(0, 0, z); camera.lookAt(0, 0, 0);
    }
    canvas.addEventListener("pointerdown", e => {
      if (e.pointerType !== "touch") return;
      doigts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
      distancePincee = distanceDoigts();
      if (doigts.size > 1) e.preventDefault();
    }, { passive: false });
    canvas.addEventListener("pointermove", e => {
      if (!doigts.has(e.pointerId)) return;
      doigts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      const distance = distanceDoigts();
      if (distancePincee && distance) { e.preventDefault(); appliquerZoom(distancePincee / distance); }
      distancePincee = distance;
    }, { passive: false });
    const finPincee = e => { doigts.delete(e.pointerId); distancePincee = distanceDoigts(); };
    canvas.addEventListener("pointerup", finPincee);
    canvas.addEventListener("pointercancel", finPincee);
    canvas.addEventListener("wheel", e => { e.preventDefault(); appliquerZoom(e.deltaY < 0 ? 0.9 : 1.1); }, { passive: false });
    function redimensionnerModele() {
      if (!renderer || !camera) return;
      const r = canvas.getBoundingClientRect(); if (!r.width || !r.height) return;
      renderer.setSize(r.width, r.height, false); camera.aspect = r.width / r.height; camera.updateProjectionMatrix();
      if (composer) { composer.setPixelRatio(renderer.getPixelRatio()); composer.setSize(r.width, r.height); }
      if (scene3d && modele) dessiner();
    }
    async function chargerMark7() {
      if (promesseModele) return promesseModele;
      promesseModele = (async () => {
        if (S.sans3d) throw new Error("PC hors ligne : le modèle 3D revient dès que le PC répond");
        const [{ GLTFLoader }, T] = await Promise.all([
          import("/vendor/three-chargeurs/GLTFLoader.js"), import("/vendor/three.module.min.js"),
        ]);
        trois = T;
        // rendu net : pleine densité de pixels de l'écran (iPhone = 3×), antialiasing matériel, GPU performant
        renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance" });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 3));
        renderer.outputColorSpace = T.SRGBColorSpace;
        renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
        scene3d = new T.Scene();
        camera = new T.PerspectiveCamera(30, 1, 0.3, 12); camera.position.set(0, 0.77, 1.88); camera.lookAt(0, 0.77, 0);
        // environnement « studio » généré sur place (aucun fichier) : c'est lui qui donne aux métaux leurs reflets
        const studio = new T.Scene();
        // éclairage « cinéma » : pièce quasi noire, quelques bandes de lumière fines et dures (reflets nets sur le métal,
        // zones d'ombre profondes), contre-jours froids de chaque côté, pas de grosse source qui délave l'armure
        studio.add(new T.Mesh(new T.BoxGeometry(10, 10, 10), new T.MeshBasicMaterial({ color: 0x03060a, side: T.BackSide })));
        const panneau = (couleur, intensite, l, h, x, y, z) => {
          const m = new T.Mesh(new T.PlaneGeometry(l, h), new T.MeshBasicMaterial({ color: new T.Color(couleur).multiplyScalar(intensite), side: T.DoubleSide }));
          m.position.set(x, y, z); m.lookAt(0, 0, 0); studio.add(m);
        };
        panneau(0xffe2bf, 7.5, 5.0, 0.45, 0, 4.2, 1.6);    // bande de face au-dessus : dessine le haut du casque et des épaules
        panneau(0xffd2a0, 5.5, 0.7, 4.6, -3.7, 0.6, 2.2);   // bande verticale chaude à gauche : clé principale, reflets longs sur l'or
        panneau(0xa8d8ff, 4.5, 0.55, 5.2, 4.0, 0.4, -1.6);  // contre-jour bleu glacé à droite (liseré sur le rouge)
        panneau(0xc4d8ff, 2.5, 0.5, 4.2, -4.0, 0.2, -2.0);  // contre-jour froid plus doux à gauche
        panneau(0xff9a55, 1.1, 3.5, 0.8, 0, -3.8, 2.6);     // rebond chaud très faible par le bas
        const pmrem = new T.PMREMGenerator(renderer);
        scene3d.environment = pmrem.fromScene(studio, 0.02).texture;
        if ("environmentIntensity" in scene3d) scene3d.environmentIntensity = 0.85;
        studio.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
        pmrem.dispose();
        scene3d.add(new T.HemisphereLight(0x9fb8d8, 0x1a0f0a, 0.12));
        const lumiere = new T.DirectionalLight(0xffdcb4, 1.1); lumiere.position.set(-3, 4, 5); scene3d.add(lumiere);
        const liseret = new T.DirectionalLight(0x8fc4ff, 1.1); liseret.position.set(3, 1, -3); scene3d.add(liseret);
        const face = new T.DirectionalLight(0xfff1e0, 0.7); face.position.set(0.5, 1, 4); scene3d.add(face);   // de face : on distingue toute l'armure
        const gltf = await new GLTFLoader().loadAsync(urlVersion(versionChoisie));
        centrerModeleCharge(gltf.scene, versionChoisie);
        // lueur « arc réacteur » : multi-échantillonnage 4× conservé (le navigateur ne l'applique plus avec un composer),
        // bloom limité aux zones très lumineuses (yeux, réacteur), puis tone mapping ACES + sRGB par OutputPass.
        // Si les modules d'effets sont absents, le rendu direct (déjà net) prend le relais.
        try {
          const [{ EffectComposer }, { RenderPass }, { UnrealBloomPass }, { OutputPass }] = await Promise.all(
            ["EffectComposer", "RenderPass", "UnrealBloomPass", "OutputPass"].map(n => import(`/vendor/three-effets/${n}.js`)));
          const cible = new T.WebGLRenderTarget(1, 1, { type: T.HalfFloatType, samples: 4 });
          const c = new EffectComposer(renderer, cible);
          c.addPass(new RenderPass(scene3d, camera));
          const lueur = new UnrealBloomPass(new T.Vector2(256, 256), 0.3, 0.35, 1.4);
          const tailleLueur = lueur.setSize.bind(lueur); lueur.setSize = (w, h) => tailleLueur(Math.max(1, Math.round(w / 2)), Math.max(1, Math.round(h / 2)));
          if (lueur.blendMaterial) { const bm = lueur.blendMaterial; bm.blending = T.CustomBlending; bm.blendEquation = T.AddEquation;
            bm.blendSrc = T.SrcAlphaFactor; bm.blendDst = T.OneFactor; bm.blendSrcAlpha = T.ZeroFactor; bm.blendDstAlpha = T.OneFactor; }
          c.addPass(lueur); c.addPass(new OutputPass());
          composer = c;
          reglerMateriaux(modele, versionActive || versionChoisie);
        } catch (e) { composer = null; console.warn("Lueur Mark VII indisponible :", e); }
        redimensionnerModele();
        return true;
      })().catch(e => { promesseModele = null; throw e; });
      return promesseModele;
    }
    async function choisirVersion(version) {
      if (version !== "mark2" && version !== "mark7") return;
      if (appel) return;
      if (versionActive === version) { versionChoisie = version; majSelecteurVersion(); return; }
      versionChoisie = version; majSelecteurVersion();
      if (!renderer || !scene3d || !modele) return;
      const id = ++changementVersion;
      boutonsVersion.forEach(b => b.disabled = true);
      etatModele.hidden = false; etatModele.textContent = `Chargement de la ${nomVersion(version)}…`;
      try {
        const { GLTFLoader } = await import("/vendor/three-chargeurs/GLTFLoader.js");
        const gltf = await new GLTFLoader().loadAsync(urlVersion(version));
        if (id !== changementVersion || vue.hidden || version !== versionChoisie) { libererModele(gltf.scene); return; }
        centrerModeleCharge(gltf.scene, version);
        etatModele.hidden = plein; etatModele.textContent = `Modèle ${nomVersion(version)} prêt`;
        $("#armure-titre").textContent = plein ? nomVersion(version) : "Déverrouillage";
        $("#armure-detail").textContent = `${nomVersion(version)} prête dans HAPPY`;
      } catch (e) {
        if (id === changementVersion) {
          versionChoisie = versionActive || "mark7"; majSelecteurVersion();
          etatModele.hidden = false; etatModele.textContent = `Modèle ${nomVersion(version)} indisponible : ${String(e.message || e).slice(0, 80)}`;
        }
      } finally { if (id === changementVersion) boutonsVersion.forEach(b => b.disabled = false); }
    }
    boutonsVersion.forEach(b => b.addEventListener("click", () => choisirVersion(b.dataset.version)));
    majSelecteurVersion();
    // ---- appel de l'armure : on touche le modèle, la Mark VII traverse l'écran et se met en position ----
    const INDICE = "TOUCHE L’ARMURE POUR L’APPELER";
    let appel = 0, toucheDebut = null;
    const freinage = t => 1 - Math.pow(1 - t, 4);   // chute rapide puis freinage des propulseurs
    function emissifs() { const l = []; modele.traverse(o => { if (o.isMesh) for (const m of [].concat(o.material)) if (m.emissiveMap) l.push([m, m.emissiveIntensity]); }); return l; }
    // répulseurs : disques blanc-bleu dans les paumes et flammes sous les bottes (sprites additifs, la lueur du rendu fait le reste)
    let feux = null;
    function preparerFeu() {
      if (feux) return feux;
      const T = trois;
      const tex = dessine => { const c = document.createElement("canvas"); c.width = c.height = 128; dessine(c.getContext("2d")); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t; };
      const lueur = tex(g => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(.22, "rgba(200,240,255,.9)"); r.addColorStop(.55, "rgba(80,175,255,.3)"); r.addColorStop(1, "rgba(80,175,255,0)"); g.fillStyle = r; g.fillRect(0, 0, 128, 128); });
      const flamme = tex(g => { const r = g.createLinearGradient(0, 0, 0, 128); r.addColorStop(0, "rgba(255,255,255,.95)"); r.addColorStop(.3, "rgba(160,220,255,.7)"); r.addColorStop(1, "rgba(60,150,255,0)"); g.fillStyle = r; g.beginPath(); g.moveTo(34, 0); g.lineTo(94, 0); g.lineTo(64, 128); g.closePath(); g.fill(); });
      const matiere = t => new T.SpriteMaterial({ map: t, blending: T.AdditiveBlending, depthWrite: false, depthTest: false, transparent: true });
      const groupe = new T.Group(), items = [];
      for (const [x, y, z, k] of [[-0.47, -0.1, 0.05, 0.55], [0.47, -0.1, 0.05, 0.55], [-0.2, -1.2, 0, 1], [0.2, -1.2, 0, 1]]) {
        const lu = new T.Sprite(matiere(lueur)), fl = new T.Sprite(matiere(flamme));
        fl.center.set(0.5, 1); lu.renderOrder = fl.renderOrder = 10;
        lu.position.set(x, y, z); fl.position.set(x, y, z); groupe.add(fl, lu); items.push({ lu, fl, k });
      }
      groupe.visible = false; pivot.add(groupe);
      feux = { groupe, maj(p) {
        groupe.visible = p > 0.01;
        for (const { lu, fl, k } of items) {
          const v = 0.85 + 0.15 * Math.random();
          lu.scale.setScalar((0.22 + 0.4 * p) * k * v); lu.material.opacity = Math.min(1, p * 1.3);
          fl.scale.set(0.17 * k, (0.12 + 1.0 * p) * k * v, 1); fl.material.opacity = Math.min(1, p * 1.1);
        }
      } };
      return feux;
    }
    function remettre(base) { if (feux) feux.maj(0); if (pivot) { pivot.position.set(0, 0, 0); pivot.rotation.set(0, 0, 0); pivot.scale.setScalar(1); } if (base) for (const [m, v] of base) m.emissiveIntensity = v; cadrer(); }
    function appelerArmure() {
      if (!pivot || !modele || plein || appel) return;
      const id = ++appel, reduit = matchMedia("(prefers-reduced-motion: reduce)").matches, base = emissifs(), feu = preparerFeu();
      scene.dataset.appel = "appel"; etatModele.hidden = false; etatModele.textContent = "LIAISON AVEC L’ARMURE…";
      $("#armure-statut").textContent = "APPEL DE L’ARMURE"; $("#armure-detail").textContent = `Protocole ${nomVersion(versionActive || versionChoisie)} en cours`;
      if (navigator.vibrate) navigator.vibrate([25, 60, 25]);
      pivot.visible = false; dessiner();
      const T1 = 900, T2 = T1 + (reduit ? 0 : 1500), T3 = T2 + 1300, t0 = performance.now();
      const boucle = now => {
        if (id !== appel || vue.hidden) { if (id === appel) appel = 0; scene.dataset.appel = ""; pivot.visible = true; remettre(base); dessiner(); return; }
        const t = now - t0;
        if (t < T1) { /* écran d'appel : anneaux et texte, l'armure n'est pas encore là */ }
        else if (t < T2) {
          pivot.visible = true;
          // l'armure descend du ciel, debout, balance un peu, puis freine d'un coup
          const e = freinage((t - T1) / (T2 - T1));
          pivot.position.set(0, 3.2 * (1 - e), 0);
          pivot.rotation.set(0.12 * (1 - e), 0, Math.sin(e * 9) * 0.1 * (1 - e));
          for (const [m, v] of base) m.emissiveIntensity = v * (1 + 2.5 * (1 - e));
          if (!reduit) feu.maj(1 - 0.55 * e);
          if (scene.dataset.appel !== "vol") { scene.dataset.appel = "vol"; etatModele.textContent = "ARMURE EN APPROCHE…"; }
        } else {
          if (scene.dataset.appel !== "impact") {
            scene.dataset.appel = "impact"; etatModele.textContent = `${nomVersion(versionActive || versionChoisie).toUpperCase()} EN POSITION`;
            $("#armure-statut").textContent = "ARMURE EN POSITION"; $("#armure-detail").textContent = `${nomVersion(versionActive || versionChoisie)} prête dans HAPPY`;
            if (navigator.vibrate) navigator.vibrate([70, 30, 40]);
          }
          const k = Math.max(0, 1 - (t - T2) / (T3 - T2));      // 1 → 0 : secousse et lueur qui retombent
          pivot.position.set(0, -0.1 * k * Math.cos((1 - k) * Math.PI * 2.5), 0); pivot.rotation.set(0, 0, 0);   // amorti : l'armure plie puis se redresse
          camera.position.set((Math.random() - .5) * .08 * k * k * k, 0.77 + (Math.random() - .5) * .08 * k * k * k, 1.88);
          for (const [m, v] of base) m.emissiveIntensity = v * (1 + 1.6 * k);
          feu.maj(0.45 * k * k * k);
          if (t >= T3) { appel = 0; scene.dataset.appel = ""; remettre(base); etatModele.textContent = INDICE; dessiner(); return; }
        }
        dessiner(); requestAnimationFrame(boucle);
      };
      requestAnimationFrame(boucle);
    }
    canvas.addEventListener("pointerdown", e => { toucheDebut = doigts.size > 1 ? null : { x: e.clientX, y: e.clientY, t: performance.now() }; });
    canvas.addEventListener("pointerup", e => {
      const d = toucheDebut; toucheDebut = null;
      if (d && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 10 && performance.now() - d.t < 450) appelerArmure();
    });
    function afficherMark7() {
      canvas.hidden = false; canvas.style.opacity = "1"; redimensionnerModele();
      boutonsVersion.forEach(b => b.disabled = false); majSelecteurVersion();
      canvas.setAttribute("aria-label", `Modèle 3D de l’armure ${nomVersion(versionActive || versionChoisie)}`);
      if (plein) { etatModele.hidden = true; $("#armure-titre").textContent = nomVersion(versionActive || versionChoisie); }
      else { etatModele.hidden = false; etatModele.textContent = INDICE; }
      cadrer(); dessiner();
    }
    window.addEventListener("resize", redimensionnerModele, { passive: true });
    if (window.ResizeObserver) new ResizeObserver(redimensionnerModele).observe(scene);
    const etapes = [
      [18, "VÉRIFICATION DE LA LIAISON", "Téléphone appairé avec HAPPY"],
      [46, "SYNCHRONISATION DU NOYAU", "Connexion au PC en cours"],
      [76, "SYSTÈMES EN LIGNE", "Vérification des commandes disponibles"],
      [100, "ARMURERIE DÉVERROUILLÉE", "Interface HAPPY prête"],
    ];
    function fermer() {
      sequence++; appel = 0; scene.dataset.appel = ""; vue.hidden = true; document.body.classList.remove("armure-ouverte");
      if (pivot) { pivot.visible = true; remettre(null); }
      if (plein) { plein = false; vue.classList.remove("plein3d"); $("#armure-titre").textContent = "Déverrouillage"; cadrer(); }
      if (pret) { scene.dataset.etat = "pret"; return; }
      scene.dataset.etat = "analyse"; $("#armure-barre").style.width = "0%";
      $("#armure-pct").textContent = "00%"; $("#armure-statut").textContent = "LIAISON SÉCURISÉE";
      $("#armure-detail").textContent = "Synchronisation avec HAPPY…"; vue.dataset.pret = "non";
      $("#armure-cockpit").hidden = true; action.hidden = false; action.disabled = true; action.textContent = "Synchronisation…";
    }
    function ouvrir() {
      sequence++; const id = sequence; vue.hidden = false; vue.dataset.pret = "non";
      document.body.classList.add("armure-ouverte"); scene.dataset.etat = "analyse";
      canvas.hidden = true; canvas.style.opacity = "0"; etatModele.hidden = false; etatModele.textContent = `Chargement de la ${nomVersion(versionChoisie)}…`;
      $("#armure-cockpit").hidden = true; action.hidden = true; action.disabled = true;
      if (navigator.vibrate) navigator.vibrate([18, 30, 18]);
      chargerMark7().catch(e => { etatModele.textContent = `Modèle ${nomVersion(versionChoisie)} indisponible : ` + String(e.message || e).slice(0, 100); });
      let n = 0;
      const avancer = async () => {
        if (sequence !== id || vue.hidden) return;
        const [pct, statut, detail] = etapes[n];
        $("#armure-barre").style.width = pct + "%"; $("#armure-pct").textContent = String(pct).padStart(2, "0") + "%";
        $("#armure-statut").textContent = statut; $("#armure-detail").textContent = detail;
        if (n === etapes.length - 1) {
          $("#armure-statut").textContent = `CHARGEMENT DE LA ${nomVersion(versionChoisie).toUpperCase()}`; $("#armure-detail").textContent = "Préparation du modèle 3D…";
          try { await chargerMark7(); if (sequence !== id || vue.hidden) return; afficherMark7(); $("#armure-statut").textContent = "ARMURERIE DÉVERROUILLÉE"; $("#armure-detail").textContent = `${nomVersion(versionActive || versionChoisie)} prête dans HAPPY`; }
          catch (e) { etatModele.hidden = false; etatModele.textContent = `Modèle ${nomVersion(versionChoisie)} indisponible : ` + String(e.message || e).slice(0, 100); $("#armure-statut").textContent = `MODÈLE ${nomVersion(versionChoisie).toUpperCase()} INDISPONIBLE`; $("#armure-detail").textContent = "Les commandes HAPPY restent accessibles"; }
          pret = true; vue.dataset.pret = "oui"; scene.dataset.etat = "pret";
          if (navigator.vibrate) navigator.vibrate(35);
          action.hidden = false; action.disabled = false; action.textContent = "Accéder au cockpit";
          return;
        }
        n++; setTimeout(avancer, 560);
      };
      setTimeout(avancer, 240);
    }
    $("#btn-armure").onclick = ouvrir;
    $("#btn-armure-3d").onclick = async () => {
      const id = ++sequence; plein = true; vue.hidden = false; vue.classList.add("plein3d");
      document.body.classList.add("armure-ouverte"); $("#armure-titre").textContent = nomVersion(versionChoisie);
      canvas.hidden = true; etatModele.hidden = false; etatModele.textContent = `Chargement de la ${nomVersion(versionChoisie)}…`;
      try { await chargerMark7(); if (sequence === id) afficherMark7(); }
      catch (e) { etatModele.textContent = `Modèle ${nomVersion(versionChoisie)} indisponible : ` + String(e.message || e).slice(0, 100); }
    };
    $("#btn-armure-fermer").onclick = fermer;
    action.onclick = () => { if (!pret) return; $("#armure-cockpit").hidden = false; action.hidden = true; if (navigator.vibrate) navigator.vibrate(12); };
    $("#armure-musique").onclick = async e => {
      const b = e.currentTarget; b.disabled = true;
      const r = await api("telecommande", { action: "lecture" }); b.disabled = false;
      alerte(r.ok ? (r.message || "Audio du PC commandé.") : (r.erreur || "PC injoignable."));
    };
    $("#armure-securite").onclick = async e => {
      const b = e.currentTarget; b.disabled = true;
      const r = await api("securite", { action: S.securite ? "desactiver" : "activer" }); b.disabled = false;
      if (r.ok) { S.securite = !!r.arme; $("#armure-securite-info").textContent = S.securite ? "Protection HAPPY activée" : "Protection HAPPY désactivée"; $("#securite-etat").textContent = S.securite ? "ACTIF : en cas d'intrusion, photo sur Telegram et PC verrouillé." : "Inactif. Active-le en partant : je surveille ton PC."; $("#btn-securite").textContent = S.securite ? "Désactiver" : "Activer"; }
      alerte(r.message || r.erreur || "Impossible de joindre HAPPY.");
    };
    $("#armure-verrouiller").onclick = async e => {
      if (!confirm("Verrouiller la session Windows du PC connecté ? Il faudra le mot de passe Windows pour revenir.")) return;
      const b = e.currentTarget; b.disabled = true;
      const r = await api("telecommande", { action: "verrouiller" }); b.disabled = false;
      if (r.ok) { alerte("PC verrouillé."); fermer(); } else alerte(r.erreur || "Impossible de verrouiller le PC.");
    };
    vue.addEventListener("click", e => { if (e.target === vue) fermer(); });
    document.addEventListener("keydown", e => { if (e.key === "Escape" && !vue.hidden) fermer(); });
  }

  // ---- discussions (enregistrées sur le PC, une liste par téléphone) ----
  const memeJour = (t, d = new Date()) => { const a = new Date(t * 1000); return a.getFullYear() === d.getFullYear() && a.getMonth() === d.getMonth() && a.getDate() === d.getDate(); };
  function groupe(t) {
    const maintenant = new Date(), hier = new Date(maintenant.getTime() - 86400000);
    if (memeJour(t, maintenant)) return "Aujourd'hui"; if (memeJour(t, hier)) return "Hier";
    const jours = (maintenant - new Date(t * 1000)) / 86400000;
    return jours < 7 ? "7 derniers jours" : jours < 31 ? "Ce mois-ci" : "Plus ancien";
  }
  async function chargerListe() { const r = await api("chats"); if (r.ok && Array.isArray(r.chats)) S.chats = r.chats; return S.chats; }
  function nouvelleDiscussion() {
    S.chat = null; S.messages = []; S.docs = []; S.photos = []; rendrePieces(); afficherFil(); fermerPanneau(); arreterVoix();
    if (!/Mobi|Android|iPhone|iPad/.test(navigator.userAgent)) $("#saisie").focus();
  }
  async function ouvrirDiscussion(id) {
    const r = await api("chat?id=" + encodeURIComponent(id));
    if (!r.ok) { alerte("Cette discussion n'existe plus."); await chargerListe(); rendreListe(); return; }
    S.chat = { id: r.id, titre: r.titre }; S.messages = r.messages || []; S.docs = r.documents || []; rendrePieces(); afficherFil(); fermerPanneau(); arreterVoix();
  }
  // Au lancement : on reprend la discussion d'AUJOURD'HUI ; sinon on repart d'une page vierge
  // (la conversation d'hier reste dans la liste, sans se mélanger à celle du jour).
  async function ouvrirDiscussionDuJour() {
    S.chat = null; S.messages = []; S.docs = []; rendrePieces(); afficherFil();
    const liste = await chargerListe();
    if (liste.length && memeJour(liste[0].maj)) await ouvrirDiscussion(liste[0].id);
  }
  function rendreListe() {
    const zone = $("#liste-chats"); zone.textContent = "";
    if (!S.chats.length) { const p = document.createElement("p"); p.className = "vide-chats"; p.textContent = "Aucune discussion pour le moment."; zone.appendChild(p); return; }
    let courant = "";
    for (const c of S.chats) {
      const g = groupe(c.maj);
      if (g !== courant) { courant = g; const h = document.createElement("div"); h.className = "groupe"; h.textContent = g; zone.appendChild(h); }
      const ligne = document.createElement("div"); ligne.className = "chat" + (S.chat && S.chat.id === c.id ? " actif" : "");
      const corps = document.createElement("button"); corps.type = "button"; corps.className = "corps";
      const t = document.createElement("b"); t.textContent = c.titre; const a = document.createElement("small"); a.textContent = (c.apercu || "").replace(/[*_`#>|]+/g, "").replace(/\s+/g, " ").trim() || "Vide";
      corps.append(t, a); corps.onclick = async () => { await ouvrirDiscussion(c.id); if (S.chat && S.chat.id === c.id) allerPage("chat"); };
      const ren = document.createElement("button"); ren.type = "button"; ren.className = "mini"; ren.textContent = "✎"; ren.setAttribute("aria-label", "Renommer");
      ren.onclick = async () => { const nom = prompt("Nom de la discussion :", c.titre); if (nom && nom.trim()) { await api("chat/renommer", { id: c.id, titre: nom.trim() }); if (S.chat && S.chat.id === c.id) { S.chat.titre = nom.trim().slice(0, 60); $("#titre-chat").textContent = S.chat.titre; } await chargerListe(); rendreListe(); } };
      const sup = document.createElement("button"); sup.type = "button"; sup.className = "mini"; sup.textContent = "🗑"; sup.setAttribute("aria-label", "Supprimer");
      sup.onclick = async () => { if (!confirm("Supprimer cette discussion ?")) return; await api("chat/supprimer", { id: c.id }); if (S.chat && S.chat.id === c.id) { S.chat = null; S.messages = []; afficherFil(); } await chargerListe(); rendreListe(); };
      ligne.append(corps, ren, sup); zone.appendChild(ligne);
    }
  }
  async function ouvrirPanneau() {
    const p = $("#panneau-chats"); p.hidden = false; $("#voile").hidden = false; requestAnimationFrame(() => p.classList.add("ouvert"));
    rendreListe(); await chargerListe(); rendreListe();
  }
  function fermerPanneau() {
    const p = $("#panneau-chats"); p.classList.remove("ouvert"); $("#voile").hidden = true; setTimeout(() => { if (!p.classList.contains("ouvert")) p.hidden = true; }, 240);
  }

  // `vocal` : appelé par le mode conversation (pas de lecture automatique, on renvoie le résultat).
  async function envoyer(texte, vocal = false) {
    texte = (texte ?? $("#saisie").value).trim();
    const photos = vocal ? [] : S.photos.splice(0);
    if ((!texte && !photos.length) || S.attente) { S.photos.unshift(...photos); return null; }
    rendrePieces();
    if (!vocal) { arreterVoix(); debloquerVoix(); } S.attente = true; $("#saisie").value = ""; majSaisie(); $("#btn-envoyer").disabled = true; majIle("reflexion");
    if (!S.messages.length) $("#fil").textContent = "";
    const bt = bulle("toi", texte || "📷");
    if (photos.length) { const g = document.createElement("div"); g.className = "vignettes"; for (const p of photos) { const i = document.createElement("img"); i.src = p.url; i.alt = p.nom; g.appendChild(i); } bt.appendChild(g); }
    const attente = bulle("jarvis reflexion", photos.length ? "HAPPY regarde la photo" : S.docs.length ? "HAPPY lit tes documents" : "HAPPY réfléchit");
    const r = await api("discuter", { texte, chat: S.chat ? S.chat.id : null, photos: photos.map(p => p.id) }, photos.length || S.docs.length ? 150000 : 90000);
    attente.remove();
    let reponse = null;
    if (r.ok && r.reponse) {
      reponse = r.reponse;
      S.messages.push({ role: "toi", texte: texte + (photos.length ? `\n[📷 ${photos.length} photo(s)]` : "") }, { role: "jarvis", texte: r.reponse });
      if (r.chat) { S.chat = r.chat; $("#titre-chat").textContent = r.chat.titre || "HAPPY"; }
      bulle("jarvis", r.reponse); S.scene = r.scene && window.HAPPY_SCENE ? r.scene : null; if (!vocal) S.scene ? HAPPY_SCENE.jouer(S.scene) : lire(r.reponse).then(x => { if (x === "bloque") alerte("Le téléphone a retenu le son : touche « Écouter » sous la réponse."); });
    } else if (r.statut !== 401) { if (photos.length) { S.photos.unshift(...photos); rendrePieces(); } bulle("erreur", r.erreur || "Je n'ai pas pu joindre le PC."); if (vocal) S.derniereErreur = r.erreur || "Je n'ai pas pu joindre le PC."; }
    S.attente = false; $("#btn-envoyer").disabled = false; majIle("veille");
    if (!vocal && !/Mobi|Android|iPhone|iPad/.test(navigator.userAgent)) $("#saisie").focus();
    sonder();
    return reponse;
  }

  // ---- voix : dictée (reconnaissance du navigateur) + lecture ----
  const Reco = window.SpeechRecognition || window.webkitSpeechRecognition;
  const IOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const APPLI = window.navigator.standalone === true || (window.matchMedia && matchMedia("(display-mode: standalone)").matches);
  let voixDebloquee = false;
  // iOS n'autorise la synthèse vocale qu'après un geste de l'utilisateur : on la « débloque » au premier envoi.
  function debloquerVoix(conversation = false) {
    if (stock.lire("jarvis_lecture", "1") === "1" && !muet() || conversation) preparerSon();
    if (voixDebloquee || !("speechSynthesis" in window)) return;
    voixDebloquee = true;
    try { const u = new SpeechSynthesisUtterance(" "); u.volume = 0; speechSynthesis.speak(u); } catch {}
  }
  // ---- notifications (Web Push) : le PC t'envoie les minuteurs, rappels et alertes même appli fermée ----
  const Notifs = {
    pris: () => ("serviceWorker" in navigator) && ("PushManager" in window) && ("Notification" in window) && window.isSecureContext,
    cle64: (b) => { const p = "=".repeat((4 - b.length % 4) % 4), r = atob((b + p).replace(/-/g, "+").replace(/_/g, "/")); return Uint8Array.from(r, c => c.charCodeAt(0)); },
  };
  async function majNotifs() {
    const case_ = $("#opt-notifs"), info = $("#info-notifs"), test = $("#btn-notif-test");
    if (!Notifs.pris()) {
      case_.disabled = true; case_.checked = false;
      info.textContent = IOS && !APPLI ? "Sur iPhone : ajoute d'abord HAPPY à l'écran d'accueil (Partager › Sur l'écran d'accueil), puis rouvre-le depuis l'icône (iOS 16.4 minimum)."
        : "Ce navigateur ne gère pas les notifications.";
      return;
    }
    let abonne = false;
    try {
      const reg = await navigator.serviceWorker.ready, sub = await reg.pushManager.getSubscription();
      abonne = !!sub && Notification.permission === "granted";
      if (abonne) await verifierCleNotifs(reg, sub);
    } catch {}
    case_.checked = abonne; test.hidden = !abonne; if (abonne) stock.ecrire("happy_notifs", "1");
    info.textContent = Notification.permission === "denied" ? "Notifications refusées : autorise-les dans les réglages du téléphone (HAPPY › Notifications)."
      : abonne ? "Activées sur ce téléphone." : "Désactivées.";
  }
  // Les PC reliés en groupe partagent une même clé de notification. Si elle a changé
  // (PC relié à un autre), l'ancien abonnement ne marche plus : on se réabonne sans rien demander.
  async function verifierCleNotifs(reg, sub) {
    const c = await api("push/cle"); if (!c.cle || !sub.options || !sub.options.applicationServerKey) return;
    const actuelle = btoa(String.fromCharCode(...new Uint8Array(sub.options.applicationServerKey))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    if (actuelle === c.cle) { if (!c.abonne) await api("push/abonner", { subscription: sub.toJSON() }); return; }
    await sub.unsubscribe();
    const nouveau = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Notifs.cle64(c.cle) });
    await api("push/abonner", { subscription: nouveau.toJSON() });
  }
  async function basculerNotifs(actif) {
    const info = $("#info-notifs"), case_ = $("#opt-notifs");
    // IMPORTANT (iOS) : la demande d'autorisation doit partir DIRECTEMENT du geste de l'utilisateur, avant tout « await ».
    const demande = actif && Notification.permission === "default" ? Notification.requestPermission() : null;
    const etape = t => { info.textContent = t; };
    try {
      etape("Activation…");
      if (!actif) {
        const reg = await navigator.serviceWorker.ready;
        const sub = await reg.pushManager.getSubscription(); if (sub) await sub.unsubscribe();
        stock.effacer("happy_notifs"); await api("push/desabonner", {}); return majNotifs();
      }
      if (IOS && !APPLI) { etape("Ajoute d'abord HAPPY à l'écran d'accueil, puis rouvre-le depuis l'icône."); case_.checked = false; return; }
      const perm = demande ? await demande : Notification.permission;
      if (perm !== "granted") { case_.checked = false; return majNotifs(); }
      etape("Étape 1/3 : service du téléphone…");
      const reg = await Promise.race([navigator.serviceWorker.ready, new Promise((_, no) => setTimeout(() => no(new Error("le service de l'appli ne démarre pas : ferme et rouvre l'appli")), 8000))]);
      etape("Étape 2/3 : clé du PC…");
      const c = await api("push/cle");
      if (!c.cle) { etape(c.dispo === false ? "Le PC ne peut pas charger « cryptography »" + (c.erreur ? " : " + c.erreur : "") + ". Il est peut-être installé pour un autre Python que celui de HAPPY."
        : c.erreur ? "Erreur sur le PC : " + c.erreur : "Le PC n'a pas répondu à la demande de clé (code " + c.statut + ") : relance HAPPY sur le PC après la mise à jour."); case_.checked = false; return; }
      etape("Étape 3/3 : abonnement auprès d'Apple…");
      let sub = await reg.pushManager.getSubscription();
      if (!sub) sub = await Promise.race([reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Notifs.cle64(c.cle) }),
        new Promise((_, no) => setTimeout(() => no(new Error("Apple ne répond pas (réseau ?)")), 15000))]);
      const r = await api("push/abonner", { subscription: sub.toJSON() });
      if (!r.ok) { etape("Abonnement refusé par le PC : " + (r.message || r.erreur || "code " + r.statut)); try { await sub.unsubscribe(); } catch {} case_.checked = false; return; }
      majNotifs();
    } catch (e) { etape("Impossible d'activer les notifications : " + (e && e.message ? e.message : e)); case_.checked = false; }
  }
  /** Le navigateur a jeté l'abonnement alors que tu avais dit oui : on se réabonne sans rien demander. */
  async function garderNotifs() {
    if (!Notifs.pris() || Notification.permission !== "granted" || !S.jeton || stock.lire("happy_notifs", "") !== "1") return;
    try { const reg = await navigator.serviceWorker.ready; if (!await reg.pushManager.getSubscription()) await basculerNotifs(true); } catch {}
  }
  const viderPastille = () => { try { navigator.clearAppBadge?.()?.catch(() => {}); } catch {} };          // tu as ouvert l'appli : plus de nombre sur l'icône
  function initNotifs() {
    $("#opt-notifs").onchange = e => basculerNotifs(e.target.checked);
    $("#btn-notif-test").onclick = async () => { const r = await api("push/test", {}, 20000); alerte(r.message || r.erreur || "Échec."); };
    majNotifs().then(garderNotifs); viderPastille();
    document.addEventListener("visibilitychange", () => { if (!document.hidden) viderPastille(); });
  }
  // ---- modes de vie : ambiance suivie en direct, et réglages de chaque mode (Réglages › Modes de vie) ----
  async function changerMode(corps) {
    const r = await api("modes_vie", corps);
    if (r && r.actuel) V.recevoir(r, true);
    return r && !r.message && r.erreur ? { ...r, message: r.erreur } : r;
  }
  function initModes() {
    S.reglagesModes = V.reglages($("#mv-zone"), {
      envoyer: changerMode, dire: alerte, theme: () => [S.theme, S.choix, S.fort],
      mienne: () => document.documentElement.classList.contains("hud") ? HUD_HABITUEL[S.choix] : null,
    });
    V.suivre(e => {
      appliquerTheme(S.theme, S.modePC); stock.ecrire("happy_vie", JSON.stringify(e));
      if (muet()) arreterVoix(); else if (C.volume) C.volume.gain.value = volumeVoix();
    });
  }
  function initVoix() {
    $("#opt-apparence").value = stock.lire("happy_apparence_tel", "pc"); $("#opt-contraste").checked = contrasteFort();
    $("#opt-apparence").onchange = e => { stock.ecrire("happy_apparence_tel", e.target.value); appliquerTheme(S.theme, S.modePC); S.reglagesModes.remplir(); };
    $("#opt-contraste").onchange = e => { stock.ecrire("happy_contraste_tel", e.target.checked ? "1" : "0"); appliquerTheme(S.theme, S.modePC); S.reglagesModes.remplir(); };
    $("#opt-lecture").checked = stock.lire("jarvis_lecture", "1") === "1";
    $("#opt-lecture").onchange = e => { stock.ecrire("jarvis_lecture", e.target.checked ? "1" : "0"); if (!e.target.checked) arreterVoix(); };
    if (Reco && !(IOS && APPLI)) {
      S.microDispo = true; $("#btn-micro").onclick = basculerMicro; majSaisie();
      $("#aide-micro").textContent = IOS ? "Le bouton 🎙 dicte ton message. Si Safari ne l'accepte pas, utilise le micro du clavier."
        : "Le bouton 🎙 dicte ton message (reconnaissance vocale du téléphone).";
    } else if (IOS) {
      $("#aide-micro").textContent = "Pour dicter sur iPhone : touche le micro 🎙 du clavier, en bas à droite, quand tu écris un message.";
    } else {
      $("#aide-micro").textContent = "Ce navigateur n'a pas de dictée intégrée : utilise le micro du clavier de ton téléphone (🎙 sur le clavier).";
    }
  }
  function basculerMicro() {
    if (S.ecoute) { try { S.ecoute.stop(); } catch {} return; }
    arreterVoix();
    const r = new Reco(); r.lang = HappyLangue.locale(); r.interimResults = true; r.continuous = false; r.maxAlternatives = 1;
    let final = "";
    r.onresult = e => { let interim = ""; for (const x of e.results) { if (x.isFinal) final += x[0].transcript; else interim += x[0].transcript; } $("#saisie").value = (final + " " + interim).trim(); majSaisie(); };
    r.onerror = e => { if (e.error === "not-allowed" || e.error === "service-not-allowed") alerte("Autorise le micro pour ce site dans les réglages du navigateur."); else if (e.error !== "no-speech" && e.error !== "aborted") alerte("Dictée indisponible (" + e.error + ")."); };
    r.onend = () => { S.ecoute = null; $("#btn-micro").classList.remove("ecoute"); majSaisie(); if (final.trim()) envoyer(final.trim()); };
    try { r.start(); S.ecoute = r; $("#btn-micro").classList.add("ecoute"); majSaisie(); } catch { alerte("Impossible de démarrer le micro."); }
  }
  function nettoyerPourVoix(t) {
    return t.split("\n---\n")[0].replace(/!\[[^\]]*\]\([^)]*\)/g, " ").replace(/```[\s\S]*?```/g, " ").replace(/https?:\/\/\S+/g, " un lien ").replace(/[#*_`>~|]/g, "")
      .replace(/[\u{1F000}-\u{1FAFF}←-⇿⌀-⏿■-➿⬀-⯿️]/gu, " ").replace(/\s+/g, " ").trim();
  }
  // modes de vie : en Concentration, en Silence et la nuit, HAPPY répond par écrit ; ailleurs, au volume du mode
  const muet = () => V.etat.valeurs.voix === false;
  const volumeVoix = () => (V.etat.valeurs.volume ?? 100) / 100;
  const voixDuTelephone = () => speechSynthesis.getVoices().find(x => x.lang.toLowerCase().startsWith(HappyLangue.code()));
  // ---- la voix de HAPPY hors conversation : la voix du PC, jouée comme le son d'une vidéo ----
  // iPhone : la voix du système se tait quand le bouton silencieux est mis, et le micro ouvert envoie le son dans l'écouteur d'appel.
  // Un vrai lecteur audio, avec la session « playback » et le micro fermé, sort sur le haut-parleur au volume des vidéos.
  const SON = { el: null, tour: 0, fin: null, niveau: 0, ouvert: false, part: null };        // part : où en est la phrase, de 0 à 1 (null : inconnu)
  /** Dans un geste : autorise le lecteur pour la suite (iOS le refuse sinon, le temps que la voix arrive du PC). */
  function preparerSon() {
    SON.el ||= new Audio(); if (SON.ouvert) return;
    const muet_ = new DataView(new ArrayBuffer(844)), mot = (i, t) => [...t].forEach((x, k) => muet_.setUint8(i + k, x.charCodeAt(0)));       // 0,05 s de silence
    mot(0, "RIFF"); muet_.setUint32(4, 836, true); mot(8, "WAVEfmt "); muet_.setUint32(16, 16, true); muet_.setUint16(20, 1, true); muet_.setUint16(22, 1, true);
    muet_.setUint32(24, 8000, true); muet_.setUint32(28, 16000, true); muet_.setUint16(32, 2, true); muet_.setUint16(34, 16, true); mot(36, "data"); muet_.setUint32(40, 800, true);
    const u = URL.createObjectURL(new Blob([muet_], { type: "audio/wav" })); SON.el.src = u;
    try { SON.el.play().then(() => { SON.ouvert = true; }, () => {}).finally(() => URL.revokeObjectURL(u)); } catch {}
  }
  /** Volume du son toutes les 50 ms, lu dans le fichier : le noyau bouge avec la voix sans passer par le micro. */
  function enveloppe(ab) {
    try {
      const v = new DataView(ab), hz = v.getUint32(24, true), voies = v.getUint16(22, true), pas = Math.round(hz * voies / 20), n = Math.floor((ab.byteLength - 44) / 2), l = [];
      if (v.getUint16(34, true) !== 16) return [];
      for (let i = 0; i < n; i += pas) { let s = 0, k = 0; for (let j = i; j < Math.min(n, i + pas); j += 8, k++) { const x = v.getInt16(44 + j * 2, true) / 32768; s += x * x; } l.push(Math.sqrt(s / k)); }
      return l;
    } catch { return []; }
  }
  async function chercherWav(texte) {
    try {
      const r = await fetch(urlApi("voix"), { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + S.jeton }, body: JSON.stringify({ texte }), cache: "no-store" });
      return r.ok ? await r.arrayBuffer() : null;
    } catch { return null; }
  }
  /** Joue un son jusqu'au bout. "fini", "coupe", "bloque" si le téléphone attend un toucher, "casse" si le son n'a pas pu partir. */
  async function jouerWav(ab, lots = [""], n = 0) {
    const el = SON.el ||= new Audio(), u = URL.createObjectURL(new Blob([ab], { type: "audio/wav" })), env = enveloppe(ab);
    el.src = u; el.volume = volumeVoix(); let suivi = null;
    const long = l => l.reduce((s, x) => s + x.length + 1, 0), tout = long(lots), avant = long(lots.slice(0, n)) / tout, ici = (lots[n].length + 1) / tout; SON.part = avant;
    try {
      return await new Promise(ok => {
        SON.fin = ok; el.onended = () => ok("fini"); el.onerror = () => ok(el.currentTime > 0 ? "fini" : "casse");
        el.play().then(() => { SON.ouvert = true; }, e => ok(e?.name === "NotAllowedError" ? "bloque" : "casse"));
        suivi = setInterval(() => { SON.niveau = env[Math.floor(el.currentTime * 20)] || 0; if (el.duration > 0) SON.part = avant + ici * Math.min(1, el.currentTime / el.duration); if (C.actif && S.sphConv) S.sphConv.externe = Math.min(1, SON.niveau * 4); }, 50);
      });
    } finally { clearInterval(suivi); SON.niveau = 0; SON.fin = el.onended = el.onerror = null; try { el.pause(); } catch {} URL.revokeObjectURL(u); }
  }
  const voixDuPc = () => S.voixPc && stock.lire("jarvis_voix_pc", "1") === "1";
  /** Dit un texte, phrase par phrase. `demande` : tu as touché « Écouter », on le dit même si la lecture automatique est coupée.
      Rend "dit", "coupe" (arrêté), "bloque" (il faut un toucher) ou "muet". */
  async function lire(texte, demande = false) {
    if (C.actif || (!demande && (stock.lire("jarvis_lecture", "1") !== "1" || muet()))) return "muet";
    arreterVoix(); if (demande) preparerSon();
    const lots = decouper(nettoyerPourVoix(texte)), tour = SON.tour, prets = [], charger = k => { if (k < lots.length) prets[k] ||= chercherWav(lots[k]); }; let i = 0;
    if (!lots.length) return "muet";
    SON.parle = true; SON.part = 0;
    try {
      if (voixDuPc()) for (; i < lots.length; i++) {
        charger(i); charger(i + 1); const ab = await prets[i];
        if (tour !== SON.tour) return "coupe";
        if (!ab) break;                                                          // voix du PC indisponible : celle du téléphone prend la suite
        sessionAudio("playback"); const r = await jouerWav(ab, lots, i);
        if (tour !== SON.tour) return "coupe"; if (r === "bloque") return r;
        if (r === "casse") break;                                                // son refusé : la voix du téléphone prend la suite, jamais le silence
      }
      if (i < lots.length) {
        if (!("speechSynthesis" in window)) return "muet";
        SON.part = null; sessionAudio("playback"); const parti = direSysteme(lots.slice(i).join(" ")), r = await Promise.race([parti, pause(2500).then(() => speechSynthesis.speaking ? parti : "bloque")]);
        if (tour !== SON.tour) return "coupe"; if (r === "bloque") { speechSynthesis.cancel(); return r; }
      }
      return "dit";
    } finally { if (tour === SON.tour) { SON.parle = false; SON.part = null; if (!C.actif) sessionAudio("auto"); } }
  }
  function arreterVoix() {
    SON.tour++; SON.parle = false; SON.part = null; if (SON.fin) SON.fin("coupe");
    try { if (S.ecoute) S.ecoute.abort(); } catch {}
    try { if ("speechSynthesis" in window) speechSynthesis.cancel(); } catch {}
    if (C.relache) C.relache(); if (!C.actif) sessionAudio("auto");
  }


  // ---- mode conversation : HAPPY écoute, répond à voix haute, puis écoute de nouveau ----
  // Le micro reste ouvert en continu (capture PCM : on garde ~0,8 s d'avance, donc le début de la phrase
  // n'est jamais coupé), le PC transcrit (Whisper) puis répond ; la voix Piper du PC est lue phrase par
  // phrase par le téléphone. On peut INTERROMPRE HAPPY en parlant par-dessus, ou en touchant le rond.
  const FIN_PHRASE = 0.9;            // silence (s) qui termine une phrase
  const AVANCE = 0.8;                // pré-enregistrement (s)
  const C = { actif: false, flux: null, ctx: null, src: null, proc: null, mute: null, sortie: null, sAna: null, sBuf: null, veille: null,
    echecs: 0, mode: "off", ring: [], ringDuree: 0, frames: [], en: false, t: 0, debut: 0, dernier: 0, nFin: 0, plancher: 0.01,
    attend: null, pret: null, sortieRms: 0, barre: 0, stopParole: null, sr: 48000 };
  const direConv = d => dispatchEvent(new CustomEvent("happy:conversation", { detail: d }));      // le panneau du « Scanner » suit la conversation
  const convEtat = (cls, texte) => { direConv({ type: "etat", etat: { ecoute: "ecoute", reflexion: "reflechit", parle: "parle" }[cls] || "" }); $("#conv").className = cls; $("#conv-etat").textContent = texte; if (S.sphConv) S.sphConv.definirEtat(cls || "veille"); };
  const pause = ms => new Promise(r => setTimeout(r, ms));

  function initConversation() {
    const possible = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) && !!(window.AudioContext || window.webkitAudioContext) && window.isSecureContext;
    $("#btn-conv").hidden = !possible;
    $("#btn-conv").onclick = demarrerConversation; $("#conv-fin").onclick = () => arreterConversation();
    $("#conv-orbe").onclick = toucherOrbe;
    document.addEventListener("visibilitychange", () => { if (document.hidden && C.actif) arreterConversation("Conversation arrêtée : l'application est passée en arrière-plan."); else if (!document.hidden && C.actif) demanderVeille(); });
    $("#opt-voix-pc").checked = stock.lire("jarvis_voix_pc", "1") === "1";
    $("#opt-voix-pc").onchange = e => { stock.ecrire("jarvis_voix_pc", e.target.checked ? "1" : "0"); };
    $("#opt-media").checked = stock.lire("jarvis_media", "1") === "1";
    $("#opt-media").onchange = e => { stock.ecrire("jarvis_media", e.target.checked ? "1" : "0"); };
    if (!navigator.audioSession) $("#ligne-media").hidden = true;
    $("#opt-interrompre").checked = stock.lire("jarvis_interrompre", "1") === "1";
    $("#opt-interrompre").onchange = e => { stock.ecrire("jarvis_interrompre", e.target.checked ? "1" : "0"); };
  }
  async function demanderVeille() { try { if (navigator.wakeLock) C.veille = await navigator.wakeLock.request("screen"); } catch {} }

  async function demarrerConversation() {
    if (C.actif) return;
    arreterVoix(); debloquerVoix(true);
    let ctx;
    try { const AC = window.AudioContext || window.webkitAudioContext; ctx = new AC(); ctx.resume && ctx.resume(); }   // créé DANS le geste (iOS)
    catch { alerte("Audio indisponible sur ce téléphone."); return; }
    try {
      C.flux = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch (e) {
      try { ctx.close(); } catch {}
      alerte(e && e.name === "NotAllowedError" ? "Autorise le micro pour HAPPY (Réglages de l'iPhone › Safari, ou de l'appli)." : "Micro indisponible sur ce téléphone.");
      return;
    }
    try {
      if (ctx.state === "suspended") await ctx.resume();
      C.ctx = ctx; C.sr = ctx.sampleRate;
      C.src = ctx.createMediaStreamSource(C.flux);
      C.proc = ctx.createScriptProcessor(2048, 1, 1); C.proc.onaudioprocess = traiterBloc;
      C.mute = ctx.createGain(); C.mute.gain.value = 0;
      C.src.connect(C.proc); C.proc.connect(C.mute); C.mute.connect(ctx.destination);
      C.sortie = ctx.createGain(); C.sAna = ctx.createAnalyser(); C.sAna.fftSize = 1024; C.sBuf = new Float32Array(C.sAna.fftSize);
      C.volume = ctx.createGain(); C.volume.gain.value = volumeVoix();                       // après la mesure : le noyau bouge pareil
      C.sortie.connect(C.sAna); C.sAna.connect(C.volume); C.volume.connect(ctx.destination);
    } catch { alerte("Impossible d'analyser le micro."); C.ctx = ctx; liberer(); return; }
    Object.assign(C, { actif: true, echecs: 0, mode: "attente", ring: [], ringDuree: 0, frames: [], en: false, t: 0, plancher: 0.01, attend: null, pret: null, barre: 0 });
    sessionAudio("play-and-record");
    $("#conv-toi").textContent = ""; $("#conv-jarvis").textContent = "";
    $("#conv").hidden = false; $("#conv-titre").textContent = (S.chat && S.chat.titre) || "Nouvelle discussion"; demanderVeille();
    boucleConversation();
  }
  function liberer() {
    try { if (C.proc) C.proc.onaudioprocess = null; } catch {}
    try { if (C.flux) C.flux.getTracks().forEach(t => t.stop()); } catch {}
    try { if (C.ctx) C.ctx.close(); } catch {}
    try { if (C.veille) C.veille.release(); } catch {}
    C.flux = C.ctx = C.src = C.proc = C.mute = C.sortie = C.sAna = C.volume = C.veille = null; C.mode = "off";
  }
  function arreterConversation(message) {
    if (!C.actif && $("#conv").hidden) return;
    C.actif = false; if (C.stopParole) C.stopParole(); try { if ("speechSynthesis" in window) speechSynthesis.cancel(); } catch {}
    if (C.attend) { const r = C.attend; C.attend = null; r(null); }
    C.scene = false; liberer(); sessionAudio("auto"); window.HAPPY_SCENE?.fermer(); $("#conv").hidden = true; $("#conv").className = ""; direConv({ type: "etat", etat: "" });
    if (message) alerte(message);
  }
  function toucherOrbe() {
    if (!C.actif) return;
    if (C.mode === "parle") { if (C.stopParole) C.stopParole(); }             // interrompt HAPPY, puis on l'écoute
    else if (C.mode === "ecoute" && C.en) finirPhrase(true);                    // envoie la phrase tout de suite
  }

  // Capture : appelée toutes les ~40 ms avec un bloc de son du micro.
  function traiterBloc(e) {
    if (!C.actif) return;
    const d = e.inputBuffer.getChannelData(0), copie = new Float32Array(d);
    let s = 0; for (let i = 0; i < d.length; i++) s += d[i] * d[i];
    const rms = Math.sqrt(s / d.length), dt = d.length / C.sr; C.t += dt;
    if (S.sphConv) S.sphConv.externe = C.mode === "parle" ? Math.min(1, C.sortieRms * 4) : Math.min(1, rms * 5);
    if (C.mode === "ecoute" && C.en) {                                          // phrase en cours
      C.frames.push(copie);
      const seuil = Math.max(0.02, C.plancher * 3);
      if (rms > seuil) { C.dernier = C.t; C.nFin = C.frames.length; }
      else if (C.t - C.dernier > FIN_PHRASE) finirPhrase(true);
      if (C.t - C.debut > 40) finirPhrase(true);
      return;
    }
    C.ring.push(copie); C.ringDuree += dt;                                      // avance (pré-enregistrement)
    while (C.ringDuree > AVANCE && C.ring.length > 1) { C.ringDuree -= C.ring[0].length / C.sr; C.ring.shift(); }
    if (C.mode === "ecoute") {
      const seuil = Math.max(0.02, C.plancher * 3);
      if (rms > seuil) { C.en = true; C.frames = C.ring.slice(); C.nFin = C.frames.length; C.debut = C.t; C.dernier = C.t; convEtat("ecoute", "Je t'entends…"); }
      else C.plancher = C.plancher * 0.97 + rms * 0.03;                         // bruit de fond de la pièce
    } else if (C.mode === "parle") {
      try { C.sAna.getFloatTimeDomainData(C.sBuf); let o = 0; for (let i = 0; i < C.sBuf.length; i++) o += C.sBuf[i] * C.sBuf[i]; C.sortieRms = Math.sqrt(o / C.sBuf.length); } catch {}
      if (modeMedia() || stock.lire("jarvis_interrompre", "1") !== "1") return;
      // Interruption à la voix : il faut parler nettement plus fort que ce que le haut-parleur renvoie au micro.
      const strict = Math.max(0.06, C.sortieRms * 1.5 + 0.02);
      C.barre = rms > strict ? C.barre + dt : 0;
      if (C.barre > 0.3) {                                                      // HAPPY se tait, on prend la parole
        C.barre = 0; C.en = true; C.frames = C.ring.slice(); C.nFin = C.frames.length; C.debut = C.t - 0.3; C.dernier = C.t; C.mode = "ecoute";
        convEtat("ecoute", "Je t'écoute…"); if (C.stopParole) C.stopParole();
      }
    }
  }
  function finirPhrase(garder) {
    if (!C.en) return;
    const frames = C.frames.slice(0, C.nFin + Math.ceil(0.3 * C.sr / 2048)), duree = C.dernier - C.debut;
    C.en = false; C.frames = []; C.mode = "attente";
    const audio = garder && duree > 0.3 ? wav16k(frames, C.sr) : null;
    if (C.attend) { const r = C.attend; C.attend = null; r(audio); } else C.pret = { audio };
  }
  // Attend la fin d'UNE phrase (ou reprend celle déjà commencée si l'utilisateur a interrompu HAPPY).
  function ecouterPhrase() {
    return new Promise(resolve => {
      if (C.pret) { const p = C.pret; C.pret = null; resolve(p.audio); return; }
      C.attend = resolve;
      if (!C.en) { C.mode = "ecoute"; }
    });
  }
  // PCM → WAV 16 kHz mono (léger, compris par Whisper, aucun souci de format sur iOS).
  function wav16k(frames, sr) {
    let n = 0; for (const f of frames) n += f.length;
    const mono = new Float32Array(n); let k = 0; for (const f of frames) { mono.set(f, k); k += f.length; }
    const ratio = sr / 16000, m = Math.max(1, Math.floor(n / ratio)), pcm = new Int16Array(m);
    for (let i = 0; i < m; i++) {
      const pos = i * ratio, a = Math.floor(pos), b = Math.min(a + 1, n - 1), fr = pos - a, v = mono[a] * (1 - fr) + mono[b] * fr;
      pcm[i] = Math.max(-1, Math.min(1, v)) * 32767;
    }
    const h = new DataView(new ArrayBuffer(44)), ecr = (o, t) => { for (let i = 0; i < t.length; i++) h.setUint8(o + i, t.charCodeAt(i)); };
    ecr(0, "RIFF"); h.setUint32(4, 36 + m * 2, true); ecr(8, "WAVE"); ecr(12, "fmt "); h.setUint32(16, 16, true); h.setUint16(20, 1, true);
    h.setUint16(22, 1, true); h.setUint32(24, 16000, true); h.setUint32(28, 32000, true); h.setUint16(32, 2, true); h.setUint16(34, 16, true);
    ecr(36, "data"); h.setUint32(40, m * 2, true);
    return new Blob([h, pcm], { type: "audio/wav" });
  }

  async function boucleConversation() {
    while (C.actif) {
      convEtat("ecoute", "Je t'écoute…");
      const audio = await ecouterPhrase();
      if (!C.actif) break;
      if (!audio) continue;
      convEtat("reflexion", "Je comprends…");
      const t = await transcrire(audio);
      if (!C.actif) break;
      if (t.erreur) { if (++C.echecs >= 3) { arreterConversation(t.erreur); break; } convEtat("", t.erreur); await pause(2000); continue; }
      if (t.texte.replace(/[^\p{L}\p{N}]/gu, "").length < 2) continue;
      C.echecs = 0; $("#conv-toi").textContent = t.texte; $("#conv-jarvis").textContent = ""; direConv({ type: "message", role: "toi", texte: t.texte });
      if (/^\W*(stop|arrête|arrete|termin[ée]|c'est tout|au revoir)\W*$/i.test(t.texte)) { arreterConversation(); break; }
      convEtat("reflexion", "Je réfléchis…");
      S.derniereErreur = null; if (!S.messages.length) $("#fil").textContent = "";
      const reponse = await envoyer(t.texte, true);
      if (!C.actif) break;
      if (!reponse) { $("#conv-jarvis").textContent = S.derniereErreur || "Je n'ai pas pu joindre le PC."; if (++C.echecs >= 3) { arreterConversation("PC injoignable : conversation arrêtée."); break; } await pause(2000); continue; }
      C.echecs = 0; $("#conv-titre").textContent = (S.chat && S.chat.titre) || "Conversation";
      $("#conv-jarvis").textContent = reponse; direConv({ type: "message", role: "jarvis", texte: reponse });
      if (S.scene) { convEtat("parle", "HAPPY parle…"); await raconterScene(S.scene); continue; }     // le point, la journée, le diagnostic : montrés en même temps
      if (muet()) continue;                                              // la réponse reste écrite à l'écran, et il écoute la suite
      convEtat("parle", "HAPPY parle…");
      await direEtAttendre(reponse);
    }
  }
  /** En conversation, la scène parle avec la voix de la conversation ; on se remet à écouter quand elle est fermée ou que tu l'interromps. */
  async function raconterScene(scene) {
    S.scene = null;
    const fermee = new Promise(ok => window.addEventListener("happy:scene-finie", ok, { once: true }));
    C.scene = true;                                                              // le micro reste fermé d'un sujet à l'autre
    const finie = await HAPPY_SCENE.jouer(scene, async t => muet() ? "muet" : await direEtAttendre(t) ? "dit" : false);
    if (finie && C.actif) await Promise.race([fermee, pause(6000)]);
    C.scene = false; if (!C.actif) return;
    HAPPY_SCENE.fermer(); if (modeMedia()) { sessionAudio("play-and-record"); await reveillerMicro(); }
  }
  async function transcrire(blob) {
    try {
      const r = await fetch(urlApi("transcrire"), { method: "POST", headers: { "Content-Type": blob.type || "audio/wav", Authorization: "Bearer " + S.jeton }, body: blob, cache: "no-store" });
      let d = {}; try { d = await r.json(); } catch {}
      if (r.status === 401) { arreterConversation(); deconnecter("Ce téléphone n'est plus autorisé. Reconnecte-le avec un nouveau code."); return { texte: "" }; }
      if (!r.ok) return { erreur: d.erreur || "Transcription impossible." };
      return { texte: (d.texte || "").trim() };
    } catch { return { erreur: "PC injoignable." }; }
  }

  // ---- la voix de HAPPY : Piper (du PC) joué par le téléphone, phrase par phrase, avec repli sur la voix du téléphone ----
  function decouper(texte) {
    const morceaux = texte.match(/[^.!?…]+[.!?…]*\s*/g) || [texte], lots = [];
    for (const m of morceaux) { const l = lots[lots.length - 1]; if (l !== undefined && l.length < 40) lots[lots.length - 1] = (l + " " + m).trim(); else lots.push(m.trim()); }
    return lots.filter(Boolean);
  }
  async function chargerVoix(texte) {
    try {
      const r = await fetch(urlApi("voix"), { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + S.jeton }, body: JSON.stringify({ texte }), cache: "no-store" });
      if (!r.ok || !C.ctx) return null;
      const ab = await r.arrayBuffer();
      return await new Promise((ok, ko) => { const p = C.ctx.decodeAudioData(ab, ok, ko); if (p && p.catch) p.catch(ko); });
    } catch { return null; }
  }
  function jouerBuffer(buf, noter) {
    return new Promise(resolve => {
      try {
        const src = C.ctx.createBufferSource(); src.buffer = buf; src.connect(C.sortie); src.onended = () => resolve(); noter(src); src.start();
      } catch { resolve(); }
    });
  }
  function direSysteme(texte) {
    return new Promise(resolve => {
      if (!("speechSynthesis" in window)) { resolve(); return; }
      const lots = decouper(texte); let fini = false;
      const terminer = () => { if (fini) return; fini = true; clearTimeout(garde); C.relache = null; resolve(); };
      const garde = setTimeout(terminer, 8000 + texte.length * 110);            // filet (iOS perd parfois « onend »)
      C.relache = terminer;
      try {
        speechSynthesis.cancel(); const voix = voixDuTelephone();
        lots.forEach((p, i) => { const u = new SpeechSynthesisUtterance(p); u.lang = HappyLangue.locale(); u.volume = volumeVoix(); if (voix) u.voice = voix; if (i === lots.length - 1) { u.onend = terminer; u.onerror = terminer; } speechSynthesis.speak(u); });
      } catch { terminer(); }
    });
  }
  async function direEtAttendre(texte) {
    const propre = nettoyerPourVoix(texte); if (!propre || !C.actif) return;
    const lots = decouper(propre); let arret = false, courant = null;
    const media = modeMedia();                                                  // sortie sur le haut-parleur « vidéo » (volume média)
    if (media) { try { C.flux.getTracks().forEach(t => t.stop()); } catch {} sessionAudio("playback"); }       // micro ouvert = écouteur d'appel : on le ferme le temps de parler
    C.stopParole = () => { arret = true; C.stopParole = null; try { if (courant) courant.stop(); } catch {} try { speechSynthesis.cancel(); } catch {} if (C.relache) C.relache(); C.mode = C.en ? "ecoute" : "attente"; };
    C.mode = "parle"; C.barre = 0;
    let i = 0;
    if (media) { const taire = C.stopParole; C.stopParole = () => { taire(); if (SON.fin) SON.fin("coupe"); }; }
    if (media && voixDuPc()) {
      SON.part = 0; const prets = [], charger = k => { if (k < lots.length) prets[k] ||= chercherWav(lots[k]); };
      for (; i < lots.length && !arret && C.actif; i++) {
        charger(i); charger(i + 1); const ab = await prets[i]; if (!ab || arret || !C.actif) break;
        if (["bloque", "casse"].includes(await jouerWav(ab, lots, i))) break;
      }
    } else if (S.voixPc && S.voixPcOk !== false && stock.lire("jarvis_voix_pc", "1") === "1") {
      const prets = [], charger = k => { if (k < lots.length && !prets[k]) prets[k] = chargerVoix(lots[k]); };
      charger(0); charger(1);                                                    // la phrase suivante se prépare pendant qu'on lit
      for (; i < lots.length && !arret && C.actif; i++) {
        charger(i + 2);
        const buf = await prets[i];
        if (arret || !C.actif) break;
        if (!buf) { if (i === 0) S.voixPcOk = false; break; }                    // voix du PC indisponible : on bascule sur celle du téléphone
        await jouerBuffer(buf, n => { courant = n; });
      }
    }
    SON.part = null;
    if (!arret && C.actif && i < lots.length) await direSysteme(lots.slice(i).join(" "));
    if (!arret) { C.stopParole = null; C.mode = "attente"; }
    if (media && C.actif && !C.scene) { sessionAudio("play-and-record"); await reveillerMicro(); }       // retour en mode écoute
    if (C.actif && !arret) await pause(media ? 50 : 150);
    return !arret;
  }
  // Safari (iOS 16.4+) : « playback » = haut-parleur principal (comme TikTok / YouTube) ; « play-and-record » = micro actif
  // (iOS envoie alors le son vers l'écouteur d'appel). On alterne : volume média quand HAPPY parle, micro quand il écoute.
  const modeMedia = () => !!(navigator.audioSession) && stock.lire("jarvis_media", "1") === "1";
  function sessionAudio(type) { try { if (navigator.audioSession) navigator.audioSession.type = type; } catch {} }
  async function reveillerMicro() {
    try {
      if (C.ctx && C.ctx.state !== "running") await C.ctx.resume();
      const vivant = () => { const p = C.flux && C.flux.getAudioTracks()[0]; return !!p && p.readyState === "live" && !p.muted; };
      const ferme = () => C.flux?.getAudioTracks()[0]?.readyState === "ended";    // on l'a fermé pour parler : on le rouvre tout de suite
      for (let k = 0; k < 8 && !vivant() && !ferme(); k++) await pause(120);     // sinon, iOS le rend un instant après
      if (vivant() || !C.actif) return;
      const flux = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      try { C.src.disconnect(); } catch {} try { C.flux.getTracks().forEach(t => t.stop()); } catch {}
      if (!C.actif) { flux.getTracks().forEach(t => t.stop()); return; }          // conversation quittée pendant ce temps
      C.flux = flux; C.src = C.ctx.createMediaStreamSource(flux); C.src.connect(C.proc);
      C.ring = []; C.ringDuree = 0;                                               // rien de ce que HAPPY vient de dire ne compte comme ta phrase
    } catch { if (C.actif) arreterConversation("Le micro ne s'est pas rouvert : touche le bouton pour reprendre."); }
  }


  // ---- onglets et démarrage ----
  function allerPage(nom) {
    // l'interface HUD ouvre « Mon PC » et « Réglages » en feuilles par-dessus la page en cours
    if (window.HAPPY_M && typeof window.HAPPY_M.intercepter === "function" && window.HAPPY_M.intercepter(nom)) return;
    $$("#onglets button[data-page]").forEach(x => x.classList.toggle("actif", x.dataset.page === nom));
    $$(".page").forEach(p => { p.hidden = p.id !== "page-" + nom; });
    document.body.dataset.onglet = nom;                              // (la carte du plan ne s'affiche que sur « Discuter »)
    if (nom === "etat" || nom === "accueil") sonder();
    if (nom === "chat") { const f = $("#fil"); if (f) f.scrollTop = f.scrollHeight; }
  }
  function initOnglets() {
    $$("#onglets button[data-page]").forEach(b => b.onclick = () => allerPage(b.dataset.page));
    document.body.dataset.onglet = "accueil";
    // le bouton central : conversation vocale si possible, sinon dictée, sinon le clavier
    $("#btn-voix").onclick = () => {
      if (navigator.vibrate) navigator.vibrate(12);
      if (!$("#btn-conv").hidden) return demarrerConversation();
      allerPage("chat");
      if (S.microDispo) basculerMicro(); else $("#saisie").focus();
    };
    // accueil : raccourcis et tuiles
    $$("#page-accueil [data-dire]").forEach(b => b.onclick = () => { allerPage("chat"); envoyer(b.dataset.dire); });
    $$("#page-accueil [data-aller]").forEach(b => b.onclick = () => b.dataset.aller === "reviser" ? reviser() : allerPage(b.dataset.aller));
    $("#t-revision").onclick = () => reviser();
    $("#t-pc").onclick = () => allerPage("etat");
    $("#acc-plan").onclick = () => allerPage("chat");
    S.sphAccueil = new Sphere2D($("#sphere-accueil"), 420);
    majHorloge(); setInterval(majHorloge, 15000);
  }
  // ---- 7.0 : accueil « futur » ----
  const ACC = { prochain: null };
  function majHorloge() {
    const d = new Date(), h = d.getHours();
    $("#acc-heure").textContent = d.toLocaleTimeString(HappyLangue.locale(), { hour: "2-digit", minute: "2-digit" });
    $("#acc-date").textContent = d.toLocaleDateString(HappyLangue.locale(), { weekday: "short", day: "numeric", month: "long" }).replace(".", "");
    $("#acc-salut").textContent = h < 5 ? "Bonne nuit" : h < 12 ? "Bonjour" : h < 18 ? "Bon après-midi" : "Bonsoir";
    const p = ACC.prochain, dans = $("#t-prochain-dans"), leg = $("#t-prochain-legende");
    if (p && p.t) {
      const m = Math.round((p.t - Date.now()) / 60000);
      if (m > 0 && m < 48 * 60) { dans.textContent = `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`; leg.textContent = "avant le début"; return; }
    }
    dans.textContent = ""; leg.textContent = "";
  }
  function majIle(etat, hors) {
    const LIB = { veille: "en ligne", ecoute: "à l'écoute", reflexion: "réfléchit", parle: "parle" };
    const e = hors ? "hors" : (S.attente ? "reflexion" : (LIB[etat] ? etat : "veille"));
    $("#ile").dataset.etat = e; $("#btn-voix").dataset.etat = e;
    $("#ile-texte").textContent = hors ? "PC injoignable" : LIB[e];
    $("#acc-statut").textContent = (S.nomIA || "H.A.P.P.Y.") + " · " + (hors ? "liaison perdue" : { veille: "système nominal", ecoute: "à l'écoute", reflexion: "analyse en cours", parle: "réponse en cours" }[e]);
  }
  function majAccueil(r) {
    majIle(r.etat, false);
    const b = r.pc && r.pc.batterie;
    $("#acc-pc").textContent = b ? `PC ${b.pct}%${b.secteur ? " ⚡" : ""}` : "PC en ligne";
    const a = (r.agenda || [])[0];
    ACC.prochain = a ? { t: Date.parse(a.iso || "") || 0 } : null;
    $("#t-prochain-titre").textContent = a ? a.titre : "Rien de prévu";
    $("#t-prochain-quand").textContent = a ? a.quand : "Ton agenda est libre.";
    const cpu = r.pc && r.pc.cpu;
    $("#t-pc-cpu").innerHTML = cpu == null ? "–" : `${Number(cpu) | 0}<small>%</small>`;
    $("#t-pc-arc").style.setProperty("--p", cpu || 0);
    // lectures du HUD (4 coins du noyau) : CPU, énergie, mémoire, disque
    const lect = (id, v, bas) => {
      const e = $("#lect-" + id), barre = $("#lect-" + id + "-b"); if (!e || !barre) return;
      e.innerHTML = v == null ? "–" : `${Number(v) | 0}<small>%</small>`; barre.style.setProperty("--p", v == null ? 0 : Math.max(0, Math.min(100, Number(v))));
      barre.parentElement.parentElement.classList.toggle("alerte", bas != null ? !!bas : Number(v) > 88);
    };
    const pc = r.pc || {};
    lect("cpu", pc.cpu); lect("ram", pc.ram); lect("dsk", pc.disque); lect("pwr", b ? b.pct : null, b ? (b.pct <= 20 && !b.secteur) : false);
    majHorloge();
  }
  // 7.0 : saisie façon messagerie : le champ grandit avec le texte ; un seul bouton rond (micro si vide, envoyer sinon) ;
  // Entrée envoie sur ordinateur, va à la ligne sur téléphone ; la barre reste au-dessus du clavier.
  const MOBILE = /Mobi|Android|iPhone|iPad/.test(navigator.userAgent);
  function majSaisie() {
    const z = $("#saisie"); if (!z) return;
    z.style.height = "auto"; z.style.height = Math.min(z.scrollHeight, 140) + "px";
    const vide = !z.value.trim() && !S.photos.length;
    $("#form-saisie").classList.toggle("ecrit", !vide);
    const micro = !!S.microDispo && vide && !S.ecoute;
    $("#btn-micro").hidden = !S.microDispo || (!micro && !S.ecoute);
    $("#btn-envoyer").hidden = micro || !!S.ecoute;
  }
  function initSaisie() {
    const z = $("#saisie");
    z.addEventListener("input", majSaisie);
    z.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !MOBILE && !e.isComposing) { e.preventDefault(); $("#form-saisie").requestSubmit(); } });
    z.addEventListener("focus", () => { if (MOBILE) document.body.classList.add("clavier"); setTimeout(() => { const f = $("#fil"); if (f) f.scrollTop = f.scrollHeight; }, 300); });
    // le dock revient APRÈS le toucher (sinon la barre remonte sous le doigt et « Envoyer » est raté)
    z.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== z) document.body.classList.remove("clavier"); }, 350));
    const vv = window.visualViewport;
    // iPhone : à l'ouverture du clavier Safari fait défiler la page, l'appli se retrouve décalée (barre de saisie en haut, vide dessous).
    // On suit la zone réellement visible (hauteur + décalage) et on ramène le défilement de la page à 0.
    if (vv) { const ajuster = () => { const r = document.documentElement.style;
        r.setProperty("--hauteur-visible", vv.height + "px"); r.setProperty("--haut-visible", vv.offsetTop + "px");
        if (document.body.classList.contains("clavier") && window.scrollY) window.scrollTo(0, 0); };
      vv.addEventListener("resize", ajuster); vv.addEventListener("scroll", ajuster); window.addEventListener("scroll", ajuster, { passive: true }); ajuster(); }
    majSaisie();
  }
  function init() {
    try { V.recevoir(JSON.parse(stock.lire("happy_vie") || "null"), true); } catch {}                              // le mode de la dernière fois, même PC éteint
    try { const [tn, tm] = (stock.lire("happy_theme", "stark|sombre") || "").split("|"); appliquerTheme(tn, tm, JSON.parse(stock.lire("jarvis_themes_perso", "[]") || "[]")); } catch {}
    initModes();
    document.documentElement.classList.add("noyau-attente");
    initFond(); S.sphApp = new Sphere2D($("#sphere-app")); S.sphEtat = new Sphere2D($("#sphere-etat")); S.sphConv = new Sphere2D($("#sphere-conv"), 260);
    demarrerAnimations();
    initAppairage(); initOnglets(); initVoix(); initNotifs(); initConversation(); initBlocs(); initPieces(); initTelecommande(); initArmurerie();
    $("#form-saisie").addEventListener("submit", e => { e.preventDefault(); envoyer(); }); initSaisie();
    $("#btn-liste").onclick = ouvrirPanneau; $("#btn-fermer-liste").onclick = fermerPanneau; $("#voile").onclick = fermerPanneau;
    $("#btn-nouveau").onclick = nouvelleDiscussion; $("#btn-nouveau2").onclick = nouvelleDiscussion;
    // l'appli reste ouverte d'un jour à l'autre : au retour, si le jour a changé, on repart d'une page vierge
    let jourVu = new Date().toDateString();
    document.addEventListener("visibilitychange", () => { if (!document.hidden && S.jeton && new Date().toDateString() !== jourVu) { jourVu = new Date().toDateString(); if (!S.attente) ouvrirDiscussionDuJour(); } });
    $("#btn-oublier").onclick = async () => { if (confirm("Déconnecter ce téléphone ? Il faudra un nouveau code pour le reconnecter.")) { await api("oublier", {}); deconnecter("Téléphone déconnecté."); } };
    document.addEventListener("visibilitychange", () => { if (!document.hidden && S.jeton) sonder(); });
    if ("serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).then(reg => {
        let vu = Date.now();                                  // l'appli reste ouverte des jours : elle vérifie au plus une fois par heure s'il y a du nouveau
        document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - vu > 3600e3) { vu = Date.now(); reg.update().catch(() => {}); } });
      }).catch(() => {});
    }
    window.HAPPY_VERROU?.preparer(requete, () => S.jeton, () => { sonder(); $("#panneau-chats").hidden || rendreListe(); });
    if (S.jeton && window.HAPPY_VERROU?.actif()) { montrer("app"); HAPPY_VERROU.demander(true).then(demarrerApp); } else if (S.jeton) demarrerApp(); else montrer("appairage");
    initStyle();
    noyauDuPC();
  }
  init();
})();
