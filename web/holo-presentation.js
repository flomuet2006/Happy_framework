// H.A.P.P.Y. — « Happy, présente-toi » : la présentation mise en scène dans l'hologramme.
// happy_scene.py mène la danse : il dit les phrases et envoie chaque étape ; ici, on les filme. Le noyau est celui de l'accueil
// (HAPPY CORE, m/happy-core-*.js) et sa voix le fait battre. Rien ne coupe : la caméra glisse d'un plan à l'autre sans jamais
// s'arrêter, et un plan s'efface pendant que le suivant arrive. Les vignettes montrent des exemples, et le disent.
// Seuls transform et opacity bougent : rien à remettre en page, l'image reste fluide.
const $ = s => document.querySelector(s);
const el = (nom, classe, texte) => { const e = document.createElement(nom); if (classe) e.className = classe; if (texte != null) e.textContent = texte; return e; };
/** Un élément qui apparaît après `s` secondes. */
const plus = (s, e) => { e.classList.add("vient"); e.style.setProperty("--quand", s + "s"); return e; };
const bloc = (classe, ...enfants) => { const b = el("div", classe); b.append(...enfants); return b; };
const rang = (s, classe, ...textes) => plus(s, bloc("rang " + (classe || ""), ...textes.map((t, i) => el(i ? "span" : "b", "", t))));

const VIGNETTES = {
  mails: () => [rang(.5, "", "Mairie", "Dossier reçu, merci"), rang(.75, "", "Lycée", "Conseil de classe jeudi"), rang(1, "", "Transporteur", "Colis livré demain"), plus(1.7, el("div", "sceau", "Brouillon prêt · j'attends ton oui"))],
  cours: () => [plus(.5, bloc("carte-mem", el("span", "face", "À quoi sert un VLAN ?"), el("span", "face dos", "À séparer un réseau en plusieurs"))), plus(1.4, bloc("points", ...[1, 1, 1, 0, 0].map(x => el("i", x ? "ok" : ""))))],
  pc: () => [plus(.45, bloc("tuiles", ...["Navigateur", "Musique", "Dossiers", "Éditeur"].map((n, i) => plus(.45 + i * .14, el("span", "tuile", n))))), plus(1.2, bloc("glissiere", el("b", "", "Son"), bloc("rail", el("i"))))],
  documents: () => [plus(.4, bloc("recherche", el("span", "tape", "attestation de stage"))), rang(1.25, "trouve", "Attestation_2025.pdf", "page 2"), rang(1.45, "pale", "Convention.docx", "page 5")],
  appli: () => [bloc("code", ...[78, 52, 88, 64, 40, 70].map((l, i) => { const x = plus(.4 + i * .12, el("i")); x.style.width = l + "%"; return x; })), plus(1.5, bloc("mini", el("b", "", "Mes notes"), el("span", "", "Moyenne 14,2"), el("em", "", "Appli prête")))],
  video: () => [plus(.4, bloc("ecran", el("b", "", "La photosynthèse"), bloc("feuille", el("i"), el("i"), el("i")), bloc("lecture", el("i"))))],
  github: () => [rang(.45, "", "site-du-lycee", "Python"), rang(.7, "", "README", "écrit"), rang(.95, "", "Secrets", "aucun trouvé"), plus(1.6, el("div", "sceau", "Publier ? Rien ne part sans ton oui"))],
  reseau: () => [plus(.4, bloc("toile", el("b"), ...["", "", "", "", "inconnu"].map((c, i) => { const p = plus(.6 + i * .16, el("i", c)); p.style.setProperty("--a", i * 72 + "deg"); return p; }))), plus(1.7, el("div", "sceau rouge", "Appareil inconnu · je te préviens"))],
  equipe: () => [bloc("agents", ...[["Iris", "Recherche", "#4cc9ff"], ["Otto", "PC et fichiers", "#8b9cff"], ["Milo", "Organisation", "#ffb84c"], ["Plume", "Rédaction", "#ff6fae"], ["Zoé", "Messages", "#4ce0a8"], ["Véra", "Contrôle", "#c58bff"]].map(([nom, metier, teinte], i) => {
    const a = plus(.45 + i * .13, bloc("agent", el("i", "", nom[0]), el("b", "", nom), el("span", "", metier), bloc("rail", el("i")))); a.style.setProperty("--teinte", teinte); a.style.setProperty("--fini", 1.5 + i * .32 + "s"); return a; })), plus(3.4, el("div", "sceau", "Un seul compte rendu · rien ne part sans ton oui"))],
  docteur: () => ["Processeur", "Mémoire", "Disque"].map((n, i) => plus(.45 + i * .2, bloc("mesure", el("span", "", n), bloc("rail", (() => { const x = el("i"); x.style.setProperty("--v", [.34, .58, .81][i]); return x; })())))).concat(plus(1.5, el("div", "sceau", "2 réparations proposées"))),
  telephone: () => [plus(.4, bloc("tel", plus(.7, el("span", "toi", "Rappelle-moi d'appeler Léa à 18 h")), plus(1.3, el("span", "lui", "C'est noté."))))],
  mains: () => [plus(.4, bloc("ondes", el("i"), el("i"), el("i"), el("b", "", "👏"))), plus(1.3, bloc("signes", el("span", "", "✌ Écoute"), el("span", "", "👊 Silence")))],
};

