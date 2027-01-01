// H.A.P.P.Y. — Les formes du point mis en scène (point.js) : ce que le noyau devient selon ce que HAPPY dit.
// Chaque forme est faite avec les vraies données : une feuille par devoir, un bloc par cours à son heure, la ville à sa place sur le
// globe, une colonne par mesure du PC, une crête par jour de modifications. Repère : x à droite, y en haut, z vers toi ; rayon ≈ 1.
import { terre } from "./terre.js";

const TAU = Math.PI * 2, RAD = Math.PI / 180;
const hasard = Math.random, entre = (a, b) => a + (b - a) * hasard();

/** Remplit `n` points avec des tirages [poids, () => [x, y, z, éclat, part d'or]]. */
function remplir(n, tirages) {
  const p = new Float32Array(n * 3), l = new Float32Array(n), or = new Float32Array(n), total = tirages.reduce((s, t) => s + t[0], 0);
  let i = 0, vu = 0;
  for (const [poids, tirer] of tirages) {
    vu += poids; const fin = Math.round(n * vu / total);
    for (; i < fin; i++) { const v = tirer(); p.set([v[0], v[1], v[2]], i * 3); l[i] = v[3]; or[i] = v[4] || 0; }
  }
  return { p, l, or };
}
const surSphere = r => { const y = entre(-1, 1), a = hasard() * TAU, c = Math.sqrt(1 - y * y); return [r * c * Math.sin(a), r * y, r * c * Math.cos(a)]; };
/** Une arête [départ, arrivée, éclat, or] devient deux points de ligne. */
const lignes = aretes => ({ p: new Float32Array(aretes.flatMap(a => [...a[0], ...a[1]])), l: new Float32Array(aretes.flatMap(a => [a[2], a[2]])), or: new Float32Array(aretes.flatMap(a => [a[3] || 0, a[3] || 0])) });
const boite = (x0, x1, y0, y1, z0, z1, eclat, or) => {
  const s = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]];
  return [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]].map(([a, b]) => [s[a], s[b], eclat, or]);
};

function noyau(n) {
  const orbites = Array.from({ length: 5 }, () => [hasard() * TAU, hasard() * Math.PI, entre(.62, 1.02)]);
  return { ...remplir(n, [
    [5, () => [...surSphere(entre(.7, .8)), entre(.25, .8), hasard() < .1 ? 1 : 0]],
    [3, () => { const [a, b, r] = orbites[Math.floor(hasard() * 5)], t = hasard() * TAU, x = Math.cos(t) * r, y = Math.sin(t) * r;
      return [x * Math.cos(a), y * Math.cos(b) + x * Math.sin(a) * Math.sin(b), y * Math.sin(b) - x * Math.sin(a) * Math.cos(b), .85, 0]; }],
    [2, () => [...surSphere(.34 * Math.pow(hasard(), .6)), 1, .85]],
  ]), lignes: null, socle: 0, tourne: .25 };
}

