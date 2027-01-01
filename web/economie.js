// HAPPY · mode Économie : un seul état pour toute l'appli (page, nouvelle interface, hologramme, caméra, gestes).
//
// Il s'allume dès qu'une de ces raisons est vraie :
//   choix   ton réglage (Réglages › Système, palette Ctrl+K, pastille) ou le profil « Économie » du Docteur PC.
//           C'est la seule raison gardée par HAPPY : la caméra, les gestes et l'hologramme la suivent aussi ;
//   systeme Windows, macOS ou Linux demande moins d'animations (réglage d'accessibilité) ;
//   auto    le PC n'arrive plus à suivre les animations ;
//   nuit    le mode Nuit ;
//   essais  HAPPY teste du code avant de l'envoyer : les tests ont besoin du processeur.
// Le couper à la main efface toutes les raisons : rien ne le rallume avant le prochain démarrage (ou la nuit suivante).

/**
 * Relance une boucle de dessin dans `ms` millisecondes. Demander chaque image de l'écran pour n'en dessiner qu'une sur
 * deux ou sur quatre fait quand même travailler le navigateur 60 fois par seconde : ici, il dort entre deux dessins.
 * `visible` faux : rien n'est à l'écran, on vérifie seulement de temps en temps, sans demander d'image.
 */
export function planifier(f, ms, visible = true) {
  if (!visible) { setTimeout(() => f(performance.now()), ms); return; }
  if (ms < 30) { requestAnimationFrame(f); return; }
  const debut = document.timeline?.currentTime ?? performance.now();                   // l'heure de l'image en cours
  const image = t => t - debut < ms - 5 ? requestAnimationFrame(image) : f(t);         // écran à 120 ou 144 Hz
  setTimeout(() => requestAnimationFrame(image), ms - 13);
}

const raisons = { choix: false, systeme: false, auto: false, nuit: false, essais: false };
const ORDRE = ["choix", "systeme", "auto", "nuit", "essais"];
const POURQUOI = {
  choix: "réglage choisi", systeme: "ton système demande moins d'animations",
  auto: "le PC avait du mal à suivre", nuit: "mode Nuit",
  essais: "des tests de code sont en cours",
};
const abonnes = [];
let enregistrer = null, coupe = false, nuitRefusee = false, essaisRefuses = false;

function appliquer() {
  const raison = ORDRE.find(r => raisons[r]) || "";
  document.body.classList.toggle("reduit", !!raison);
  document.body.dataset.eco = raison;
  for (const f of abonnes) f(!!raison, POURQUOI[raison] || "");
}

export const economie = {
  get actif() { return ORDRE.some(r => raisons[r]); },
  get pourquoi() { return POURQUOI[ORDRE.find(r => raisons[r])] || ""; },
  /** Appelle f(actif, pourquoi) tout de suite, puis à chaque changement. */
  suivre(f) { abonnes.push(f); f(this.actif, this.pourquoi); },
  /** sauver(actif) garde ton choix dans HAPPY ; `initial` est la valeur déjà gardée. */
  demarrer(initial, sauver) {
    enregistrer = sauver; raisons.choix = !!initial;
    const m = matchMedia("(prefers-reduced-motion: reduce)");
    raisons.systeme = m.matches;
    m.addEventListener?.("change", () => { raisons.systeme = m.matches; appliquer(); });
    appliquer();
  },
  /** Valeur venue de HAPPY (Docteur PC, autre fenêtre) : appliquée sans être renvoyée. */
  recu(actif) { if (!!actif !== raisons.choix) { raisons.choix = !!actif; appliquer(); } },
  /** Ton choix : il passe avant tout le reste et il est gardé. */
  choisir(actif) {
    coupe = !actif; nuitRefusee = !actif && raisons.nuit; essaisRefuses = !actif && raisons.essais;
    if (!actif) for (const r of ORDRE) raisons[r] = false;
    raisons.choix = !!actif;
    appliquer(); enregistrer?.(!!actif);
  },
  basculer() { this.choisir(!this.actif); return this.actif; },
  /** Le PC rame -> true si le mode vient d'être allumé pour ça. */
  rame() { if (coupe || this.actif) return false; raisons.auto = true; appliquer(); return true; },
  nuit(oui) {
    if (!oui) nuitRefusee = false;
    const v = !!oui && !nuitRefusee;
    if (v !== raisons.nuit) { raisons.nuit = v; appliquer(); }
  },
  /** Des tests tournent (ou non). Coupé à la main, il reste coupé jusqu'aux prochains tests. */
  essais(oui) {
    if (!oui) essaisRefuses = false;
    const v = !!oui && !essaisRefuses;
    if (v !== raisons.essais) { raisons.essais = v; appliquer(); }
  },
};
