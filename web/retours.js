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
const loc = () => window.HappyLangue.locale();
const date = t => new Date(t * 1000).toLocaleDateString(loc(), { day: "numeric", month: "short" });
const heure = t => new Date(t * 1000).toLocaleTimeString(loc(), { hour: "2-digit", minute: "2-digit" });
const regler = (cle, valeur) => api("retours", { action: "regler", cle, valeur });
let filtre = "ouverts", dejaLu = null;                   // dejaLu : ce qui était vu en entrant, pour que « Nouveau » reste le temps de la visite

const bouton = (texte, f, classe = "") => { const b = el("button", "btn " + classe, texte); b.type = "button"; b.onclick = async () => { b.disabled = true; try { await f(); } finally { b.disabled = false; } }; return b; };
const brut = (balise, classe, texte) => { const e = el(balise, classe, texte); e.translate = false; return e; };        // écrit par un inconnu, ou du code : jamais traduit
const neuf = t => dejaLu !== null && t > dejaLu;

function carteMessage(x) {
  const c = el("article", "ret-fiche" + (x.traite ? " fini" : "")), haut = el("div", "ret-haut"), bas = el("div", "ret-actions");
  haut.append(el("span", "ret-genre message", "Message")); if (neuf(x.t) && !x.traite) haut.append(el("em", "", "Nouveau"));
  haut.append(brut("time", "", `${date(x.t)} ${heure(x.t)}`));
  const soi = { t: x.t, texte: x.texte }, suite = async cle => { const r = await regler(cle, soi); if (r && r.message) toast(r.message, "info"); await charger(); };
  bas.append(bouton(x.traite ? "Rouvrir" : "C'est réglé", () => suite("traite")), bouton("Supprimer", () => suite("supprimer"), "ret-discret"));
  c.append(haut, brut("p", "ret-mot", x.texte), brut("p", "sous", `HAPPY ${x.version} · ${x.systeme}`), bas); return c;
}

function carteErreur(g) {
  const fini = g.etat === "corrigee", c = el("article", "ret-fiche erreur" + (fini ? " fini" : "")), haut = el("div", "ret-haut"), bas = el("div", "ret-actions");
  const ou = g.ou.filter(o => !o.startsWith("dans ")).pop() || g.ou[0];
  haut.append(el("span", "ret-genre", "Erreur"));
  if (g.etat === "revenue") haut.append(el("em", "rouge", "Revenue après correction")); else if (neuf(g.t) && !fini) haut.append(el("em", "", "Nouveau"));
  haut.append(brut("time", "", `${date(g.t)} ${heure(g.t)}`));
  const d = el("details", "ret-technique"), pre = brut("pre", "", [g.type + (g.precision ? " : " + g.precision : ""), ...g.ou].join("\n")); d.append(el("summary", "", "Détails techniques"), pre);
  if (etat.dev && !fini) bas.append(bouton("Corriger avec HAPPY-DEV", async () => { const r = await regler("dev", g.sig); toast((r && r.message) || "Pas de réponse.", r && r.ok ? "info" : "alerte"); if (r && r.ok) window.HAPPY.coque?.allerA("dev"); }, "primaire"));
  if (!fini) bas.append(bouton("Copier", async () => { const r = await regler("texte", g.sig); if (r && r.texte) { await navigator.clipboard.writeText(r.texte); toast("Copié : colle-le à ton assistant de code.", "info"); } }));
  bas.append(bouton(fini ? "Rouvrir" : "C'est corrigé", async () => { await regler("corrigee", g.sig); await charger(); }));
  const signes = el("p", "ret-signes"); signes.append(el("b", "", g.rapports > 1 ? `${g.rapports} PC touchés environ` : "1 PC touché"), brut("span", "", `HAPPY ${g.versions.join(", ")} · ${g.systemes.join(", ")}`));
  c.append(haut, brut("h4", "", g.quoi || g.type), brut("code", "", ou), signes, d, bas); return c;
}

