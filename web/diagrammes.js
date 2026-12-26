// H.A.P.P.Y. -- dessin des diagrammes (Mermaid) dans un cadre ISOLÉ.
// Le texte d'un diagramme vient de l'IA, donc parfois d'une page web ou d'un mail qu'elle a lu. Mermaid tourne dans un
// cadre « sandbox » sans origine : il ne voit ni la page de HAPPY, ni son jeton, ni le réseau. Le dessin revient en
// texte et s'affiche comme une IMAGE : une image n'exécute jamais de code.
const DELAI_MS = 20000;
let cadre = null, pret = null, numero = 0;
const attentes = new Map();

// Ce code tourne DANS le cadre (envoyé en texte, avec un nonce)
function interieur() {
  const repondre = m => parent.postMessage({ diagramme: true, ...m }, "*");
  addEventListener("message", async e => {
    if (e.source !== parent) return;
    const { id, code, theme } = e.data || {};
    try {
      window.mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme, fontFamily: "Segoe UI, Arial, sans-serif" });
      const { svg } = await window.mermaid.render("jdiag" + id, String(code));
      const zone = document.createElement("div"); zone.innerHTML = svg;
      const s = zone.querySelector("svg"), vue = (s.getAttribute("viewBox") || "").split(/[\s,]+/).map(Number);
      if (vue.length === 4 && vue[2] > 0 && vue[3] > 0) { s.setAttribute("width", vue[2]); s.setAttribute("height", vue[3]); }
      repondre({ id, svg: new XMLSerializer().serializeToString(s) });   // XML bien formé, exigé par une image
    } catch (err) { repondre({ id, erreur: String((err && err.message) || err).slice(0, 300) }); }
    finally { document.querySelectorAll("body > [id^=djdiag]").forEach(x => x.remove()); }
  });
  repondre({ pret: !!window.mermaid });
}

function ouvrirCadre() {
  if (pret) return pret;
  pret = new Promise((ok, ko) => {
    const nonce = [...crypto.getRandomValues(new Uint8Array(16))].map(x => x.toString(16).padStart(2, "0")).join("");
    const biblio = new URL("vendor/mermaid.min.js", import.meta.url).href;
    const regles = `default-src 'none'; script-src 'nonce-${nonce}'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'`;
    cadre = document.createElement("iframe");
    cadre.setAttribute("sandbox", "allow-scripts"); cadre.setAttribute("aria-hidden", "true"); cadre.tabIndex = -1;
    cadre.style.cssText = "position:fixed;left:-10000px;top:0;width:1200px;height:800px;border:0;visibility:hidden;pointer-events:none";
    cadre.srcdoc = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${regles}"><body>`
      + `<script nonce="${nonce}" src="${biblio}"></script><script nonce="${nonce}">(${interieur})()</script>`;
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
