// H.A.P.P.Y. — HAPPY-DEV : la fenêtre où l'on développe en discutant (happy_dev.py).
// À gauche les chantiers, au milieu la discussion, à droite ce qui est modifié à part. Rien n'est écrit dans le projet sans « Appliquer ».
import { rendreMarkdown, diffLignes } from "./md.js";
import { initListeProjets } from "./projets.js";

const JETON = document.querySelector('meta[name="jarvis-jeton"]').content, $ = s => document.querySelector(s), t = x => window.HappyLangue ? HappyLangue.t(x) : x;
const COTE_IMAGE = 1568, PLANCHES = 3, PAR_PLANCHE = 9, TEXTE_MAX = 60000;
let E = { projets: [], ias: [], chantiers: [], annules: [] }, C = null, jointes = [], colle = true, prevu = 0;

// Dans la fenêtre de HAPPY (l'onglet du haut), la page qui l'encadre est là ; dans sa propre fenêtre, non.
const HOTE = parent !== window && parent.HAPPY ? parent : null;
let cible = "", quel = "";                                                      // l'accueil : à quoi s'applique ce que tu écris

async function api(corps, route = "dev") {
  try {
    const r = await fetch("/api/" + route, { method: corps ? "POST" : "GET", headers: { "Content-Type": "application/json", "X-Jarvis-Token": JETON }, body: corps && JSON.stringify(corps) });
    return await r.json();
  } catch { return { ok: false, message: "HAPPY ne répond pas. Est-il encore ouvert ?" }; }
}
async function agir(cle, valeur) {
  const r = await api({ action: "regler", cle, valeur });
  if (r.message) avis(r.message, r.ok === false);
  if (r.chantier && (!C || r.chantier.id === C.id || cle === "nouveau" || cle === "nouveau_projet")) { C = r.chantier; rendre(); }
  return r;
}
function avis(texte, rate = false) {
  const a = $("#avis"); a.textContent = texte; a.hidden = false; a.classList.toggle("rate", rate);
  clearTimeout(avis.fin); avis.fin = setTimeout(() => a.hidden = true, 4000 + texte.length * 50);
}
const el = (balise, classe, texte) => { const e = document.createElement(balise); if (classe) e.className = classe; if (texte !== undefined) e.textContent = texte; return e; };
const perso = (balise, classe, texte) => { const e = el(balise, classe, texte); e.setAttribute("translate", "no"); return e; };
function bouton(texte, f, classe = "") { const b = el("button", "btn " + classe, texte); b.type = "button"; b.onclick = f; return b; }

function fenetre(titre, corps, boutons, large = false) {
  return new Promise(fini => {
    const avant = document.activeElement, fond = el("div", "modale"), boite = el("div", "modale-boite" + (large ? " large" : ""));
    boite.setAttribute("role", "dialog"); boite.setAttribute("aria-modal", "true"); boite.setAttribute("aria-label", titre);
    const zone = el("div", "modale-corps"), bas = el("div", "modale-actions");
    typeof corps === "string" ? zone.textContent = corps : zone.append(corps);
    const fermer = v => { document.removeEventListener("keydown", touche, true); fond.remove(); avant?.focus?.(); fini(v); };
    const touche = e => { if (e.key === "Escape") { e.stopPropagation(); fermer(null); } };
    fenetre.fermer = fermer;
    for (const [texte, valeur, classe] of boutons) bas.append(bouton(texte, () => fermer(valeur), classe));
    boite.append(el("h3", "", titre), zone, bas); fond.append(boite); document.body.append(fond);
    fond.onmousedown = e => { if (e.target === fond) fermer(null); };
    document.addEventListener("keydown", touche, true);
    (zone.querySelector("textarea, input, button") || bas.lastChild).focus();
  });
}
const demander = (titre, texte, oui, classe = "primaire") => fenetre(titre, texte, [["Annuler", false], [oui, true, classe]]);

// ------------------------------------------------------------------ dessin
const VERBES = { lister: "Regarde les fichiers", chercher: "Cherche", plan: "Parcourt", lire: "Lit", remplacer: "Modifie", creer: "Crée", renommer: "Renomme partout", traduire: "Traduit", tester: "Teste", regarder: "Regarde le résultat", internet: "Cherche sur Internet", page: "Lit une page web", verifier: "Vérifie en vrai", acquis: "Redit tes anciennes demandes", constater: "Le code ne dit pas la même chose que toi", remettre_cles: "Remet le nom interne d'avant, pour garder ce que tu as enregistré", relayer: "Une autre IA essaie à sa façon", pieges: "Pièges trouvés dans le travail fini", planifier: "Son plan", decouper: "L'architecte a découpé le travail en morceaux", chercher_cause: "Une autre IA cherche pourquoi ça bloque", garder: "Je garde la meilleure version", relire: "Relecture : points vérifiés", reprendre: "Reprend autrement, avec une autre IA si possible" };
function etapes(m, vif) {
  const d = el("details", "dv-etapes"), actes = m.etapes.filter(e => e.verbe !== "dit");
  d.open = vif || ouverts.has(m.date); d.ontoggle = () => vif ? 0 : d.open ? ouverts.add(m.date) : ouverts.delete(m.date);
  d.append(el("summary", "", `${actes.length} étape${actes.length > 1 ? "s" : ""}`));
  const l = el("ol");
  for (const e of m.etapes) {
    if (e.verbe === "dit") { l.append(perso("li", "dit", e.texte)); continue; }
    const li = el("li", e.ok ? "" : "rate"); li.append(el("span", "", VERBES[e.verbe] || e.verbe), " "); if (e.texte) li.append(["tester", "verifier", "acquis"].includes(e.verbe) ? el("span", "", e.texte) : perso("code", "", e.texte));
    if (["pieges", "planifier", "decouper", "chercher_cause", "constater"].includes(e.verbe)) { if (e.detail) { const p = el("details", "dv-plan"); p.append(el("summary", "", "Voir"), perso("pre", "", e.detail)); li.append(p); } }
    else if (e.detail) { li.append(" "); if (e.verbe !== "verifier") li.append(el("span", "", "refusé")); li.title = e.detail; }
    if (e.bilan) li.append(perso("p", "dv-bilan", e.bilan));
    if (e.photo && (vif || e !== m.etapes.findLast(x => x.photo))) li.append(photo(e.photo));
    l.append(li);
  }
  d.append(l); return d;
}
/** La photo du résultat, demandée une seule fois : la discussion est redessinée à chaque étape. */
const photos = new Map();
function photo(fichier) {
  const b = el("button", "dv-photo"), i = el("img"), id = C.id; b.type = "button"; b.setAttribute("aria-label", t("Agrandir la photo du résultat")); i.alt = t("Photo du résultat"); b.append(i);
  if (!photos.has(fichier)) photos.set(fichier, api({ action: "regler", cle: "vue", valeur: { id, fichier } }).then(r => r.image || ""));
  photos.get(fichier).then(x => { if (x) i.src = x; else b.remove(); });
  b.onclick = () => { const g = el("img", "dv-grande"); g.src = i.src; g.alt = i.alt; fenetre("Ce que HAPPY-DEV a vu", g, [["Fermer", null]], true); };
  return b;
}