// La journée : un cadran couché, ouvert devant toi ; le matin à gauche, le soir à droite. Un bloc par cours (cyan) ou rendez-vous (or).
function journee(n, d) {
  const angle = m => (-150 + 300 * Math.max(0, Math.min(1, (m - d.debut) / Math.max(60, d.fin - d.debut)))) * RAD;
  const sur = (a, r, y) => [Math.sin(a) * r, y, -Math.cos(a) * r], aretes = [], tirages = [];
  const bas = -.8, R0 = .74, R1 = .98;
  for (const r of [R0, R1]) for (let i = 0; i < 90; i++) aretes.push([sur((-150 + i * 300 / 90) * RAD, r, bas), sur((-150 + (i + 1) * 300 / 90) * RAD, r, bas), .45]);
  for (let m = Math.ceil(d.debut / 60) * 60; m <= d.fin; m += 60) aretes.push([sur(angle(m), R1, bas), sur(angle(m), R1 + (m % 180 ? .05 : .12), bas), .8]);
  tirages.push([1, () => [...sur(entre(-150, 150) * RAD, entre(R0, R1), bas), .3, 0]]);
  for (const [a, b0, genre] of d.blocs) {
    const b = Math.max(b0, a + 14), or = genre === "agenda" ? 1 : 0, haut = or ? -.02 : .32, passe = b <= d.maintenant, ici = a <= d.maintenant && d.maintenant < b, e = passe ? .3 : ici ? 1 : .75;
    const A = angle(a) + .012, B = Math.max(angle(b) - .012, A + .03), pas = Math.max(2, Math.ceil((B - A) / .09));
    for (const [r, y] of [[R0, haut], [R1, haut], [R0, bas], [R1, bas]]) for (let i = 0; i < pas; i++) aretes.push([sur(A + (B - A) * i / pas, r, y), sur(A + (B - A) * (i + 1) / pas, r, y), e, or]);
    for (const x of [A, B]) { for (const r of [R0, R1]) aretes.push([sur(x, r, bas), sur(x, r, haut), e, or]); aretes.push([sur(x, R0, haut), sur(x, R1, haut), e, or]); }
    tirages.push([4 * (B - A) + .6, () => { const x = entre(A, B); return hasard() < .35 ? [...sur(x, entre(R0, R1), haut), e, or] : [...sur(x, hasard() < .5 ? R0 : R1, entre(bas, haut)), e * entre(.3, .9), or]; }]);
  }
  if (d.maintenant >= d.debut && d.maintenant <= d.fin) {                                   // l'heure qu'il est
    const a = angle(d.maintenant); aretes.push([[0, bas, 0], sur(a, R1 + .14, bas), 1, 1], [sur(a, R1 + .14, bas), sur(a, R1 + .14, .5), 1, 1]);
    tirages.push([.8, () => { const k = hasard(); return hasard() < .5 ? [...sur(a, k * (R1 + .14), bas), 1, 1] : [...sur(a, R1 + .14, bas + k * 1.3), 1 - k * .7, 1]; }]);
  }
  tirages.push([1.4, () => { const v = surSphere(.17); return [v[0], v[1] - .3, v[2], entre(.5, 1), .7]; }]);
  return { ...remplir(n, tirages), lignes: lignes(aretes), socle: 1, balance: .22 };
}

// Les rappels : une cloche ; son battant est en or quand il y a un rappel à venir.
function rappels(n, d) {
  const rayon = k => k > .5 ? .42 * Math.sqrt(Math.max(0, 1 - Math.pow((k - .5) / .5, 2))) : .42 + .34 * Math.pow(1 - k / .5, 2), haut = k => -.42 + k * 1.1, sur = (k, a) => [rayon(k) * Math.cos(a), haut(k), rayon(k) * Math.sin(a)];
  const aretes = [], or = d.nombre ? 1 : 0, e = or ? .85 : .45;
  for (const k of [0, .08, .55, .9]) for (let i = 0; i < 60; i++) aretes.push([sur(k, i * TAU / 60), sur(k, (i + 1) * TAU / 60), e]);
  for (let j = 0; j < 12; j++) for (let i = 0; i < 14; i++) aretes.push([sur(i / 14, j * TAU / 12), sur((i + 1) / 14, j * TAU / 12), e * .45]);
  return { ...remplir(n, [
    [6, () => [...sur(hasard(), hasard() * TAU), entre(.3, e), 0]],
    [1.2, () => [...sur(entre(0, .08), hasard() * TAU), e, 0]],
    [1, () => { const v = surSphere(.14); return [v[0], v[1] - .52, v[2], or ? 1 : .4, or]; }],
    [.6, () => { const a = hasard() * TAU; return [Math.cos(a) * .12, .79 + Math.sin(a) * .12, entre(-.02, .02), e, 0]; }],
  ]), lignes: lignes(aretes), socle: 1, balance: .3 };
}

