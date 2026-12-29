// Tourne DANS le cadre isolé (diagramme.html) : dessine le diagramme reçu et rend le dessin en texte (voir diagrammes.js).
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
