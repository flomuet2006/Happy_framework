// H.A.P.P.Y. -- dessin des diagrammes (Mermaid) dans un cadre ISOLÉ.
// Le texte d'un diagramme vient de l'IA, donc parfois d'une page web ou d'un mail qu'elle a lu. Mermaid tourne dans un
// cadre « sandbox » sans origine : il ne voit ni la page de HAPPY, ni son jeton, ni le réseau. Le dessin revient en
// texte et s'affiche comme une IMAGE : une image n'exécute jamais de code.
const DELAI_MS = 20000;
let cadre = null, pret = null, numero = 0;
const attentes = new Map();

function ouvrirCadre() {
  if (pret) return pret;
  pret = new Promise((ok, ko) => {
    cadre = document.createElement("iframe");
    cadre.setAttribute("sandbox", "allow-scripts"); cadre.setAttribute("aria-hidden", "true"); cadre.tabIndex = -1;
    cadre.style.cssText = "position:fixed;left:-10000px;top:0;width:1200px;height:800px;border:0;visibility:hidden;pointer-events:none";
    cadre.src = new URL("diagramme.html", import.meta.url).href;           // ses règles arrivent avec la page (happy_serveur.CSP_DIAGRAMME)
    const minuterie = setTimeout(() => { fermerCadre(); ko(new Error("mermaid introuvable")); }, DELAI_MS);
    attentes.set("pret", m => { clearTimeout(minuterie); if (m.pret) ok(cadre); else { fermerCadre(); ko(new Error("mermaid introuvable")); } });
    document.body.appendChild(cadre);
  });
  return pret;
}
function fermerCadre() { if (cadre) cadre.remove(); cadre = null; pret = null; attentes.delete("pret"); }

addEventListener("message", e => {
  if (!cadre || e.source !== cadre.contentWindow || !e.data || e.data.diagramme !== true) return;
  const cle = "pret" in e.data ? "pret" : e.data.id, suite = attentes.get(cle);
  if (suite) { attentes.delete(cle); suite(e.data); }
});

/** Dessine `code` et rend { svg, image } ; lève une erreur si la syntaxe est fausse ou si le dessin est trop long. */
export async function dessiner(code, theme) {
  const c = await ouvrirCadre(), id = ++numero;
  const r = await new Promise((ok, ko) => {
    const minuterie = setTimeout(() => { attentes.delete(id); fermerCadre(); ko(new Error("trop long")); }, DELAI_MS);
    attentes.set(id, m => { clearTimeout(minuterie); ok(m); });
    c.contentWindow.postMessage({ id, code, theme }, "*");             // le cadre n'a pas d'origine : « * » est la seule cible possible
  });
  if (typeof r.svg !== "string" || !r.svg.startsWith("<svg")) throw new Error(r.erreur || "diagramme vide");
  const image = new Image(); image.alt = "Diagramme"; image.className = "diag-img";
  image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(r.svg);
  await image.decode();
  return { svg: r.svg, image };
}
