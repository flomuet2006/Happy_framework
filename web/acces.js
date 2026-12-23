// HAPPY · noms accessibles des réglages : un lecteur d'écran annonce « Volume des sons, 35 % » et non « curseur », ou
// « Mode Économie, Activé » et non « Activé ». Chaque ligne .bascule est nommée par son propre texte, déjà à l'écran :
// rien n'est écrit deux fois, et une traduction de la ligne suffit.
const REGLAGES = "input:not([type=hidden]):not([type=file]), select, textarea, button";
let numero = 0;
const idDe = el => el.id || (el.id = `nom-${++numero}`);

export function nommer(racine) {
  for (const ligne of racine.querySelectorAll(".bascule")) {
    const texte = ligne.querySelector(":scope > span");
    if (!texte || !texte.textContent.trim()) continue;
    for (const champ of ligne.querySelectorAll(REGLAGES)) {
      if (champ.hasAttribute("aria-label") || champ.hasAttribute("aria-labelledby") || (champ.labels && champ.labels.length)) continue;
      // un bouton garde son propre texte à la suite : « Accès depuis le téléphone, Désactivé »
      champ.setAttribute("aria-labelledby", champ.tagName === "BUTTON" ? `${idDe(texte)} ${idDe(champ)}` : idDe(texte));
    }
  }
}

/** Nomme les réglages de ces pages, maintenant puis quand HAPPY y ajoute des lignes. */
export function suivre(selecteur) {
  for (const page of document.querySelectorAll(selecteur)) {
    let attente = 0;
    nommer(page);
    new MutationObserver(() => { clearTimeout(attente); attente = setTimeout(() => nommer(page), 150); })
      .observe(page, { childList: true, subtree: true });
  }
}
