// H.A.P.P.Y. -- la liste des projets et la barre commune à Projets et à l'Atelier.
// Un clic ouvre un projet, un clic en crée un. Quatre vues : cartes, liste, tableau (par état) et chronologie.
const esc = x => String(x ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const STATUTS = [["idee", "Idée"], ["cours", "En cours"], ["pause", "En pause"], ["fini", "Terminé"]];
const VUES = [["cartes", "Cartes"], ["liste", "Liste"], ["tableau", "Tableau"], ["chronologie", "Chronologie"]];
const JOUR = 86400000;
const nomStatut = s => (STATUTS.find(x => x[0] === s) || STATUTS[1])[1];
const $ = s => document.querySelector(s);

let O = null, projets = [], vue = "cartes", filtre = "", racine = "";

const locale = () => window.HappyLangue.locale();
const date = (t, court) => new Date(t).toLocaleDateString(locale(), court ? { day: "numeric", month: "short" } : { day: "numeric", month: "long", year: "numeric" });
const deJour = iso => new Date(iso + "T12:00:00").getTime();          // « 2027-01-15 » sans décalage de fuseau
const actif = () => projets.find(p => p.actif);
const activite = p => Math.max(p.modifie, p.cree) * 1000;
function echeance(p) {
  if (!p.echeance || p.statut === "fini") return "";
  const reste = Math.round((deJour(p.echeance) - new Date().setHours(12, 0, 0, 0)) / JOUR);
  const texte = reste < 0 ? "En retard" : reste === 0 ? "Pour aujourd'hui" : reste === 1 ? "Pour demain" : `Pour le ${date(deJour(p.echeance), true)}`;
  return `<span class="pj-ech${reste < 0 ? " retard" : reste <= 3 ? " proche" : ""}">${texte}</span>`;
}
const nbFichiers = p => p.beaucoup ? `plus de ${p.fichiers} fichiers` : `${p.fichiers} fichier${p.fichiers > 1 ? "s" : ""}`;

// ---------------------------------------------------------------- barre commune
function barres() {
  const ouvert = actif();
  document.querySelectorAll(".pj-barre").forEach(b => {
    const page = b.dataset.barre, ici = page === "atelier" ? "editeur" : $("#p-projets").dataset.vue;
    b.innerHTML = `<nav class="pj-onglets" aria-label="Projets et Atelier">${[["liste", "Tous les projets"], ["fichiers", "Fichiers"], ["editeur", "Éditeur"]].map(([v, t]) =>
      `<button type="button" data-aller="${v}"${v === ici ? ' aria-current="page"' : ""}${v === "fichiers" && !ouvert ? " disabled" : ""}>${t}</button>`).join("")}</nav>
      <label class="pj-courant"><span>Projet</span><select class="champ" aria-label="Projet ouvert">${ouvert ? "" : '<option value="">Aucun projet ouvert</option>'}${projets.map(p =>
        `<option value="${esc(p.id)}"${p.actif ? " selected" : ""}${p.present ? "" : " disabled"} translate="no">${esc(p.nom)}</option>`).join("")}</select></label>
      <form class="pj-creer" hidden><input class="champ" maxlength="80" placeholder="Nom du projet" aria-label="Nom du projet" autocomplete="off"><button class="btn primaire">Créer</button></form>
      <button type="button" class="btn primaire" data-a="nouveau">＋ Nouveau projet</button>`;
    b.querySelector("select").onchange = e => e.target.value && ouvrir(e.target.value, page === "atelier" ? null : "fichiers");
    b.querySelectorAll("[data-aller]").forEach(x => x.onclick = () => allerA(x.dataset.aller));
    const form = b.querySelector("form"), plus = b.querySelector('[data-a="nouveau"]');
    plus.onclick = () => { form.hidden = false; plus.hidden = true; form.querySelector("input").focus(); };
    form.onsubmit = e => { e.preventDefault(); creer(form.querySelector("input")); };
    form.onkeydown = e => { if (e.key === "Escape") { e.stopPropagation(); form.hidden = true; plus.hidden = false; plus.focus(); } };
  });
}
function allerA(ou) {
  if (O.choisir) return;                                                        // dans HAPPY-DEV : la liste seulement
  if (ou === "liste" && O.versDev && O.versDev()) return;                       // la liste est dans HAPPY-DEV, quand il est là
  if (ou === "editeur") { O.aller("atelier"); return; }
  $("#p-projets").dataset.vue = ou;
  O.aller("projets");
  if (ou === "liste") charger(); else { barres(); O.rafraichirEditeur(); }
}

// ---------------------------------------------------------------- actions
const regler = (cle, valeur) => O.api("projets", { action: "regler", cle, valeur });
function recevoir(r) { if (r && r.projets) { ({ projets, vue, racine } = r); } barres(); rendre(); }
async function agir(cle, valeur) {
  const r = await regler(cle, valeur);
  recevoir(r);
  if (r && r.message) O.toast(r.message, r.ok ? "info" : "alerte");
  return !!(r && r.ok);
}
async function creer(champ) {
  const nom = champ.value.trim(); if (!nom) { champ.focus(); return; }
  const r = await regler("creer", nom);
  if (!r || !r.ok) { O.toast((r && r.message) || "Le projet n'a pas pu être créé.", "alerte"); champ.focus(); return; }   // le nom tapé reste là
  recevoir(r); O.dossierOuvert(r.dossier); allerA("fichiers");
}
async function ouvrir(id, ensuite) {
  const deja = actif(), p = projets.find(x => x.id === id);
  if (!(deja && deja.id === id)) {
    const r = await regler("ouvrir", id);
    recevoir(r);
    if (!r || !r.ok) { O.toast((r && r.message) || "Ce projet ne s'ouvre pas.", "alerte"); return; }
    O.dossierOuvert(r.dossier);
  }
  if (ensuite) allerA(ensuite); else if (p) O.toast(`Projet « ${p.nom} » ouvert.`, "info");
}
async function modifier(p) {
  const corps = document.createElement("div"); corps.className = "pj-fiche";
  corps.innerHTML = `<label>Nom<input class="champ" data-c="nom" maxlength="80" value="${esc(p.nom)}"></label>
    <label>État<select class="champ" data-c="statut">${STATUTS.map(([v, t]) => `<option value="${v}"${v === p.statut ? " selected" : ""}>${t}</option>`).join("")}</select></label>
    <label>Échéance<input class="champ" type="date" data-c="echeance" value="${esc(p.echeance)}"></label>
    <label>Note<textarea class="champ" data-c="note" maxlength="300" rows="3">${esc(p.note)}</textarea></label>
    <p class="sous" translate="no">${esc(p.chemin)}</p>`;
  const choix = await O.modale({ titre: "Modifier le projet", corps, boutons: [{ lib: "Retirer de la liste", classe: "danger", valeur: "retirer" }, { lib: "Annuler", valeur: null }, { lib: "Enregistrer", classe: "primaire", valeur: "ok" }] });
  if (choix === "ok") agir("modifier", { id: p.id, ...Object.fromEntries([...corps.querySelectorAll("[data-c]")].map(x => [x.dataset.c, x.value])) });
  else if (choix === "retirer") { const etait = p.actif; if (await agir("retirer", p.id) && etait) O.dossierOuvert(""); }     // le dossier reste sur le PC
}

// ---------------------------------------------------------------- vues
const choixStatut = p => `<select class="champ pj-statut" data-statut="${esc(p.id)}" aria-label="État de ${esc(p.nom)}">${STATUTS.map(([v, t]) => `<option value="${v}"${v === p.statut ? " selected" : ""}>${t}</option>`).join("")}</select>`;
const boutonOuvrir = (p, contenu, classe) => `<button type="button" class="${classe}" data-ouvrir="${esc(p.id)}"${p.present ? "" : " disabled"}>${contenu}</button>`;
const plus = p => `<button type="button" class="pj-plus" data-modifier="${esc(p.id)}" aria-label="Modifier ${esc(p.nom)}" title="Nom, état, échéance, note">✎</button>`;
const nom = p => `<span><b translate="no">${esc(p.nom)}</b>${p.actif ? '<i class="pj-ici">ouvert</i>' : ""}</span>`;
const infos = p => p.present ? `${nbFichiers(p)}${p.langages.length ? ` · <span translate="no">${esc(p.langages.join(", "))}</span>` : ""}` : "Dossier introuvable";

function carte(p, etat = true) {
  return `<article class="pj-carte${p.actif ? " actif" : ""}">${boutonOuvrir(p, `${nom(p)}<small>${infos(p)}</small>${p.note ? `<em translate="no">${esc(p.note)}</em>` : ""}<small>Modifié le ${date(activite(p), true)}</small>`, "pj-ouvrir")}
    <footer>${etat ? choixStatut(p) : ""}${echeance(p)}${O.fichiers && p.present ? `<button type="button" class="pj-plus" data-fichiers="${esc(p.id)}" aria-label="Fichiers de ${esc(p.nom)}" title="Voir les fichiers">▤</button>` : ""}${plus(p)}</footer></article>`;
}
const RENDU = {
  cartes: l => `<div class="pj-cartes">${l.map(p => carte(p)).join("")}</div>`,
  liste: l => `<div class="pj-defile"><table class="pj-liste"><thead><tr><th>Projet</th><th>État</th><th>Échéance</th><th>Modifié</th><th>Contenu</th><th></th></tr></thead><tbody>${l.map(p =>
    `<tr><td>${boutonOuvrir(p, nom(p), "pj-lien")}</td><td>${choixStatut(p)}</td><td>${echeance(p)}</td><td>${date(activite(p), true)}</td><td>${infos(p)}</td><td>${plus(p)}</td></tr>`).join("")}</tbody></table></div>`,
  tableau: l => `<div class="pj-colonnes">${STATUTS.map(([s, t]) => { const c = l.filter(p => p.statut === s);
    return `<section aria-label="${t}"><h3>${t}<span>${c.length}</span></h3>${c.map(p => carte(p)).join("") || '<p class="vide">Aucun projet</p>'}</section>`; }).join("")}</div>`,
  chronologie: l => {
    const auj = Date.now();
    const lignes = l.map(p => ({ p, d: p.cree * 1000, f: p.echeance ? deJour(p.echeance) : p.statut === "fini" ? activite(p) : auj })).map(x => ({ ...x, f: Math.max(x.f, x.d + JOUR) })).sort((a, b) => a.f - b.f);
    const debut = Math.min(...lignes.map(x => x.d), auj) - 2 * JOUR, fin = Math.max(...lignes.map(x => x.f), auj) + 4 * JOUR, pos = t => (100 * (t - debut) / (fin - debut)).toFixed(2);
    const mois = []; for (const m = new Date(debut); ;) { m.setMonth(m.getMonth() + 1, 1); m.setHours(0, 0, 0, 0); if (m.getTime() > fin) break; mois.push(m.getTime()); }
    const pas = Math.ceil(mois.length / 8);
    return `<div class="pj-chrono"><div class="pj-echelle"><span></span><div>${mois.filter((_, i) => i % pas === 0).map(m => `<i style="left:${pos(m)}%">${new Date(m).toLocaleDateString(locale(), { month: "short", year: "2-digit" })}</i>`).join("")}<b style="left:${pos(auj)}%">Aujourd'hui</b></div></div>
      ${lignes.map(({ p, d, f }) => `<div class="pj-rang">${boutonOuvrir(p, nom(p), "pj-lien")}<div class="pj-piste"><u style="left:${pos(auj)}%"></u><span class="${esc(p.statut)}" style="left:${pos(d)}%;width:${(pos(f) - pos(d)).toFixed(2)}%" title="${esc(date(d) + " → " + date(f))}"></span></div>${echeance(p) || `<small>${nomStatut(p.statut)}</small>`}</div>`).join("")}</div>`;
  },
};
function rendre() {
  const zone = $("#pj-accueil .pj-vue"); if (!zone) return;
  document.querySelectorAll("#pj-accueil [data-vue]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.vue === vue)));
  const m = filtre.toLowerCase(), l = projets.filter(p => !m || [p.nom, p.note, p.chemin, p.langages.join(" ")].join(" ").toLowerCase().includes(m));
  zone.innerHTML = l.length ? RENDU[vue](l) : `<div class="vide pj-vide">${projets.length ? "Aucun projet ne correspond." : "Aucun projet pour l'instant.<br>« ＋ Nouveau projet » crée un dossier, « Ajouter un dossier » reprend un projet déjà sur ton PC."}</div>`;
}
async function charger() { recevoir(await O.api("projets")); }

export function initListeProjets(outils) {
  O = outils;
  const page = $("#p-projets"); page.dataset.vue = "liste";
  $("#pj-accueil").innerHTML = `<div class="halo"></div><div class="pj-outils"><input class="champ" type="search" placeholder="Retrouver un projet…" aria-label="Retrouver un projet" autocomplete="off">
      <div class="pj-vues" role="group" aria-label="Affichage des projets">${VUES.map(([v, t]) => `<button type="button" data-vue="${v}">${t}</button>`).join("")}</div>
      <button type="button" class="btn" data-a="ajouter">Ajouter un dossier</button></div><div class="pj-vue"></div>`;
  const zone = $("#pj-accueil"), champ = zone.querySelector("input");
  champ.oninput = () => { filtre = champ.value.trim(); rendre(); };
  champ.onkeydown = e => { if (e.key === "Enter") zone.querySelector("[data-ouvrir]:not(:disabled)")?.click(); };
  zone.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.ouvrir) O.choisir ? O.choisir(projets.find(p => p.id === b.dataset.ouvrir)) : ouvrir(b.dataset.ouvrir, "fichiers");
    else if (b.dataset.fichiers) O.fichiers(b.dataset.fichiers);
    else if (b.dataset.modifier) modifier(projets.find(p => p.id === b.dataset.modifier));
    else if (b.dataset.vue) { vue = b.dataset.vue; rendre(); regler("vue", vue); }
    else if (b.dataset.a === "ajouter") O.choisirDossier();
  });
  zone.addEventListener("change", e => { if (e.target.dataset.statut) agir("modifier", { id: e.target.dataset.statut, statut: e.target.value }); });
  document.addEventListener("happy:flux", async ({ detail: m }) => {            // « ouvre le projet… » dit à la voix
    if (m.type !== "projets") return;
    const r = await O.api("projets"); recevoir(r);
    if (m.vue === "fichiers" && r) { O.dossierOuvert(r.dossier); O.montrer && O.montrer(); }
    allerA(m.vue);
  });
  charger();
}
export const dossierAjoute = () => { charger(); allerA("fichiers"); };
export const pageProjets = () => { if ($("#p-projets").dataset.vue === "liste") charger(); };