// Les devoirs : une feuille par devoir, le plus proche devant ; en or, une interro. Rien à rendre : une coche.
function devoirs(n, d) {
  const F = d.feuilles;
  if (!F.length) return { ...remplir(n, [
    [3, () => { const k = hasard(), e = [entre(-.05, .05), entre(-.05, .05), entre(-.06, .06)]; const v = k < .33 ? [-.55 + k * 1.2, .05 - k * 1.5, 0] : [-.154 + (k - .33) * 1.15, -.445 + (k - .33) * 1.65, 0]; return [v[0] + e[0], v[1] + e[1], e[2], 1, 0]; }],
    [1, () => { const a = hasard() * TAU; return [Math.cos(a) * .85, Math.sin(a) * .85, entre(-.03, .03), .6, 0]; }]]), lignes: null, socle: 1, balance: .3 };
  const aretes = [], tirages = [], pas = Math.min(.17, .9 / F.length);
  F.forEach((interro, i) => {
    const c = i - (F.length - 1) / 2, x = c * pas * .9, y = -.18 + c * pas * .55, z = -c * pas * 1.9, e = Math.max(.3, .95 - i * .14), or = interro ? 1 : 0, w = .36, h = .48;
    const q = (u, v) => [x + u * w, y + v * h, z + u * .1];
    aretes.push([q(-1, -1), q(1, -1), e, or], [q(1, -1), q(1, .7), e, or], [q(1, .7), q(.6, 1), e, or], [q(.6, 1), q(-1, 1), e, or], [q(-1, 1), q(-1, -1), e, or], [q(.6, 1), q(.6, .7), e, or], [q(.6, .7), q(1, .7), e, or]);
    const longueurs = Array.from({ length: 7 }, () => entre(.2, .8));
    tirages.push([2, () => { const l = Math.floor(hasard() * 7); return [...q(-.8 + (longueurs[l] + .8) * hasard(), .55 - l * .22), e * .7, or]; }], [1, () => [...q(entre(-1, 1), entre(-1, 1)), e * .35, or]]);
  });
  return { ...remplir(n, tirages), lignes: lignes(aretes), socle: 1, balance: .3 };
}

// Les mails : une enveloppe entrouverte, sa lettre qui dépasse, un point d'or par mail qui arrive. Aucun mail : elle est fermée et vide.
function mails(n, d) {
  const L = .84, B = -.62, H = .26, N = Math.min(12, d.nombre || 0), e = N ? .95 : .5, S = N ? [0, .78, -.3] : [0, -.2, .07], aretes = boite(-L, L, B, H, -.05, .05, e, 0);
  aretes.push([[-L, H, 0], S, e], [S, [L, H, 0], e], [[-L, B, .06], [-.12, -.2, .06], .5], [[L, B, .06], [.12, -.2, .06], .5], [[-L, H, .06], [0, -.32, .06], .8], [[L, H, .06], [0, -.32, .06], .8]);
  const tirages = [[3, () => [entre(-L, L), entre(B, H), hasard() < .5 ? .05 : -.05, entre(.12, .4), 0]],
    [1.2, () => { const k = hasard(), c = hasard() < .5 ? -1 : 1; return [c * L * (1 - k), H + (-.32 - H) * k, .06, e, 0]; }],
    [1.4, () => { const k = Math.sqrt(hasard()), u = entre(-1, 1) * k; return [u * L, S[1] + (H - S[1]) * k, S[2] * (1 - k), entre(.15, .5), 0]; }]];
  if (N) {
    const haut = .62, l = .6; aretes.push([[-l, H, -.02], [-l, haut, -.02], .9, 0], [[-l, haut, -.02], [l, haut, -.02], .9, 0], [[l, haut, -.02], [l, H, -.02], .9, 0]);
    tirages.push([1.6, () => { const k = Math.floor(hasard() * 3); return [entre(-l * .8, l * (k === 2 ? .1 : .8)), haut - .1 - k * .09, -.02, 1, 0]; }]);
    for (let i = 0; i < N; i++) { const a = (i / N) * TAU + .4, x = Math.cos(a) * 1.02, y = .3 + Math.sin(a) * .42, z = Math.sin(a) * .5; tirages.push([.35, () => { const v = surSphere(.045); return [x + v[0], y + v[1], z + v[2], 1, 1]; }]); }
  }
  return { ...remplir(n, tirages), lignes: lignes(aretes), socle: 1, balance: .34 };
}