// ------------------------------------------------------------------ la barre : où en est le travail, et combien de temps encore
const ETAPES = { liste: "Je note ce que tu demandes", code: "L'IA écrit le code", tests: "Les tests tournent", regard: "Je regarde le résultat", relecture: "Une autre IA relit" };
function duree(s) { const m = Math.max(1, Math.round(s / 60)); return m; }
function restant(T, passe) {
  if (T.pause) return `Tes IA se reposent. Prochain essai à ${new Date(T.pause * 1000).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
  const haut = T.haut - passe, bas = Math.max(0, T.bas - passe);
  if (haut < 5) return "Un peu plus long que prévu…";
  if (haut < 60) return "Encore moins d'une minute";
  const a = duree(bas), b = duree(haut); return a === b ? (a > 1 ? `Encore environ ${a} minutes` : "Encore environ une minute") : `Encore ${a} à ${b} minutes environ`;
}
const chrono = s => s < 60 ? `${s} s` : s < 3600 ? `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s` : `${Math.floor(s / 3600)} h ${String(Math.floor(s % 3600 / 60)).padStart(2, "0")} min`;
/** Depuis combien de temps le travail est lancé. */
function depuis(lance) {
  const p = el("p", "dv-depuis"), poser = () => { p.textContent = `En cours depuis ${chrono(Math.max(0, Math.round(Date.now() / 1000 - lance)))}`; };
  poser(); clearInterval(depuis.horloge); depuis.horloge = setInterval(() => p.isConnected ? poser() : clearInterval(depuis.horloge), 1000); return p;
}
/** Les IA qui travaillent sur la demande, comme les agents de l'équipe. Le temps de celle qui répond avance : sans ça, une réponse longue a l'air d'une panne. */
const FAIT = { code: "Écrit le code", lecture: "Relit et vérifie", repos: "Limite atteinte ou en pause", prete: "Prête" };
const TEINTES = ["#5fd7ff", "#ffc857", "#7ee2a8", "#c9a2ff", "#ff9d7a", "#8fb4ff", "#f28fc4", "#b8d86b"];
function equipe(ias) {
  const l = el("ul", "dv-ias"); l.setAttribute("aria-label", t("Les IA qui travaillent"));
  for (const [k, a] of ias.entries()) {
    const li = el("li", a.etat), n = a.code + a.lecture, dit = el("span", "", a.compte && a.etat === "repos" ? "Compte à activer sur son site" : FAIT[a.etat]), s = el("small"); li.style.setProperty("--c", TEINTES[k % TEINTES.length]);
    li.append(perso("b", "", a.nom), dit); if (a.modele) li.append(perso("span", "dv-modele", a.modele.split("/").pop()));
    if (a.depuis) { const h = perso("i"), poser = () => { h.textContent = `${Math.max(0, Math.round(Date.now() / 1000 - a.depuis))} s`; }; poser(); li.append(h); clearInterval(equipe.horloge); equipe.horloge = setInterval(() => h.isConnected ? poser() : clearInterval(equipe.horloge), 1000); }
    s.append(el("span", "", n > 1 ? `${n} réponses` : n ? "1 réponse" : "Pas encore de réponse")); if (a.refus) s.append(" · ", el("span", "", a.refus > 1 ? `${a.refus} échecs` : "1 échec")); li.append(s); l.append(li);
  }
  return l;
}
/** Entre deux nouvelles de HAPPY, le temps descend tout seul, seconde par seconde. */
function barre() {
  const T = C.temps, d = el("div", "dv-avance"), b = el("div", "dv-barre"), i = el("i"), q = el("span", "dv-quoi", C.info || ETAPES[T.etape] || "HAPPY-DEV travaille…"), r = el("span", "dv-reste-temps");
  b.setAttribute("role", "progressbar"); b.setAttribute("aria-label", t("Avancement")); b.setAttribute("aria-valuemin", 0); b.setAttribute("aria-valuemax", 100);
  d.classList.toggle("pause", !!T.pause); b.append(i); const bas = el("div"); bas.append(q, r); d.append(b, bas); if (C.lance) d.append(depuis(C.lance)); if (C.equipe?.length) d.append(equipe(C.equipe));
  const poser = () => {
    const passe = T.pause ? 0 : Math.max(0, Date.now() / 1000 - T.maj), milieu = (T.bas + T.haut) / 2 || 1, part = T.pause ? T.part : Math.min(.98, T.part + (1 - T.part) * .9 * Math.min(1, passe / milieu));
    const haut = Math.max(part, barre.vu.id === C?.id && barre.vu.date === d.dataset.date ? barre.vu.part : 0); barre.vu = { id: C?.id, date: d.dataset.date, part: haut };
    i.style.width = (haut * 100).toFixed(1) + "%"; b.setAttribute("aria-valuenow", Math.round(haut * 100)); const x = restant(T, passe); if (r.dataset.x !== x) { r.dataset.x = x; r.textContent = x; }
  };
  d.dataset.date = C.messages[C.messages.length - 1]?.date || ""; poser(); clearInterval(barre.horloge); barre.horloge = setInterval(() => d.isConnected ? poser() : clearInterval(barre.horloge), 1000);
  return d;
}
barre.vu = {};
const ouverts = new Set();
function message(m, dernier) {
  if (m.de === "note") {
    const d = el("div", "dv-msg note" + (m.ok === false ? " rate" : "")); d.append(el("span", "", m.texte));
    if (m.sauvegarde && !E.annules.includes(m.sauvegarde)) d.append(bouton("Annuler cette application", async () => {
      if (await demander("Remettre comme avant ?", "Les fichiers de ton projet reviennent à leur version d'avant. Les modifications restent ici, à part.", "Remettre")) { await agir("annuler", { id: C.id, nom: m.sauvegarde }); await charger(); rendre(); }
    }));
    return d;
  }
  if (m.de === "toi") {
    const d = perso("div", "dv-msg toi", m.texte);
    if (m.pieces.length) { const z = el("div"); for (const p of m.pieces) { const s = perso("span", "dv-piece" + (p.erreur ? " rate" : ""), p.nom); s.title = p.erreur || p.contenu.slice(0, 1200); z.append(s); if (p.erreur) z.append(el("small", "", p.erreur)); } d.append(z); }
    return d;
  }
  const d = el("div", "dv-msg happy"), vif = dernier && !m.fini;
  if (m.etapes.length) d.append(etapes(m, vif));
  if (vif && C.etat !== "autorisation") d.append(C.temps ? barre() : el("div", "dv-cours", C.info || "HAPPY-DEV travaille…"));
  if (m.texte) { const c = m.systeme ? el("p", "", m.texte) : perso("div", "md"); if (!m.systeme) c.innerHTML = rendreMarkdown(m.texte); d.append(c); }
  if (m.detail) d.append(perso("p", "dv-bloque", m.detail));
  if (m.fini && m.mis) d.append(el("p", "dv-depuis", `Temps passé : ${chrono(m.mis)}`));
  const vue = m.fini && m.etapes.findLast(e => e.photo); if (vue) d.append(photo(vue.photo));
  if (dernier && C.etat === "autorisation") { const z = el("div", "dv-choix"); z.append(bouton("Autoriser les tests", () => agir("autoriser", { id: C.id, oui: true }), "primaire"), bouton("Pas maintenant", () => agir("autoriser", { id: C.id, oui: false }))); d.append(z); }
  else if (dernier && C.etat === "libre" && m.choix?.length) {           // les réponses de HAPPY se traduisent, celles que l'IA propose sont déjà dans ta langue
    const z = el("div", "dv-choix"); z.append(...m.choix.map((x, k) => { const b = m.systeme ? bouton(x, () => repondre(x), k ? "" : "primaire") : perso("button", "btn" + (k ? "" : " primaire"), x); b.type = "button"; if (!m.systeme) b.onclick = () => repondre(x); return b; })); d.append(z);
  }
  else if (dernier && C.etat === "libre" && C.reprendre) { const z = el("div", "dv-choix"), n = (C.points || []).filter(p => p.etat === "a_faire").length; if (n) z.append(el("span", "dv-reste", n > 1 ? `Il reste ${n} points.` : "Il reste 1 point.")); z.append(bouton("Continuer", () => agir("continuer", { id: C.id }), "primaire")); d.append(z); }
  return d;
}
const ETATS = { travail: "travaille…", attend: "attend une IA", autorisation: "attend ton accord" };
function liste() {
  $("#chantiers").replaceChildren(...E.chantiers.map(ligne));
  if (!E.chantiers.length) $("#chantiers").append(el("p", "dv-rien", "Tes chantiers s'affichent ici."));
}
function ligne(c) {
  const b = el("button"); b.type = "button"; if (C && c.id === C.id) b.setAttribute("aria-current", "true");
    const s = el("small"); s.append(perso("span", "", c.projet)); if (ETATS[c.etat]) { s.append(" · "); s.append(el("span", "vif", ETATS[c.etat])); }
    if (c.changements) { s.append(" · "); s.append(el("span", "", c.changements > 1 ? `${c.changements} fichiers à appliquer` : "1 fichier à appliquer")); }
    b.dataset.etat = ETATS[c.etat] ? c.etat : c.changements ? "pret" : "libre";
    b.append(c.titre ? perso("b", "", c.titre) : el("b", "", "Nouveau chantier"), s); b.onclick = () => ouvrir(c.id); return b;
}
const POINTS = { a_faire: "À faire", fait: "Vérifié dans le code", a_verifier: "Sans preuve dans le code : vérifie-le toi-même" };
/** Un point de ta demande. Seule la relecture le coche. */
function point(p) {
  const l = el("li", p.etat), d = el("div"); d.append(perso("span", "", p.texte));
  if (p.etat === "a_verifier") d.append(el("small", "", POINTS.a_verifier)); else if (p.etat === "a_faire" && p.manque) d.append(perso("small", "", p.manque));
  l.title = t(POINTS[p.etat]); l.append(el("b", "lecteur", POINTS[p.etat]), d);
  const x = el("button", "", "✕"); x.type = "button"; x.setAttribute("aria-label", t("Retirer ce point")); x.onclick = () => agir("point_retirer", { id: C.id, texte: p.texte }); l.append(x);
  return l;
}
const TESTS = { a_faire: "Pas encore testé.", ok: "", echec: "", impossible: "" };
function rendre() {
  liste();
  document.body.classList.toggle("ouvert", !!C);
  document.body.classList.toggle("accueil", !C);
  for (const s of ["#haut", "#fil", ".dv-ia"]) $(s).hidden = !C;
  for (const s of ["#accueil-haut", "#accueil-bas"]) $(s).hidden = !!C;
  $("#ecrire").hidden = false; $("#envoyer").textContent = C ? "Envoyer" : "C'est parti";
  const fil = $("#fil");
  if (!C) return accueil();
  const travaille = C.etat === "travail" || C.etat === "attend", dernier = C.messages[C.messages.length - 1];
  C.titre ? ($("#titre").textContent = C.titre) : ($("#titre").textContent = t("Nouveau chantier"));
  $("#projet").textContent = C.projet.nom;
  const ia = $("#ia"), choix = [{ id: "auto", nom: t("Automatique") }, ...E.ias]; if (!choix.some(x => x.id === C.ia)) choix.push({ id: C.ia, nom: C.ia });
  if (document.activeElement !== ia) { ia.replaceChildren(...choix.map(x => { const o = perso("option", "", x.nom); o.value = x.id; return o; })); ia.value = C.ia; }
  const bas = colle || fil.scrollHeight - fil.scrollTop - fil.clientHeight < 60, haut = fil.scrollTop;
  fil.replaceChildren(...C.messages.map(m => message(m, m === dernier)));
  if (!C.messages.length) fil.append(exemple());
  fil.scrollTop = bas ? fil.scrollHeight : haut; colle = false;
  $("#arreter").hidden = !travaille; $("#info").textContent = C.absent ? "Le dossier de ce projet n'est plus là." : travaille ? (dernier?.de === "happy" ? "Tu peux déjà écrire la suite." : C.info) : "";
  const noms = Object.keys(C.changements).sort();
  const demandes = C.points || [], restent = demandes.filter(p => p.etat === "a_faire").length, large = noms.length > 0 || demandes.length > 0;
  $("#nombre").textContent = noms.length || ""; $("#droite").hidden = !large; document.body.classList.toggle("modifie", large); suivi(noms.length);
  for (const s of ["#actions", "#titre-modifs", "#droite .sous"]) $(s).hidden = !noms.length;
  $("#demandes").hidden = !demandes.length; $("#faits").textContent = `${demandes.length - restent} / ${demandes.length}`;
  $("#points").replaceChildren(...demandes.map(point));
  $("#fichiers").replaceChildren(...noms.map(n => {
    const x = C.changements[n], b = el("button", "dv-fichier"), s = el("small"); b.type = "button";
    if (x.nouveau) s.append(el("span", "", "Nouveau"), " "); s.append(el("span", "plus", "+" + x.plus), " ", el("span", "moins", "−" + x.moins)); if (x.test) s.append(" ", el("span", "garde", "Test existant modifié : vérifie pourquoi"));
    b.append(perso("b", "", n), s); b.onclick = () => differences(n); return b;
  }));
  const z = $("#tests"), e = C.etat_tests; z.hidden = !e; z.className = e;
  if (e) {
    z.replaceChildren(el("div", "", e === "a_faire" ? TESTS.a_faire : C.tests.resume));
    if (e !== "a_faire" && C.tests.echecs.length) { const u = perso("ul"); u.append(...C.tests.echecs.map(x => el("li", "", x))); z.append(u); }
  }
  for (const b of ["#tester", "#tester-tout", "#appliquer"]) $(b).disabled = C.etat !== "libre" || C.absent;
  $("#tester-tout").hidden = !C.projet.happy;
}
/** Où en est le chantier : l'idée, le code, les tests, l'application dans le projet. */
function suivi(n) {
  const pose = !n && C.messages.some(m => m.sauvegarde && !E.annules.includes(m.sauvegarde)), e = C.etat_tests;
  const pas = [["Idée", C.messages.length > 0], ["Code", n > 0 || pose], ["Tests", pose || e === "ok"], ["Appliqué", pose]], ici = pas.findIndex(p => !p[1]);
  $("#suivi").replaceChildren(...pas.map(([nom, fait], k) => { const l = el("li", fait ? "fait" : k === ici ? "ici" : "", nom); if (k === 2 && e === "echec") l.className = "rate"; if (k === ici) l.setAttribute("aria-current", "step"); return l; }));
}
function viser(genre, id = "") {
  const autres = E.projets.filter(p => !p.happy);
  if (genre === "happy" && !E.projets.some(p => p.happy)) genre = "";
  cible = genre === "projet" && !autres.length ? "nouvelle" : genre || (E.projets.some(p => p.happy) ? "happy" : "nouvelle");
  quel = id || (autres.some(p => p.id === quel) ? quel : autres[0]?.id || "");
  for (const b of document.querySelectorAll("#cible button")) { b.setAttribute("aria-pressed", String(b.dataset.cible === cible)); b.hidden = b.dataset.cible === "happy" ? !E.projets.some(p => p.happy) : b.dataset.cible === "projet" && !autres.length; }
  const s = $("#quel"); s.replaceChildren(...autres.map(p => { const o = perso("option", "", p.nom); o.value = p.id; return o; })); s.value = quel; s.hidden = cible !== "projet"; $("#nom").hidden = cible !== "nouvelle";
}
function accueil() {
  $("#droite").hidden = true; document.body.classList.remove("modifie"); $("#arreter").hidden = true; $("#info").textContent = "";
  $("#sans-ia").hidden = E.ias.length > 0; $("#une-ia").hidden = E.ias.length !== 1; if (document.activeElement !== $("#quel")) viser(cible, quel);
  const suite = E.chantiers.filter(c => ETATS[c.etat] || c.changements).slice(0, 6);            // ce qui attend quelque chose de toi, ou qui travaille
  const r = E.reussite; $("#reussite").hidden = !r?.total; if (r?.total) $("#reussite").textContent = `Tes derniers travaux : ${r.finis} finis sur ${r.total}, dont ${r.premier} du premier coup.`;
  retenter(); examen(); $("#reprendre").hidden = !suite.length; $("#recents").replaceChildren(...suite.map(ligne));
}
// un travail raté : il propose de le reprendre, tu dis oui ou non (happy_dev_carnet.py)
function retenter() {
  const r = E.a_reprendre, z = $("#retenter-corps"); $("#retenter").hidden = !r?.id; if (!r?.id) return;
  const vu = JSON.stringify([r, E.causes]); if (z.dataset.vu === vu) return;
  z.dataset.vu = vu;
  const p = el("p"); p.append(el("span", "", r.cause)); if (r.detail) p.append(" ", perso("small", "", r.detail));
  const b = el("div", "dv-choix"); b.append(bouton("Oui, retente", async () => { await agir("rate_reprendre", { id: r.id }); await charger(); ouvrir(r.id); }, "primaire"), bouton("Non, laisse", async () => { await agir("rate_laisser", { id: r.id }); await charger(); rendre(); }));
  z.replaceChildren(perso("b", "", r.demande), p, b);
  if (E.causes?.length) { const l = el("ul", "dv-causes"); l.append(...E.causes.slice(0, 3).map(([c, n]) => { const li = el("li"); li.append(el("span", "", c), " ", perso("b", "", "× " + n)); return li; })); z.append(el("h3", "", "Ses ratés, du plus fréquent au plus rare"), l); }
}
// ------------------------------------------------------------------ l'examen (happy_dev_examen.py)
const nombre = x => String(x).replace(".", ","), jour = d => new Date(d * 1000).toLocaleDateString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const temps = s => s < 60 ? "moins d'une minute" : `${Math.round(s / 60)} min`;
const GENRES = { rapide: "Rapide", complet: "Complet", nova: "Comme sur HAPPY", pieges: "Pièges", neufs: "Nouveaux pièges" };
function examen() {
  const X = E.examen || { passes: [] }, x = X.en_cours, z = $("#ex-corps"), c = [];
  if (x) {
    const b = el("div", "dv-barre"), i = el("i"), d = el("div", "dv-avance"), l = el("div"); b.append(i); d.append(b, l); d.classList.toggle("pause", !!x.attend);
    const part = (x.faits + (x.nb_points ? .9 * x.faits_points / x.nb_points : 0)) / x.sujets; i.style.width = Math.max(2, part * 100).toFixed(1) + "%";
    b.setAttribute("role", "progressbar"); b.setAttribute("aria-label", t("Avancement")); b.setAttribute("aria-valuemin", 0); b.setAttribute("aria-valuemax", 100); b.setAttribute("aria-valuenow", Math.round(part * 100));
    l.append(el("span", "dv-quoi", `Demande ${Math.min(x.faits + 1, x.sujets)} sur ${x.sujets}`)); if (x.titre) l.append(el("span", "dv-reste-temps", x.titre));
    c.push(d); if (x.attend) c.push(el("p", "", "Tes IA sont en pause ou ne répondent pas. L'examen reprend tout seul."));
    if (x.lance) c.push(depuis(x.lance));
    if (x.equipe?.length) c.push(equipe(x.equipe));
    if (x.note !== null) c.push(el("p", "", `Note pour l'instant : ${nombre(x.note)} sur 20`));
    c.push(bouton("Arrêter l'examen", () => agir("examen_arreter").then(charger)));
  } else {
    c.push(el("p", "", "Toujours les mêmes demandes, sur des projets inventés, notées par le programme. C'est comme ça qu'on sait si HAPPY-DEV progresse, et quelle IA code le mieux."));
    const b = bouton("Passer l'examen", passer, "primaire"); b.disabled = !E.ias.length; c.push(b);
  }
  if (X.passes.length) { const l = el("ul", "dv-notes"); l.append(...X.passes.map(copie)); c.push(l); }
  z.replaceChildren(...c);
}
function copie(x) {
  const li = el("li"), b = el("button"), g = el("b", "", x.note === null ? "Pas de note" : `${nombre(x.note)} / 20`), s = el("small"); b.type = "button";
  s.append(perso("span", "", `v${x.version}`), " · ", el("span", "", GENRES[x.genre])); if (x.ia_nom) s.append(" · ", perso("span", "", x.ia_nom)); s.append(" · ", el("span", "", x.etat === "arrete" ? `Arrêté : ${x.faits} sur ${x.sujets}` : x.parfaits > 1 ? `${x.parfaits} demandes parfaites sur ${x.sujets}` : `${x.parfaits} demande parfaite sur ${x.sujets}`), " · ", perso("span", "", jour(x.date)));
  b.append(g, s); if (x.ecart) b.append(perso("em", x.ecart > 0 ? "plus" : "moins", (x.ecart > 0 ? "+" : "−") + nombre(Math.abs(x.ecart)))); b.onclick = () => details(x.id); li.append(b); return li;
}
async function passer() {
  const z = el("div", "dv-passer"), genre = el("select", "champ"), ia = el("select", "champ"), ligne = (nom, s) => { const l = el("label", ""); l.append(el("span", "", nom), s); return l; };
  for (const [v, x] of [["rapide", "Rapide : 4 demandes"], ["complet", "Complet : 14 demandes"], ["nova", "Comme sur HAPPY : 10 demandes"], ["pieges", "Pièges : 9 demandes"], ["neufs", "Nouveaux pièges : 6 demandes"]]) { const o = el("option", "", x); o.value = v; genre.append(o); }
  const o = el("option", "", "Toutes, comme d'habitude"); o.value = "auto"; ia.append(o, ...E.ias.map(x => { const o = perso("option", "", x.nom); o.value = x.id; return o; }));
  z.append(ligne("Longueur", genre), ligne("Qui écrit le code", ia), el("p", "", "Le rapide utilise environ 40 à 150 demandes de tes IA gratuites, le complet environ 150 à 500. Si une limite est atteinte, l'examen attend et reprend tout seul."),
    el("p", "", "Les programmes écrits par tes IA sont lancés sur une copie, sans Internet et sans accès à tes fichiers."));
  const F = E.forfaits || { pauses: [], envoyees: [] };
  if (F.envoyees.length) z.append(el("p", "", `Demandes envoyées aujourd'hui : ${F.envoyees.map(([n, k]) => `${n} ${k}`).join(", ")}`));
  if (F.pauses.length) z.append(el("p", "", `En pause en ce moment : ${F.pauses.join(", ")}. La note peut être plus basse que d'habitude.`));
  const choix = fenetre("Passer l'examen", z, [["Annuler", false], ["Commencer", true, "primaire"]]);
  if (await choix) { await agir("examen_lancer", { genre: genre.value, ia: ia.value }); await charger(); if (!C) rendre(); }
}
function tableau(tetes, lignes) {
  const tb = el("table", "dv-table"), h = el("tr"); h.append(...tetes.map(x => el("th", "", x))); tb.append(h);
  for (const l of lignes) { const r = el("tr"); r.append(...l.map(x => { const d = el("td"); d.append(x); return d; })); tb.append(r); } return tb;
}
async function details(id) {
  const r = await api({ action: "regler", cle: "examen_lire", valeur: { id } }); if (!r.ok) return avis(r.message, true);
  const x = r.copie, z = el("div", "dv-details"), n = v => perso("span", "", v);
  z.append(el("p", "", `Temps total : ${temps(x.secondes)}. Demandes aux IA : ${x.appels}.`));
  z.append(tableau(["Demande", "Points", "Temps", "Demandes aux IA"], x.details.map(s => [el("span", "", s.nom), s.etat !== "note" ? el("span", "", "Pas faite") : s.total ? n(`${s.points} / ${s.total}`) : el("span", "", "Pas notée"), s.etat === "note" ? el("span", "", temps(s.secondes)) : "", s.etat === "note" ? n(s.appels) : ""])));
  if (x.ias.length) z.append(el("h4", "", "Les IA qui ont répondu"), tableau(["IA", "Code", "Relecture", "Refus", "Secondes par réponse"], x.ias.map(a => [n(a.nom), n(a.code), n(a.lecture), n(a.refus), n(nombre(a.secondes))])));
  z.append(el("p", "sous", "Un petit écart entre deux examens peut venir du hasard : refais-le avant de conclure."));
  const reprendre = x.etat === "arrete" && !E.examen?.en_cours;
  if (await fenetre(x.note === null ? "Examen" : `Examen : ${nombre(x.note)} / 20`, z, [...(reprendre ? [["Reprendre l'examen", "reprendre", "primaire"]] : []), ["Fermer", null]], true) === "reprendre") { await agir("examen_continuer", { id }); await charger(); if (!C) rendre(); }
}
/** L'accueil : « projets » descend jusqu'à la liste. */
function allerAccueil(ou = "") {
  if (ou) lever();                                                       // tes projets sont ici : l'écran de pause ne les cache pas
  C = null; colle = true; rendre(); $("#centre").scrollTo({ top: 0 });
  if (ou === "projets") { relireProjets(); $("#p-projets").scrollIntoView(); } else $("#texte").focus();
}
/** Le premier message ouvre le chantier. */
async function commencer() {
  const nom = $("#nom").value.trim();
  if (cible === "nouvelle" && !nom) { avis("Donne un nom à ta nouvelle application.", true); $("#nom").focus(); return false; }
  const r = await agir(cible === "nouvelle" ? "nouveau_projet" : "nouveau", cible === "nouvelle" ? nom : { projet: cible === "happy" ? "happy" : quel });
  if (r.ok && cible === "nouvelle") { $("#nom").value = ""; relireProjets(); cible = "projet"; quel = r.chantier.projet.id; }
  return r.ok;
}
function exemple() {
  const z = el("div", "dv-vide"); z.append(el("h2", "", "Dis-moi ce que tu veux"), el("p", "", "Une chose à la fois marche le mieux : « le bouton X ne fait rien », « ajoute Y sur la page Z ». Tu peux aussi juste discuter d'une idée."),
    el("p", "", "Le code nécessaire est envoyé à tes IA connectées. Tes clés et tes données de HAPPY ne le sont jamais."));
  return z;
}
async function differences(rel) {
  const r = await agir("fichier", { id: C.id, rel }); if (!r.ok) return;
  const d = diffLignes(r.avant, r.apres), z = perso("div", "dv-diff");
  for (const [g, l] of d.lignes.slice(0, 4000)) z.append(el("div", g === "+" ? "p" : g === "-" ? "m" : g === "@" ? "s" : "", (g === "@" ? "" : g + " ") + l));
  const choix = await fenetre(rel, z, C.etat === "libre" ? [["Retirer cette modification", "retirer", "danger"], ["Fermer", null]] : [["Fermer", null]], true);
  if (choix === "retirer" && await demander("Retirer cette modification ?", "HAPPY-DEV oublie ce qu'il a changé dans ce fichier.", "Retirer", "danger")) agir("retirer", { id: C.id, rel });
}
// ------------------------------------------------------------------ captures, vidéos, fichiers
const toile = (l, h) => { const c = document.createElement("canvas"); c.width = l; c.height = h; return c; };
async function image(fichier) {
  const i = await createImageBitmap(fichier), k = Math.min(1, COTE_IMAGE / Math.max(i.width, i.height)), c = toile(Math.round(i.width * k), Math.round(i.height * k)), x = c.getContext("2d");
  x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(i, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", .86);
}
const attendre = (v, nom, faire, ms = 15000) => new Promise((ok, non) => { const fin = setTimeout(() => non(new Error(nom)), ms); v.addEventListener(nom, () => { clearTimeout(fin); ok(); }, { once: true }); v.addEventListener("error", () => { clearTimeout(fin); non(new Error("vidéo")); }, { once: true }); faire(); });
/** Une vidéo devient des planches de 9 images avec leur temps : les IA gratuites ne lisent pas les vidéos. Le son n'est pas lu. */
async function video(fichier) {
  const v = document.createElement("video"), url = URL.createObjectURL(fichier); v.muted = true; v.preload = "auto"; v.playsInline = true;
  try {
    await attendre(v, "loadeddata", () => { v.src = url; });
    if (!isFinite(v.duration)) await attendre(v, "durationchange", () => { v.currentTime = 1e7; });
    const duree = v.duration, n = Math.max(PAR_PLANCHE, Math.min(PLANCHES * PAR_PLANCHE, Math.ceil(duree))), l = 500, h = Math.max(1, Math.round(l * v.videoHeight / v.videoWidth)), planches = [];
    for (let k = 0; k < n; k++) {
      const s = duree * (k + .5) / n, o = k % PAR_PLANCHE; if (!o) planches.push(toile(l * 3, h * Math.ceil(Math.min(PAR_PLANCHE, n - k) / 3)));
      await attendre(v, "seeked", () => { v.currentTime = s; });
      const x = planches[planches.length - 1].getContext("2d"), px = o % 3 * l, py = Math.floor(o / 3) * h, marque = Math.floor(s / 60) + ":" + (s % 60).toFixed(1).padStart(4, "0");
      x.drawImage(v, px, py, l, h); x.fillStyle = "#000"; x.fillRect(px, py, 92, 30); x.fillStyle = "#fff"; x.font = "bold 20px sans-serif"; x.fillText(marque, px + 8, py + 22);
    }
    return planches.map(c => { const k = Math.min(1, COTE_IMAGE / Math.max(c.width, c.height)); if (k === 1) return c.toDataURL("image/jpeg", .82); const p = toile(Math.round(c.width * k), Math.round(c.height * k)); p.getContext("2d").drawImage(c, 0, 0, p.width, p.height); return p.toDataURL("image/jpeg", .82); });
  } finally { URL.revokeObjectURL(url); v.removeAttribute("src"); }
}
async function joindre(fichiers) {
  for (const f of fichiers) {
    if (jointes.length >= 6) { avis("Six pièces jointes au plus.", true); break; }
    $("#info").textContent = t("Je prépare la pièce jointe…");
    try {
      if (f.type.startsWith("image/")) jointes.push({ type: "image", nom: f.name || "capture.jpg", contenu: await image(f) });
      else if (f.type.startsWith("video/")) { const p = await video(f); p.forEach((contenu, k) => jointes.push({ type: "image", nom: `${f.name} (${k + 1}/${p.length})`, contenu })); avis("Vidéo découpée en images. Le son n'est pas lu : écris ce que tu y dis d'important."); }
      else { if (f.size > 400000) throw new Error(); const x = await f.text(); if (x.includes("\u0000")) throw new Error(); jointes.push({ type: "texte", nom: f.name, contenu: x.slice(0, TEXTE_MAX) }); }
    } catch { avis("Je n'arrive pas à lire ce fichier. Essaie une image, une vidéo MP4 ou un fichier texte.", true); }
    $("#info").textContent = "";
  }
  jointes.length = Math.min(jointes.length, 6); montrerJointes();
}
function montrerJointes() {
  $("#jointes").replaceChildren(...jointes.map((p, k) => { const s = perso("span", "dv-piece", p.nom), b = el("button", "", "✕"); b.type = "button"; b.setAttribute("aria-label", t("Retirer")); b.onclick = () => { jointes.splice(k, 1); montrerJointes(); }; s.append(b); return s; }));
}

// ------------------------------------------------------------------ actions
async function charger() { const r = await api(); if (r && r.dispo) E = r; liste(); return r; }
async function ouvrir(id) { const r = await api({ action: "regler", cle: "lire", valeur: { id } }); if (!r.ok) return avis(r.message, true); C = r.chantier; colle = true; rendre(); $("#texte").focus(); }
async function repondre(texte) { colle = true; await agir("envoyer", { id: C.id, texte, pieces: [] }); charger(); }
async function envoyer() {
  const z = $("#texte"), texte = z.value.trim(); if ((!texte && !jointes.length) || $("#envoyer").disabled) return;
  $("#envoyer").disabled = true; colle = true;
  const r = C || await commencer() ? await agir("envoyer", { id: C.id, texte, pieces: jointes }) : { ok: false };
  $("#envoyer").disabled = false;
  if (r.ok) { z.value = ""; z.style.height = ""; jointes = []; montrerJointes(); charger(); }
}
async function appliquer() {
  const n = Object.keys(C.changements).length, sur = C.etat_tests === "ok";
  const restent = (C.points || []).filter(p => p.etat === "a_faire").length;
  if (restent && !await demander("Tout n'est pas fini", `Il reste ${restent} point${restent > 1 ? "s" : ""} de ta demande. Tu peux appliquer ce qui est prêt, et continuer après.`, "Appliquer ce qui est prêt")) return;
  if (!await demander("Appliquer dans ton projet ?", `${n} fichier${n > 1 ? "s" : ""} à écrire. Une sauvegarde est faite avant, et tu peux annuler.`, "Appliquer")) return;
  const r = await api({ action: "regler", cle: "appliquer", valeur: { id: C.id } });
  if (r.a_confirmer && !sur) {
    if (await fenetre("Appliquer quand même ?", r.message, [["Appliquer quand même", true, "danger"], ["Non, attendre", false, "primaire"]])) await agir("appliquer", { id: C.id, forcer: true });
  } else { avis(r.message, !r.ok); if (r.chantier) { C = r.chantier; rendre(); } }
  charger();
}
$("#nouveau").onclick = () => allerAccueil();
$("#cible").onclick = e => { const b = e.target.closest("button"); if (b) { viser(b.dataset.cible); $(cible === "nouvelle" ? "#nom" : "#texte").focus(); } };
$("#quel").onchange = e => { quel = e.target.value; };
$("#nom").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); $("#texte").focus(); } };
$("#ecrire").onsubmit = e => { e.preventDefault(); envoyer(); };
$("#texte").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); envoyer(); } };
$("#texte").oninput = e => { e.target.style.height = "auto"; e.target.style.height = Math.min(240, e.target.scrollHeight + 2) + "px"; };
$("#texte").onpaste = e => { const f = [...e.clipboardData.files]; if (f.length) { e.preventDefault(); joindre(f); } };
$("#joindre").onclick = () => $("#choix").click(); $("#choix").onchange = e => { joindre([...e.target.files]); e.target.value = ""; };
addEventListener("dragover", e => { e.preventDefault(); $("#ecrire").classList.add("depot"); }); addEventListener("dragleave", () => $("#ecrire").classList.remove("depot"));
addEventListener("drop", e => { e.preventDefault(); $("#ecrire").classList.remove("depot"); if (!$("#ecrire").hidden) joindre([...e.dataTransfer.files]); });
$("#ajout").onsubmit = async e => { e.preventDefault(); const z = $("#point"); if (!z.value.trim()) return; const r = await agir("point_ajouter", { id: C.id, texte: z.value }); if (r.ok) z.value = ""; };
$("#arreter").onclick = () => agir("arreter", { id: C.id });
$("#tester").onclick = () => agir("tester", { id: C.id });
$("#tester-tout").onclick = async () => { if (await demander("Lancer tous les tests ?", "Cela prend plusieurs minutes et occupe ton PC.", "Lancer")) agir("tester", { id: C.id, complet: true }); };
$("#appliquer").onclick = appliquer;
$("#ia").onchange = e => { e.target.blur(); agir("ia", { id: C.id, ia: e.target.value }); };
$("#notes").onclick = async () => {
  const z = el("textarea"); z.value = C.notes; z.maxLength = 8000; z.placeholder = t("Exemples : écris les textes en français simple. Ne touche pas à la page d'accueil. Idée pour plus tard : …");
  z.setAttribute("aria-label", t("Règles et idées"));
  const corps = el("div"); corps.append(z);
  if (C.lecons?.length) {
    const l = el("ul", "dv-lecons"), projet = C.projet.id; corps.append(el("h4", "", "Ce que HAPPY-DEV a appris sur ce projet"), l);
    for (const x of C.lecons) { const li = el("li"), b = el("button", "", "✕"); b.type = "button"; b.setAttribute("aria-label", t("Oublier")); b.onclick = async () => { if ((await agir("lecon_retirer", { projet, texte: x })).ok) { li.remove(); C.lecons = C.lecons.filter(y => y !== x); } }; li.append(perso("span", "", x), b); l.append(li); }
  }
  if (C.acquis?.length) {
    const l = el("ul", "dv-lecons"), projet = C.projet.id; corps.append(el("h4", "", "Ce qui doit toujours marcher"), l);
    for (const x of C.acquis) { const li = el("li"), b = el("button", "", "✕"); b.type = "button"; b.setAttribute("aria-label", t("Oublier")); b.onclick = async () => { if ((await agir("acquis_retirer", { projet, dite: x.dite })).ok) { li.remove(); C.acquis = C.acquis.filter(y => y !== x); } }; li.append(perso("span", "", `« ${x.dite} »` + (x.voulu.length ? ` → « ${x.voulu.join(" », « ")} »` : "")), b); l.append(li); }
  }
  if (await fenetre("Règles et idées", corps, [["Annuler", false], ["Enregistrer", true, "primaire"]])) { await agir("notes", { projet: C.projet.id, texte: z.value }); C.notes = z.value; }
};
$("#supprimer").onclick = async () => { if (await demander("Supprimer ce chantier ?", "La discussion et les modifications pas encore appliquées sont effacées. Ton projet ne change pas.", "Supprimer", "danger")) { const r = await agir("supprimer", { id: C.id }); if (r.ok) { C = null; await charger(); rendre(); } } };