// Les plans : où la caméra place le noyau (centre en % de l'écran, taille). Il reste à droite du texte, plus près ou plus loin,
// et toujours entier : filmer() le réduit s'il touche un bord. À l'atelier, il rétrécit jusqu'au réacteur de l'armure et s'y éteint.
const PLANS = {
  "": [50, 44, .25], intro: [50, 42, .8], mails: [72, 49, .84], cours: [74, 47, .94], pc: [70, 51, .76], documents: [73, 48, .9], appli: [71, 47, .8], video: [74, 49, .96],
  github: [71, 49, .82], reseau: [73, 47, .94], equipe: [75, 46, .86], docteur: [72, 50, .76], telephone: [73, 48, .92], mains: [71, 49, .84], mark2: [50, 46, .1], fin: [50, 37, .72],
};
const NOYAU = .44, MARGE = .035;                         // son rayon à la taille 1 (88vmin de large, hologramme.html) et l'espace gardé au bord, en part du petit côté
const MOTEUR = ["etats", "geometrie", "gl", "2d", ""].map(n => "m/happy-core" + (n && "-" + n) + ".js");
let moteur = null;
/** La musique de la présentation : elle s'efface quand HAPPY parle et remonte entre deux phrases. */
class Musique {
  constructor(jeton) { this.jeton = jeton; this.a = null; this.v = 0; this.parle = 0; this.but = 0; this.essai = 0; }
  async lancer(src) {
    this.couper(); if (!src) return;
    const moi = ++this.essai;
    try {
      const r = await fetch(src, { headers: { "X-Jarvis-Token": this.jeton } }); if (!r.ok) throw new Error(r.status);
      const url = URL.createObjectURL(await r.blob()); if (moi !== this.essai) return URL.revokeObjectURL(url);
      const a = this.a = new Audio(url); a.loop = true; a.volume = 0; this.v = 0; this.but = .62; await a.play();
    } catch (e) { console.warn("Présentation sans musique :", e); if (moi === this.essai) this.couper(); }
  }
  /** `niveau` : sa voix, 0 à 1. La musique baisse aussitôt, et attend un silence d'une demi-seconde pour remonter. */
  suivre(dt, niveau) {
    if (!this.a) return;
    this.parle = niveau > .04 ? .5 : Math.max(0, this.parle - dt);
    const cible = this.but * (this.parle > 0 ? .26 : 1); this.v += (cible - this.v) * (1 - Math.exp(-dt / (cible < this.v ? .12 : .7)));
    this.a.volume = Math.max(0, Math.min(1, this.v));
  }
  baisser() { this.but = 0; this.parle = 0; }
  couper() { this.essai++; if (this.a) { this.a.pause(); URL.revokeObjectURL(this.a.src); this.a = null; } }
}
/** HAPPY CORE, chargé à la première présentation seulement. */
const chargerMoteur = () => moteur ||= (async () => {
  for (const src of MOTEUR) await new Promise((ok, non) => { const e = el("script"); e.src = src; e.onload = ok; e.onerror = () => non(new Error(src)); document.head.append(e); });
  return window.HappyCore;
})().catch(e => { moteur = null; throw e; });

