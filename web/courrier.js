// H.A.P.P.Y. — Un mail prêt à partir, à l'écran : l'adresse, l'objet et le texte se corrigent sur place (happy_courrier.py, événements « courrier »).
// Ce que tu tapes devient aussitôt le vrai brouillon : « envoie », dit à voix haute, envoie ce que tu vois. Rien ne part sans ton clic ou ta voix.
let O = null, carte = null, minuterie = 0;
const $ = s => carte.querySelector(s);

/** options : api, poser(carte) : au-dessus de la conversation, à la place du noyau, ranger(carte) : traitée, elle rejoint le fil */
export function brancherCourrier(options) { O = options; O.api("courrier").then(r => { if (r?.brouillon) montrer(r.brouillon); }).catch(() => {}); }

const contenu = () => ({ id: +carte.dataset.id, a: $(".a").value, sujet: $(".objet").value, corps: $("textarea").value });
const regler = (cle, valeur) => O.api("courrier", { action: "regler", cle, valeur });
const etat = (texte, souci) => { const z = $(".cr-etat"); z.textContent = texte; z.classList.toggle("souci", !!souci); };
const ajuster = () => { const t = $("textarea"); t.style.height = "auto"; t.style.height = Math.min(420, t.scrollHeight + 2) + "px"; };

function finir(texte) {
  if (!carte) return;
  clearTimeout(minuterie); carte.classList.add("fait"); $("h4 span:last-child").textContent = texte; $(".cq-actions").remove(); $(".cr-etat").remove();
  carte.querySelectorAll("input, textarea").forEach(e => { e.readOnly = true; }); $("textarea").style.height = ""; document.body.classList.remove("cq-courrier"); O.ranger(carte); carte = null;
}

function montrer(m) {
  if (carte && +carte.dataset.id === m.id) { $(".a").value = m.a; $(".objet").value = m.sujet; $("textarea").value = m.corps; ajuster(); etat(""); return; }
  finir("remplacé");
  carte = document.createElement("form"); carte.className = "cq-carte cq-cadre courrier"; carte.dataset.id = m.id; carte.setAttribute("aria-label", "Mail à relire");
  carte.innerHTML = `<h4><span>Mail à relire</span><span>pas encore envoyé</span></h4>
    <label><span>À</span><input class="a" type="text" autocomplete="off" spellcheck="false" translate="no"></label><label><span>Objet</span><input class="objet" type="text" autocomplete="off" translate="no"></label>
    <textarea aria-label="Message" rows="5" translate="no"></textarea><div class="cr-avis" hidden></div>
    <div class="cq-actions"><button type="submit" class="primaire">Envoyer</button><button type="button" class="non">Ne pas envoyer</button></div><div class="cr-etat" role="status"></div>`;
  $(".a").value = m.a; $(".objet").value = m.sujet; $("textarea").value = m.corps;
  if (m.avis) { $(".cr-avis").textContent = m.avis; $(".cr-avis").hidden = false; }
  const c = carte;
  c.oninput = () => { ajuster(); clearTimeout(minuterie); minuterie = setTimeout(async () => { const r = await regler("modifier", contenu()); if (carte === c) etat(r?.message || "", !r?.ok); }, 250); };
  c.onkeydown = e => e.stopPropagation();                     // Échap ou une touche ne pilote pas le reste de la page pendant que tu écris
  c.onsubmit = async e => {
    e.preventDefault(); clearTimeout(minuterie); const b = c.querySelectorAll(".cq-actions button"); b.forEach(x => { x.disabled = true; }); etat("Envoi…");
    const r = await regler("envoyer", contenu()).catch(() => null);
    if (carte === c && !r?.ok) { b.forEach(x => { x.disabled = false; }); etat(r?.message || "HAPPY ne répond pas : le mail n'est pas parti.", true); }
  };
  // la touche Entrée dans un champ n'envoie jamais
  c.querySelectorAll("input").forEach(i => i.addEventListener("keydown", e => { if (e.key === "Enter") e.preventDefault(); }));
  $(".non").onclick = () => regler("retirer", { id: m.id });
  document.body.classList.add("cq-courrier"); O.poser(c); ajuster();
}

/** Un événement « courrier » de HAPPY. */
export function recevoirCourrier(m) {
  if (m.acte === "montrer") montrer(m);
  else if (carte && +carte.dataset.id === m.id) finir(m.acte === "envoye" ? "envoyé" : "non envoyé");
}
