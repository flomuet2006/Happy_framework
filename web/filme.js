// H.A.P.P.Y. — Le point rouge : visible tant que HAPPY filme l'écran (happy_filmer.py), dans l'interface comme dans l'hologramme. Un clic arrête.
let bouton = null, veille = 0, depuis = 0, horloge = 0;
const ecrire = () => { const s = Math.max(0, Math.floor((performance.now() - depuis) / 1000)); bouton.querySelector("b").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
function cacher() { clearInterval(horloge); clearTimeout(veille); bouton?.remove(); bouton = null; }
/** `m` : l'événement « filme » ; `arreter` : ce que fait un clic. HAPPY le répète toutes les deux secondes : s'il se tait, le point disparaît. */
export function recevoirFilme(m, arreter) {
  if (!m.actif) return cacher();
  depuis = performance.now() - m.depuis * 1000;
  if (!bouton) {
    bouton = document.createElement("button"); bouton.type = "button"; bouton.id = "filme"; bouton.title = "Arrêter de filmer"; bouton.setAttribute("aria-label", "Arrêter de filmer"); bouton.innerHTML = '<i></i><b translate="no"></b>';
    bouton.style.cssText = "position:fixed;left:14px;bottom:14px;z-index:9999;display:flex;align-items:center;gap:7px;padding:5px 10px;border:0;border-radius:14px;background:rgba(0,0,0,.55);color:#fff;font:600 12px 'Segoe UI',system-ui,sans-serif;font-variant-numeric:tabular-nums;cursor:pointer";
    bouton.firstChild.style.cssText = "width:10px;height:10px;border-radius:50%;background:#ff3b30";
    bouton.onclick = () => { bouton.disabled = true; arreter(); }; document.body.append(bouton); horloge = setInterval(ecrire, 500);
  }
  ecrire(); clearTimeout(veille); veille = setTimeout(cacher, 9000);
}
