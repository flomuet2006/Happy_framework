// HAPPY — téléphone : la tablette hologramme. Le téléphone montre deux marqueurs à la webcam du PC, qui affiche HAPPY en grand autour de lui.
// Rien n'est envoyé : le PC reconnaît le dessin dans SON image. Le gris, assez foncé, évite que l'écran éblouisse la webcam.
import { SUPPORTS, dessinMarque } from "/holo-motifs.js";

const T = SUPPORTS.telephone, CLAIR = "#9a9a9a";
let vue = null, veille = null;
const garderAllume = async () => { try { if (vue && !document.hidden && navigator.wakeLock) veille = await navigator.wakeLock.request("screen"); } catch { /* réglage du téléphone */ } };

export function fermerTablette() {
  if (!vue) return;
  vue.remove(); vue = null; dispatchEvent(new Event("happy:tablette")); document.removeEventListener("visibilitychange", garderAllume);
  veille?.release?.().catch(() => { }); veille = null; if (document.fullscreenElement) document.exitFullscreen().catch(() => { });
}
export function ouvrirTablette() {
  if (vue) return;
  vue = document.createElement("div"); vue.id = "vue-tablette"; vue.setAttribute("role", "dialog"); vue.setAttribute("aria-label", "Tablette hologramme");
  // le téléphone tenu couché, même si l'appli reste droite : la planche est alors tournée d'un quart de tour
  vue.innerHTML = `<div class="tb-planche"><svg viewBox="0 0 ${T.l} ${T.h}" aria-hidden="true"><rect width="${T.l}" height="${T.h}" fill="${CLAIR}"/>${Object.entries(T.marques).map(([n, [x, y]]) => dessinMarque(+n, x, y, T.marque, CLAIR)).join("")}</svg>
    <div class="tb-milieu"><span aria-hidden="true">▲</span><b>Ce côté en haut</b><button type="button" aria-label="Fermer">✕</button></div>
    <p class="tb-conseil"><b>Dis à ton PC : « montre la tablette »</b><span>Puis montre cet écran à la webcam, téléphone couché, sans cacher les deux carrés. S'il brille trop, baisse la luminosité.</span></p></div>`;
  const conseil = vue.querySelector(".tb-conseil");
  vue.onclick = e => { if (e.target.closest("button")) fermerTablette(); else conseil.hidden = !conseil.hidden; };
  document.body.append(vue); dispatchEvent(new Event("happy:tablette")); document.addEventListener("visibilitychange", garderAllume);
  vue.requestFullscreen?.({ navigationUI: "hide" }).catch(() => { }); garderAllume();
}