// La météo : la Terre, avec ta ville à sa vraie place, tournée vers toi.
function meteo(n, d) {
  const R = .84, sur = (lat, lon, r) => [r * Math.cos(lat * RAD) * Math.sin(lon * RAD), r * Math.sin(lat * RAD) + .06, r * Math.cos(lat * RAD) * Math.cos(lon * RAD)], aretes = [];
  for (let lat = -60; lat <= 60; lat += 30) for (let lon = -180; lon < 180; lon += 6) aretes.push([sur(lat, lon, R), sur(lat, lon + 6, R), .16]);
  for (let lon = -180; lon < 180; lon += 30) for (let lat = -84; lat < 84; lat += 6) aretes.push([sur(lat, lon, R), sur(lat + 6, lon, R), .16]);
  const tirages = [[9, () => { for (;;) { const lat = Math.asin(entre(-1, 1)) / RAD, lon = entre(-180, 180); if (terre(lat, lon)) return [...sur(lat, lon, R), entre(.55, 1), 0]; } }],
    [1, () => { const v = surSphere(R); return [v[0], v[1] + .06, v[2], .2, 0]; }]], repere = d.lat != null;
  if (repere) {
    aretes.push([sur(d.lat, d.lon, R), sur(d.lat, d.lon, R + .42), 1, 1]);
    const c = Math.cos(d.lat * RAD) || 1;
    for (const r of [3, 6]) for (let i = 0; i < 24; i++) { const f = k => sur(d.lat + r * Math.sin(k * TAU / 24), d.lon + r * Math.cos(k * TAU / 24) / c, R + .01); aretes.push([f(i), f(i + 1), 1, 1]); }
    tirages.push([.7, () => { const k = hasard(); return [...sur(d.lat, d.lon, R + k * .42), 1 - k * .5, 1]; }]);
  }
  return { ...remplir(n, tirages), lignes: lignes(aretes), socle: 1, angle: repere ? -d.lon * RAD : 0, ...(repere ? { balance: .28 } : { tourne: .2 }), profondeur: 1 };
}

// Le PC : processeur, mémoire, disque. Dix étages par colonne, allumés jusqu'à la vraie mesure.
function pc(n, d) {
  const aretes = [], tirages = [], L = .2, H = .125, pas = .163;
  d.niveaux.forEach((v, c) => {
    const x = (c - 1) * .62;
    for (let i = 0; i < 10; i++) {
      const y = -.8 + i * pas, part = Math.max(0, Math.min(1, v / 10 - i)), allume = part > 0;
      aretes.push(...boite(x - L, x + L, y, y + H, -L, L, allume ? .85 : .13, 0));
      if (allume) tirages.push([.35 + part, () => { const f = Math.floor(hasard() * 3), u = entre(-L, -L + 2 * L * part), w = entre(-L, L), e = entre(.35, 1);
        return f === 0 ? [x + u, y + H, w, e, 0] : f === 1 ? [x + u, entre(y, y + H), hasard() < .5 ? -L : L, e, hasard() < .06 ? 1 : 0] : [x - L, entre(y, y + H), w, e, 0]; }]);
    }
  });
  if (!tirages.length) tirages.push([1, () => [entre(-.8, .8), -.8, entre(-.2, .2), .4, 0]]);
  return { ...remplir(n, tirages), lignes: lignes(aretes), socle: 1, balance: .35 };
}

// GitHub : un relief, sept jours de gauche à droite, un dépôt par rangée ; la hauteur est le nombre de modifications du jour.
function github(n, d) {
  const J = d.jours.length ? d.jours : [[0, 0, 0, 0, 0, 0, 0]], maxi = Math.max(1, ...J.flat()), nb = J.length;
  const adoucir = k => k * k * (3 - 2 * k), rang = i => nb === 1 ? 0 : .5 - i / (nb - 1);
  const haut = (x, z) => { const j = Math.max(0, Math.min(5.999, (x + 1) * 3)), a = Math.floor(j), k = adoucir(j - a);
    return J.reduce((s, r, i) => s + (r[a] + (r[a + 1] - r[a]) * k) / maxi * Math.exp(-Math.pow((z - rang(i)) / .2, 2)), 0) * 1.15; };
  const bas = -.78, aretes = [], point = (x, z) => [x, bas + haut(x, z), z * .95];
  for (let z = -.7; z <= .701; z += .1) for (let i = 0; i < 48; i++) { const a = -1 + i / 24, b = a + 1 / 24; aretes.push([point(a, z), point(b, z), .2 + .7 * Math.min(1, haut((a + b) / 2, z))]); }
  for (let j = 0; j < 7; j++) for (let i = 0; i < 14; i++) { const x = -1 + j / 3, z = -.7 + i / 10; aretes.push([point(x, z), point(x, z + .1), .4]); }
  return { ...remplir(n, [[1, () => { for (;;) { const x = entre(-1, 1), z = entre(-.7, .7), h = haut(x, z); if (hasard() < .25 + h) return [...point(x, z), .3 + .7 * Math.min(1, h), h > .95 ? 1 : 0]; } }]]), lignes: lignes(aretes), socle: 1, balance: .4 };
}

