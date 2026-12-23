// HAPPY CORE · rendu de secours en Canvas 2D, pour les appareils sans WebGL (ou si le contexte est perdu).
// Même pilote, mêmes états ; tracés regroupés par teinte dans des Path2D, lueur sur une toile au tiers.
(function () {
  "use strict";
  const HC = window.HappyCore = window.HappyCore || {};
  const TAU = Math.PI * 2;
  // ---------- le noyau : sphère holographique orange ambré, en couches qui tournent chacune à leur rythme ----------
  // Canvas 2D, sans dépendance. Pour tenir 30 images/s sur un téléphone, les tracés d'une image sont regroupés par
  // teinte, intensité et épaisseur dans des Path2D (quelques dizaines de stroke() au lieu de milliers), et ces mêmes
  // chemins servent deux fois : net sur la toile, puis épaissis sur une toile au tiers pour la lueur.
  function hasard(g) { return () => (g = (g * 16807) % 2147483647) / 2147483647; }
  // orange foncé #8F4318, ambre #D97724, orange #FF8C32, orange lumineux #FFAA45, point chaud (réservé au centre et aux impulsions)
  const TEINTES = ["143,67,24", "217,119,36", "255,140,50", "255,170,69", "255,206,150"];
  const ENCRES = ["122,60,24", "158,80,22", "182,92,28", "192,104,34", "150,74,22"];        // les mêmes, pour un fond clair
  const LARG = [.45, .85, 1.5, 2.6, 4.6];
  // mode de vie : la même lumière dans une autre couleur (voir HappyCore.teinter) ; un seul calcul par couleur et par clarté
  const teintees = new Map();
  function teinter(rvb, T) {
    if (!T) return rvb;
    const cle = rvb + "|" + T; let r = teintees.get(cle);
    if (!r) { const l = Math.max(...rvb.split(",")); teintees.set(cle, r = T.map(x => Math.round(l * x)).join(",")); }
    return r;
  }
  function creerNoyau(nb) {
    const r = hasard(11), F = [], C = [], A = [], X = [], P = [], G = [];
    const nF = Math.round(nb * .95), nC = Math.round(nb * .06), nP = Math.round(nb * .08);
    // couche extérieure : fragments de données, traînées dans le sens de la rotation et extrusions radiales
    for (let i = 0; i < nF; i++) {
      const q = r(), ph = Math.acos(2 * r() - 1), th = r() * TAU, rad = q < .7 ? .87 + r() * .06 : q < .85 ? .72 + r() * .12 : .55 + r() * .15, radial = r() < .2;
      F.push({ rad, th, ph, radial, l: radial ? .025 + r() * r() * .15 : (.015 + r() * r() * .16) / Math.max(.3, Math.sin(ph)),
        dph: r() < .25 ? (r() - .5) * .08 : 0, a: .45 + r() * .55, w: r(), lum: r(), k: r() * TAU, cycle: 1800 + r() * 4200 });
    }
    // couche intermédiaire : circuits à angles droits ; une onde de lumière les parcourt de temps en temps
    for (let i = 0; i < nC; i++) {
      const rad = .5 + r() * .1; let th = r() * TAU, ph = .4 + r() * (Math.PI - .8); const pts = [[th, ph]]; let sens = r() < .5;
      for (let g = 0, n = 2 + Math.floor(r() * 3); g < n; g++) {
        const lg = (.05 + r() * .16) * (r() < .5 ? -1 : 1), dth = sens ? lg / Math.max(.35, Math.sin(ph)) : 0, dph = sens ? 0 : lg;
        for (let k = 1; k <= 3; k++) pts.push([th + dth * k / 3, Math.min(Math.PI - .15, Math.max(.15, ph + dph * k / 3))]);
        th += dth; ph = Math.min(Math.PI - .15, Math.max(.15, ph + dph)); sens = !sens;
      }
      C.push({ rad, pts, a: .35 + r() * .5, phase: r(), v: .5 + r() * .9 });
    }
    // grands arcs en croissant autour du centre, épais et fondus aux extrémités, puis anneaux techniques fins et incomplets
    for (let i = 0; i < 3; i++) A.push({ rad: .3 + i * .09 + r() * .05, ax: .7 + r() * 1.1, az: r() * TAU, v: (i % 2 ? -1 : 1) * (.6 + r() * .6), long: 2.2 + r() * 2, w: 3, a: .8 + r() * .2 });
    for (let i = 0; i < 7; i++) A.push({ rad: .42 + r() * .5, ax: (r() - .5) * 2.8, az: r() * TAU, v: (r() < .5 ? -1 : 1) * (.3 + r() * .8), long: 1 + r() * 3.6, w: r() < .5 ? 0 : 1, a: .3 + r() * .35 });
    // le cœur : un écheveau de brins elliptiques qui tournent sur eux-mêmes
    for (let i = 0; i < 16; i++) X.push({ rx: .04 + r() * .11, ry: .015 + r() * .07, rot: r() * TAU, v: (r() - .5) * 2.4, a0: r() * TAU, long: 1.6 + r() * 3.6, w: r() < .3 ? 2 : r() < .6 ? 1 : 0 });
    // particules qui gravitent librement, et arcs plats du cadre
    for (let i = 0; i < nP; i++) P.push({ rad: .25 + r() * .8, th: r() * TAU, ph: Math.acos(2 * r() - 1), v: (r() - .5) * 2.2, s: .3 + r() * .7, k: r() * 100 });
    for (let i = 0; i < 4; i++) G.push({ rad: .955 + i * .018, d: r() * TAU, long: .5 + r() * 1.7, v: (i % 2 ? 1 : -1) * (.25 + r() * .35) });
    return { F, C, A, X, P, G };
  }
  HC.Rendu2D = class {
    constructor(cv, nb) {
    const ctx0 = cv.getContext("2d"), flou = document.createElement("canvas"), cf = flou.getContext("2d"); let L = 0;
    const N = creerNoyau(nb);
    let ci = 1, si = 0;
    const traits = new Map(), taches = new Map(); let tons = TEINTES;
    function rot(x, y, z, yaw) {
      const c = Math.cos(yaw), s = Math.sin(yaw), x1 = x * c + z * s, z1 = -x * s + z * c;
      const y2 = y * ci - z1 * si, z2 = y * si + z1 * ci, k = 1 / (1 - z2 * .24);
      return [x1 * k, y2 * k, z2];
    }
    const sph = (rad, th, ph, yaw) => rot(rad * Math.sin(ph) * Math.cos(th), rad * Math.cos(ph), rad * Math.sin(ph) * Math.sin(th), yaw);
    // range un tracé dans le bon seau (teinte 0-4, intensité 0-1, épaisseur 0-4) et renvoie son Path2D
    function seau(table, teinte, alpha, larg) {
      const ai = Math.min(8, Math.round(alpha * 8)); if (ai <= 0) return null;
      const cle = (teinte * 9 + ai) * 5 + larg; let s = table.get(cle);
      if (!s) table.set(cle, s = { teinte, ai, larg, p: null });
      if (!s.p) s.p = new Path2D(); return s.p;
    }
    function vider(c, table, gras, gAlpha, remplir) {
      for (const s of table.values()) {
        if (!s.p) continue; const style = `rgba(${tons[s.teinte]},${(s.ai / 8 * gAlpha).toFixed(3)})`;
        if (remplir) { c.fillStyle = style; c.fill(s.p); } else { c.lineWidth = LARG[s.larg] * gras; c.strokeStyle = style; c.stroke(s.p); }
      }
    }
    const teinte = (p, lum) => Math.max(0, Math.min(3, Math.floor(p * 2.6 + lum * 1.5 - .35)));
    // P : paramètres du pilote (happy-core-etats.js) ; fraction : part des fragments dessinés
    this.taille = (w) => { if (w !== L) { L = w; cv.width = cv.height = w; flou.width = flou.height = Math.ceil(w / 3); } };
    this.dessiner = (P, fraction) => {
      if (!L) return;
      const t = P.horloge, eclat = P.lumiere * (1 - P.alerte * .5 * Math.random()), nF = Math.floor(N.F.length * fraction);
      const n = P.activite * .5 + P.audio * .4, R = L / 2, u = L / 200, S = R * .86, pouls = Math.min(1, P.pouls);
      const inc = -.36 + .07 * Math.sin(t / 7300); ci = Math.cos(inc); si = Math.sin(inc);          // léger roulis : la profondeur bouge
      for (const s of traits.values()) s.p = null; for (const s of taches.values()) s.p = null;

      // couche extérieure (tourne dans un sens) : traînées tangentes et extrusions radiales
      const yawF = t / 24000, resp = 1 + n * .05 * Math.sin(t / 210);
      for (let i = 0; i < nF; i++) { const f = N.F[i];
        const vie = .55 + .45 * Math.sin(f.k + t / f.cycle);                                  // chaque fragment s'allume et s'éteint à son rythme
        const [x1, y1, z] = sph(f.rad * resp, f.th, f.ph, yawF), p = (z + 1) / 2;
        const [x2, y2] = f.radial ? sph((f.rad + f.l) * resp, f.th, f.ph, yawF) : sph(f.rad * resp, f.th + f.l, f.ph + f.dph, yawF);
        const a = f.a * vie * (.3 + .75 * p) * (.9 + n * .5);
        const pa = seau(traits, teinte(p, f.lum), a, f.w < .55 ? 0 : f.w < .9 ? 1 : 2); if (!pa) continue;
        pa.moveTo(x1 * S, y1 * S); pa.lineTo(x2 * S, y2 * S);
      }
      // couche intermédiaire (tourne dans l'autre sens) : circuits, l'onde de lumière les parcourt
      const yawC = -t / 15000;
      for (const c of N.C) {
        const tete = ((t / 2600 * c.v + c.phase) % 1) * 1.8, m = c.pts.length - 1; let prec = null;
        for (let i = 0; i <= m; i++) {
          const q = c.pts[i], pr = sph(c.rad, q[0], q[1], yawC);
          if (prec) {
            const p = (pr[2] + prec[2] + 2) / 4, dd = tete - i / m, onde = dd >= 0 && dd < .4 ? 1 - dd / .4 : 0;
            const pa = seau(traits, onde > .55 ? 3 + (p > .6 && onde > .85) : teinte(p, .3), c.a * (.15 + .6 * p) + onde * .75 * (.4 + .6 * p), onde > .6 ? 1 : 0);
            if (pa) { pa.moveTo(prec[0] * S, prec[1] * S); pa.lineTo(pr[0] * S, pr[1] * S); }
          }
          prec = pr;
        }
        const p = (prec[2] + 1) / 2, pt = seau(taches, teinte(p, .6), .3 + .5 * p, 0); if (pt) pt.rect(prec[0] * S - .8 * u, prec[1] * S - .8 * u, 1.6 * u, 1.6 * u);
      }
      // arcs : croissants épais autour du centre et anneaux fins, chacun sur son axe et à sa vitesse
      for (const an of N.A) {
        const sa = Math.sin(an.ax), ca = Math.cos(an.ax), dep = an.az + t * an.v / 30000, pas = Math.ceil(an.long * 14);
        let prec = null;
        for (let j = 0; j <= pas; j++) {
          const s = j / pas, a = dep + s * an.long, x = Math.cos(a) * an.rad, y0 = Math.sin(a) * an.rad;
          const pr = rot(x, y0 * ca, y0 * sa, t / 40000);
          if (prec) {
            const p = (pr[2] + prec[2] + 2) / 4, fondu = Math.sin(Math.PI * s);
            const pa = seau(traits, an.w === 3 ? 2 + (fondu > .8 && p > .5) : teinte(p, .5), an.a * fondu * (.3 + .7 * p) * (.85 + n * .4), an.w === 3 ? 3 : an.w);
            if (pa) { pa.moveTo(prec[0] * S, prec[1] * S); pa.lineTo(pr[0] * S, pr[1] * S); }
          }
          prec = pr;
        }
      }
      // particules en orbite libre
      for (const b of N.P) {
        const [x, y, z] = sph(b.rad, b.th + t * b.v / 20000, b.ph, 0), p = (z + 1) / 2, s = b.s * (.6 + p) * u;
        const pt = seau(taches, 2 + (p > .6), (.2 + .7 * p) * (.6 + .4 * Math.sin(b.k + t / 1300)), 0); if (pt) pt.rect(x * S - s / 2, y * S - s / 2, s, s);
      }
      // le cœur : anneaux concentriques et écheveau de brins
      for (let k = 0; k < 4; k++) {
        const rr = (.06 + k * .03 + n * .02) * S, dd = t / (2400 + k * 900) * (k % 2 ? 1 : -1), pa = seau(traits, k ? 3 : 4, .9 - k * .15, k ? 1 : 2);
        pa.moveTo(Math.cos(dd) * rr, Math.sin(dd) * rr * .8); pa.ellipse(0, 0, rr, rr * .8, 0, dd, dd + TAU - .6 - k * .5);
      }
      for (const x of N.X) {
        const o = x.rot + t * x.v / 9000, co = Math.cos(o), so = Math.sin(o), pas = Math.ceil(x.long * 9), pa = seau(traits, x.w === 2 ? 4 : 3, .4 + .25 * pouls + n * .3, x.w);
        for (let j = 0; j <= pas; j++) {
          const a = x.a0 + t / 3000 + j / pas * x.long, ex = Math.cos(a) * x.rx * (1 + n * .6), ey = Math.sin(a) * x.ry * (1 + n * .6);
          const X = (ex * co - ey * so) * S, Y = (ex * so + ey * co) * S; j ? pa.lineTo(X, Y) : pa.moveTo(X, Y);
        }
      }
      // le cadre : arcs plats incomplets
      for (const g of N.G) { const dd = g.d + t * g.v / 20000, pa = seau(traits, 1, .35, 0); pa.moveTo(Math.cos(dd) * g.rad * R, Math.sin(dd) * g.rad * R); pa.arc(0, 0, g.rad * R, dd, dd + g.long); }

      // rendu : halo, tracés nets, puis la lueur (mêmes chemins, plus épais) sur la toile au tiers
      const fusion = P.clair ? "source-over" : "lighter";       // sur fond clair, on n'ajoute pas de lumière
      const T = P.alerte > .5 ? null : P.teinte; tons = (P.clair ? ENCRES : TEINTES).map(x => teinter(x, T));
      const ctx = ctx0; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, L, L); ctx.translate(R, R); ctx.globalCompositeOperation = fusion; ctx.lineCap = "butt"; ctx.lineJoin = "round";
      const h = ctx.createRadialGradient(0, 0, 0, 0, 0, R);
      const ton = x => teinter(x, T);
      h.addColorStop(0, `rgba(${ton("255,140,50")},${(.22 + .1 * pouls + n * .2) * eclat})`); h.addColorStop(.35, `rgba(${ton("217,119,36")},${(.08 + n * .06) * eclat})`); h.addColorStop(1, `rgba(${ton("143,67,24")},0)`);
      ctx.fillStyle = h; ctx.fillRect(-R, -R, L, L);
      vider(ctx, traits, u, eclat, false); vider(ctx, taches, u, eclat, true);
      cf.setTransform(1, 0, 0, 1, 0, 0); cf.clearRect(0, 0, flou.width, flou.height); cf.setTransform(1 / 3, 0, 0, 1 / 3, R / 3, R / 3);
      cf.globalCompositeOperation = fusion; cf.lineCap = "round"; cf.lineJoin = "round";
      vider(cf, traits, u * 2.4, .55 * eclat, false);
      const c = cf.createRadialGradient(0, 0, 0, 0, 0, S * .28);                            // le centre pulse
      c.addColorStop(0, `rgba(${ton("255,190,120")},${(.3 + .15 * pouls + n * .3) * eclat})`); c.addColorStop(.4, `rgba(${ton("255,140,50")},${(.16 + .08 * pouls) * eclat})`); c.addColorStop(1, `rgba(${ton("217,119,36")},0)`);
      cf.fillStyle = c; cf.fillRect(-S * .3, -S * .3, S * .6, S * .6);
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high"; ctx.globalAlpha = .6;
      ctx.drawImage(flou, -L * .005, -L * .005, L * 1.01, L * 1.01); ctx.drawImage(flou, L * .005, L * .005, L * .99, L * .99); ctx.globalAlpha = 1;
    };
    }
  };
})();
