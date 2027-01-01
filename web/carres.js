// H.A.P.P.Y. — Les deux carrés à scanner avec le téléphone, en plein sur l'écran du PC. Vu dans le téléphone (« Scanner »), le panneau de HAPPY
// recouvre exactement cette page : les carrés sont au milieu de la place qu'il prendra.
import { SUPPORTS, dessinMarque } from "./holo-motifs.js";

const T = SUPPORTS.telephone, GRIS = "#c4c4c4";
let vue = null, oubli = 0;
const touche = e => { if (e.key === "Escape") { e.stopPropagation(); montrerCarres(false); } };
export function montrerCarres(actif) {
  clearTimeout(oubli);
  if (!actif) { vue?.remove(); vue = null; removeEventListener("keydown", touche, true); return; }
  oubli = setTimeout(montrerCarres, 600_000, false);       // oubliés là : ils s'en vont au bout de dix minutes
  if (vue) return;
  const { x, y, l, h } = T.ecran;
  vue = document.createElement("div"); vue.id = "vue-carres"; vue.setAttribute("role", "dialog"); vue.setAttribute("aria-label", "Les carrés à scanner");
  vue.style.cssText = `position:fixed;inset:0;z-index:99999;background:${GRIS};color:#222;font:600 18px/1.4 system-ui,sans-serif;text-align:center`;
  vue.innerHTML = `<svg viewBox="${x} ${y} ${l} ${h}" style="width:100%;height:100%" aria-hidden="true">${Object.entries(T.marques).map(([n, [a, b]]) => dessinMarque(+n, a, b, T.marque, GRIS)).join("")}</svg>
    <p style="position:absolute;left:0;right:0;bottom:3vh;margin:0">Sur ton téléphone : HAPPY, « Tout », « Scanner ». Vise les deux carrés.</p>
    <button type="button" aria-label="Fermer" style="position:absolute;right:16px;top:16px;width:52px;height:52px;border:0;background:none;color:#222;font-size:28px;cursor:pointer">✕</button>`;
  vue.querySelector("button").onclick = () => montrerCarres(false);
  document.body.append(vue); addEventListener("keydown", touche, true);
}