/** @param {{ pause: (oui: boolean) => void, armure: (acte: string) => Promise<void> | void, dire: (quoi: "prete" | "vue", mesures?: object) => void, jeton: string, film: () => boolean }} o */
export function creerPresentation(o) {
  const z = $("#presentation"), CANAL = "presentation", musique = new Musique(o.jeton);
  let coeur = null, image = 0, niveau = 0, points = null, poussieres = [], avant = 0, minuteurs = [], essai = 0, attend = false;
  const cam = { x: 50, y: 44, s: .25, o: 0, vx: 0, vy: 0, vs: 0, vo: 0 };                // position du noyau, et sa vitesse
  const apres = (ms, f) => { minuteurs.push(setTimeout(f, ms)); };
  const dire = etat => window.HappyCore?.publier(CANAL, etat);

  /** Le noir, avant tout le reste. Rend le numéro de cet essai : ce qui arrive après un arrêt ne compte plus. */
  function ouvrir() {
    const moi = ++essai; minuteurs.forEach(clearTimeout); minuteurs = [];
    document.body.classList.add("presente"); z.hidden = false; z.classList.remove("sort", "vue", "nu"); z.dataset.cle = ""; $("#pz-scene").textContent = $("#pz-dit").textContent = ""; o.pause(true);
    Object.assign(cam, { x: 50, y: 44, s: .25, o: 0, vx: 0, vy: 0, vs: 0, vo: 0 }); avant = 0;
    if (!image) image = requestAnimationFrame(filmer);
    return moi;
  }
  /** Tout ce qui est lourd se fait ici, derrière le noir : le noyau, l'armure, l'atelier. HAPPY ne commence qu'ensuite, et plus rien n'attend. */
  async function preparer(c) {
    const moi = ouvrir(); attend = true; z.classList.add("attend");
    const [, mesures] = await Promise.allSettled([allumer(moi), o.armure("prepare", c.objet)]);
    if (moi === essai) o.dire("prete", mesures.value);
  }
  function debut(c) {
    const moi = attend ? essai : ouvrir(); attend = false; z.classList.remove("attend"); musique.lancer(c.musique);
    return allumer(moi);
  }
  async function allumer(moi) {
    if (coeur) return;
    try {
      const HC = await chargerMoteur(); if (moi !== essai || z.hidden || coeur) return;
      const toile = el("canvas"); $("#pz-noyau").append(toile);
      coeur = HC.creer(toile, { canal: CANAL, densite: 1600, largeurMax: 960, film: o.film(), audio: () => niveau });
      if (z.dataset.cle) dire("parole");
    } catch (e) { console.warn("Présentation sans noyau :", e); }                                      // la voix et les textes suffisent
  }
  /** Un ressort sans rebond : il part doucement, arrive doucement, et change de cap sans à-coup. */
  function glisser(nom, cible, dt, duree) {
    const w = 2 / duree, x = w * dt, k = 1 / (1 + x + .48 * x * x + .235 * x * x * x), v = "v" + nom, d = cam[nom] - cible, e = (cam[v] + w * d) * dt;
    cam[v] = (cam[v] - w * e) * k; cam[nom] = cible + (d + e) * k;
  }
  function filmer(t) {
    if (z.hidden) { image = 0; return; }
    image = requestAnimationFrame(filmer);
    const dt = Math.min(.05, avant ? (t - avant) / 1000 : .016), cle = z.dataset.cle, [x, y, s] = PLANS[cle] || PLANS.mails, haut = innerHeight > innerWidth, vue = z.classList.contains("vue"); avant = t; musique.suivre(dt, niveau);
    glisser("x", haut ? 50 : x, dt, .95); glisser("y", haut && cle !== "mark2" ? 26 : y, dt, .95); glisser("s", s, dt, 1.05); glisser("o", vue || !coeur || attend ? 0 : 1, dt, .7);
    // la caméra respire : même quand rien ne change, le plan vit
    const px = (cam.x / 100 + .006 * Math.sin(t / 3100)) * innerWidth, py = (cam.y / 100 + .008 * Math.sin(t / 2300 + 1)) * innerHeight, n = $("#pz-noyau");
    const petit = Math.min(innerWidth, innerHeight), place = Math.min(px, py, innerWidth - px, innerHeight - py) - MARGE * petit;     // jusqu'au bord le plus proche
    const taille = Math.max(0, Math.min(cam.s * (1 + .012 * Math.sin(t / 2700)), place / (NOYAU * petit)));
    n.style.transform = `translate3d(${px.toFixed(2)}px, ${py.toFixed(2)}px, 0) translate(-50%, -50%) scale(${taille.toFixed(4)})`;
    n.style.opacity = Math.max(0, Math.min(1, cam.o)).toFixed(3);
    const cache = vue && cam.o < .01; if (n.hidden !== cache) n.hidden = cache;           // pendant l'armure, la carte graphique n'a qu'elle à dessiner
    if (poussieres.length) dessinerPoussieres(t);
  }
  /** Le bouquet final : des points d'or partent du cœur. */
  function bouquet() {
    points = $("#pz-poussieres"); points.width = innerWidth * devicePixelRatio; points.height = innerHeight * devicePixelRatio; const t = performance.now();
    poussieres = Array.from({ length: 150 }, () => { const a = Math.random() * 6.283, v = .08 + Math.random() * .34; return { x: Math.cos(a) * v, y: Math.sin(a) * v, t, vie: 1800 + Math.random() * 2400, r: .8 + Math.random() * 1.8 }; });
  }
  function dessinerPoussieres(t) {
    const g = points.getContext("2d"), k0 = devicePixelRatio, cx = cam.x / 100 * innerWidth, cy = cam.y / 100 * innerHeight;
    g.setTransform(k0, 0, 0, k0, 0, 0); g.clearRect(0, 0, innerWidth, innerHeight); g.fillStyle = "#ffb964";
    poussieres = poussieres.filter(p => t - p.t < p.vie);
    for (const p of poussieres) { const a = Math.max(0, t - p.t), k = 1 - Math.exp(-a / 900); g.globalAlpha = (1 - a / p.vie) * .9; g.fillRect(cx + p.x * k * innerHeight * 1.9, cy + p.y * k * innerHeight * 1.9, p.r * 1.6, p.r * 1.6); }
  }
  /** Le plan d'avant s'efface pendant que le nouveau arrive. */
  function relever(id) {
    const vieux = $("#" + id); if (!vieux.textContent) return vieux;
    const neuf = vieux.cloneNode(false); vieux.removeAttribute("id"); vieux.classList.add("part"); vieux.after(neuf); apres(700, () => vieux.remove());
    return neuf;
  }
  function etape(c) {
    const avantCle = z.dataset.cle, dit = relever("pz-dit"), s = relever("pz-scene");
    // la copie d'un plan garde ses marques : celles qui ne servent plus s'enlèvent
    z.dataset.cle = c.cle; s.className = "pz-scene plan"; s.dataset.cle = dit.dataset.cle = c.cle; if (c.objet) s.dataset.objet = c.objet; else delete s.dataset.objet; s.style.setProperty("--duree", c.duree + "s"); dit.textContent = c.dit;
    dire(avantCle ? "traitement" : "parole"); if (avantCle) apres(650, () => dire("parole"));                         // il s'emballe au passage d'un plan à l'autre, puis reparle
    const t0 = avantCle ? .28 : .9;                                                                    // le texte laisse d'abord partir l'ancien
    if (c.titre) s.append(plus(t0, el("h2", "", c.titre)));
    if (c.phrase) s.append(plus(t0 + .2, el("p", "phrase", "« " + c.phrase + " »")));
    if (c.sous) s.append(plus(t0 + .35, el("p", "sous", c.sous)));
    if (VIGNETTES[c.cle]) s.append(plus(t0 + .3, bloc("vignette v-" + c.cle, el("small", "", "Exemple"), ...VIGNETTES[c.cle]())));
    dit.classList.add("vient"); dit.style.setProperty("--quand", t0 + "s");
    if (c.cle === "mark2") montrerAtelier(c.objet);
    else if (avantCle === "mark2") { z.classList.remove("nu"); void z.offsetWidth; z.classList.remove("vue"); allumer(essai); o.armure("range"); apres(1000, () => o.pause(true)); }               // l'atelier vit encore pendant que le noir revient
    if (c.cle === "fin") apres(900, bouquet);
  }
  /** Le noir ne s'ouvre qu'une fois l'atelier vraiment dessiné. HAPPY le sait, et laisse le temps de le regarder. */
  async function montrerAtelier(objet) {
    const moi = essai, la = () => moi === essai && z.dataset.cle === "mark2"; o.pause(false);
    const mesures = await o.armure("montre", objet); if (!la()) return;
    z.classList.add("vue"); o.dire("vue", mesures);
    apres(1100, () => { if (la()) { z.classList.add("nu"); eteindre(); } });       // plus rien par-dessus, et la carte graphique est toute à l'atelier
  }
  function eteindre() { coeur?.fermer(); coeur = null; $("#pz-noyau").textContent = ""; }
  /** `fondu` : la fin normale s'éteint en douceur ; Échap et « stop » coupent net. */
  function fin(fondu) {
    if (z.hidden || z.classList.contains("sort")) { if (!fondu && !z.hidden) fermer(); return; }
    if (z.dataset.cle === "mark2") o.armure("range");
    if (fondu && z.dataset.cle === "fin") { z.classList.add("sort"); musique.baisser(); document.body.classList.remove("presente"); o.pause(false); apres(1000, fermer); } else fermer();
  }
  function fermer() {
    essai++; attend = false; musique.couper(); minuteurs.forEach(clearTimeout); minuteurs = []; o.pause(false);
    document.body.classList.remove("presente"); z.hidden = true; z.classList.remove("sort", "vue", "nu", "attend"); poussieres = [];
    document.querySelectorAll("#presentation .part").forEach(e => e.remove());
    eteindre();
  }
  return {
    get enCours() { return !z.hidden && !z.classList.contains("sort"); }, set niveau(v) { niveau = v; }, cam, get coeur() { return coeur; }, musique,
    recevoir(c) { if (c.acte === "prepare") return preparer(c); if (c.acte === "debut") return debut(c); if (c.acte === "etape") return etape(c); return fin(c.acte === "fin"); },
  };
}
