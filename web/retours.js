// H.A.P.P.Y. -- les retours : la question « accepter ou refuser », « Signaler un problème », et chez le créateur la liste des erreurs reçues.
// Tout vient de /api/retours (happy_retours.py). Les textes reçus viennent d'inconnus : ils passent toujours par textContent.
const $ = s => document.querySelector(s);
const el = (balise, classe, texte) => { const e = document.createElement(balise); if (classe) e.className = classe; if (texte != null) e.textContent = texte; return e; };
let api, toast, etat = {};

/** Ce que la loi demande de dire (articles 6 et 13 du RGPD), au même texte dans les deux fenêtres. */
const DROITS = `<p class="bv-note">Le rapport n'est envoyé que si tu es d'accord, et refuser ne change rien pour toi. Cloudflare peut traiter ces données aux États-Unis, sous l'accord entre l'Europe et les États-Unis sur la protection des données.</p>
  <p class="bv-note">Tu peux demander à voir, corriger ou effacer ce que tu as envoyé. Comme rien ne te désigne, donne la date et le texte de ton message. Tu peux aussi te plaindre à la CNIL. <a href="https://www.cnil.fr/fr/adresser-une-plainte" target="_blank" rel="noopener">Adresser une plainte</a></p>
  <p class="bv-note">Une question sur tes données ? <a href="https://github.com/flomuet2006/happy_release" target="_blank" rel="noopener">Contacte le créateur sur GitHub</a></p>`;

function fenetre(titre) {
  const avant = document.activeElement, ov = el("div", "ret-fond"), c = el("div", "ret-carte"), h = el("h2", "bv-titre", titre);
  ov.setAttribute("role", "dialog"); ov.setAttribute("aria-modal", "true"); ov.setAttribute("aria-label", titre);
  c.appendChild(h); ov.appendChild(c); document.body.appendChild(ov);
  const fermer = () => { ov.remove(); if (avant && avant.focus) avant.focus(); };
  ov.addEventListener("keydown", e => {
    if (e.key === "Escape") { e.stopPropagation(); fermer(); }
    if (e.key !== "Tab") return;
    const l = [...c.querySelectorAll("button, textarea, summary")].filter(x => !x.disabled && x.checkVisibility());
    const bord = e.shiftKey ? l[0] : l[l.length - 1];
    if (document.activeElement === bord) { e.preventDefault(); (e.shiftKey ? l[l.length - 1] : l[0]).focus(); }
  });
  return { ov, c, fermer };
}

// ---------------------------------------------------------------- la question du premier lancement
function demander() {
  if ($("#ret-accord")) return;
  const { ov, c, fermer } = fenetre("M'aider à progresser ?"); ov.id = "ret-accord";
  c.insertAdjacentHTML("beforeend", `<p class="bv-intro">Quand je rencontre une erreur, je peux l'envoyer à mon créateur pour qu'il la corrige. Un compte rendu part aussi après chaque mise à jour.</p>
    <ul class="ret-liste"><li><b>Ce qui part :</b> ma version, ton système (par exemple Windows 11) et l'endroit du code où j'ai eu un problème.</li>
    <li><b>Ce qui ne part jamais :</b> tes conversations, ton nom, tes fichiers, tes mails et tes clés.</li></ul>
    <details class="ret-details"><summary>En savoir plus</summary><p class="bv-note">Le rapport est chiffré sur ton PC : seul Florian Muet, le créateur de HAPPY, peut le lire. Il attend dans une boîte hébergée par Cloudflare, qui voit ton adresse IP pendant l'envoi, comme tout site. Il y est effacé après 30 jours au plus, et chez lui après 6 mois. Aucun identifiant ne permet de te retrouver. Si tu as moins de 15 ans, demande à un parent.</p>
      ${DROITS}</details>
    <p class="bv-note">Je marche pareil si tu refuses. Tu peux changer d'avis dans Réglages › Système.</p>
    <div class="ret-choix"><button type="button" class="btn" data-v="0">Refuser</button><button type="button" class="btn" data-v="1">Accepter</button></div>`);
  c.querySelectorAll("[data-v]").forEach(b => b.onclick = async () => {
    const r = await api("retours", { action: "regler", cle: "accord", valeur: b.dataset.v === "1" });
    fermer(); if (r && r.message) toast(r.message, "info"); charger();
  });
  c.querySelector("[data-v]").focus();
}