/** Messages et erreurs dans la même liste : les plus récents d'abord, les erreurs revenues tout en haut. */
function dessinerRecus() {
  const erreurs = etat.erreurs || [], messages = etat.messages || [], fini = x => x.traite || x.etat === "corrigee";
  const tout = [...messages.map(x => ({ x, t: x.t, message: true })), ...erreurs.map(x => ({ x, t: x.t }))].sort((a, b) => (b.x.etat === "revenue") - (a.x.etat === "revenue") || b.t - a.t);
  const vues = { ouverts: ["À traiter", o => !fini(o.x)], messages: ["Messages", o => o.message && !fini(o.x)], erreurs: ["Erreurs", o => !o.message && !fini(o.x)], finis: ["Réglés", o => fini(o.x)] };
  $("#ret-tuiles").replaceChildren(...Object.entries(vues).map(([id, [nom, f]]) => { const b = el("button", "ret-tuile"), n = tout.filter(f).length; b.type = "button"; b.setAttribute("aria-pressed", String(filtre === id)); b.append(el("b", n ? "" : "zero", String(n)), el("span", "", nom)); b.onclick = () => { filtre = id; dessinerRecus(); $('#ret-tuiles [aria-pressed="true"]').focus(); }; return b; }));
  $("#ret-bilan").textContent = etat.souci || (etat.releve ? `Dernier relevé à ${heure(etat.releve)}` : ""); $("#ret-bilan").classList.toggle("rouge", !!etat.souci);
  const ouverts = [...$("#ret-liste").querySelectorAll("details[open]")].map(d => d.dataset.id), z = $("#ret-liste"); z.replaceChildren();
  for (const o of tout.filter(vues[filtre][1])) { const c = o.message ? carteMessage(o.x) : carteErreur(o.x), d = c.querySelector("details"); if (d) { d.dataset.id = o.x.sig; d.open = ouverts.includes(o.x.sig); } z.append(c); }
  if (z.children.length) return;
  const v = el("div", "ret-vide");
  if (tout.length) v.append(el("b", "", filtre === "finis" ? "Rien de réglé pour l'instant" : "Tout est réglé"), el("p", "", filtre === "finis" ? "Ce que tu marques comme réglé ou corrigé se range ici." : "Les prochains signalements arriveront ici."));
  else v.append(el("b", "", "Ta boîte est ouverte"), el("p", "", "Aucun signalement pour l'instant. Les utilisateurs pourront t'écrire dès qu'ils auront une version de HAPPY publiée après l'ouverture de ta boîte."), el("p", "", "Pour vérifier que tout marche, clique sur « Tester la boîte » : un message d'essai doit arriver ici."));
  z.append(v);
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

/** La page s'ouvre : ce qui n'a pas encore été vu porte « Nouveau ». */
export function entrer() { dejaLu = null; return charger(); }

async function charger() {
  const r = await api("retours"); if (!r || !r.dispo) return;
  etat = r;
  $("#ret-ligne").hidden = r.createur || !r.ouverte;
  $("#ret-auto").textContent = r.accord ? "Activé" : "Désactivé"; $("#ret-auto").classList.toggle("primaire", !!r.accord);
  $("#ret-createur").hidden = !r.createur; $("#nav-signalements").hidden = !r.accredite;
  $("#ret-acces").textContent = r.accredite ? "Tes signalements sont ouverts pour cette session." : "Tes signalements s'ouvrent avec ton visage et Windows Hello.";
  $("#ret-page").textContent = r.accredite ? "Ouvrir mes signalements" : "Me reconnaître";
  $("#nav-sig").classList.add("cache");
  if (!r.accredite) {                                   // verrouillé : rien ne reste, même caché dans la page
    for (const s of ["#ret-liste", "#ret-tuiles", "#ret-bilan", "#ret-suivi"]) $(s).replaceChildren();
    $("#ret-accueil")?.remove(); $("#ret-jeton").value = ""; $("#ret-ouvrir").hidden = $("#ret-recus").hidden = true;
    if (document.body.dataset.page === "signalements") window.HAPPY.aller("chat");
    return;
  }
  $("#ret-ouvrir").hidden = r.ouverte && r.lisible; $("#ret-recus").hidden = !(r.ouverte && r.lisible);
  const ici = document.body.dataset.page === "signalements", n = r.nouveautes.n_messages + r.nouveautes.n_erreurs;
  if (ici && dejaLu === null) dejaLu = r.lu;
  $("#nav-sig").textContent = n > 99 ? "99+" : n; $("#nav-sig").classList.toggle("cache", !n || ici);
  dessinerRecus();
  if (ici && r.nouveautes.jusqu) api("retours", { action: "regler", cle: "lu", valeur: r.nouveautes.jusqu });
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
  const suivi = (texte, rate = false) => { $("#ret-suivi").textContent = texte; $("#ret-suivi").classList.toggle("rouge", rate); $("#ret-suivi").scrollIntoView({ block: "nearest" }); };
  /** Une action qui parle à Cloudflare : le bouton attend, et la page dit où elle en est. */
  const agir = (sel, attente, cle, valeur) => async () => {
    const b = $(sel); b.disabled = true; suivi(attente);
    const r = await regler(cle, valeur && valeur()); b.disabled = false;
    suivi((r && r.message) || "Pas de réponse.", !(r && r.ok)); await charger(); return r;
  };
  $("#ret-relever").onclick = agir("#ret-relever", "Je relève la boîte…", "relever");
  const essai = agir("#ret-essai", "J'envoie un message d'essai, puis je le relève…", "essai");
  $("#ret-essai").onclick = async () => { filtre = "ouverts"; const r = await essai(); if (r && r.ok && !r.arrive) setTimeout($("#ret-relever").onclick, 60000); };
  const creer = agir("#ret-creer", "Je crée ta boîte…", "boite", () => $("#ret-jeton").value);
  $("#ret-creer").onclick = async () => { const r = await creer(); if (r && r.ok) $("#ret-jeton").value = ""; };
  $("#ret-jeton").onkeydown = e => { if (e.key === "Enter") $("#ret-creer").click(); };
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