// Un souci : les anneaux se relèvent face à toi, le cœur bat au milieu.
function alerte(n) {
  return { ...remplir(n, [
    [3, () => [...surSphere(.36 * Math.pow(hasard(), .5)), entre(.6, 1), .9]],
    [4, () => { const k = Math.floor(hasard() * 5), a = hasard() * TAU, r = .5 + k * .12 + entre(-.012, .012); return [Math.cos(a) * r, Math.sin(a) * r, entre(-.04, .04), entre(.4, .95), 0]; }],
    [1, () => { const a = Math.floor(hasard() * 48) * TAU / 48, r = entre(1.02, 1.16); return [Math.cos(a) * r, Math.sin(a) * r, 0, .9, 0]; }],
  ]), lignes: null, socle: 0, tourne: 0 };
}

// Le prochain cours : une horloge debout, à l'heure où il commence.
function horloge(n, d) {
  const sur = (a, r, z = 0) => [Math.sin(a) * r, .06 + Math.cos(a) * r, z], aretes = [], h = (d.minutes % 720) / 720 * TAU, m = (d.minutes % 60) / 60 * TAU;
  for (const [r, z, e] of [[.84, .07, .9], [.84, -.07, .5], [.76, .07, .4]]) for (let i = 0; i < 90; i++) aretes.push([sur(i * TAU / 90, r, z), sur((i + 1) * TAU / 90, r, z), e]);
  for (let i = 0; i < 60; i++) aretes.push([sur(i * TAU / 60, i % 5 ? .72 : .62, .07), sur(i * TAU / 60, .76, .07), i % 5 ? .4 : .95]);
  aretes.push([sur(0, 0, .09), sur(h, .42, .09), 1, 1], [sur(0, 0, .09), sur(m, .6, .09), 1, 1]);
  const aiguille = (a, r) => () => { const k = hasard(), v = sur(a, k * r, .09); return [v[0] + entre(-.016, .016), v[1] + entre(-.016, .016), v[2] + entre(-.02, .02), 1, 1]; };
  return { ...remplir(n, [
    [4, () => [...sur(hasard() * TAU, .84, entre(-.07, .07)), entre(.3, 1), 0]],
    [2, () => { const k = Math.floor(hasard() * 12); return [...sur(k * TAU / 12, entre(.62, .76), .07), 1, 0]; }],
    [2, () => [...sur(hasard() * TAU, .8 * Math.sqrt(hasard()), -.02), entre(.08, .28), 0]],
    [1.4, aiguille(h, .42)], [1.6, aiguille(m, .6)],
  ]), lignes: lignes(aretes), socle: 1, balance: .38 };
}