/** Une seule fenêtre à la fois : la question attend la fin de l'assistant de démarrage. */
function demanderQuandLibre() {
  if (!document.querySelector("#bienvenue, #demarrage")) return demander();
  setTimeout(demanderQuandLibre, 800);
}

// ---------------------------------------------------------------- signaler un problème
export function signaler() {
  if ($("#ret-message")) return;
  const { ov, c, fermer } = fenetre("Signaler un problème"); ov.id = "ret-message";
  c.insertAdjacentHTML("beforeend", `<label class="bv-champ">Qu'est-ce qui n'a pas marché ?<textarea class="champ" id="ret-texte" rows="4" maxlength="1000" placeholder="Par exemple : j'ai cliqué sur Vocal et rien ne s'est passé"></textarea></label>
    <p class="bv-note">Évite les noms et les mots de passe : ton message part tel que tu l'écris, avec les dernières erreurs de HAPPY.</p>
    <details class="ret-details" id="ret-voir"><summary>Voir exactement ce qui part</summary><pre id="ret-apercu" tabindex="0"></pre></details>
    <details class="ret-details"><summary>Tes données et tes droits</summary><p class="bv-note">Ton message est chiffré : seul Florian Muet, le créateur de HAPPY, peut le lire, pour corriger le problème. Il attend 30 jours au plus dans une boîte hébergée par Cloudflare, qui voit ton adresse IP pendant l'envoi, puis reste 6 mois au plus chez lui.</p>
      ${DROITS}</details>
    <p class="bv-msg" id="ret-msg" role="status"></p>
    <div class="ret-choix"><button type="button" class="btn" id="ret-copier">Copier le rapport</button><button type="button" class="btn primaire" id="ret-envoyer">Envoyer</button></div>`);
  const texte = c.querySelector("#ret-texte"), msg = c.querySelector("#ret-msg"), envoyer = c.querySelector("#ret-envoyer");
  const apercu = async () => { const r = await api("retours", { action: "regler", cle: "apercu", valeur: texte.value }); return (r && r.texte) || ""; };
  const voir = async () => { if (c.querySelector("#ret-voir").open) c.querySelector("#ret-apercu").textContent = await apercu(); };
  c.querySelector("#ret-voir").addEventListener("toggle", voir); texte.oninput = () => { clearTimeout(voir.t); voir.t = setTimeout(voir, 300); };
  c.querySelector("#ret-copier").onclick = async () => { await navigator.clipboard.writeText(await apercu()); msg.textContent = "Copié : colle-le dans un message au créateur de HAPPY."; };
  envoyer.hidden = !etat.ouverte;                       // pas de boîte dans cette version : il reste la copie
  envoyer.onclick = async () => {
    envoyer.disabled = true; msg.textContent = "Envoi…";
    const r = await api("retours", { action: "regler", cle: "message", valeur: texte.value }); envoyer.disabled = false;
    if (r && r.ok) { fermer(); toast(r.message, "info"); } else msg.textContent = (r && r.message) || "L'envoi n'a pas marché.";
  };
  texte.focus();
}

// ---------------------------------------------------------------- la page « Signalements » : le créateur accrédité seulement
const date = t => new Date(t * 1000).toLocaleDateString(window.HappyLangue.locale(), { day: "numeric", month: "short" });

