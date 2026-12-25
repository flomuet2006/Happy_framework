// H.A.P.P.Y. 10.2 — Réglages › Général › Langue : français (par défaut), une autre langue prête, ou celle de Windows.
// Le choix est gardé par HAPPY (happy_langue.py) et s'applique tout de suite, sans redémarrer ; la traduction est faite par langue.js.
const L = window.HappyLangue;
let etat = null, api = null, toast = () => {};

/** Remplit chaque rangée .lg-choix : les réglages, et l'assistant de première installation. */
export function dessiner() {
  if (!etat) return;
  document.querySelectorAll(".lg-choix").forEach(rangee);
  const n = document.querySelector("#lg-note");
  if (n) n.textContent = etat.langue === "fr" ? "HAPPY s'affiche et te répond en français." : "HAPPY s'affiche, t'écoute et te répond dans cette langue." + (etat.langue === "en" ? "" : " Traduction automatique, relue en partie : certaines phrases longues peuvent être maladroites.")
    + (etat.voix === false ? " Il manque la voix de cette langue : je réponds par écrit (Réglages › Audio pour la télécharger)." : "");
}
function rangee(z) {
  z.innerHTML = "";
  const bouton = (code, nom, lang) => {
    const b = document.createElement("button"); b.type = "button"; b.dataset.langue = code; b.setAttribute("role", "radio"); b.setAttribute("aria-checked", String(etat.choix === code));
    b.className = etat.choix === code ? "actif" : ""; const s = document.createElement("span"); s.textContent = nom; b.appendChild(s);
    if (lang) { s.lang = lang; s.setAttribute("translate", "no"); }                       // « English » reste « English »
    b.onclick = () => choisirLangue(code); z.appendChild(b);
  };
  etat.disponibles.forEach(l => bouton(l.code, l.nom, l.code)); bouton("auto", "Automatique (langue de Windows)");
}
export async function choisirLangue(code) {
  const r = await api("langue", { langue: code });
  if (!r || !r.ok) { toast((r && r.message) || "HAPPY ne répond pas.", "erreur"); return; }
  await majLangue(r);
}
/** Les langues que l'on peut choisir : [{ code, nom }]. */
export const languesPretes = () => (etat && etat.disponibles) || [];
/** Appelée au démarrage, après un choix et quand la langue change ailleurs (à la voix, par exemple). */
export async function majLangue(e) {
  if (!e || !e.langue || !e.disponibles) return;
  etat = e; await L.changer(e.langue); dessiner();
}
export function initLangue(o) { api = o.api; toast = o.toast; }
