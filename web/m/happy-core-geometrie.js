// HAPPY CORE · géométrie procédurale et particules.
// Tout est généré une fois, dans l'espace propre de chaque couche ; le GPU anime ensuite (rotations, ondes,
// clignements) à partir de quelques uniformes : aucun calcul par élément côté JavaScript à chaque image.
//
// Un segment = 4 sommets (un quad élargi à l'écran par le shader). Par sommet, 20 flottants :
//   a   (3) extrémité A dans l'espace de la couche      b    (3) extrémité B
//   coin(2) [0|1 : A ou B, -1|+1 : côté du trait]
//   rot (4) [vitesse de rotation (rad par ms d'horloge), inclinaison X, inclinaison Z, angle de départ]
//   style(4)[largeur, intensité, teinte 0-1.2, genre]   genre : 0 fragment · 1 circuit · 2 arc · 3 cœur · 4 cadre
//   anim(4) [graine, cycle de clignement (ms), position le long du tracé 0-1, phase de l'onde]
// Les éléments « essentiels » (cœur, arcs, circuits, cadre) viennent d'abord, puis les fragments dans un ordre
// aléatoire : dessiner un préfixe des index revient à sous-échantillonner uniformément (qualité adaptative).
(function () {
  "use strict";
  const HC = window.HappyCore = window.HappyCore || {};
  const TAU = Math.PI * 2;
  function hasard(g) { return () => (g = (g * 16807) % 2147483647) / 2147483647; }
  const sph = (rad, th, ph) => [rad * Math.sin(ph) * Math.cos(th), rad * Math.cos(ph), rad * Math.sin(ph) * Math.sin(th)];

  HC.geometrie = function (densite) {
    const r = hasard(11), V = [], ess = [], frag = [];
    const seg = (liste, a, b, rot, style, anim) => liste.push([a, b, rot, style, anim]);

    // ----- le cœur : anneaux concentriques presque face à la caméra, puis un écheveau de brins elliptiques -----
    for (let k = 0; k < 4; k++) {
      const rr = .065 + k * .032, pas = 40, long = TAU - .6 - k * .5, rot = [(k % 2 ? 1 : -1) / (2400 + k * 900), Math.PI / 2 - .55, .2, r() * TAU];
      for (let j = 0; j < pas; j++) {
        const a0 = j / pas * long, a1 = (j + 1) / pas * long;
        seg(ess, [Math.cos(a0) * rr, 0, Math.sin(a0) * rr], [Math.cos(a1) * rr, 0, Math.sin(a1) * rr], rot, [k ? 1.5 : 2.6, .9 - k * .14, 1.15 - k * .05, 3], [r() * 100, 3000, j / pas, 0]);
      }
    }
    for (let i = 0; i < 18; i++) {
      const rx = .04 + r() * .11, rz = .015 + r() * .07, long = 1.6 + r() * 3.6, a0 = r() * TAU, pas = Math.ceil(long * 9);
      const rot = [(r() - .5) * 2.4 / 9000 * 3, r() * Math.PI, r() * Math.PI, r() * TAU], w = r() < .3 ? 2 : r() < .6 ? 1.3 : .8;
      for (let j = 0; j < pas; j++) {
        const u0 = a0 + j / pas * long, u1 = a0 + (j + 1) / pas * long, f = Math.sin(Math.PI * (j + .5) / pas);
        seg(ess, [Math.cos(u0) * rx, 0, Math.sin(u0) * rz], [Math.cos(u1) * rx, 0, Math.sin(u1) * rz], rot, [w, .45 + .45 * f, .95 + .2 * f, 3], [r() * 100, 2600, j / pas, 0]);
      }
    }
    // ----- arcs : 3 grands croissants épais autour du centre, puis des anneaux techniques fins et incomplets -----
    const arc = (rad, incl, v, long, larg, intens, teinte) => {
      const pas = Math.ceil(long * 16), dep = r() * TAU, rot = [v / 30000, incl[0], incl[1], dep];
      for (let j = 0; j < pas; j++) {
        const a0 = j / pas * long, a1 = (j + 1) / pas * long, fondu = Math.sin(Math.PI * (j + .5) / pas);
        seg(ess, [Math.cos(a0) * rad, 0, Math.sin(a0) * rad], [Math.cos(a1) * rad, 0, Math.sin(a1) * rad], rot, [larg, intens * fondu, teinte + .25 * fondu, 2], [r() * 100, 5000, j / pas, 0]);
      }
    };
    for (let i = 0; i < 3; i++) arc(.3 + i * .09 + r() * .05, [.7 + r() * 1.1, r() * TAU], (i % 2 ? -1 : 1) * (.6 + r() * .6), 2.2 + r() * 2, 3.6, .7 + r() * .2, .55);
    for (let i = 0; i < 8; i++) arc(.42 + r() * .5, [(r() - .5) * 2.8, r() * TAU], (r() < .5 ? -1 : 1) * (.3 + r() * .8), 1 + r() * 3.6, r() < .5 ? .7 : 1.2, .3 + r() * .35, .45);
    // ----- circuits : pistes à angles droits sur une coque intermédiaire, parcourues par une onde -----
    const nC = Math.round(densite * .07);
    for (let i = 0; i < nC; i++) {
      const rad = .5 + r() * .1, rot = [-1 / 15000, .2, .1, 0], phase = r(), pts = [];
      let th = r() * TAU, ph = .4 + r() * (Math.PI - .8), sens = r() < .5; pts.push([th, ph]);
      for (let g = 0, n = 2 + Math.floor(r() * 3); g < n; g++) {
        const lg = (.05 + r() * .16) * (r() < .5 ? -1 : 1), dth = sens ? lg / Math.max(.35, Math.sin(ph)) : 0, dph = sens ? 0 : lg;
        for (let k = 1; k <= 3; k++) pts.push([th + dth * k / 3, Math.min(Math.PI - .15, Math.max(.15, ph + dph * k / 3))]);
        th += dth; ph = Math.min(Math.PI - .15, Math.max(.15, ph + dph)); sens = !sens;
      }
      const a = .35 + r() * .5, m = pts.length - 1;
      for (let j = 0; j < m; j++) seg(ess, sph(rad, ...pts[j]), sph(rad, ...pts[j + 1]), rot, [.9, a, .35, 1], [r() * 100, 4000, j / m, phase]);
      const fin = sph(rad, ...pts[m]), avant = sph(rad, ...pts[m - 1]), d = fin.map((x, q) => (x - avant[q]) * .25);
      seg(ess, fin, fin.map((x, q) => x + d[q]), rot, [2.4, a + .2, .55, 1], [r() * 100, 4000, 1, phase]);     // plot au bout de la piste
    }
    // ----- cadre : arcs plats incomplets autour de la sphère -----
    for (let i = 0; i < 4; i++) {
      const rad = 1.11 + i * .021, long = .5 + r() * 1.7, pas = Math.ceil(long * 20), rot = [(i % 2 ? 1 : -1) * (.25 + r() * .35) / 20000, Math.PI / 2, 0, r() * TAU];
      for (let j = 0; j < pas; j++) { const a0 = j / pas * long, a1 = (j + 1) / pas * long; seg(ess, [Math.cos(a0) * rad, 0, Math.sin(a0) * rad], [Math.cos(a1) * rad, 0, Math.sin(a1) * rad], rot, [.8, .38, .3, 4], [0, 9000, 0, 0]); }
    }
    // ----- couche extérieure : fragments de données (traînées tangentes et extrusions radiales) -----
    // trois sous-couches qui tournent à des vitesses et dans des sens différents
    const nF = Math.round(densite * 1.8);
    for (let i = 0; i < nF; i++) {
      const q = r(), ph = Math.acos(2 * r() - 1), th = r() * TAU, radial = r() < .2;
      const rad = q < .7 ? .87 + r() * .06 : q < .85 ? .72 + r() * .12 : .55 + r() * .15;
      const rot = q < .7 ? [1 / 24000, 0, 0, 0] : q < .85 ? [-1 / 31000, .15, -.1, 0] : [1 / 16000, -.2, .1, 0];
      const l = radial ? .025 + r() * r() * .15 : (.015 + r() * r() * .16) / Math.max(.3, Math.sin(ph)), dph = r() < .25 ? (r() - .5) * .08 : 0;
      const a = sph(rad, th, ph), b = radial ? sph(rad + l, th, ph) : sph(rad, th + l, ph + dph), w = r();
      seg(frag, a, b, rot, [w < .55 ? .35 : w < .88 ? .65 : 1.15, .3 + r() * .7, r() < .1 ? 1.3 : r(), 0], [r() * TAU, 1800 + r() * 4200, 0, 0]);
    }

    // ----- assemblage des sommets et des index -----
    const tous = ess.concat(frag), nV = tous.length * 4, sommets = new Float32Array(nV * 20), index = new Uint16Array(tous.length * 6);
    tous.forEach((s, i) => {
      const [a, b, rot, style, anim] = s;
      [[0, -1], [0, 1], [1, -1], [1, 1]].forEach((c, k) => {
        const o = (i * 4 + k) * 20;
        sommets.set(a, o); sommets.set(b, o + 3); sommets[o + 6] = c[0]; sommets[o + 7] = c[1];
        sommets.set(rot, o + 8); sommets.set(style, o + 12); sommets.set(anim, o + 16);
      });
      const v = i * 4; index.set([v, v + 1, v + 2, v + 1, v + 3, v + 2], i * 6);
    });

    // ----- particules libres en orbite : 11 flottants [position (3), rotation (4), taille, graine, teinte, dérive] -----
    const nP = Math.round(densite * .75), parts = new Float32Array(nP * 11);
    for (let i = 0; i < nP; i++) {
      const p = sph(.25 + Math.pow(r(), .6) * .8, r() * TAU, Math.acos(2 * r() - 1));
      parts.set([...p, (r() - .5) * 2.2 / 20000, (r() - .5) * .8, (r() - .5) * .8, r() * TAU, .6 + r() * 1.6, r() * 100, r(), .02 + r() * .05], i * 11);
    }
    return { sommets, index, nIndexEssentiels: ess.length * 6, nIndex: index.length, particules: parts, nParticules: nP };
  };
})();