function dessinerRecus() {
  const z = $("#ret-erreurs"), m = $("#ret-messages"); z.replaceChildren(); m.replaceChildren();
  const ouvertes = (etat.erreurs || []).filter(g => g.etat !== "corrigee").length;
  $("#ret-bilan").textContent = etat.souci || `Rapports reçus : ${etat.total || 0} · Erreurs à corriger : ${ouvertes} · Mises à jour signalées : ${etat.majs || 0}`;
  for (const g of etat.erreurs || []) {
    const l = el("div", "ret-erreur " + g.etat), haut = el("div", "ret-haut"), boutons = el("div", "rangee");
    haut.append(el("b", "", g.type), el("span", "", `Rapports : ${g.rapports}`)); haut.firstChild.translate = false;
    if (g.etat === "revenue") haut.appendChild(el("em", "", "Revenue après correction"));
    const code = el("code", "", `${g.ou.filter(o => !o.startsWith("dans ")).pop()}${g.precision ? " · " + g.precision : ""}`); code.translate = false;
    const quoi = el("p", "sous", g.quoi); quoi.translate = false;
    const ou = el("p", "sous", `${g.versions.join(", ")} · ${g.systemes.join(", ")} · ${date(g.t)}`); ou.translate = false;
    const copier = el("button", "btn", "Copier pour la corriger"), fait = el("button", "btn", g.etat === "corrigee" ? "Rouvrir" : "Marquer corrigée");
    copier.onclick = async () => { const r = await api("retours", { action: "regler", cle: "texte", valeur: g.sig }); if (r && r.texte) { await navigator.clipboard.writeText(r.texte); toast("Copié : colle-le à ton assistant de code.", "info"); } };
    fait.onclick = async () => { await api("retours", { action: "regler", cle: "corrigee", valeur: g.sig }); charger(); };
    boutons.append(copier, fait); l.append(haut, code, quoi, ou, boutons); z.appendChild(l);
  }
  if (!z.children.length) z.appendChild(el("p", "sous", "Aucune erreur reçue pour l'instant."));
  for (const x of etat.messages || []) {
    const l = el("div", "ret-erreur"), t = el("p", "ret-mot", x.texte), s = el("p", "sous", `${x.version} · ${x.systeme} · ${date(x.t)}`);
    const b = el("div", "rangee"), sup = el("button", "btn", "Supprimer ce message"); b.appendChild(sup);
    sup.onclick = async () => { const r = await api("retours", { action: "regler", cle: "supprimer", valeur: { t: x.t, texte: x.texte } }); if (r && r.message) toast(r.message, "info"); charger(); };
    t.translate = false; s.translate = false; l.append(t, s, b); m.appendChild(l);
  }
  $("#ret-mots").hidden = !m.children.length;
}

/** Visage reconnu au démarrage : ce qui est arrivé depuis la dernière fois. */
function accueil() {
  const n = etat.nouveautes; $("#ret-accueil")?.remove(); if (!etat.accredite || !n || !(n.n_messages || n.n_erreurs)) return;
  const c = el("div", "cq-visage-carte"), liste = el("ul", "ret-liste"), bas = el("div"); c.id = "ret-accueil"; c.setAttribute("role", "status");
  const ligne = (titre, texte) => { const l = el("li"), t = el("span", "ret-court", texte); t.translate = false; l.append(el("strong", "", titre), t); liste.appendChild(l); };
  for (const m of n.messages) ligne("Message", m);
  for (const e of n.erreurs) ligne("Erreur", `${e.type} · ${e.ou}`);
  const voir = el("button", "oui", "Tout voir"), tard = el("button", "", "Plus tard");
  voir.type = tard.type = "button"; voir.onclick = () => { c.remove(); ouvrirPage(); }; tard.onclick = () => c.remove();
  bas.append(voir, tard); c.append(el("b", "", "Tes signalements"), el("p", "", `Nouveaux messages : ${n.n_messages} · Erreurs : ${n.n_erreurs}`), liste, bas); document.body.appendChild(c);
}