// La santé du PC : un bouclier, rempli jusqu'à la vraie note. Pas encore de note : seul son contour est là.
function bouclier(n, d) {
  const note = Math.max(0, Math.min(100, d.note || 0)) / 100, BAS = -.78, H = 1.58, large = v => .66 * (v < .55 ? Math.pow(Math.sin(v / .55 * Math.PI / 2), .85) : 1), haut = u => 1 - .07 * (1 - u * u);
  const sur = (u, v, z = 0) => [u * large(v), BAS + v * H, .2 * (1 - u * u) - .06 + z], aretes = [];
  for (const [f, z, e] of [[1, .03, 1], [1, -.09, .4], [.86, .03, .35]]) {
    const q = (u, v) => { const p = sur(u, v, z); return [p[0] * f, .06 + (p[1] - .06) * f, p[2]]; };
    for (const c of [-1, 1]) for (let i = 0; i < 40; i++) aretes.push([q(c, i / 40), q(c, (i + 1) / 40), e]);
    for (let i = 0; i < 24; i++) { const a = -1 + i / 12, b = a + 1 / 12; aretes.push([q(a, haut(a)), q(b, haut(b)), e]); }
  }
  if (note) for (let i = 0; i < 24; i++) { const a = -1 + i / 12; aretes.push([sur(a, note * haut(a), .04), sur(a + 1 / 12, note * haut(a + 1 / 12), .04), 1, 1]); }
  return { ...remplir(n, [
    [note ? 7 * note : .01, () => { const v = Math.pow(hasard(), .75) * note, u = entre(-1, 1); return [...sur(u, v * haut(u), .02), entre(.35, 1), 0]; }],
    [note ? .5 : 1.6, () => { const u = entre(-1, 1); return [...sur(u, hasard() * haut(u), -.02), entre(.06, .2), 0]; }],
    [2, () => { const c = hasard() < .5 ? -1 : 1; return [...sur(c, hasard(), entre(-.09, .03)), entre(.4, 1), 0]; }],
  ]), lignes: lignes(aretes), socle: 1, balance: .42 };
}

// Le téléphone : sa coque debout, une ligne allumée par contrôle réussi, en or ceux à voir. Avant la mesure : l'écran est vide.
function telephone(n, d) {
  const L = .46, H = .88, R = .13, E = .05, Y = .04, C = d.controles || [], aretes = [], contour = (l, h, r) => {
    const p = []; for (const [cx, cy, a0] of [[l - r, h - r, 0], [r - l, h - r, 1], [r - l, r - h, 2], [l - r, r - h, 3]]) for (let i = 0; i <= 8; i++) { const a = (a0 + i / 8) * Math.PI / 2; p.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); } return p; };
  const dehors = contour(L, H, R), dedans = contour(L - .035, H - .035, R - .03);
  for (const [f, z, e] of [[dehors, E, 1], [dehors, -E, .55], [dedans, E, .45]]) f.forEach((a, i) => { const b = f[(i + 1) % f.length]; aretes.push([[a[0], a[1] + Y, z], [b[0], b[1] + Y, z], e]); });
  for (let i = 0; i < dehors.length; i += 9) aretes.push([[dehors[i][0], dehors[i][1] + Y, E], [dehors[i][0], dehors[i][1] + Y, -E], .5]);
  const tirages = [
    [3, () => { const i = Math.floor(hasard() * dehors.length), a = dehors[i], b = dehors[(i + 1) % dehors.length], k = hasard(); return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k + Y, entre(-E, E), entre(.4, 1), 0]; }],
    [1.2, () => [entre(-L, L) * .9, entre(-H, H) * .94 + Y, entre(-E, 0), entre(.06, .2), 0]],
    [.5, () => { const a = hasard() * TAU, r = .032; return [entre(-.07, .07) + Math.cos(a) * r, H - .12 + Y + Math.sin(a) * r, E, 1, 0]; }],
  ];
  const pas = Math.min(.17, 1.4 / Math.max(1, C.length)), haut = H - .3 + Y;
  C.forEach((ok, i) => {
    const y = haut - i * pas, or = ok ? 0 : 1, h = Math.min(.034, pas * .22);
    tirages.push([.75, () => [entre(-L * .52, L * .72), y + entre(-h, h), E + .012, entre(.45, 1), or]], [.35, () => { const a = hasard() * TAU, r = .038 * Math.sqrt(hasard()); return [-L * .74 + Math.cos(a) * r, y + Math.sin(a) * r, E + .012, 1, or]; }]);
  });
  return { ...remplir(n, tirages), lignes: lignes(aretes), socle: 1, balance: .5 };
}

// « Qu'est-ce que j'ai raté ? » : une feuille par nouvelle des cours, une coche pour les tâches finies, la cloche pour ce que HAPPY a dit.
const FORMES = { telephone, horloge, bouclier, noyau, journee, rappels, devoirs, mails, meteo, pc, github, alerte, ecole: devoirs, messages: rappels, taches: n => devoirs(n, { feuilles: [] }) };
export const fabriquer = (nom, donnees, n) => FORMES[nom](n, donnees || {});