/** Les couleurs de HAPPY : celles de la page qui encadre, gardées pour la fenêtre à part. */
function couleurs() {
  const racine = document.documentElement, poser = c => { racine.style.cssText = c.style; racine.dataset.mode = c.mode; racine.dataset.contraste = c.contraste; };
  if (HOTE) {
    document.body.classList.add("integre");
    const h = HOTE.document.documentElement, suivre = () => { const c = { style: h.style.cssText, mode: h.dataset.mode || "sombre", contraste: h.dataset.contraste || "" }; poser(c); localStorage.setItem("happy_dev_couleurs", JSON.stringify(c)); };
    new MutationObserver(suivre).observe(h, { attributes: true, attributeFilter: ["style", "data-mode", "data-contraste"] }); suivre();
  } else {
    const lire = () => { try { const c = JSON.parse(localStorage.getItem("happy_dev_couleurs")); if (c) poser(c); } catch { } };
    addEventListener("storage", e => { if (e.key === "happy_dev_couleurs") lire(); }); lire();
  }
}
couleurs();
if (HOTE) {
  // Les raccourcis de HAPPY marchent aussi quand le curseur est ici : Ctrl+K, F11.
  addEventListener("keydown", e => { if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") || e.key === "F11") { e.preventDefault(); HOTE.document.dispatchEvent(new HOTE.KeyboardEvent("keydown", { key: e.key, ctrlKey: e.ctrlKey, metaKey: e.metaKey, bubbles: true })); HOTE.focus(); } });
  const page = (p, f) => () => { HOTE.HAPPY.coque.allerA("travail"); HOTE.HAPPY.aller(p); f && f(); };
  $("#outils").hidden = false;
  $("#ou-editeur").onclick = page("atelier"); $("#ou-portfolio").onclick = page("atelier", () => HOTE.document.querySelector("#at-portfolio")?.click());
  $("#ou-fenetre").onclick = async () => { const r = await agir("ouvrir"); if (r.ok && !r.ouvert) window.open("dev.html", "happy-dev"); };
}

// ------------------------------------------------------------------ l'écran « En cours de développement »
/** HAPPY-DEV est en pause. Les utilisateurs voient l'écran, sans aucun bouton. Le créateur reconnu, lui, peut l'ouvrir quand même, jusqu'à la fermeture de la fenêtre. */
for (const s of ["#gauche", "#centre", "#droite"]) $(s).inert = true;
function recevoir() {
  $("#pause-texte").textContent = "HAPPY-DEV est en pause. Il reviendra avec une IA plus forte, installée sur ce PC. Tes chantiers sont gardés.";
  $(".dv-suite").hidden = $("#pause-ouvrir").hidden = false; if (sessionStorage.getItem("happy_dev_ouvert")) lever();
}
function lever() { sessionStorage.setItem("happy_dev_ouvert", "1"); $("#pause").hidden = true; for (const s of ["#gauche", "#centre", "#droite"]) $(s).inert = false; }
$("#pause-ouvrir").onclick = () => { lever(); $("#texte").focus(); }; $("#pause-projets").onclick = () => allerAccueil("projets");
for (const [ici, la] of [["#pause-editeur", "#ou-editeur"], ["#pause-portfolio", "#ou-portfolio"]]) { $(ici).hidden = !HOTE; $(ici).onclick = () => $(la).click(); }

// ------------------------------------------------------------------ mes projets (projets.js, la même liste que HAPPY)
const relireProjets = () => document.dispatchEvent(new CustomEvent("happy:flux", { detail: { type: "projets" } }));
async function ajouterDossier() {
  const pont = (HOTE || window).pywebview?.api; let chemin = "";
  if (pont?.choisir_dossier) chemin = await pont.choisir_dossier();
  else {
    const i = el("input", "champ"); i.setAttribute("aria-label", t("Dossier du projet"));
    if (await fenetre("Colle le chemin complet du dossier", i, [["Annuler", false], ["Ajouter", true, "primaire"]])) chemin = i.value;
  }
  if (!(chemin || "").trim()) return;
  const r = await api({ chemin: chemin.trim() }, "projet/dossier"); if (!r.ok) return avis(r.erreur || r.message || "Dossier invalide.", true);
  await charger(); relireProjets(); rendre();
}
initListeProjets({
  api: (route, corps) => api(corps, route), toast: (x, genre) => avis(x, genre === "alerte" || genre === "erreur"), aller() { }, dossierOuvert() { }, rafraichirEditeur() { }, choisirDossier: ajouterDossier,
  modale: ({ titre, corps, boutons }) => fenetre(titre, corps, boutons.map(b => [b.lib, b.valeur, b.classe])),
  choisir: p => { if (!E.projets.some(x => x.id === p.id)) return avis("Dossier introuvable", true); viser("projet", p.id); $("#centre").scrollTo({ top: 0 }); $("#texte").focus(); },
  fichiers: HOTE && (async id => { const r = await api({ action: "regler", cle: "ouvrir", valeur: id }, "projets"); r.ok ? HOTE.document.dispatchEvent(new HOTE.CustomEvent("happy:flux", { detail: { type: "projets", vue: "fichiers" } })) : avis(r.message, true); }),
});

/** Un changement arrive : la discussion ouverte est relue, au plus quelques fois par seconde. */
function rafraichir(id) {
  clearTimeout(prevu); prevu = setTimeout(async () => {
    const r = await charger();
    if (!C && r && r.actif) accueil();
    if (C && (!id || C.id === id)) { const vu = C.id, r = await api({ action: "regler", cle: "lire", valeur: { id: vu } }); if (r.ok && C && C.id === vu) { C = r.chantier; rendre(); } }
  }, 250);
}
(function ecouter() {
  const es = new EventSource("/events?t=" + encodeURIComponent(JETON));
  es.onmessage = ev => { try { const m = JSON.parse(ev.data); if (m.type === "dev") rafraichir(m.id); } catch { } };
  es.onopen = () => rafraichir(); es.onerror = () => { es.close(); setTimeout(ecouter, 3000); };
})();
charger().then(r => { if (r && r.actif === false) { $("#nouveau").disabled = true; $("#fil").replaceChildren(el("div", "dv-vide", "HAPPY-DEV est coupé dans Réglages.")); window.HAPPY_DEV = { coupe: true }; return; } recevoir(); if (!C) rendre(); window.HAPPY_DEV = { pret: true, aller: allerAccueil }; if (HOTE) HOTE.HAPPY.coque.devPret(); });