export async function charger() {
  const r = await api("retours"); if (!r || !r.dispo) return;
  etat = r;
  $("#ret-ligne").hidden = r.createur || !r.ouverte;
  $("#ret-auto").textContent = r.accord ? "Activé" : "Désactivé"; $("#ret-auto").classList.toggle("primaire", !!r.accord);
  $("#ret-createur").hidden = !r.createur; $("#nav-signalements").hidden = !r.accredite;
  $("#ret-acces").textContent = r.accredite ? "Tes signalements sont ouverts pour cette session." : "Tes signalements s'ouvrent avec ton visage et Windows Hello.";
  $("#ret-page").textContent = r.accredite ? "Ouvrir mes signalements" : "Me reconnaître";
  if (!r.accredite) {                                   // verrouillé : rien ne reste, même caché dans la page
    for (const s of ["#ret-erreurs", "#ret-messages", "#ret-bilan", "#ret-suivi"]) $(s).replaceChildren();
    $("#ret-accueil")?.remove(); $("#ret-jeton").value = ""; $("#ret-ouvrir").hidden = $("#ret-recus").hidden = true;
    if (document.body.dataset.page === "signalements") window.HAPPY.aller("chat");
    return;
  }
  $("#ret-ouvrir").hidden = r.ouverte && r.lisible; $("#ret-recus").hidden = !(r.ouverte && r.lisible);
  dessinerRecus();
  if (document.body.dataset.page === "signalements" && r.nouveautes.jusqu) api("retours", { action: "regler", cle: "lu", valeur: r.nouveautes.jusqu });
}

function ouvrirPage() { window.HAPPY.coque?.allerA("travail"); window.HAPPY.aller("signalements"); }

export function initRetours(outils) {
  ({ api, toast } = outils);
  $("#ret-auto").onclick = async () => { const r = await api("retours", { action: "regler", cle: "accord", valeur: !etat.accord }); $("#ret-info").textContent = (r && r.message) || ""; charger(); };
  $("#ret-signaler").onclick = signaler; $("#dg-signaler").onclick = signaler;
  $("#ret-page").onclick = async () => {
    if (etat.accredite) return ouvrirPage();
    const b = $("#ret-page"); b.disabled = true; $("#ret-info").textContent = "Regarde la webcam…";
    const r = await api("retours", { action: "regler", cle: "deverrouiller" }); b.disabled = false;
    $("#ret-info").textContent = (r && r.message) || "Pas de réponse."; await charger(); if (r && r.ok) ouvrirPage();
  };
  $("#ret-verrouiller").onclick = async () => { const r = await api("retours", { action: "regler", cle: "verrouiller" }); if (r && r.message) toast(r.message, "info"); charger(); };
  $("#ret-relever").onclick = async () => { $("#ret-suivi").textContent = "Je relève la boîte…"; const r = await api("retours", { action: "regler", cle: "relever" }); $("#ret-suivi").textContent = (r && r.message) || ""; charger(); };
  $("#ret-creer").onclick = async () => {
    const champ = $("#ret-jeton"), b = $("#ret-creer"); b.disabled = true; $("#ret-suivi").textContent = "Je crée ta boîte…";
    const r = await api("retours", { action: "regler", cle: "boite", valeur: champ.value }); b.disabled = false;
    if (r && r.ok) champ.value = "";
    $("#ret-suivi").textContent = (r && r.message) || "Pas de réponse."; charger();
  };
  // Une erreur de l'interface : le fichier, la ligne et le type, jamais le message. Dix au plus par ouverture.
  let reste = 10;
  const noter = (e, fichier, ligne) => {
    if (reste-- > 0) api("retours", { action: "regler", cle: "erreur_page", valeur: { type: (e && e.name) || "Error", fichier: String(fichier || "").split(/[?#]/)[0].split("/").pop(), ligne: ligne || 0 } });
  };
  window.addEventListener("error", e => { if (e.filename) noter(e.error, e.filename, e.lineno); });
  window.addEventListener("unhandledrejection", e => { const m = /([^/\s(]+\.js)[^:\s]*:(\d+)/.exec((e.reason && e.reason.stack) || ""); if (m) noter(e.reason, m[1], +m[2]); });
  document.addEventListener("happy:flux", ev => {
    const m = ev.detail; if (m.type === "reseau") charger();   // accréditation ouverte ou fermée
    if (m.type !== "retours") return;
    if (m.ouvrir === "message") signaler();
    if (m.ouvrir === "liste") ouvrirPage();
    if (m.messages) toast(`Nouveaux messages de tes utilisateurs : ${m.messages}`, "alerte");
    if (m.inedites) toast(`Nouvelles erreurs chez tes utilisateurs : ${m.inedites}`, "alerte");
    charger().then(() => { if (m.accueil) accueil(); });
  });
  charger().then(() => { if (etat.demander) demanderQuandLibre(); });
}
